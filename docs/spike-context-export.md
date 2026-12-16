# MBSS → SSM Spike Anatomy point-in-time context export

## Purpose and boundary

This exporter creates a **single latest-session MBSS context snapshot** for the opt-in SSM Spike Anatomy research bridge. It does not change MBSS A/B/C/D definitions, activate A/C, approve allocation, or change SSM SEC Screener decisions.

The exporter reads an unpacked immutable MBSS Actions artifact and verifies the artifact files against the `output_sha256` entries in `run_manifest.json`. It exports only derived market-context values and provenance metadata. It does not export raw A/D counts, source price levels, tickers, or historical event rows.

## Why the artifact timestamp is mandatory

`run_manifest.created_at` is the time the MBSS report was written. The GitHub Actions artifact is uploaded later. The point-in-time `available_at` must therefore come from the GitHub Actions artifact metadata field `created_at`, not from the run's `created_at`, observation date, workflow start time, or the time the file is later downloaded.

The exporter requires both:

- `--artifact-id`: the Actions artifact ID associated with the MBSS run.
- `--artifact-created-at`: that artifact's exact timezone-aware `created_at` timestamp from the GitHub Actions API.

It rejects an artifact timestamp earlier than the report creation or any source observation retrieval timestamp. A snapshot is not eligible for an event unless it is for the immediately preceding completed NYSE session and was available before the event session's 09:30 America/New_York open. No older observation is carried forward and no later historical retrieval is backdated.

## Usage

1. Download the MBSS Actions artifact ZIP for the desired successful run.
2. Unpack it. The input directory must be the artifact's `runs/daily/` directory containing `run_manifest.json`, `data_quality.json`, `observations.csv`, `signal_events.json`, `publisher_page_reconciliation.json`, `breadth_revision_audit.json`, and `auxiliary_breadth.json`.
3. Read the artifact ID and `created_at` from the artifact listing. Do not substitute the workflow run's start or completion time.
4. Run:

```bash
python -m mbss.spike_context \
  --run-dir /path/to/unpacked/runs/daily \
  --artifact-id 17014966121 \
  --artifact-created-at 2026-12-16T15:03:38Z \
  --output /path/outside-the-artifact/mbss-context.json
```

The identifiers and timestamp above refer to one observed example artifact; they are not permanent defaults. Use the metadata of the artifact actually exported.

## Schema and field policy

The output is schema version 2 and contains exactly one snapshot per MBSS artifact.

- Provenance: MBSS workflow run ID/URL, artifact ID, source commit, manifest SHA256, and hashes for the required report files. Hash consistency is checked against the source run manifest.
- NYSE breadth: `breadth_ratio=A/(A+D)`, `ad_ratio=A/D`, 5/10-session breadth changes, and the MBSS-defined EMA10 (SMA10 seed, 100 consecutive valid-session warmup). A publisher-count conflict or revised date is suppressed. If the universe or reference comparability is unverified, finite values remain `UNVERIFIED_REFERENCE_ONLY`, not official signals.
- Volatility: VIX level and 1/5-session point changes, only when the exact session and dataset pass MBSS quality checks.
- Index trend: SPX and QQQ 1/5/20-session close-to-close returns. Source changes or missing sessions suppress the affected window.
- SPY holdings breadth: separate holdings proxy only; never treated as official S&P 500 membership or an MBSS signal.
- A/B/C/D: current MBSS state, data quality and hold reasons are preserved as descriptive fields. A/C DATA_HOLD remains DATA_HOLD.
- Market-wide traded value, new-high/new-low ratio, and small-cap relative strength are explicitly `NOT_AVAILABLE` in the current MBSS run contract. They are not estimated from unrelated data.

All output is marked `safe_to_act=false`. Hashes establish internal consistency with the MBSS run manifest; they do not independently authenticate the upstream data publisher, licensing rights, or the truth of the universe attestation.

## Current limitation

One artifact produces one latest-session snapshot. It cannot create a genuine historical point-in-time series from old observations downloaded today. A usable research history must be accumulated prospectively from successive daily artifacts, retaining each artifact's original creation timestamp and provenance. The current workflow artifact retention is limited; export and preserve snapshots in an operator-controlled private location before expiration, subject to each source's terms.

No automatic cross-repository download is performed. The SSM bridge accepts operator-supplied snapshots and must retain its own fail-closed checks. Stage 1 outcomes remain T+1/T+5/T+20 daily close-to-close descriptions; they are not scalping P&L or evidence of causality.
