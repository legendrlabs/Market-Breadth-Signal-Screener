# Market Breadth Signal Screener (MBSS) v0.1.3

미국 상승 참여도 신호를 **독립 검증**하는 Python 연구 도구입니다. 과거 100% 승률을 전제로 삼지 않습니다. 기존 Mechanical Top15, K-Mechanical, SSM 코드나 규칙을 가져오거나 변경하지 않습니다. 자동매매 기능은 없습니다.

**연구 상태: 소스 구현·로컬 실자료 실행 완료. B/D 집계 수치와 A/C 일부 사건 날짜 대조. A/C 전체·복합 신호 실자료 검증 미완료. SAFE_TO_ACT=False.**

개발·배포 저장소는 [legendrlabs/Market-Breadth-Signal-Screener](https://github.com/legendrlabs/Market-Breadth-Signal-Screener)입니다. v0.1.3은 검증 진행 중인 연구 프리릴리스입니다. 실제 게시 여부는 [Releases](https://github.com/legendrlabs/Market-Breadth-Signal-Screener/releases), 실행·보고서는 [Actions](https://github.com/legendrlabs/Market-Breadth-Signal-Screener/actions)에서 확인합니다.

## 빠른 실행

Python 3.10 이상, 인터넷과 무료 패키지 설치가 가능한 환경에서:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e .
python -m unittest discover -s tests -v
mbss collect --input data/normalized --start 1999-01-01 --aux-breadth
mbss run --input data/normalized --start 2000-01-01
```

Windows PowerShell 활성화는 `.venv\Scripts\Activate.ps1`입니다. 설치하지 않고 실행할 때는 `PYTHONPATH=src python -m mbss.cli ...`를 사용합니다.

수집 명령이 실패하면 종료코드 2를 반환합니다. 이후 `run`을 실행하면 확보된 입력만 검증하여 보고서를 만들며, 부족한 항목은 DATA_HOLD로 남깁니다. McClellan 무료 최근 NYSE A/D XLS를 일일 수집하지만 장기 공백·집계 범위·NDR 비교 검증을 통과하지 못했으므로, 가격 수집 성공만으로 A/C 신호가 활성화되지 않습니다. 거래일 라이브러리가 없으면 평일로 대체하지 않습니다.

```bash
mbss run --as-of 2026-10-19T08:57:00Z --output runs/research-20261019
mbss run --start 1974-01-01 --cost-bps 5 --output runs/long-history-costs
```

1974 검증에는 충분한 워밍업을 포함하여 그 이전부터의 가격 입력을 준비해야 합니다. 19회 등 전후 표본 검증에는 2000년보다 훨씬 이전의 자료가 필요합니다. `--as-of`는 시간대를 포함해야 하며, 완료된 NYSE 종가까지만 사용합니다. 출력 폴더는 새 경로여야 합니다. 기존 실행을 덮어쓰지 않습니다.

## 입력과 출력

- `data/normalized/{spx,spy,qqq}.csv`: `date,open,high,low,close,adj_close,dividend`
- `data/normalized/vix.csv`: `date,close`
- `data/normalized/breadth.csv`: `date,advances,declines`
- `data/normalized/metadata.json`: 출처·정의·조정·검색시각·검토 내역. 계약은 [docs/data-contract.md](docs/data-contract.md)를 참조합니다.

출력 실행 폴더에는 `latest.md`, 독립 실행 HTML인 `latest.html`, `signals.csv`, `backtest_results.csv`, `signal_events.json`, `data_quality.json`, `run_manifest.json`을 저장합니다. 보조 파일에는 원관측/조정값 감사표, 신호 정의 민감도, 국면별 사례, 통계 요약, 무작위 진입 기준, SPY 전략별 일별 자산곡선과 거래가 포함됩니다. 데이터가 없을 때는 빈 CSV에 헤더를 보존하고 그래프에 DATA_HOLD를 표시합니다.

## SSM Spike Anatomy 연구 연계 (선택형)

최신 MBSS Actions artifact에서 **실제 artifact 생성시각과 파일 해시를 검증한 단일 PIT 시장환경 스냅샷**을 내보낼 수 있습니다. NYSE breadth, VIX, SPX/QQQ 추세, SPY 보유종목 대용치, A/B/C/D 상태를 필드별 품질과 함께 분리합니다. 원시 A/D 수·가격 수준은 내보내지 않으며, A/C DATA_HOLD와 `SAFE_TO_ACT=False`는 유지합니다.

실행 방법, 입력 파일, artifact `created_at` 사용 규칙, 지표 정의 및 미구현 범위는 [docs/spike-context-export.md](docs/spike-context-export.md)를 참조합니다. 이 기능은 자동 저장소 간 전송이나 스캘핑 수익률 계산을 수행하지 않습니다.

## 신호와 성과

| 신호 | 구현 정의 | 처리 |
|---|---|---|
| A ZBT | NYSE A/(A+D)의 EMA10, `<0.400`에서 `>0.615`까지 1~10거래일 | SMA10 초기값, 연속 100개 관측 워밍업. 경계 포함·9일 거리·첫 값 초기화 민감도 별도 |
| B Strong Rally | 각각 +1.5% 이상인 연속 3거래일 | 연속 구간의 최초 세 번째 날만 신호 |
| C Expansion | 비율 `>70%`인 날이 완전한 최근 10거래일 중 6일 이상 | 최초 충족, 해제 후 재진입, 10거래일 재발 제한 |
| D Midterm | 중간선거 이후 첫 NYSE 거래일 시가 | 계절성 참고. 미래 선거는 제외 |

원전 책의 해당 페이지와 NDR 원자료 시계열은 확보되지 않았습니다. Carson 원문 표의 사건 목록은 직접 확인해 참조 CSV로 기록했습니다. A의 원전 일치나 19/19·10/10·8/8·13/13 주장을 VERIFIED로 표시하지 않습니다. 출처와 상충 사항은 [docs/research.md](docs/research.md)에 기록합니다.

2026-10-19 실제 실행에서는 Yahoo 가격·분배금, Cboe VIX, XNYS 달력을 확보했습니다. SPX/SPY/QQQ는 관측기간 내 검사를 통과했지만 VIX는 역사적 결측·비NYSE 날짜 불일치로 엄격 게이트를 통과하지 못했습니다. NYSE Breadth는 Unicorn 1965~2020 아카이브와 McClellan 최근·과거 보관본을 부분 확보했지만 검증된 연속 입력은 없습니다. 1970 보충 실행에서 B의 원문 성숙 표본 10/10·252거래일 평균 +21.63%, D의 1974~2022 표본 13/13·선거일 종가 기준 달력 6개월 평균 +12.41%로 집계값이 일치했습니다. 정확한 원문 사건 목록·정의까지 검증된 것은 아닙니다. 같은 표본의 실제 다음 시가 진입 평균은 B +21.78%, D +11.97%입니다.

2000년 이후 B는 5회·1년 평균 +24.30%였지만, 신호만 기다리는 B 12개월 전략의 누적 성과 +217.91%는 SPY 단순 보유 +723.67%에 미달했습니다. 현금 이자 0%, 비용 0인 가정이며 계좌 실현성과가 아닙니다. 1950~1969 달력 규칙은 미검증이라 엔진이 역사적 달력 시작을 1970년으로 제한하고 그 사실을 기록합니다.

신호 확정 다음 거래일 시가부터 실제 진입일 + 1/3/6/12개월의 다음 거래일 종가까지 계산합니다. 거래일 수 21/63/126/252개로 달력을 대신하지 않습니다. SPX 가격수익률과 SPY/QQQ 배당조정 대용 수익률을 구분합니다. 비용 단위는 편도 bps이며 매수·매도 양쪽에 적용됩니다. 모든 수익률은 소수입니다(`0.10=10%`). 가격지수는 직접 매수 가능한 자산이 아닙니다.

추가 원문 대조에서 A는 1970~2020 중첩 구간의 11회 날짜가 모두 일치했고, C는 원문 5회를 모두 탐지했으나 추가 3회가 있어 중복 집계 규칙이 미해결입니다. B의 11회 날짜 목록도 신규 2025년 사례를 포함해 일치했습니다. A의 2025년 날짜 표기와 B의 그림별 평균 수치에는 원문 내부 불일치가 있습니다. 자세한 근거·참조 CSV·남은 공백은 [추가 대조 보고서](docs/publication-reconciliation-2026-10-19.md)에 기록했습니다. 전체 재현 성공이나 실전 승인으로 표시하지 않습니다.

## 검증과 운영

합성자료는 테스트에만 사용하며 보고서에 SYNTHETIC TEST ONLY를 표시합니다. 입력이 없을 때의 정상 보고, 잘못된 메타데이터, 누락·중복·무한값, 인과적 신호, 경계, 겹치는 보유기간, 비용과 배당 조정, 비교기간 정렬 등을 테스트합니다. 거래일 의존성을 설치하지 못한 환경에서는 조기 폐장 검증을 SKIP하고 그 사실을 보고합니다.

최초 엔진 검수는 Python 47개 통과이며 등록 단계의 배포 검사를 포함한 최종 로컬 검수는 Python 85개와 Node 6개 전체 통과입니다. 의존성 설치 후에는 휴장일·조기 폐장 검사도 생략하지 않았습니다. 같은 실행 환경을 복원하려면 `requirements.lock.txt`를 사용합니다. 잠금 파일은 이 실행의 Python 3.12 환경 스냅샷입니다.

GitHub 워크플로는 `.github/workflows/ci.yml`, `daily.yml`에 있습니다. 일일 작업은 미국 거래일 저녁 이후 UTC 23:17 / 다음 날 KST 08:17에 시도하며 휴장일에는 직전 완료 거래일을 사용합니다. 개인/조직의 Actions 무료 사용량 한도는 별도이며 무제한 무료 실행을 보장하지 않습니다. 공급원 자료와 보고서를 코드 릴리스에 자동 커밋하지 않습니다.

main의 버전 변경은 테스트 후 연구 프리릴리스를 준비하고 첫 일일 보고서를 생성합니다. 기존 태그·공개 파일을 덮어쓰지 않습니다. 실제 배포 근거와 상태는 [docs/deployment.md](docs/deployment.md), 운용은 [docs/운용매뉴얼.md](docs/운용매뉴얼.md)를 참조합니다.


## v0.1.2 실행 출처 수정

v0.1.0의 첫 GitHub 보고서에서 publication 필드가 로컬 개발 당시의 NOT_PUBLISHED 상수로 남아 있던 오류를 수정했습니다. GitHub Actions 환경의 repository/run/SHA와 실제 checkout commit이 일치할 때 실행 URL을 기록합니다. 로컬 실행이나 일치하지 않는 환경은 UNKNOWN_NOT_CHECKED이며 원격 release의 존재는 조회 없이 단정하지 않습니다. 신호 수식·수익률·DATA_HOLD 판정은 변경하지 않았습니다.


## v0.1.2 현재 상태·품질 원인·관측 자료

- 현재 신호가 없으면 `SIGNAL_STATUS=NO_SIGNAL`, `SIGNAL_DATE=null`입니다. 과거 사건은 `LAST_SIGNAL_DATE`와 `LAST_SIGNAL_STATUS=EXPIRED`로 추적합니다. D에는 `SEASONALITY_STATUS=ACTIVE/INACTIVE`를 별도로 표시합니다.
- 보류 원인은 `DATA_HOLD_REASONS`와 데이터별 `reason_codes`로 구분합니다: SOURCE_UNAVAILABLE, INSUFFICIENT_HISTORY, VALIDATION_FAILED, STALE_DATA. 상세 기존 flags도 보존합니다.
- McClellan 최근 XLS에서 실제 상승·하락 수를 읽습니다. 10거래일 연속성·100관측 EMA 워밍업을 검사한 참고 지표는 `data_quality.json.breadth_diagnostics`와 별도 보고서 표에만 표시합니다. 미검증 범위를 신호·백테스트에 투입하지 않습니다.
- 장중 보도·S&P500 보조 참고값은 입력 폴더의 선택적 `external_context.json`에 보관하고 같은 이름의 출력으로 분리합니다. 출처·모집단·관측/수집시각·장중 여부를 표시하며 A/C 입력으로 사용하지 않습니다. S&P500 일별 자동 Breadth 시계열 수집은 아직 구현하지 않았습니다.

추가 자료와 한계는 [v0.1.2 연구](docs/breadth-live-research-2026-10-19.md)를 참조합니다.


## v0.1.3 보조 Breadth와 외부 자료 오류

`collect --aux-breadth`는 State Street 공식 SPY 보유종목 XLSX에서 기준일·거래 가능한 티커를 읽고, 같은 기준일의 Yahoo 일봉 종가를 최대 20종목씩 요청합니다. 일일 Actions도 이 옵션을 사용합니다. **공식 S&P500 구성종목 Breadth가 아니라 SPY 보유종목 기반 대용 참고값**입니다. 지원하지 않는 티커·현금 등 제외 원본 행을 숨기지 않습니다.

최신 완료 거래일과 보유종목 기준일이 다르거나, 전 거래일/당일 가격이 하나라도 누락되거나, 일봉 응답이 확인되지 않으면 비율은 null입니다. 450~550개는 잘린 상위 보유목록 방지를 위한 점검 범위이며 S&P500 공식 구성 인증이 아닙니다. 상승/(상승+하락+보합), 상승/(상승+하락)을 구분합니다. 현재 구성으로 과거 시계열을 소급 생성하지 않습니다.

별도 입력·출력 `auxiliary_breadth.json` 및 `data_quality.json.auxiliary_breadth`에서 기준일·범위·제외 행·분모·가격 커버리지·보류 사유를 확인합니다. A/C 신호·백테스트·SAFE_TO_ACT에 연결하지 않습니다. 외부 JSON 파싱 실패는 Markdown/HTML에도 표시하며, 외부 수치의 누락·NaN·불리언 값은 명시적으로 차단합니다.

NYSE 장기 무료 원천·정의 비교는 아직 미완료입니다. 실제 접근 시도와 보조 지표 한계는 [2026-10-20 검증 기록](docs/breadth-remaining-work-2026-10-20.md)을 참조합니다.

후속 아카이브 조사에서 McClellan 보관본 43개를 복원해 2,086거래일을 부분 확보했습니다. Unicorn과 겹치는 1,605일 중 상승·하락 수가 모두 같은 날은 455일(28.35%)로, 공급원 간 단순 접합은 승인하지 않습니다. 장기 연속 검증 완료를 뜻하지 않습니다.

## 2026-10-20 NYSE 참고 관측·VIX 품질 감사 (v0.1.3 유지)

- `data_quality.json.breadth_diagnostics`에 실제 최근 NYSE 관측일, 원자료 상승/하락 수, CURRENT/STALE 상태, 연속 유효 거래일 수, 10일 창·100일 EMA 충족 여부, 출처·검색시각을 노출합니다. 이는 `UNVERIFIED_REFERENCE_ONLY`이며 A/C 신호·백테스트·실전 승인 입력이 아닙니다.
- Cboe VIX에서 NYSE 달력 외 날짜는 원자료에 보존하고 `excluded_non_xnys_dates`로 감사하지만, 정상 NYSE 거래일 누락은 `missing_xnys_dates`와 `MISSING_SESSIONS`로 계속 차단합니다. FRED 값으로 자동 대체하지 않습니다.
- 공개 VIX CSV의 동일 OHLC 첫 506행은 1990-01-02~1991-12-31이며 1992-01-02부터 OHLC가 분리됩니다. 2004-06-11까지 506행이라는 외부 조사문 설명은 정정했습니다.
- 원전 확인 수준, Carson/NDR C 신호 중복 미해결, WSJ 최종값 대조 미구현과 후속 과제: [2026-10-20 후속 검증](docs/verification-followup-2026-10-20.md). `SAFE_TO_ACT=False`, `OBSERVE_ONLY` 유지.

## 2026-10-20 WSJ/McClellan 확정치 감사 모듈 (v0.1.3 유지)

WSJ 일별 NYSE 상승·하락 수는 공개 HTML 열람에서 동적 로딩만 확인되어 **실측 일치 검증은 아직 0건(자료 미확보)**입니다. 출처와 일자·캡처시각이 분명한 `wsj_reference.json`을 수동 입력할 수 있으며, 정규 NYSE 세션·미래일·잠정치·중복일·원천 확인 여부를 감사하여 McClellan XLS 원관측과 날짜별 차이를 `wsj_reconciliation.json` 및 Markdown/HTML 보고서에 표시합니다.

증거가 없으면 `NO_WSJ_REFERENCE`로 표시하고 수치를 만들지 않습니다. 일치하더라도 `COUNTS_MATCH_REFERENCE_ONLY`이며 원전/NDR 비교 인증이 아닙니다. **A/C 신호·백테스트·자금배분·SAFE_TO_ACT에 연결하지 않습니다.**

자세한 스키마와 원문 근거: [WSJ/McClellan 대조 및 미완료 과제](docs/wsj-mcclellan-reconciliation-2026-10-20.md).

## 2026-10-20 McClellan 공개 웹페이지 ↔ 무료 XLS 감시

`mbss collect`가 동일 McClellan 발행사의 NYSE 일일 공개 표(`market_breadth_data/`)와 기존 최근 A/D 엑셀(`OSC-DATA.xls`)을 별도로 수집해 수치·날짜가 일치하는지 감시합니다. 원본 웹페이지는 실행별 raw 디렉터리에 해시와 함께 저장하고, `publisher_page_snapshot.json`과 `publisher_page_reconciliation.json` 및 Markdown/HTML에 날짜·상승·하락·차이를 제공합니다. 실패·구버전 페이지·XLS 결측은 값을 생성하거나 자동 보정하지 않습니다.

2026-10-19 McClellan 공개 페이지: NYSE 상승 961/하락 1,751, 하락 우위 790개. 이는 하루 관측값이며 ZBT EMA10이 아닙니다. **발행사 자체 두 표현을 대조하는 것일 뿐, WSJ 독립 확정치/NDR/Carson 비교 완료가 아닙니다.** A/C `DATA_HOLD`, `SAFE_TO_ACT=False` 유지. 실제 수집이 시작된 실행의 품질 JSON을 확인해야 하며, 이 설명만으로 자동 수집 성공을 단정하지 않습니다.

원문과 구현 경계: [McClellan 웹/XLS 비교](docs/mcclellan-publisher-audit-2026-10-20.md).

## 2026-10-20 VIX 실측 결측 보완 — FRED VIXCLS (v0.1.3 연구용)

1999-12-31은 SEC가 확인한 **실제 NYSE 오후 1시 조기 폐장 세션**이며 FRED VIXCLS의 원 관측값은 **24.64**다. 따라서 당시 Cboe VIX_History.csv의 단일 누락일을 거래일 아님으로 삭제하지 않는다. Cboe VIX 신규 다운로드가 성공했고 XNYS 달력에서 실제 결측을 찾으면 FRED가 재배포한 Cboe 관측값이 **각 결측 날짜에 실제 존재하는 경우에만** 원자료 보존과 함께 계산용 vix.csv에 추가한다. 보간·대치·임의 상수는 사용하지 않으며 다운로드 실패나 미관측은 DATA_HOLD다.

복구 날짜 및 값과 FRED 원문 해시/출처는 `vix_recovery.json` 및 보고서에, 복구된 행의 출처는 `observations.csv`에 기록한다. 이 출처는 독립된 산출기관의 인증이 아니며, NYSE A/C와 전체 `SAFE_TO_ACT=False`는 유지한다. [자료·구현·검증 근거](docs/vix-fred-observed-gap-2026-10-20.md).

## 2026-10-20 NYSE Breadth 원천 모집단·Carson 신호 C 정의 감사

- McClellan 발행자는 주로 NYSE `Composite A-D`를 사용한다고 직접 설명한다. `Common Only`와 구분해야 하며 **2005-02-09 집계 변경은 Common Only의 변화**로 설명되어 있다. 발행사의 범위 설명을 `provider_declared_scope`에 추가했지만, ETF/우선주/폐쇄형 펀드의 개별 PIT 포함 플래그와 Carson/NDR 동등성은 **검증되지 않아 품질 게이트를 계속 차단**한다.
- Carson 2025-04-25 원문은 **10일 중 6일, 70% 초과**라는 범위까지만 설명한다. C 중복 제거 쿨다운이나 보합 포함 분모는 확정되지 않았다. Unicorn 기반 기존 8개 연구 후보 중 인쇄표에 없는 1982-10-18, 2009-09-15, 2011-11-03 세 날짜는 삭제하지 않는다.
- `mbss audit-c --input-csv <source.csv> --source <url-or-name> --output <new-dir>`는 **운용 코드와 격리**된 연구용 비교기다. 11개 연속 NYSE 거래일이 확인된 사건만 비교하고 원본의 인쇄 날짜 목록·집계 범위·쿨다운·분모/경계 민감도·미확보 날짜를 별도 JSON/CSV에 기록한다. 1970년 전 사건은 달력 범위 밖이다.
- 일일 GitHub Actions는 McClellan 최근 XLS가 실제 존재하면 `runs/c-audit/`를 추가 생성한다. 최근 140거래일만으로 과거 Carson C 인쇄 표본을 재현했다고 주장하지 않으며, 참고 자료가 없을 때는 `INSUFFICIENT_REFERENCE_COVERAGE`가 정상이다.
- 연구용 감사 값은 기존 `mbss run`, A/C 이벤트 및 백테스트, 주문에 **절대 연결하지 않는다**. `SAFE_TO_ACT=False` 유지.

[원문 근거·비교 가능성·미해결 사건 정의 정리](docs/nyse-universe-carson-c-audit-2026-10-20.md).

## 2026-10-20 C 추가 후보 세 건 집중 조사 (P1)

장기 무료 NYSE 데이터의 전체 재현을 기다리는 대신 1982-10-18·2009-09-15·2011-11-03의 **추가 C 후보가 실제로 왜 탐지됐는지**를 별도 사례 연구로 다룹니다. `mbss audit-c-episodes --input-csv <dated-A-D.csv> --source <original-provider> --output <new-dir>`는 실제로 확보한 상승·하락·보합 관측값만 사용하여 후보일별 6/10 조건, 직전 Carson 인쇄일과 거래일 간격, 63거래일 전후의 시계열, 다른 공급원과 동일날짜 비교를 JSON·CSV·Markdown으로 남깁니다. 인쇄표에 없는 후보를 삭제하거나 가상의 cooldown으로 공식 C 정의를 교체하지 않습니다.

[연구 절차·원자료 확보 조건](docs/c-three-episode-fieldwork-2026-10-20.md) · [P1 사건 검증 #13](https://github.com/legendrlabs/Market-Breadth-Signal-Screener/issues/13) · [P2 장기 원자료 #14](https://github.com/legendrlabs/Market-Breadth-Signal-Screener/issues/14)

**현 단계는 감사 기능·작업분리 구축이며 세 사건의 새 실측값 확보가 아님.** A/C `DATA_HOLD` · `SAFE_TO_ACT=False` 유지.

## 2026-12-10 — NYSE XLS 사후 수정 및 같은 발행사 불일치 게이트

2026-12-07 NYSE A/D에서 첫 실행 McClellan XLS는 `754/197`을 보고했지만, 같은 시점 McClellan 웹 페이지는 `754/1967`이었다. 다음 실행의 XLS도 `754/1967`으로 변경됐다. 이전 보고서가 754/(754+197)=79.28%를 정상 참고 관측값처럼 표시했던 것은 잘못이었다.

- **같은 날짜 웹 ↔ XLS 불일치**: `publisher_page_reconciliation.json.status=COUNTS_DIFFER_SAME_PUBLISHER`가 유효하게 확인되면 해당 날짜의 XLS A/D를 참고 지표 계산용 복제 프레임에서만 결측 처리한다. 원시 CSV, `observations.csv`, 원본 웹 스냅샷, 정수 차이, 원천 SHA256은 보존한다. 최신일 충돌 시 상승 참여율·ZBT EMA10·6/10 강세 확산일 수는 **null/미검증**이고, 이전 값으로 채우지 않는다.
- **이전 실행과 비교**: `mbss run --prior-observations /path/to/prior/runs/daily/observations.csv`로 이전 run의 실제 A/D 수치와 현재 XLS의 동일 날짜·같은 필드를 비교한다. `breadth_revision_audit.json`과 `latest.md`에 수정된 날짜·필드·이전 값·현재 값·차이를 기록한다. 이전 ZIP이 없으면 `PRIOR_RUN_UNAVAILABLE`을 명시하며, 변경 0건이라고 주장하지 않는다.
- **정기 GitHub Actions**: 직전 성공 실행의 기존 artifact에서 `observations.csv`만 취득하여 비교한다. 해당 자료를 확보할 수 없으면 일일 시장보고는 계속하지만 감사 공백을 명시한다. 제공자 데이터 라이선스를 검증하지 못한 원시 XLS/HTML 바이너리는 저장소·공개 artifact에 추가 재배포하지 않는다.
- **최신 빈티지의 수정값도 자동 승인 아님**: 같은 발행사 일치 및 빈티지 수정을 서로 독립적인 진위 검증으로 계산하지 않는다. 수정 원인은 사후 정정·중간값·파서 가능성을 남겨 둔다. Carson/NDR 등가성, A/C 신호 및 전술 매매 승인 여부는 여전히 `DATA_HOLD`/`SAFE_TO_ACT=False`.

[수정 발생 근거](https://github.com/legendrlabs/Market-Breadth-Signal-Screener/actions/runs/48017238924) · [수정 후 수집](https://github.com/legendrlabs/Market-Breadth-Signal-Screener/actions/runs/48253948374)

## McClellan A/C 연구 실행

`research-mcclellan`은 McClellan의 공개 XLS와 일일 웹 표를 받아 공급원 한정 A/C를 계산합니다. 공식 `collect`·`run`과 독립적으로 실행되며 결과는 `MCCLELLAN_RESEARCH_ONLY`입니다.

```bash
mbss research-mcclellan --output runs/mcclellan-first --market-input data/normalized
mbss research-mcclellan --output runs/mcclellan-next --prior-run runs/mcclellan-first --market-input data/normalized
```

- `research.json`에 원본 SHA-256, 관측일별 최초 수집 시각, 같은 날짜의 웹·XLS 대조, 직전 실행과 겹치는 관측의 수정 내역, XNYS 결측과 A/C 연구 사건일을 기록합니다. 원본과 관측 CSV는 실행 디렉터리에 보존합니다.
- A는 EMA10에 100거래일 워밍업을 적용합니다. C의 첫 전이를 판정하려면 직전 10거래일 창도 확인할 수 있어야 합니다. 웹·XLS 수치가 충돌한 날짜는 지표 계산에서 결측 처리합니다. 웹 대조가 없으면 최신 XLS의 연구 계산 상태를 별도로 표시합니다.
- 최신 XLS를 재계산한 사건과 당시 수집한 사건을 별도 집계합니다. 당시 기록은 최신 거래일의 웹·XLS 수치가 일치하고 다음 정규장 개장 전에 수집한 경우에만 추가합니다. 수정이 감지된 실행에서는 당시 기록을 추가하지 않습니다. `--market-input`을 제공하면 1·3·6·12개월 이벤트 성과와 성숙 표본 수를 표시합니다.
- Carson 인쇄 사건은 독립 계산을 마친 뒤 관측 가능 범위에서 대조합니다. `SAFE_TO_ACT=False`와 `OBSERVE_ONLY`를 유지합니다. 원본 XLS·HTML은 로컬 연구 디렉터리에서 관리합니다. 공급원 간 비교는 이용 조건이 확인된 별도 자료가 필요합니다.
