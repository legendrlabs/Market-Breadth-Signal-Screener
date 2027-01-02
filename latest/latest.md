# MBSS v0.1.3 — Independent research report

As of UTC: 2027-01-02T03:29:03.192322+00:00 / completed NYSE session: 2026-12-31

**DATA_HOLD · SAFE_TO_ACT=False · OBSERVE_ONLY**



기존 장기 주식모으기·인컴 분배금 TQQQ 재투자·Mechanical Top15·K-Mechanical·SSM 규칙은 변경하지 않습니다. 전술 유동성 판단 보조용 연구 결과이며 자금 투입 비중은 아직 승인되지 않았습니다.



## Daily signal states



| Signal | Current state | Current signal date | Last signal | Last lifecycle | Seasonality | Data quality | Hold reasons |
|---|---|---|---|---|---|---|---|
| A | DATA_HOLD | — | — | — | — | DATA_HOLD | VALIDATION_FAILED |
| B | NO_SIGNAL | — | 2025-04-24 | EXPIRED | — | PASSED_RESEARCH |  |
| C | DATA_HOLD | — | — | — | — | DATA_HOLD | VALIDATION_FAILED |
| D | HISTORICAL_SIGNAL | 2026-11-03 | 2026-11-03 | HISTORICAL_SIGNAL | ACTIVE | PASSED_RESEARCH |  |



## Observed market data and indicators



| Metric | Value |
|---|---|
| spx_close | 7265.60986328125 |
| strong_rally_streak | 0 |
| spx_sma200 | 7404.7767651367185 |
| spx_vs_sma200 | -0.018794206263002544 |
| spx_drawdown_252 | -0.070766754538093 |
| vix_close | 17.69 |
| vix_change_5_sessions | 0.12818877551020424 |



## Data quality



| Dataset | Rows | From | Through | History valid | Freshness | Missing XNYS sessions | Excluded non-XNYS | Reason codes | Flags |
|---|---|---|---|---|---|---|---|---|---|
| spx | 7042 | 1999-01-04 | 2026-12-31 | True | CURRENT | 0 | 0 |  |  |
| spy | 7042 | 1999-01-04 | 2026-12-31 | True | CURRENT | 0 | 0 |  |  |
| qqq | 6997 | 1999-03-10 | 2026-12-31 | True | CURRENT | 0 | 0 |  |  |
| vix | 7077 | 1999-01-04 | 2026-12-31 | True | CURRENT | 0 | 35 |  |  |
| breadth | 129 | 2026-06-30 | 2026-12-31 | False | CURRENT | 0 | 0 | VALIDATION_FAILED | UNIVERSE_UNVERIFIED, REFERENCE_COMPARABILITY_UNVERIFIED |



Calendar valid: True. 



## Independent claim audit



| Signal | Published n | Horizon | Status | Complete n | Published mean | Next-open mean |
|---|---|---|---|---|---|---|
| A | 19 | 12m | UNVERIFIED | 0 | +23.40% | — |
| B | 10 | 12m | UNVERIFIED | 4 | +21.60% | +22.70% |
| C | 8 | 6m | UNVERIFIED | 0 | +14.00% | — |
| D | 13 | 6m | UNVERIFIED | 6 | +12.40% | +6.75% |



Reference-only comparison (same-day close is not an executable after-close entry):



| Signal | Signal close → calendar horizon | Signal close → 21/63/126/252 sessions |
|---|---|---|
| A | — | — |
| B | +22.19% | +22.28% |
| C | — | — |
| D | +7.34% | +6.43% |



These are validation targets. UNVERIFIED means the published date list, data universe, or return convention has not been independently reconciled. A 2000 start cannot replicate the WWII sample or all 13 elections since 1974.



## Event study (hypothetical next-open entries)



| Signal | Months | Complete n | Immature | Mean | Median | Win rate | Overlap clusters | Cluster-bootstrap 95% |
|---|---|---|---|---|---|---|---|---|
| B | 1 | 5 | 0 | +5.63% | +6.33% | +100.00% | 5 | +2.98% / +7.71% |
| B | 3 | 5 | 0 | +8.33% | +9.93% | +80.00% | 5 | +2.06% / +13.39% |
| B | 6 | 5 | 0 | +14.02% | +18.64% | +80.00% | 5 | +3.49% / +21.79% |
| B | 12 | 5 | 0 | +24.30% | +24.97% | +100.00% | 5 | +16.14% / +31.09% |
| D | 1 | 7 | 0 | +0.13% | +1.98% | +57.14% | 7 | -2.36% / +2.44% |
| D | 3 | 6 | 1 | +2.13% | +3.55% | +66.67% | 6 | -2.86% / +6.71% |
| D | 6 | 6 | 1 | +6.75% | +6.03% | +100.00% | 6 | +3.66% / +10.02% |
| D | 12 | 6 | 1 | +9.56% | +8.94% | +100.00% | 6 | +6.43% / +13.12% |



