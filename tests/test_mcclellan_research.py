from datetime import datetime
from hashlib import sha256
from io import BytesIO, StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import pandas as pd

from mbss.cli import main
from mbss.collectors.calendar import market_sessions
from mbss.collectors.mcclellan_page import PAGE_URL, XLS_URL
from mbss.mcclellan_research import _detect, run_mcclellan_research
from mbss.pipeline import run


AS_OF = '2026-12-12T02:00:00Z'
REFERENCE = Path(__file__).resolve().parents[1] / 'docs/reference/carson-2025-04-25-events-as-printed.csv'


class McClellanResearchTests(unittest.TestCase):
    def setUp(self):
        self.sessions, _ = market_sessions('2026-03-31', AS_OF)
        self.latest = self.sessions[-1]
        self.counts = pd.DataFrame({'advances': 350, 'declines': 650}, index=self.sessions)
        self.counts.iloc[-6:] = [900, 100]

    def provider(self, counts, *, checked_at=AS_OF, web_counts=None, web_date=None,
                 unavailable=None):
        advances, declines = web_counts or counts.iloc[-1].tolist()
        date = (web_date or self.latest).strftime('%m/%d/%Y')
        page = (f'<h3>NYSE: {date}</h3><table><tr><td>Advances</td><td>{advances}</td></tr>'
                f'<tr><td>Declines</td><td>{declines}</td></tr>'
                f'<tr><td>Difference</td><td>{advances - declines}</td></tr></table>').encode()
        stamp = pd.Timestamp(checked_at).to_pydatetime()
        raw_xls = counts.to_csv().encode()

        def download(request, timeout):
            if request.full_url == unavailable:
                raise OSError('provider offline')
            return BytesIO({PAGE_URL: page, XLS_URL: raw_xls}[request.full_url])

        return patch.multiple('mbss.mcclellan_research', urlopen=download,
                              parse_mcclellan=lambda body: counts, utc_now=lambda: checked_at), stamp, raw_xls

    def collect(self, output, counts=None, *, prior=None, checked_at=AS_OF,
                web_counts=None, web_date=None, unavailable=None, market_input=None):
        provider, stamp, _ = self.provider(self.counts if counts is None else counts,
                                           checked_at=checked_at, web_counts=web_counts,
                                           web_date=web_date, unavailable=unavailable)
        with provider, patch('mbss.collectors.mcclellan_page.datetime', wraps=datetime) as clock:
            clock.now.return_value = stamp
            return run_mcclellan_research(output, prior_run=prior, market_input=market_input,
                                          reference_csv=REFERENCE)

    def market_inputs(self, path):
        path.mkdir()
        values = pd.Series(100.0, index=self.sessions)
        values.iloc[-3:] = [102.0, 104.04, 106.1208]
        pd.DataFrame({'open': values, 'high': values, 'low': values, 'close': values,
                      'adj_close': values, 'dividend': 0}, index=self.sessions).to_csv(path / 'spx.csv', index_label='date')
        definition = {'source': 'https://example.test/synthetic', 'retrieval_timestamp': '2026-12-12T01:00:00Z',
                      'definition': 'CI fixture', 'adjustment_method': 'none', 'review_status': 'documented'}
        (path / 'metadata.json').write_text(json.dumps({'spx': definition, 'breadth': {
            **definition, 'source': XLS_URL,
        }}))
        self.counts.to_csv(path / 'breadth.csv', index_label='date')

    def test_research_cli_keeps_official_report_identical_with_detected_research_events(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            market = root / 'market'
            self.market_inputs(market)
            before = run(market, root / 'before', as_of=AS_OF, start='2026-03-31', bootstrap_draws=20)
            output = root / 'research'
            provider, stamp, raw = self.provider(self.counts)
            with provider, patch('mbss.collectors.mcclellan_page.datetime', wraps=datetime) as clock, patch('sys.stdout', new=StringIO()):
                clock.now.return_value = stamp
                self.assertEqual(main(['research-mcclellan', '--output', str(output), '--market-input', str(market),
                                       '--reference-csv', str(REFERENCE)]), 0)
            result = json.loads((output / 'research.json').read_text())
            self.assertEqual(result['xls']['raw_sha256'], sha256(raw).hexdigest())
            self.assertEqual((output / 'raw' / 'mcclellan.xls').read_bytes(), raw)
            self.assertEqual(result['signals']['A']['event_dates'], [str(self.sessions[-3].date())])
            self.assertEqual(result['signals']['C']['event_dates'], [str(self.latest.date())])
            self.assertEqual(result['data_status'], 'CURRENT_SESSION_SAME_PUBLISHER_MATCH')
            self.assertEqual(result['as_observed'][0]['signals']['C'], 'RESEARCH_SIGNAL')
            self.assertEqual(result['as_observed_backtest']['events_by_signal'], {'A': 0, 'C': 1})
            self.assertTrue(all(row['immature'] == 1 for row in result['latest_vintage_backtest']['summary']))
            self.assertEqual(result['reference_comparison']['signals']['C']['comparable_printed_dates'], 0)
            self.assertFalse(result['SAFE_TO_ACT'])
            self.assertFalse(result['eligible_for_official_ac'])
            after = run(market, root / 'after', as_of=AS_OF, start='2026-03-31', bootstrap_draws=20)
            self.assertEqual(before['assessment'], after['assessment'])
            for label in ('A', 'C'):
                self.assertEqual(after['assessment']['signals'][label]['SIGNAL_STATUS'], 'DATA_HOLD')
            self.assertEqual(after['assessment']['signals']['B']['SIGNAL_STATUS'], 'CONFIRMED')
            self.assertEqual(after['assessment']['signals']['D']['SEASONALITY_STATUS'], 'ACTIVE')
            self.assertFalse(after['assessment']['SAFE_TO_ACT'])
            self.assertEqual(after['assessment']['RECOMMENDED_ACTION'], 'OBSERVE_ONLY')
            self.assertEqual((root / 'before' / 'signal_events.json').read_bytes(),
                             (root / 'after' / 'signal_events.json').read_bytes())

    def test_revision_preserves_first_seen_and_as_observed_vintage(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            earlier = self.collect(root / 'first')
            revised_counts = self.counts.copy()
            revised_counts.iloc[-2] = [350, 650]
            revised = self.collect(root / 'second', revised_counts, prior=root / 'first', checked_at='2026-12-12T03:00:00Z')
            self.assertEqual(revised['revisions']['revised_dates'], [str(self.sessions[-2].date())])
            self.assertEqual(revised['first_seen'], earlier['first_seen'])
            self.assertEqual(revised['as_observed'], earlier['as_observed'])
            self.assertEqual(revised['signals']['C']['event_dates'], [])
            self.assertEqual(earlier['signals']['C']['event_dates'], [str(self.latest.date())])
            with self.assertRaises(FileExistsError):
                self.collect(root / 'first')

    def test_disputed_latest_count_is_excluded_and_failed_page_stays_xls_only(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            disputed = self.collect(root / 'disputed', web_counts=(899, 101))
            self.assertEqual(disputed['data_status'], 'DATA_HOLD')
            self.assertEqual(disputed['signals']['C']['event_dates'], [])
            self.assertEqual(disputed['as_observed'], [])
            self.assertEqual(disputed['missing_or_invalid_sessions'], [])
            self.assertEqual(disputed['publisher_comparison']['delta_advances'], -1)
            stale = self.collect(root / 'stale', web_counts=(899, 101), web_date=self.sessions[-2])
            self.assertEqual(stale['data_status'], 'XLS_ONLY_LATEST_SESSION')
            self.assertEqual(stale['signals']['C']['latest_status'], 'INSUFFICIENT_HISTORY')
            xls_only = self.collect(root / 'xls-only', unavailable=PAGE_URL)
            self.assertEqual(xls_only['data_status'], 'XLS_ONLY_LATEST_SESSION')
            self.assertEqual(xls_only['as_observed'], [])
            failed = self.collect(root / 'offline', unavailable=XLS_URL)
            self.assertEqual(failed['data_status'], 'DATA_HOLD')
            self.assertEqual(failed['valid_xls_sessions'], 0)

    def test_missing_session_resets_warmup_and_first_active_window_is_not_a_c_edge(self):
        counts = self.counts.copy()
        counts.iloc[-11:] = [900, 100]
        events, coverage = _detect(counts.drop(index=self.sessions[-11]), self.sessions)
        self.assertFalse(coverage['A'].at[self.latest])
        self.assertFalse(coverage['C'].at[self.latest])
        self.assertEqual(events, [])
