"""Opt-in research on the public McClellan XLS. No official inputs are written."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen

import pandas as pd

from mbss.analytics.stats import summarize
from mbss.backtest.events import event_study
from mbss.c_reference_audit import PUBLICATION_DATE
from mbss.collectors.calendar import as_utc, market_sessions
from mbss.collectors.mcclellan_page import (
    XLS_URL, audit_publisher_page, collect_publisher_page,
)
from mbss.collectors.quality import validate_dataset
from mbss.collectors.revisions import audit_breadth_revision
from mbss.collectors.sources import load_inputs, parse_mcclellan, utc_now
from mbss.indicators.core import breadth_ratio, ema
from mbss.models import Event
from mbss.pipeline import dump
from mbss.signals.core import expansion_events, zbt_events


MODE = 'MCCLELLAN_RESEARCH_ONLY'
COUNTS = ['advances', 'declines']


def _collect_xls(raw_dir, timeout):
    attempt = {'source': XLS_URL, 'status': 'SOURCE_UNAVAILABLE'}
    try:
        request = Request(XLS_URL, headers={'User-Agent': 'MBSS/0.1.3 public breadth research'})
        with urlopen(request, timeout=timeout) as response:
            body = response.read(5_000_001)
        attempt['retrieval_timestamp'] = utc_now()
        attempt.update(raw_sha256=sha256(body).hexdigest(), bytes=len(body))
        if len(body) > 5_000_000:
            raise ValueError('XLS exceeds the download size limit')
        (raw_dir / 'mcclellan.xls').write_bytes(body)
        frame = parse_mcclellan(body)
        attempt['status'] = 'DOWNLOADED_REFERENCE_ONLY'
        return frame, attempt
    except Exception as exc:
        attempt.setdefault('retrieval_timestamp', utc_now())
        attempt['error'] = f'{type(exc).__name__}: {exc}'
        return pd.DataFrame(columns=COUNTS), attempt


def _load_prior(path, as_of):
    if path is None:
        return {}, None, 'NOT_REQUESTED'
    try:
        prior = json.loads((path / 'research.json').read_text(encoding='utf-8'))
        if prior['mode'] != MODE or as_utc(prior['as_of_utc']) >= as_of:
            raise ValueError('prior run must be an earlier McClellan research run')
        observations = path / 'observations.csv'
        if sha256(observations.read_bytes()).hexdigest() != prior['observations_sha256']:
            raise ValueError('prior normalized observations hash mismatch')
        if prior['xls']['status'] == 'DOWNLOADED_REFERENCE_ONLY':
            raw = path / 'raw' / 'mcclellan.xls'
            if sha256(raw.read_bytes()).hexdigest() != prior['xls']['raw_sha256']:
                raise ValueError('prior raw XLS hash mismatch')
        return prior, observations, 'AVAILABLE'
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        return {}, None, f'PRIOR_RUN_UNUSABLE: {exc}'


def _clean_counts(frame, sessions):
    flags = []
    if frame.index.has_duplicates or not frame.index.is_monotonic_increasing:
        return frame.iloc[:0], ['DUPLICATE_OR_UNSORTED_DATES'], []
    excluded_dates = frame.index.difference(sessions)
    raw = frame.loc[frame.index.isin(sessions), COUNTS].apply(pd.to_numeric, errors='coerce')
    valid = raw.ge(0).all(axis=1) & raw.mod(1).eq(0).all(axis=1) & raw.sum(axis=1).gt(0)
    if len(excluded_dates):
        flags.append('NON_COMPLETED_XNYS_DATES_EXCLUDED')
    if not valid.all():
        flags.append('INVALID_COUNTS_EXCLUDED')
    return raw.loc[valid].astype('int64'), flags, [str(day.date()) for day in excluded_dates]


def _detect(counts, sessions):
    data = counts.reindex(sessions)
    ratio = breadth_ratio(data.advances, data.declines)
    smoothed = ema(ratio, span=10, warmup=100, seed='sma')
    # A full 10-session setup lookback needs ten EMA values before today.
    a_observable = smoothed.notna().rolling(11, min_periods=11).sum().eq(11)
    # Establish the prior window too, so an active first window is not an edge.
    c_observable = ratio.notna().rolling(11, min_periods=11).sum().eq(11)
    events = zbt_events(smoothed) + expansion_events(ratio, require_prior_window=True)
    return sorted(events, key=lambda event: (event.date, event.signal)), {
        'A': a_observable, 'C': c_observable,
    }


def _reference_comparison(path, events, observable):
    if path is None:
        return {'status': 'REFERENCE_NOT_SUPPLIED'}
    try:
        raw = path.read_bytes()
        table = pd.read_csv(path, dtype={'date_as_printed': 'string'})
        table = table.loc[table.signal.isin(('A', 'C'))].copy()
        if not table.date_as_printed.str.fullmatch(r'\d{4}-\d{2}-\d{2}', na=False).all():
            raise ValueError('invalid Carson reference date format')
        table['date'] = pd.to_datetime(table.date_as_printed, format='%Y-%m-%d', errors='raise')
        if (set(table.signal) != {'A', 'C'} or table.duplicated(['signal', 'date']).any()
                or table.date.gt(PUBLICATION_DATE).any()):
            raise ValueError('incomplete, duplicate or post-publication Carson references')
    except (OSError, ValueError, KeyError, AttributeError) as exc:
        return {'status': 'REFERENCE_UNUSABLE', 'error': str(exc)}
    result = {'status': 'UNVERIFIED_UNIVERSE_DATE_COMPARISON', 'sha256': sha256(raw).hexdigest(),
              'publication_date': str(PUBLICATION_DATE.date()), 'signals': {}}
    for signal, coverage in observable.items():
        covered = set(coverage.index[coverage & (coverage.index <= PUBLICATION_DATE)])
        printed = set(table.loc[table.signal.eq(signal), 'date'])
        seen = {event.date for event in events if event.signal == signal} & covered
        result['signals'][signal] = {
            'coverage_sessions': len(covered), 'printed_dates': len(printed),
            'comparable_printed_dates': len(printed & covered),
            **{label: [str(day.date()) for day in sorted(days)] for label, days in (
                ('matched', printed & seen), ('missed', (printed & covered) - seen),
                ('extra', seen - printed), ('unobservable', printed - covered),
            )},
        }
    return result


def _study(events, directory, sessions, cutoff):
    if directory is None:
        return {'status': 'MARKET_INPUT_NOT_SUPPLIED', 'summary': []}
    frames, metadata, errors = load_inputs(directory)
    prices = {}
    expected = sessions[-1] if len(sessions) else None
    for name in ('spx', 'spy', 'qqq'):
        frame = frames[name]
        if frame.empty or name in errors or 'metadata' in errors or expected is None:
            continue
        frame = frame.loc[(frame.index >= sessions[0]) & (frame.index <= expected)]
        meta = metadata.get(name, {})
        if validate_dataset(name, frame, meta, sessions, expected)['history_valid']:
            if as_utc(meta['retrieval_timestamp']) <= cutoff:
                prices[name] = frame
    if 'spx' not in prices:
        return {'status': 'VALIDATED_SPX_UNAVAILABLE', 'summary': []}
    outcomes = event_study(events, prices, sessions, as_of=expected)
    status = 'DESCRIPTIVE_ONLY' if events else 'NO_RESEARCH_EVENTS'
    return {'status': status, 'cost_bps_per_side': 0, 'price_datasets': sorted(prices),
            'events_by_signal': {signal: sum(e.signal == signal for e in events) for signal in ('A', 'C')},
            'summary': summarize(outcomes)}


def _as_observed(prior, publisher, revisions, stamp, latest, signals, xls_hash):
    history = list(prior.get('as_observed', []))
    if (latest is None or publisher['status'] != 'COUNTS_MATCH_SAME_PUBLISHER_ONLY'
            or publisher['publisher_date'] != str(latest.date())
            or revisions['has_revisions'] or revisions['status'] == 'PRIOR_OBSERVATIONS_INVALID'
            or any(row['session'] == str(latest.date()) for row in history)):
        return history
    # Confirm availability before the next XNYS open before using next-open entry.
    import exchange_calendars as calendars
    calendar = calendars.get_calendar('XNYS', start=latest - pd.Timedelta(days=7),
                                      end=latest + pd.Timedelta(days=14))
    if stamp >= calendar.session_open(calendar.next_session(latest)):
        return history
    return history + [{'session': str(latest.date()), 'recorded_at_utc': stamp.isoformat(),
                       'xls_sha256': xls_hash, 'page_sha256': publisher['raw_sha256'],
                       'signals': {signal: row['latest_status'] for signal, row in signals.items()}}]


def run_mcclellan_research(output_dir, *, prior_run=None, market_input=None,
                           reference_csv=None, timeout=8):
    """Collect a new vintage and publish one immutable research directory."""
    output = Path(output_dir)
    if output.exists():
        raise FileExistsError('Use a new immutable McClellan research output directory')
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix='.mcclellan-', dir=output.parent) as temp:
        stage = Path(temp) / 'result'
        raw_dir = stage / 'raw'
        raw_dir.mkdir(parents=True)
        frame, xls = _collect_xls(raw_dir, timeout)
        page = collect_publisher_page(stage, raw_dir, timeout, opener=urlopen)
        page_path = stage / 'publisher_page_snapshot.json'
        snapshot = json.loads(page_path.read_text(encoding='utf-8'))
        if snapshot['raw_file']:
            snapshot['raw_file'] = 'raw/mcclellan_publisher_page.html'
            dump(page_path, snapshot)
        stamp = as_utc(utc_now())
        prior, prior_observations, prior_status = _load_prior(Path(prior_run) if prior_run else None, stamp)
        local_date = stamp.tz_convert('America/New_York').tz_localize(None).normalize()
        start = min(frame.index.min(), local_date) if not frame.empty else local_date - pd.Timedelta(days=14)
        sessions, calendar = market_sessions(start, stamp)
        latest = sessions[-1] if len(sessions) else None
        clean, flags, excluded_dates = _clean_counts(frame, sessions)
        publisher = audit_publisher_page(stage, clean, xls, sessions, stamp, require_fresh=False)
        revisions = audit_breadth_revision(prior_observations, clean, XLS_URL, latest)
        if prior_run and prior_observations is None:
            revisions['status'] = 'PRIOR_OBSERVATIONS_INVALID'
        elif clean.empty:
            revisions['status'] = 'CURRENT_OBSERVATIONS_UNAVAILABLE'
        # Use prior raw source evidence for revisions, and retain even a disputed
        # XLS row in the archived observations while withholding it from signals.
        observations = clean.rename_axis('observation_date').reset_index().melt(
            id_vars='observation_date', value_vars=COUNTS, var_name='field', value_name='original_value',
        ).assign(dataset='breadth', source=XLS_URL)
        observations.to_csv(stage / 'observations.csv', index=False)
        first_seen = dict(prior.get('first_seen', {}))
        for day in clean.index:
            first_seen.setdefault(str(day.date()), {
                'retrieved_at_utc': xls['retrieval_timestamp'], 'xls_sha256': xls['raw_sha256'],
            })
        conflict = publisher['status'] == 'COUNTS_DIFFER_SAME_PUBLISHER'
        usable = clean.drop(index=pd.Timestamp(publisher['publisher_date'])) if conflict else clean
        events, observable = _detect(usable, sessions)
        signals = {}
        for signal, coverage in observable.items():
            dates = [str(event.date.date()) for event in events if event.signal == signal]
            state = 'DATA_HOLD'
            if latest is not None and latest in usable.index:
                if str(latest.date()) in dates:
                    state = 'RESEARCH_SIGNAL'
                elif coverage.at[latest]:
                    state = 'NO_RESEARCH_SIGNAL'
                else:
                    state = 'INSUFFICIENT_HISTORY'
            signals[signal] = {'latest_status': state, 'event_dates': dates,
                               'fully_observable_sessions': int(coverage.sum())}
        recorded = _as_observed(prior, publisher, revisions, stamp, latest, signals, xls.get('raw_sha256'))
        recorded_events = [Event(signal, pd.Timestamp(row['session'])) for row in recorded
                           for signal, state in row['signals'].items() if state == 'RESEARCH_SIGNAL']
        # Prior prospective events may precede the current rolling XLS window.
        study_sessions = sessions
        if recorded_events:
            first_recorded = min(e.date for e in recorded_events)
            if not len(sessions) or first_recorded < sessions[0]:
                study_sessions, _ = market_sessions(first_recorded, stamp)
        if latest is None or latest not in usable.index:
            data_status = 'DATA_HOLD'
        elif publisher['status'] == 'COUNTS_MATCH_SAME_PUBLISHER_ONLY' and publisher['publisher_date'] == str(latest.date()):
            data_status = 'CURRENT_SESSION_SAME_PUBLISHER_MATCH'
        else:
            data_status = 'XLS_ONLY_LATEST_SESSION'
        result = {
            'mode': MODE, 'data_status': data_status, 'as_of_utc': stamp.isoformat(), 'calendar': calendar,
            'SAFE_TO_ACT': False, 'RECOMMENDED_ACTION': 'OBSERVE_ONLY',
            'eligible_for_official_ac': False, 'carson_ndr_comparability': 'UNVERIFIED',
            'xls': xls, 'page_attempt': {k: v for k, v in page.items() if k != 'raw_file'},
            'publisher_comparison': publisher, 'prior_run_status': prior_status, 'revisions': revisions,
            'data_flags': flags, 'excluded_dates': excluded_dates,
            'valid_xls_sessions': len(clean), 'missing_or_invalid_sessions': [
                str(day.date()) for day in sessions.difference(clean.index)],
            'observations_sha256': sha256((stage / 'observations.csv').read_bytes()).hexdigest(),
            'first_seen': first_seen, 'signals': signals, 'as_observed': recorded,
            'reference_comparison': _reference_comparison(Path(reference_csv) if reference_csv else None, events, observable),
            'latest_vintage_backtest': _study(events, market_input, study_sessions, stamp),
            'as_observed_backtest': _study(recorded_events, market_input, study_sessions, stamp),
        }
        dump(stage / 'research.json', result)
        # A concurrent run always publishes a nonempty directory, which rename cannot replace.
        stage.rename(output)
    return result
