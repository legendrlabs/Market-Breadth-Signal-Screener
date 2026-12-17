"""Export a provenance-checked, research-only MBSS context snapshot for Spike Anatomy.

This deliberately exports one latest-session snapshot per immutable MBSS run.
Historical observations retrieved in a later run are never backdated into PIT
snapshots. The artifact creation timestamp must be supplied from GitHub Actions
artifact metadata; the run's own created_at precedes artifact publication.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import re
from pathlib import Path

import pandas as pd

from .indicators.core import ema

UTC = dt.timezone.utc
REQUIRED_FILES = (
    "run_manifest.json",
    "data_quality.json",
    "observations.csv",
    "signal_events.json",
    "publisher_page_reconciliation.json",
    "breadth_revision_audit.json",
    "auxiliary_breadth.json",
)
HASHED_OUTPUTS = REQUIRED_FILES[1:]


class ExportError(ValueError):
    """The MBSS artifact is incomplete, inconsistent or unsafe to export."""


def _read_json(path: Path):
    try:
        value = json.loads(path.read_text(encoding="utf8"))
    except (OSError, ValueError) as exc:
        raise ExportError(f"required JSON missing or invalid: {path.name}") from exc
    if not isinstance(value, dict):
        raise ExportError(f"{path.name} must contain a JSON object")
    return value


def _utc(value, label):
    if not isinstance(value, str):
        raise ExportError(f"{label} must be a timezone-aware ISO8601 timestamp")
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ExportError(f"{label} is not a valid ISO8601 timestamp") from exc
    if parsed.tzinfo is None:
        raise ExportError(f"{label} must include a UTC offset")
    return parsed.astimezone(UTC)


def _sha256(path: Path):
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _finite(value):
    try:
        return value is not None and math.isfinite(float(value))
    except (TypeError, ValueError):
        return False


def _metric(value, status, *, source=None, session=None, retrieved=None, flags=(), unit=None):
    if not _finite(value):
        value = None
    return {
        "value": float(value) if value is not None else None,
        "status": status,
        "source": source,
        "observed_session": session,
        "retrieval_timestamp": retrieved,
        "flags": sorted(set(str(x) for x in flags if x)),
        "unit": unit,
    }


def _rows_for(observations, dataset, field):
    rows = observations[(observations.dataset == dataset) & (observations.field == field)].copy()
    if rows.empty:
        return rows
    rows["observation_date"] = pd.to_datetime(rows.observation_date, errors="coerce")
    if rows.observation_date.isna().any() or rows.observation_date.duplicated().any():
        raise ExportError(f"invalid or duplicate observation dates: {dataset}.{field}")
    rows = rows.sort_values("observation_date").set_index("observation_date")
    return rows


def _series(rows, column):
    if rows.empty or column not in rows:
        return pd.Series(dtype=float)
    return pd.to_numeric(rows[column], errors="coerce").astype(float)


def _window_has_one_source(rows, dates):
    if rows.empty or any(day not in rows.index for day in dates):
        return False
    window = rows.loc[dates]
    sources = {str(x) for x in window.source.dropna().tolist()}
    return len(sources) == 1 and all(str(x) for x in window.retrieval_timestamp.tolist())


def _quality_ok(dataset_quality, session):
    return (
        dataset_quality.get("history_valid") is True
        and dataset_quality.get("fresh") is True
        and dataset_quality.get("freshness") == "CURRENT"
        and dataset_quality.get("validation_status") == "PASSED_RESEARCH"
        and dataset_quality.get("end") == session
    )


def _price_return(series, rows, sessions, session, lookback):
    if session not in sessions:
        return None, ["SESSION_NOT_IN_VALIDATED_PRICE_CALENDAR"]
    idx = sessions.index(session)
    if idx < lookback:
        return None, ["INSUFFICIENT_LOOKBACK"]
    window_dates = sessions[idx - lookback:idx + 1]
    if any(day not in series.index or not _finite(series.get(day)) for day in window_dates):
        return None, ["MISSING_SESSION_IN_WINDOW"]
    if not _window_has_one_source(rows, window_dates):
        return None, ["MIXED_OR_MISSING_SOURCE_WINDOW"]
    start, end = float(series.loc[window_dates[0]]), float(series.loc[window_dates[-1]])
    if start <= 0:
        return None, ["INVALID_BASE_PRICE"]
    return end / start - 1.0, []


def _breadth_metrics(observations, quality, publisher, revision, sessions, session):
    q = quality.get("breadth", {})
    a_rows = _rows_for(observations, "breadth", "advances")
    d_rows = _rows_for(observations, "breadth", "declines")
    a = _series(a_rows, "original_value")
    d = _series(d_rows, "original_value")
    flags = list(q.get("flags") or [])
    conflict_dates = set()
    if publisher.get("status") == "COUNTS_DIFFER_SAME_PUBLISHER" and publisher.get("publisher_date"):
        conflict_dates.add(str(publisher["publisher_date"]))
    revised_dates = set(str(x) for x in (revision.get("revised_dates") or []))
    blocked_dates = conflict_dates | revised_dates
    ratios = {}
    for day in sessions:
        key = day.date().isoformat()
        if key in blocked_dates or day not in a.index or day not in d.index:
            ratios[day] = float("nan")
            continue
        av, dv = a.get(day), d.get(day)
        if not (_finite(av) and _finite(dv) and av >= 0 and dv >= 0 and av + dv > 0
                and float(av).is_integer() and float(dv).is_integer()):
            ratios[day] = float("nan")
        else:
            ratios[day] = float(av) / (float(av) + float(dv))
    ratio = pd.Series(ratios, dtype=float)
    universe = q.get("universe") if isinstance(q.get("universe"), dict) else {}
    universe_keys = ("etf_included", "preferred_included", "closed_end_fund_included",
                     "point_in_time_membership")
    universe_reviewed = (
        q.get("review_status") == "reviewed"
        and q.get("universe_evidence")
        and universe.get("exchange") == "NYSE"
        and all(isinstance(universe.get(k), bool) for k in universe_keys)
        and universe.get("point_in_time_membership") is True
    )
    source_status = "REVIEWED" if universe_reviewed else "UNVERIFIED_REFERENCE_ONLY"
    source = q.get("source")
    retrieved = None
    if session in a_rows.index and session in d_rows.index:
        ar = a_rows.loc[session]
        dr = d_rows.loc[session]
        retrieved = ar.get("retrieval_timestamp") or dr.get("retrieval_timestamp")
    value = ratio.get(session)
    if not _finite(value):
        if session.date().isoformat() in conflict_dates:
            flags.append("PUBLISHER_COUNTS_CONFLICT_ON_SESSION")
        if session.date().isoformat() in revised_dates:
            flags.append("HISTORICAL_REVISION_ON_SESSION")
        breadth_status = "DATA_HOLD"
        value = None
    else:
        breadth_status = "PASSED_RESEARCH" if universe_reviewed else "UNVERIFIED_REFERENCE_ONLY"

    metrics = {
        "breadth_ratio": _metric(value, breadth_status, source=source, session=session.date().isoformat(),
                                 retrieved=retrieved, flags=flags, unit="share_of_advances_plus_declines"),
        "ad_ratio": _metric(None, "DATA_HOLD", source=source, session=session.date().isoformat(),
                            retrieved=retrieved, flags=flags, unit="advances_divided_by_declines"),
        "breadth_change_5d": _metric(None, "DATA_HOLD", source=source, session=session.date().isoformat(),
                                     retrieved=retrieved, flags=flags, unit="percentage_points"),
        "breadth_change_10d": _metric(None, "DATA_HOLD", source=source, session=session.date().isoformat(),
                                      retrieved=retrieved, flags=flags, unit="percentage_points"),
        "breadth_ema10": _metric(None, "DATA_HOLD", source=source, session=session.date().isoformat(),
                                 retrieved=retrieved, flags=flags + ["EMA10_REQUIRES_100_VALID_SESSIONS"],
                                 unit="share"),
    }
    if value is not None and session in a.index and session in d.index and _finite(d.get(session)) and float(d.get(session)) > 0:
        metrics["ad_ratio"] = _metric(float(a.loc[session]) / float(d.loc[session]), breadth_status,
                                      source=source, session=session.date().isoformat(),
                                      retrieved=retrieved, flags=flags, unit="advances_divided_by_declines")
    if value is not None:
        idx = sessions.index(session)
        for lookback, name in ((5, "breadth_change_5d"), (10, "breadth_change_10d")):
            dates = sessions[idx - lookback:idx + 1] if idx >= lookback else []
            if (dates and all(_finite(ratio.get(day)) for day in dates)
                    and _window_has_one_source(a_rows, dates) and _window_has_one_source(d_rows, dates)):
                metrics[name] = _metric(float(ratio.loc[dates[-1]] - ratio.loc[dates[0]]), breadth_status,
                                        source=source, session=session.date().isoformat(),
                                        retrieved=retrieved, flags=flags, unit="percentage_points")
            else:
                metrics[name] = _metric(None, "DATA_HOLD", source=source, session=session.date().isoformat(),
                                        retrieved=retrieved, flags=flags + ["INCOMPLETE_BREADTH_WINDOW"],
                                        unit="percentage_points")
        ema10 = ema(ratio, span=10, warmup=100, seed="sma")
        ema_window = sessions[max(0, sessions.index(session) - 99):sessions.index(session) + 1]
        if (len(ema_window) == 100 and all(_finite(ratio.get(day)) for day in ema_window)
                and _window_has_one_source(a_rows, ema_window) and _window_has_one_source(d_rows, ema_window)
                and _finite(ema10.get(session))):
            metrics["breadth_ema10"] = _metric(float(ema10.loc[session]), breadth_status, source=source,
                                                session=session.date().isoformat(), retrieved=retrieved,
                                                flags=flags, unit="share")
        else:
            metrics["breadth_ema10"] = _metric(None, "DATA_HOLD", source=source,
                                               session=session.date().isoformat(), retrieved=retrieved,
                                               flags=flags + ["EMA10_WARMUP_OR_GAP_INCOMPLETE"], unit="share")
    return metrics, source_status


def export_context(run_dir, output, *, artifact_id, artifact_created_at):
    """Export exactly one latest-session snapshot from an immutable MBSS Actions artifact."""
    root = Path(run_dir)
    missing = [name for name in REQUIRED_FILES if not (root / name).is_file()]
    if missing:
        raise ExportError("missing required artifact files: " + ", ".join(missing))

    manifest_path = root / "run_manifest.json"
    manifest = _read_json(manifest_path)
    quality = _read_json(root / "data_quality.json")
    signal_doc = _read_json(root / "signal_events.json")
    publisher = _read_json(root / "publisher_page_reconciliation.json")
    revision = _read_json(root / "breadth_revision_audit.json")
    auxiliary = _read_json(root / "auxiliary_breadth.json")

    if manifest.get("project") != "MBSS" or manifest.get("synthetic") is not False:
        raise ExportError("only non-synthetic MBSS runs may be exported")
    if not isinstance(artifact_id, int) or artifact_id <= 0:
        raise ExportError("a positive GitHub Actions artifact ID is required")
    artifact_time = _utc(artifact_created_at, "artifact_created_at")
    run_created = _utc(manifest.get("created_at"), "run_manifest.created_at")
    if artifact_time < run_created:
        raise ExportError("artifact_created_at precedes run_manifest.created_at")

    publication = manifest.get("publication") or {}
    run_url = publication.get("workflow_run_url")
    match = re.fullmatch(
        r"https://github\.com/legendrlabs/Market-Breadth-Signal-Screener/actions/runs/(\d+)",
        run_url or "",
    )
    if (publication.get("execution_context") != "GITHUB_ACTIONS_MATCHING_CHECKOUT"
            or not match or not re.fullmatch(r"[0-9a-f]{40}", manifest.get("git_commit") or "")):
        raise ExportError("matching MBSS GitHub Actions provenance is required")
    run_id = match.group(1)

    session = manifest.get("expected_last_session")
    try:
        session_day = dt.date.fromisoformat(session)
    except (TypeError, ValueError):
        raise ExportError("expected_last_session must be YYYY-MM-DD") from None
    if session_day.isoformat() != session:
        raise ExportError("expected_last_session is not canonical")

    hashes = {}
    output_hashes = manifest.get("output_sha256") or {}
    for name in HASHED_OUTPUTS:
        expected = output_hashes.get(name)
        actual = _sha256(root / name)
        if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected) or actual != expected:
            raise ExportError(f"output hash mismatch or missing manifest hash: {name}")
        hashes[name] = actual
    manifest_hash = _sha256(manifest_path)

    signal_assessment = signal_doc.get("assessment") or {}
    if signal_assessment.get("as_of_session") != session:
        raise ExportError("signal_events assessment session does not match MBSS manifest")
    if signal_assessment.get("SAFE_TO_ACT") is not False:
        raise ExportError("MBSS SAFE_TO_ACT must remain false")

    try:
        observations = pd.read_csv(root / "observations.csv", dtype=str)
    except Exception as exc:
        raise ExportError("observations.csv could not be parsed") from exc
    required_columns = {"dataset", "observation_date", "field", "source", "retrieval_timestamp",
                        "original_value", "adjusted_value", "freshness", "validation_status"}
    if not required_columns.issubset(observations.columns):
        raise ExportError("observations.csv is missing required columns")
    for stamp in observations["retrieval_timestamp"].dropna().unique():
        if _utc(str(stamp), "observations.csv retrieval_timestamp") > artifact_time:
            raise ExportError("artifact_created_at precedes an observation retrieval timestamp")

    session_ts = pd.Timestamp(session_day)
    spx_q = (quality.get("datasets") or {}).get("spx", {})
    spx_rows = _rows_for(observations, "spx", "close")
    spx_close = _series(spx_rows, "adjusted_value")
    sessions = [x for x in spx_close.index if x.date() <= session_day]
    sessions = sorted(sessions)
    if not _quality_ok(spx_q, session) or session_ts not in sessions:
        sessions = []

    metrics, source_universe_status = _breadth_metrics(
        observations, quality.get("datasets") or {}, publisher, revision, sessions, session_ts
    )
    if not sessions:
        for name in ("breadth_ratio", "ad_ratio", "breadth_change_5d",
                     "breadth_change_10d", "breadth_ema10"):
            metrics[name]["flags"] = sorted(set(metrics[name]["flags"] + ["SPX_CALENDAR_NOT_VALIDATED"]))

    def add_unavailable(name, unit=None, flags=("NO_VALIDATED_SOURCE_IN_MBSS_V0_1_3",)):
        metrics[name] = _metric(None, "NOT_AVAILABLE", session=session, flags=flags, unit=unit)

    # VIX level and changes are used only when the exact session is validated and current.
    vix_q = (quality.get("datasets") or {}).get("vix", {})
    vix_rows = _rows_for(observations, "vix", "close")
    vix_series = _series(vix_rows, "original_value")
    vix_ok = _quality_ok(vix_q, session) and session_ts in vix_series.index and _finite(vix_series.get(session_ts))
    vix_value = float(vix_series.loc[session_ts]) if vix_ok else None
    vix_source = vix_rows.loc[session_ts].get("source") if session_ts in vix_rows.index else vix_q.get("source")
    vix_retrieved = vix_rows.loc[session_ts].get("retrieval_timestamp") if session_ts in vix_rows.index else vix_q.get("retrieval_timestamp")
    metrics["vix"] = _metric(vix_value, "PASSED_RESEARCH" if vix_ok else "DATA_HOLD",
                             source=vix_source, session=session, retrieved=vix_retrieved,
                             flags=[] if vix_ok else (vix_q.get("flags") or ["VIX_NOT_CURRENT_OR_VALID"]),
                             unit="index_points")
    for lookback in (1, 5):
        name = f"vix_change_{lookback}d_points"
        value = None
        flags = ["VIX_NOT_CURRENT_OR_VALID"]
        if not sessions:
            flags = ["SESSION_CALENDAR_NOT_VALIDATED"]
        elif vix_ok and session_ts in sessions:
            idx = sessions.index(session_ts)
            if idx >= lookback:
                dates = sessions[idx - lookback:idx + 1]
                if all(day in vix_series.index and _finite(vix_series.get(day)) for day in dates) and _window_has_one_source(vix_rows, dates):
                    value = float(vix_series.loc[dates[-1]] - vix_series.loc[dates[0]])
                    flags = []
                else:
                    flags = ["MISSING_OR_MIXED_SOURCE_WINDOW"]
            else:
                flags = ["INSUFFICIENT_LOOKBACK"]
        metrics[name] = _metric(value, "PASSED_RESEARCH" if value is not None else "DATA_HOLD",
                                source=vix_source, session=session, retrieved=vix_retrieved,
                                flags=flags, unit="index_points")

    # SPX/QQQ close-to-close trends; only return percentages leave MBSS.
    for dataset, prefix in (("spx", "spx"), ("qqq", "qqq")):
        q = (quality.get("datasets") or {}).get(dataset, {})
        rows = _rows_for(observations, dataset, "close")
        series = _series(rows, "adjusted_value")
        ok = _quality_ok(q, session) and session_ts in series.index and _finite(series.get(session_ts))
        source = rows.loc[session_ts].get("source") if session_ts in rows.index else q.get("source")
        retrieved = rows.loc[session_ts].get("retrieval_timestamp") if session_ts in rows.index else q.get("retrieval_timestamp")
        for lookback in (1, 5, 20):
            if not sessions:
                value, flags = None, ["SESSION_CALENDAR_NOT_VALIDATED"]
            elif not ok:
                value, flags = None, ["DATASET_NOT_CURRENT_OR_VALID"]
            else:
                value, flags = _price_return(series, rows, sessions, session_ts, lookback)
            metrics[f"{prefix}_return_{lookback}d"] = _metric(
                value, "PASSED_RESEARCH" if value is not None else "DATA_HOLD",
                source=source, session=session, retrieved=retrieved, flags=flags, unit="return_fraction"
            )

    # SPY holdings are an explicitly non-official proxy; no value is accepted from a DATA_HOLD snapshot.
    aux_status = auxiliary.get("status")
    aux_coverage = auxiliary.get("coverage")
    aux_ok = (aux_status == "REFERENCE_ONLY_PROXY" and auxiliary.get("eligible_for_signal") is False
              and auxiliary.get("freshness") == "CURRENT" and _finite(aux_coverage)
              and float(aux_coverage) >= .95 and auxiliary.get("observation_date") == session)
    for key, out_name in (("advancing_share_all", "spy_holdings_advancing_share_all"),
                          ("advancing_share_active", "spy_holdings_advancing_share_active")):
        val = auxiliary.get(key) if aux_ok else None
        metrics[out_name] = _metric(
            val, "UNVERIFIED_REFERENCE_ONLY" if val is not None else "DATA_HOLD",
            source=auxiliary.get("source"), session=auxiliary.get("observation_date"),
            retrieved=auxiliary.get("retrieval_timestamp"),
            flags=[] if val is not None else (auxiliary.get("flags") or ["SPY_PROXY_NOT_VALIDATED"]),
            unit="share_of_supported_spy_holdings"
        )

    add_unavailable("market_traded_value", "currency")
    add_unavailable("new_high_low_ratio", "ratio")
    add_unavailable("small_cap_relative_strength", "return_fraction")

    signal_states = {}
    for label in ("A", "B", "C", "D"):
        state = (signal_assessment.get("signals") or {}).get(label) or {}
        signal_states[label] = {
            "status": state.get("SIGNAL_STATUS", "UNKNOWN"),
            "signal_date": state.get("SIGNAL_DATE"),
            "last_signal_date": state.get("LAST_SIGNAL_DATE"),
            "last_signal_status": state.get("LAST_SIGNAL_STATUS"),
            "data_quality": state.get("DATA_QUALITY", "UNKNOWN"),
            "data_hold_reasons": state.get("DATA_HOLD_REASONS") or [],
            "safe_to_act": False,
        }

    source_files = {"run_manifest.json": manifest_hash, **hashes}
    snapshot = {
        "session": session,
        "available_at": artifact_time.isoformat().replace("+00:00", "Z"),
        "source_run_id": run_id,
        "source_run_url": run_url,
        "source_artifact_id": artifact_id,
        "source_run_created_at": run_created.isoformat().replace("+00:00", "Z"),
        "source_git_commit": manifest["git_commit"],
        "source_sha256": manifest_hash,
        "source_files_sha256": source_files,
        "source_integrity": "MBSS_OUTPUT_HASHES_MATCH_RUN_MANIFEST",
        "source_universe_status": source_universe_status,
        "safe_to_act": False,
        "breadth_ratio": metrics.get("breadth_ratio", {}).get("value"),
        "vix": metrics.get("vix", {}).get("value"),
        "metrics": metrics,
        "signal_states": signal_states,
        "source_quality": {
            "overall_status": quality.get("status", "UNKNOWN"),
            "breadth_validation_status": (quality.get("datasets") or {}).get("breadth", {}).get("validation_status"),
            "breadth_flags": (quality.get("datasets") or {}).get("breadth", {}).get("flags") or [],
            "vix_validation_status": vix_q.get("validation_status"),
            "spx_validation_status": spx_q.get("validation_status"),
            "qqq_validation_status": (quality.get("datasets") or {}).get("qqq", {}).get("validation_status"),
            "spy_proxy_status": auxiliary.get("status"),
            "spy_proxy_flags": auxiliary.get("flags") or [],
            "safe_to_act": False,
        },
    }
    document = {
        "schema_version": 2,
        "source_system": "MBSS",
        "generated_at": dt.datetime.now(UTC).isoformat().replace("+00:00", "Z"),
        "safe_to_act": False,
        "snapshots": [snapshot],
        "limitations": [
            "One snapshot per immutable MBSS run; historical observations are not backdated.",
            "NYSE breadth may be unverified reference-only and is never promoted to official A/C signal status.",
            "SPY holdings breadth is a proxy, not official index membership.",
            "Market traded value, new-high/low ratio and small-cap relative strength are unavailable in this MBSS run contract.",
            "Hashes prove artifact-file consistency against the MBSS run manifest, not independent source licensing or issuer truth.",
        ],
    }
    output_path = Path(output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(document, ensure_ascii=False, indent=2, allow_nan=False), encoding="utf8")
    return document


def main(argv=None):
    parser = argparse.ArgumentParser(description="Export one PIT MBSS context snapshot for Spike Anatomy research.")
    parser.add_argument("--run-dir", required=True, help="unpacked runs/daily directory from an MBSS Actions artifact")
    parser.add_argument("--output", required=True, help="output JSON path outside the source artifact")
    parser.add_argument("--artifact-id", required=True, type=int, help="GitHub Actions artifact ID from the artifact listing")
    parser.add_argument("--artifact-created-at", required=True, help="artifact created_at from GitHub Actions API, ISO8601 with timezone")
    args = parser.parse_args(argv)
    try:
        doc = export_context(args.run_dir, args.output, artifact_id=args.artifact_id,
                             artifact_created_at=args.artifact_created_at)
    except ExportError as exc:
        parser.error(str(exc))
    snap = doc["snapshots"][0]
    print(json.dumps({
        "status": "EXPORTED_RESEARCH_ONLY",
        "session": snap["session"],
        "available_at": snap["available_at"],
        "source_run_id": snap["source_run_id"],
        "artifact_id": snap["source_artifact_id"],
        "metrics": {k: {"value": v["value"], "status": v["status"]} for k, v in snap["metrics"].items()},
        "safe_to_act": False,
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