## VIX observed-value recovery — Cboe-origin FRED redistribution



A missing completed XNYS session may be supplied only from an actual dated FRED VIXCLS observation; no interpolation or forward fill. Cboe raw file remains separately archived. FRED republishes Cboe observations and is not independent validation.



| Metric | Value |
|---|---|
| status | RECOVERED_OBSERVED_YAHOO_CBOE_DISTRIBUTION |
| primary_source | https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv |
| secondary_source | https://finance.yahoo.com/quote/%5EVIX/history/ |
| independent_provider | False |
| method | observed_values_only; no imputation; Cboe-origin secondary publication |
| as_of_utc | 2027-01-02T03:28:38.994816+00:00 |
| requested_start | 1999-01-01 |
| identified_missing_xnys_dates | ['1999-12-31'] |
| recovered | [{'date': '1999-12-31', 'close': 24.64, 'provider_raw_close': 24.639999389648438, 'source': 'https://finance.yahoo.com/quote/%5EVIX/history/', 'retrieval_timestamp': '2027-01-02T03:28:38.994816+00:00', 'source_raw_sha256': '61550090d520dca3b8df1a42ef0edb3ebf6d86e366ad620c7937862665372cd9', 'origin': 'Cboe-index secondary distribution', 'independent_confirmation': False}] |
| unresolved_xnys_dates | [] |
| raw_sha256 | 61550090d520dca3b8df1a42ef0edb3ebf6d86e366ad620c7937862665372cd9 |
| raw_file | data/raw/20270102T032838447992Z/yahoo_vix_chart.json |
| download_url | https://query1.finance.yahoo.com/v8/finance/chart/%5EVIX?period1=945993600&period2=947289600&interval=1d |
| eligible_for_signal | False |
| errors | [] |
| download_attempts | [{'url': 'https://fred.stlouisfed.org/graph/fredgraph.csv?id=VIXCLS&cosd=1999-12-31&coed=1999-12-31', 'status': 'FETCH_OR_PARSE_FAILED', 'raw_sha256': None, 'error': 'TimeoutError: The read operation timed out'}, {'url': 'https://fred.stlouisfed.org/data/VIXCLS', 'status': 'FETCH_OR_PARSE_FAILED', 'raw_sha256': None, 'error': 'TimeoutError: The read operation timed out'}, {'url': 'https://query1.finance.yahoo.com/v8/finance/chart/%5EVIX?period1=945993600&period2=947289600&interval=1d', 'status': 'OBSERVATIONS_COMPLETE', 'raw_sha256': '61550090d520dca3b8df1a42ef0edb3ebf6d86e366ad620c7937862665372cd9', 'raw_file': 'data/raw/20270102T032838447992Z/yahoo_vix_chart.json', 'overlap_checks': [{'date': '1999-12-27', 'cboe_close': 23.07, 'yahoo_close': 23.06999969482422, 'match': True}, {'date': '1999-12-28', 'cboe_close': 22.97, 'yahoo_close': 22.969999313354492, 'match': True}, {'date': '1999-12-29', 'cboe_close': 23.09, 'yahoo_close': 23.09000015258789, 'match': True}, {'date': '1999-12-30', 'cboe_close': 24.76, 'yahoo_close': 24.760000228881836, 'match': True}, {'date': '2000-01-03', 'cboe_close': 24.21, 'yahoo_close': 24.209999084472656, 'match': True}, {'date': '2000-01-04', 'cboe_close': 27.01, 'yahoo_close': 27.010000228881836, 'match': True}, {'date': '2000-01-05', 'cboe_close': 26.41, 'yahoo_close': 26.40999984741211, 'match': True}, {'date': '2000-01-06', 'cboe_close': 25.73, 'yahoo_close': 25.729999542236328, 'match': True}, {'date': '2000-01-07', 'cboe_close': 21.72, 'yahoo_close': 21.719999313354492, 'match': True}]}] |



## NYSE Breadth universe source statement — NOT NDR VERIFIED



McClellan says it generally uses composite NYSE A-D values rather than Common Only. This is a provider statement, not a point-in-time security roster or Carson/NDR equivalence. The 2005-02-09 definition change applies to a distinct Common Only series, not a proven breakpoint in McClellan composite.



