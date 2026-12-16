import datetime as dt
import hashlib
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
import pandas as pd

from mbss.spike_context import ExportError, export_context


ARTIFACT_CREATED = "2026-12-16T23:01:00Z"
RUN_CREATED = "2026-12-16T23:00:00Z"
RETRIEVED = "2026-12-16T22:59:00Z"


def _write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf8")


def _hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_artifact(root, *, conflict=False, synthetic=False, retrieval=RETRIEVED):
    root.mkdir(parents=True, exist_ok=True)
    dates = pd.bdate_range(end="2026-12-15", periods=120)
    session = str(dates[-1].date())
    records = []
    for i, day in enumerate(dates):
        day_s = str(day.date())
        advances, declines = 60 + i % 7, 40 + (i * 2) % 9
        values = {
            ("breadth", "advances"): advances,
            ("breadth", "declines"): declines,
            ("vix", "close"): 30.0 - i * 0.05,
            ("spx", "close"): 100.0 * (1.01 ** i),
            ("qqq", "close"): 200.0 * (1.015 ** i),
        }
        for (dataset, field), value in values.items():
            source = {
                "breadth": "https://example.org/NYSE-breadth",
                "vix": "https://example.org/VIX",
                "spx": "https://example.org/SPX",
                "qqq": "https://example.org/QQQ",
            }[dataset]
            records.append({
                "dataset": dataset,
                "observation_date": day_s,
                "field": field,
                "source": source,
                "retrieval_timestamp": retrieval,
                "original_value": value,
                "adjusted_value": value,
                "missing_count": 0,
                "freshness": "CURRENT",
                "validation_status": "DATA_HOLD" if dataset == "breadth" else "PASSED_RESEARCH",
            })
    pd.DataFrame(records).to_csv(root / "observations.csv", index=False)

    datasets = {}
    for name, source in (
        ("breadth", "https://example.org/NYSE-breadth"),
        ("vix", "https://example.org/VIX"),
        ("spx", "https://example.org/SPX"),
        ("qqq", "https://example.org/QQQ"),
    ):
        valid = name != "breadth"
        datasets[name] = {
            "source": source,
            "retrieval_timestamp": retrieval,
            "review_status": "documented",
            "history_valid": valid,
            "fresh": True,
            "freshness": "CURRENT",
            "validation_status": "PASSED_RESEARCH" if valid else "DATA_HOLD",
            "rows": 120,
            "start": str(dates[0].date()),
            "end": session,
            "missing_count": 0,
            "flags": [] if valid else ["UNIVERSE_UNVERIFIED", "REFERENCE_COMPARABILITY_UNVERIFIED"],
            "universe": None if name == "breadth" else None,
            "universe_evidence": None,
        }
    _write_json(root / "data_quality.json", {
        "status": "DATA_HOLD",
        "calendar": {"valid": True, "source": "synthetic test calendar", "expected_last": session},
        "datasets": datasets,
    })

    signals = {}
    for key, state in (("A", "DATA_HOLD"), ("B", "NO_SIGNAL"), ("C", "DATA_HOLD"), ("D", "NO_SIGNAL")):
        signals[key] = {
            "SIGNAL_STATUS": state,
            "SIGNAL_DATE": None,
            "LAST_SIGNAL_DATE": None,
            "LAST_SIGNAL_STATUS": None,
            "DATA_QUALITY": "DATA_HOLD" if state == "DATA_HOLD" else "PASSED_RESEARCH",
            "DATA_HOLD_REASONS": ["VALIDATION_FAILED"] if state == "DATA_HOLD" else [],
        }
    _write_json(root / "signal_events.json", {
        "assessment": {"as_of_session": session, "SAFE_TO_ACT": False, "signals": signals}
    })
    _write_json(root / "publisher_page_reconciliation.json", {
        "status": "COUNTS_DIFFER_SAME_PUBLISHER" if conflict else "CONSISTENT",
        "publisher_date": session if conflict else None,
        "safe_to_act": False,
    })
    _write_json(root / "breadth_revision_audit.json", {
        "status": "NO_REVISIONS_IN_OVERLAP", "revised_dates": [], "safe_to_act": False,
    })
    _write_json(root / "auxiliary_breadth.json", {
        "status": "DATA_HOLD", "eligible_for_signal": False, "coverage": 0.0,
        "observation_date": session, "advancing_share_all": None,
        "advancing_share_active": None, "flags": ["SOURCE_UNAVAILABLE"],
    })

    output_hashes = {
        name: _hash(root / name)
        for name in (
            "data_quality.json", "observations.csv", "signal_events.json",
            "publisher_page_reconciliation.json", "breadth_revision_audit.json",
            "auxiliary_breadth.json",
        )
    }
    _write_json(root / "run_manifest.json", {
        "project": "MBSS",
        "version": "0.1.3",
        "synthetic": synthetic,
        "created_at": RUN_CREATED,
        "as_of_utc": "2026-12-16T22:59:30Z",
        "expected_last_session": session,
        "git_commit": "a" * 40,
        "publication": {
            "execution_context": "GITHUB_ACTIONS_MATCHING_CHECKOUT",
            "workflow_run_url": "https://github.com/legendrlabs/Market-Breadth-Signal-Screener/actions/runs/123456789",
        },
        "output_sha256": output_hashes,
    })
    return session


class SpikeContextExportTests(unittest.TestCase):
    def test_exports_one_latest_snapshot_with_verified_file_hashes_and_safe_states(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "run"
            session = make_artifact(root)
            output = Path(tmp) / "mbss-context.json"
            doc = export_context(root, output, artifact_id=987654321, artifact_created_at=ARTIFACT_CREATED)
            snap = doc["snapshots"][0]
            self.assertEqual(doc["schema_version"], 2)
            self.assertEqual(snap["session"], session)
            self.assertEqual(snap["source_run_id"], "123456789")
            self.assertEqual(snap["source_artifact_id"], 987654321)
            self.assertEqual(snap["source_integrity"], "MBSS_OUTPUT_HASHES_MATCH_RUN_MANIFEST")
            self.assertFalse(snap["safe_to_act"])
            self.assertFalse(doc["safe_to_act"])
            self.assertEqual(snap["source_quality"]["qqq_validation_status"], "PASSED_RESEARCH")
            self.assertEqual(snap["source_quality"]["spy_proxy_status"], "DATA_HOLD")
            self.assertEqual(snap["metrics"]["breadth_ratio"]["status"], "UNVERIFIED_REFERENCE_ONLY")
            self.assertAlmostEqual(snap["metrics"]["breadth_ratio"]["value"], 60 / 104)
            self.assertEqual(snap["metrics"]["breadth_ema10"]["status"], "UNVERIFIED_REFERENCE_ONLY")
            self.assertIsNotNone(snap["metrics"]["vix"]["value"])
            self.assertAlmostEqual(snap["metrics"]["spx_return_1d"]["value"], .01)
            self.assertAlmostEqual(snap["metrics"]["qqq_return_1d"]["value"], .015)
            self.assertEqual(snap["metrics"]["market_traded_value"]["status"], "NOT_AVAILABLE")
            self.assertEqual(snap["signal_states"]["A"]["status"], "DATA_HOLD")
            self.assertFalse(snap["signal_states"]["A"]["safe_to_act"])
            text = output.read_text(encoding="utf8")
            self.assertNotIn('"advances"', text)
            self.assertNotIn('"declines"', text)

    def test_latest_publisher_conflict_suppresses_breadth_but_not_valid_vix(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "run"
            make_artifact(root, conflict=True)
            doc = export_context(root, Path(tmp) / "out.json", artifact_id=987654321,
                                 artifact_created_at=ARTIFACT_CREATED)
            metrics = doc["snapshots"][0]["metrics"]
            self.assertIsNone(metrics["breadth_ratio"]["value"])
            self.assertEqual(metrics["breadth_ratio"]["status"], "DATA_HOLD")
            self.assertIn("PUBLISHER_COUNTS_CONFLICT_ON_SESSION", metrics["breadth_ratio"]["flags"])
            self.assertIsNotNone(metrics["vix"]["value"])
            self.assertFalse(doc["safe_to_act"])

    def test_artifact_timestamp_must_follow_report_and_observation_availability(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "run"
            make_artifact(root)
            with self.assertRaisesRegex(ExportError, "precedes run_manifest"):
                export_context(root, Path(tmp) / "out.json", artifact_id=1,
                               artifact_created_at="2026-12-16T22:59:00Z")
            root_late = Path(tmp) / "late"
            make_artifact(root_late, retrieval="2026-12-16T23:00:45Z")
            with self.assertRaisesRegex(ExportError, "retrieval timestamp"):
                export_context(root_late, Path(tmp) / "out2.json", artifact_id=1,
                               artifact_created_at="2026-12-16T23:00:30Z")

    def test_tampered_output_is_rejected_against_run_manifest_hash(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "run"
            make_artifact(root)
            with (root / "observations.csv").open("a", encoding="utf8") as fh:
                fh.write("tampered\n")
            with self.assertRaisesRegex(ExportError, "hash mismatch"):
                export_context(root, Path(tmp) / "out.json", artifact_id=1,
                               artifact_created_at=ARTIFACT_CREATED)

    def test_synthetic_or_unmatched_execution_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "synthetic"
            make_artifact(root, synthetic=True)
            with self.assertRaisesRegex(ExportError, "non-synthetic"):
                export_context(root, Path(tmp) / "out.json", artifact_id=1,
                               artifact_created_at=ARTIFACT_CREATED)

    def test_current_breadth_conflict_does_not_backfill_previous_session(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "run"
            session = make_artifact(root, conflict=True)
            doc = export_context(root, Path(tmp) / "out.json", artifact_id=1,
                                 artifact_created_at=ARTIFACT_CREATED)
            snap = doc["snapshots"][0]
            self.assertEqual(snap["session"], session)
            self.assertIsNone(snap["breadth_ratio"])
            self.assertIsNone(snap["metrics"]["breadth_change_5d"]["value"])
            self.assertIsNone(snap["metrics"]["breadth_change_10d"]["value"])


    def test_unvalidated_spx_calendar_suppresses_session_dependent_metrics(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "run"
            make_artifact(root)
            quality = json.loads((root / "data_quality.json").read_text(encoding="utf8"))
            quality["datasets"]["spx"]["history_valid"] = False
            quality["datasets"]["spx"]["validation_status"] = "DATA_HOLD"
            quality["datasets"]["spx"]["flags"] = ["CALENDAR_SOURCE_NOT_VALID"]
            _write_json(root / "data_quality.json", quality)
            manifest = json.loads((root / "run_manifest.json").read_text(encoding="utf8"))
            manifest["output_sha256"]["data_quality.json"] = _hash(root / "data_quality.json")
            _write_json(root / "run_manifest.json", manifest)
            doc = export_context(root, Path(tmp) / "out.json", artifact_id=987654321,
                                 artifact_created_at=ARTIFACT_CREATED)
            metrics = doc["snapshots"][0]["metrics"]
            self.assertIsNone(metrics["breadth_ratio"]["value"])
            self.assertIn("SPX_CALENDAR_NOT_VALIDATED", metrics["breadth_ratio"]["flags"])
            self.assertIsNone(metrics["spx_return_1d"]["value"])
            self.assertIsNotNone(metrics["vix"]["value"])


    def test_spy_proxy_requires_current_full_coverage_and_remains_reference_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "run"
            session = make_artifact(root)
            aux = json.loads((root / "auxiliary_breadth.json").read_text(encoding="utf8"))
            aux.update({
                "status": "REFERENCE_ONLY_PROXY", "eligible_for_signal": False,
                "freshness": "CURRENT", "coverage": .96, "observation_date": session,
                "source": "https://example.org/SPY-holdings", "retrieval_timestamp": RETRIEVED,
                "advancing_share_all": .58, "advancing_share_active": .61,
            })
            _write_json(root / "auxiliary_breadth.json", aux)
            manifest = json.loads((root / "run_manifest.json").read_text(encoding="utf8"))
            manifest["output_sha256"]["auxiliary_breadth.json"] = _hash(root / "auxiliary_breadth.json")
            _write_json(root / "run_manifest.json", manifest)
            doc = export_context(root, Path(tmp) / "out.json", artifact_id=987654321,
                                 artifact_created_at=ARTIFACT_CREATED)
            metric = doc["snapshots"][0]["metrics"]["spy_holdings_advancing_share_all"]
            self.assertAlmostEqual(metric["value"], .58)
            self.assertEqual(metric["status"], "UNVERIFIED_REFERENCE_ONLY")
            self.assertFalse(doc["snapshots"][0]["safe_to_act"])


if __name__ == "__main__":
    unittest.main()