| Provider field | Value |
|---|---|
| dataset | McClellan NYSE composite A-D issue counts |
| status | PUBLISHER_STATEMENT_ONLY_NOT_PIT_CONSTITUENT_AUDIT |
| source | https://www.mcoscillator.com/learning_center/kb/market_data/a-d_data_composite_or_operating_companies_only/ |
| distinct_from | NYSE Common Only / NYSE Composite Index membership / SPY holdings proxy |
| reported_final_aggregate | Barrons/WSJ as described by McClellan |
| common_only_historical_break | 2005-02-09 applies to Common Only, not a proven composite discontinuity |
| instrument_inclusion_flags_verified | False |
| carson_ndr_universe_equivalence | False |



## NYSE recent observations — UNVERIFIED_REFERENCE_ONLY



Source-only NYSE observations, not Carson/NDR-validated A/C signals. As-of versus last observed NYSE session, consecutive valid sessions, and 100-session EMA warmup are reported separately. Missing sessions reset the EMA and ten-session window. SAFE_TO_ACT remains False.



| Metric | Value |
|---|---|
| status | UNVERIFIED_REFERENCE_ONLY |
| eligible_for_signal | False |
| excluded_reference_dates | [] |
| revision_warning | — |
| as_of_session | 2026-12-31 |
| observed_session | 2026-12-31 |
| source_freshness | CURRENT |
| advances | 866 |
| declines | 1838 |
| recent_10_complete | True |
| ema100_warmup_complete | True |
| consecutive_valid_sessions | 129 |
| breadth_ratio | 0.3202662721893491 |
| zbt_ema10 | 0.4570462389756867 |
| expansion_days_10 | 3.0 |
| source | https://www.mcoscillator.com/data/osc_data/OSC-DATA.xls |
| retrieval_timestamp | 2027-01-02T03:28:38.662638+00:00 |
| ndr_comparability_validated | False |



## McClellan public page vs McClellan XLS — SAME_PUBLISHER_REFERENCE_ONLY



This checks two public representations from the same publisher; it is not an independent WSJ value or Carson/NDR validation. Stale page, missing XLS, parse failures or mismatches do not produce A/C signals or change SAFE_TO_ACT.



| Field | Value |
|---|---|
| status | COUNTS_MATCH_SAME_PUBLISHER_ONLY |
| source | https://www.mcoscillator.com/market_breadth_data/ |
| xls_source | https://www.mcoscillator.com/data/osc_data/OSC-DATA.xls |
| publisher_date | 2026-12-31 |
| expected_last_session | 2026-12-31 |
| advances | 866 |
| declines | 1838 |
| xls_advances | 866 |
| xls_declines | 1838 |
| delta_advances | 0 |
| delta_declines | 0 |
| raw_sha256 | 287ab1b98e2fed57db481b6d4f7fe6097a3337cec72a6c631a763648934a26ba |
| eligible_for_signal | False |
| independent_source | False |
| wsj_independently_verified | False |
| ndr_comparability_validated | False |
| safe_to_act | False |



Quality flags: 



## NYSE Breadth prior-run source revisions — REFERENCE_ONLY



Prior-run immutable observations are compared at identical session and field, without altering the current raw XLS. A revised source value is not automatically correct; no previous run can certify NYSE composition or NDR events. If page and XLS disagree on the current date, conflicting values are masked from all trailing reference metrics.



| Field | Value |
|---|---|
| status | NO_REVISIONS_IN_OVERLAP |
| previous_run_id | 53084303283 |
| prior_observations_sha256 | 9bd1b643a9c911e7ab1af3565dc2aee80c9bd0c5f41f8c078c19b7c5e758ba25 |
| same_day_pairs_compared | 258 |
| overlap_dates | 129 |
| revised_dates | [] |
| affected_latest_10_sessions | False |
| has_revisions | False |
| eligible_for_signal | False |
| safe_to_act | False |



No comparable revisions established; do not equate missing prior snapshot with zero revisions.



Caution: Cross-run source revision is a provenance warning, never evidence of approved A/C signals.



## WSJ vs McClellan NYSE count audit — SOURCE_REFERENCE_ONLY



Explicitly supplied dated WSJ FINAL snapshots are compared with raw McClellan counts only. No WSJ page scraping, no authentication of user-supplied finality, no NDR comparability, no A/C backtest inputs, and no trading eligibility.



| Status | Final rows | Compared | Exact matches | Mismatches | Errors |
|---|---|---|---|---|---|
| NO_WSJ_REFERENCE | 0 | 0 | 0 | 0 |  |



No source-captured WSJ reference supplied. Comparable observations unavailable.



## SPY holdings breadth proxy — auxiliary only



Not official S&P500 breadth or NYSE A/D. Only same-session holdings and complete prior/current daily closes qualify. Advancing share all includes unchanged holdings; active denominator excludes unchanged. No historical constituent backfill, ZBT substitution, or allocation use.



| Metric | Value |
|---|---|
| label | SPY holdings breadth proxy |
| status | DATA_HOLD |
| eligible_for_signal | False |
| universe | SPY published holdings with supported traded symbols; S&P500 proxy, not official index membership |
| holdings_date | 2026-12-30 |
| observation_date | 2026-12-31 |
| source | https://www.ssga.com/library-content/products/fund-data/etfs/us/holdings-daily-us-en-spy.xlsx |
| price_source | Yahoo daily spark close |
| retrieval_timestamp | 2027-01-02T03:28:59.774816+00:00 |
| expected_count | 503 |
| covered_count | 0 |
| missing_count | 503 |
| coverage | 0.0 |
| advances | — |
| declines | — |
| unchanged | — |
| advancing_share_all | — |
| advancing_share_active | — |
| original_value | — |
| adjusted_value | — |
| freshness | STALE_OR_UNKNOWN |
| errors | [] |
| flags | ['HOLDINGS_DATE_MISMATCH', 'INSUFFICIENT_PRICE_COVERAGE'] |
| validation_status | DATA_HOLD |



Excluded holding records: [{"original_ticker": "-", "name": "US DOLLAR", "identifier": "999USDZ92", "weight_pct": 0.291915, "reason": "MISSING_OR_UNSUPPORTED_TICKER"}, {"original_ticker": "2602335D", "name": "CONTRA HOLOGIC INCORPO", "identifier": "436CVR021", "weight_pct": 3e-06, "reason": "MISSING_OR_UNSUPPORTED_TICKER"}]



## External intraday references — excluded from MBSS signals



No external reference supplied.



## SPY buy-and-hold comparison



| Strategy | Cumulative return | CAGR | Volatility | Sharpe rf=0 | Max drawdown | Exposure | Opportunity cost vs B&H |
|---|---|---|---|---|---|---|---|
| SPY Buy & Hold | +683.22% | +7.92% | +19.28% | 0.493 | -55.19% | +100.00% | +0.00% |
| B 6m | +95.40% | +2.51% | +5.37% | 0.490 | -18.86% | +9.32% | +587.82% |
| B 12m | +217.91% | +4.38% | +6.79% | 0.667 | -18.86% | +18.65% | +465.30% |
| D 6m | +46.55% | +1.43% | +5.62% | 0.280 | -16.18% | +11.53% | +636.67% |
| D 12m | +80.76% | +2.22% | +8.16% | 0.310 | -18.61% | +22.92% | +602.45% |

Common comparison window: 2000-01-03 through 2026-12-31. No history outside this observed intersection is treated as known cash waiting.



## Tactical assessment



Historical replication incomplete; no trading/allocation authorization encoded



Risk flags: RESEARCH_VALIDATION_PENDING, RISK_BUDGET_NOT_APPROVED, BELOW_SMA200, BREADTH_UNAVAILABLE



## Assumptions and limits



- Signal after close; entry at the next session open; horizons from actual entry; holiday targets roll forward. Immature horizons stay unavailable.

- Same-close calendar/session reference returns are source-reconciliation diagnostics only. They never feed executable strategy returns, entry decisions or allocation; 252 sessions is not substituted for the primary calendar-year holding period.

- S&P 500 is a non-investable price index. Its total-return series is unavailable. SPY/QQQ adjusted OHLC produces an approximate dividend-reinvestment proxy, not index total return. Dividend cash is not added twice.

- Drawdown is close-to-close with entry open included; max upside/adverse excursion uses daily high/low. Intraday event order is unknowable.

- Event returns can overlap. Cluster bootstrap and Wilson intervals are descriptive; small samples including 8–19 perfect wins cannot guarantee future success.

- 5/10-session combinations and regimes create multiple comparisons. No parameter search or best-combination selection is performed; no significance claim is made.

- Cash earns zero; signal strategy holds one unlevered SPY position, ignores overlapping entries, and marks open tails to market. Opportunity cost is B&H terminal return minus strategy return.

- Provider revisions and historical universe changes can affect results. No point-in-time certification is implied by a structurally valid file.



## Sources



- https://www.carsongroup.com/insights/blog/houston-we-have-a-zweig-breadth-thrust-and-four-more-bullish-developments/

- https://www.schwab.com/learn/story/what-2026-midterms-could-mean-markets

- https://www.mcoscillator.com/learning_center/weekly_chart/zweig_breadth_thrust_signal/

- https://www.nyse.com/trade/hours-calendars

- https://www.cboe.com/tradable-products/vix/vix-historical-data

- https://in.help.yahoo.com/kb/adjusted-close-sln28256.html



The original Zweig book page and original NDR breadth/event archive remain unavailable. See docs/research.md for definition conflicts and acquisition limits.
