# 프로젝트 안내 (Claude Code용)

한국회계학회 제6회 대학생 회계경진대회(세션 2: AI 활용 회계분석) 출품 연구의 분석 코드 레포다.
팀 트리플 시그널(숭실대). 주제: 숫자·텍스트·감사 신호를 융합한 상장폐지 회피 위험 조기경보 모형.
대회 종료 후 팀원 동의를 받아 공개 레포로 전환했고(2026-11-10), 포트폴리오로 계속 개발한다.
이 파일은 AI 코딩 도구(Claude Code)가 작업할 때 읽는 안내서다.

## 가장 중요한 규칙

1. **`docs/research_design.md`가 기준 문서다.** 표본, 기간, 시장, 지표, 임계값 등은 이 문서를 그대로 따른다.
2. **연구 설계 결정만 먼저 묻는다.** 표본·라벨·변수 추가·모형 선택·결론에 영향을 주는 기준값은 정하기 전에 묻는다.
   파싱 규칙, 자료 정리, 저장 방식, 오류 처리 같은 구현 세부는 직접 정하고 `[구현]`으로 기록한 뒤 사후 보고한다.
   연구 설계 값을 진행 편의상 임시로 정해야 하면 답변에 **[가정]**이라고 표시하고 이유를 적는다. (2026-11-10 변경)
3. `[미정]` 항목은 팀 결정 전까지 사용하지 않는다. 결정되면 research_design.md를 먼저 고치고 코드에 반영한다.
4. 코드를 짜면서 새로 정한 내용은 research_design.md에 `[구현]`(팀 확인 필요)으로 기록한다.

## 작업 안내 방식

- 연구 설계와 회계·감사 판단은 팀(공인회계사 시험 합격자 포함)이 하고, AI는 구현과 자료 점검을 맡는다.
- 답변은 한국어로, 단계를 번호로 나눠 하나씩 안내한다. 명령어는 어디(터미널/편집창/노트북)에서 실행하는지 밝힌다.
- 코드를 고칠 때는 일부 줄만 고치라고 하지 말고 **함수 단위로 통째로** 바꾼다 (들여쓰기 실수 방지).
- 회계 개념과 연결해서 설명하면 이해가 빠르다.

## 환경

- Windows, PowerShell, VS Code
- 경로: `C:\Users\tomvv\projects\delisting-risk-early-warning`
- Python 3.14 가상환경 `.venv` (`py -3.14 -m venv .venv` → `.venv\Scripts\activate`)
- 라이브러리: pandas, matplotlib, openpyxl, ipykernel, requests, python-dotenv, scikit-learn (`requirements.txt`)
- 노트북 커널은 `.venv` 선택. 노트북은 `notebooks/` 안에서 `sys.path.insert(0, "..")` 후 `from src... import`
- `src` 파일을 고치면 노트북 Restart 필요
- GitHub: Organization `triple-signal` / 레포 `delisting-risk-early-warning` (Public, 2026-11-10 전환)

## 절대 GitHub에 올리면 안 되는 것

- `.env` (DART_API_KEY). 인증키를 코드·노트북·답변에 직접 쓰지 않는다
- `data/` (원자료·수집 데이터), `.venv/`
- 커밋 전에 변경 목록에 `.env`, `data/`가 없는지 확인하도록 안내한다

## 레포 구조

```
docs/research_design.md   연구 설계 기준 문서
docs/HANDOFF.md           강태욱 인수인계 안내 (설치·자료 전달·담당 범위)
src/dart.py               [공동] OpenDART API: get_corp_codes(), get_financials()
src/mscore.py             [공동] Beneish M-Score 8변수: extract_items(), compute_mscore()
src/labels.py             [강태욱] KIND 상장폐지 사유 분류: load_delisted()
src/panel.py              [강태욱] 기업-연도 패널: build(), finalize(), report() → data/panel.csv (`python -m src.panel`)
src/pilot.py              [임근영] 파일럿 검증: pick_events(), run_pilot(), match_controls(), run_controls(), compare()
src/company.py            [임근영] 기업개황·다중회사 자산총계: get_company_info(), get_total_assets()
src/audit.py              [임근영] 감사 신호·강조사항: audit_vars()
src/disclosure.py         [임근영] 사업보고서 원문 텍스트: fetch_document(), mdna(), split_sentences(), ngram_vectors(), text_change(embed=...), sanction_litigation(), text_vars()
src/standardize.py        [임근영] 표준화: abnormal(), winsorize(), zscore(), fill_missing(), standardize()
src/fusion.py             [임근영] 융합·평가: time_split(), fit_logit(), risk_score(), contributions(), evaluate(), boosting_check()
notebooks/01_collect_test.ipynb   수집 테스트
notebooks/02_mscore_test.ipynb    M-Score 계산 테스트 (대형 상장사 1곳)
notebooks/03_pilot_mscore.ipynb   파일럿: 사건 8개 + 대조군 8개 M-Score 비교
data/corp_codes.csv       DART 전체 기업 목록 119,949개 (상장폐지 기업 포함)
data/company_info.csv     기업개황 4,013개 (시장구분·업종코드·결산월, 2026-11-09 수집)
data/dart_fs/             재무제표 캐시 ({corp_code}_{연도}.csv, 빈 파일 = 자료 없음)
data/dart_doc/            사업보고서 원문 XML ({접수번호}/{접수번호}.xml.gz, 예전 파일은 압축 없는 .xml)
data/filing_index.csv     수집 기준표: 기업-연도별 최초·최종 접수번호, 최초공시일, 정정횟수
data/collect_failed.csv   수집 실패 목록 (실패가 있을 때만 생성)
data/dart_audit/          감사의견·감사용역 API 원본
data/pilot_control_map.csv  대조군 ID ↔ 실명 대응표 (현재 상장 기업, 절대 공개 금지)
data/raw/kind_delisted_kospi.xls   KIND 상장폐지현황 유가증권 (2018-01-01~2026-11-06)
data/raw/kind_delisted_kosdaq.xls  KIND 상장폐지현황 코스닥 (같은 기간)
```

KIND 엑셀은 실제로는 EUC-KR 인코딩 HTML 표다 (`labels.py`의 `_read_kind` 참고).

## 진행 상황 (2026-12-02 기준)

완료
- 개발 환경, GitHub 팀 레포(2026-11-10 공개 전환), DART 인증키
- 재무 신호: 재무제표 수집, M-Score 계산 모듈 (감가상각비 미검출 시 DEPI 중립값 대체)
- 상장폐지 라벨: 431건 중 사건 156건 (유가증권 22, 코스닥 134), 보류 21건
- 파일럿 (research_design.md 8절): 사건 8개 + 대조군 8개. M-Score 경보 비율 사건군 75%, 대조군 12.5%
- 감사 신호 `src/audit.py`: 감사인 교체, 감사시간·보수 변화, 계약 대비 초과율, 계속기업 불확실성, 강조사항 유형
- 텍스트 신호 `src/disclosure.py`: MD&A 서술 변화(T3·T4), XI장 제재·소송·횡령배임·상폐 절차(T5). 파일럿에서 T5만 뚜렷한 차이
- 표준화 `src/standardize.py`, 융합 `src/fusion.py`: 가상 자료로 동작 검증 완료, 실제 자료 적용 전
- 전체 표본 수집 `src/collect.py` **완료 (2026-11-18)**. 예약 작업은 자동 삭제됨
  - 대상: 3,016개 기업, 19,901 기업-연도(2018~2025), 원문은 2017년 포함 21,975건
  - 재무제표·감사 19,901건 전부, 원문 21,969건. 원문 실패 3건(DART "파일이 존재하지 않습니다", `data/collect_failed.csv`)과 미수집 3건
  - 진행 확인: `.venv\Scripts\python -m src.collect --status`
  - 수집 자료(`data/`)는 GitHub에 없음. `data` 압축본을 강태욱에게 전달해 패널 구성에 사용
- 기업-연도 패널 `src/panel.py` (강태욱, 2026-11-26 커밋 `a50e224`) → `data/panel.csv` (강태욱 PC, Git 제외. 임근영 PC에는 아직 없음)
  - 19,901줄, 2,994개 기업, 65열: 재무(M-Score·발생액) + 감사(A1·A2·A4·A5, T1·T2) + 텍스트(T3~T5) + 라벨
  - 라벨: 최초공시일 다음 날부터 1년·2년 안 부실 폐지 (`사건_1년` 132줄/132개 기업, `사건_2년` 267줄/139개 기업), 보류는 별도 열
  - 표시 열: 사유 발생 후(+감사 근거만 쓴 열), 금융업, 폐지 후 공시(누출 방지), 텍스트 결측, 전기 자료 없음
  - A3(감사시간·보수 비정상값)는 패널이 아니라 표준화 단계에서 계산
  - `[가정 2026-11-26]` 팀 확인 필요: 라벨 기준 시점(최초공시일), 라벨 범위(상장폐지만, 비적정 의견은 `다음연도_비적정` 열로만)
  - 확인 필요: `사유 발생 후`가 비사건 기업-연도의 8.1%에서 1, 대부분 T5 상폐절차 규칙(비사건의 7.3%)에서 나옴 → T5가 일반 문구까지 잡는지 점검 (T5는 임근영 담당 `src/disclosure.py`)

팀 결정 대기 (`[미정]`)
- 시가총액 미달 4건(일정실업, 수성웹툰, 원풍물산, 코이즈)·"해산 사유 발생" 17건을 사건에 포함할지
- 보류 21건 포함 여부, 대조군 규모 차이 허용 한도, 금융업 처리 방법(패널에서는 표시만 하고 제외하지 않음)
- 학습·검증 연도 구체 범위, 예측 기간(1년/2년 — 패널에 둘 다 있음), 최초 상장폐지 사유 발생일 기준 분석 추가 여부
- 패널의 `[가정]` 2건(라벨 기준 시점, 라벨 범위) 확인
- 그 밖의 미정 항목은 research_design.md 하단 목록 참고

알려진 자료 문제
- DEPI 중립값 대체가 대부분 (감가상각비 계정 미검출)
- 재무제표 API 값은 정정 반영 최신값 (사후 수정 숫자 혼입 가능). 공시일·원문은 최초 공시 기준으로 해결
- DART 원자료 오류 사례 있음 ("전기 불일치" 열로 점검), 감사시간 입력 오류 사례 있음 (극단값 처리로 대응)
- 원문 파일 없음 6건 (수집 실패 3건 + 미수집 3건), 전기 금액 열이 없는 재무제표 143줄은 M-Score 결측

다음 단계 (임근영)
0. (강태욱 진행 중) 임베딩 파일럿: 모델 비교 결과 공유 대기
1. 강태욱에게서 `data/panel.csv` 받기 (12-02 요청함) (또는 같은 `data/`로 `python -m src.panel` 직접 실행)
2. T5 상폐절차 규칙이 일반 문구까지 잡는지 점검 (`사유 발생 후` 8.1% 문제)
3. 표준화(A3 포함) → 학습·검증 분할 → 융합 모형 → 단일 신호·동일가중과 비교 (H1). 기존 n-gram T3·T4 결과가 임베딩 비교의 기준선
4. 신호별 최초 발현 시점 비교 (H2), 개혁 전후 비교 (H3)

## 역할 분담과 코드 소유 (이후 모든 작업과 기록은 이 구분을 따른다)

- 팀 공동 작업 (실무 주도: 강태욱): 연구 설계 문서, OpenDART 재무데이터 수집, M-Score 산출 코드, 계정명 표준화·결측 대체 기록
  → `src/dart.py`, `src/mscore.py`
- 임근영 담당: M-Score 유효성 검증, 텍스트·감사 신호 추가와 표준화·융합 종합 위험점수 기준 개발, 기업별 신호 기여도 표시 방식, 시점 정렬 원칙, 세 신호 융합 방향 제안
  → `src/pilot.py`, `src/company.py`, `src/audit.py`, `src/disclosure.py`, `src/standardize.py`, `src/fusion.py`, 이후 새 모듈
- 강태욱 담당: KIND 상장폐지 자료 수집·분류(431건 → 사건 156건), 수집 완료 자료 정리, 기업-연도 패널 구성(재무·감사·텍스트 신호 + 라벨 결합)
  → `src/labels.py`, 새 모듈 `src/panel.py` (이후 강태욱이 만드는 모듈 포함). 융합 모형·가설 검증은 계속 임근영 담당
- 공시 텍스트 임베딩 (2026-12-02 강태욱에게 이관): 강태욱이 새 모듈을 만들고 `src/disclosure.py`는 import만 한다.
  임베딩은 `text_change(prev, cur, embed=함수, sim_deleted=기준값)`로 끼운다. `disclosure.py`·T5 규칙은 계속 임근영 담당
  - 모델 선택(BGE-M3 vs multilingual-E5)은 연구 설계 결정 → 강태욱이 파일럿 32개 보고서 비교 결과를 공유한 뒤 팀이 정함.
    선택 기준은 라벨을 쓰지 않는 것으로 합의 제안(상투 문구 구분, 사람이 판정한 문장 짝 일치도, 처리 속도). 전체 표본 실행 여부도 그 뒤 판단
- **작업자 확인**: 세션을 시작하면 `git config user.name`으로 작업자를 확인하고, 그 사람의 담당 모듈만 고친다.
  다른 사람 담당 모듈은 import해서 쓰기만 하고, 고쳐야 하면 먼저 묻는다
- 커밋 메시지 앞에 담당자를 표시한다: `[임근영]`, `[강태욱]`. 각자 본인 GitHub 계정으로 커밋한다
- **공동 작업 파일은 고치지 않는다.** 필요한 기능은 임근영 담당의 별도 모듈에 만들고 공동 모듈을 import해서 쓴다.
  공동 파일을 꼭 고쳐야 하면 먼저 묻는다
- 임근영 담당 작업은 별도 커밋으로 올리고, 커밋 메시지에 담당 영역이 드러나게 쓴다
- README의 "팀과 역할" 표가 공개용 기준이다. 팀원 기여도 평가는 공개 문서에 쓰지 않는다

## 작업 방식

- "올려"는 변경 파일만 골라 커밋 후 `main`에 바로 push하는 것을 뜻한다 (브랜치·PR 사용 안 함)
- 작업 단위가 끝나면 확인 질문 없이 커밋·push까지 진행해도 된다. 커밋 전 `.env`·`data/` 미포함 점검은 매번 한다
- `.vscode/`, `회계경진대회/` 폴더는 커밋하지 않는다

## 참고

- 유가증권 사건이 22건으로 적어 시장별 결과는 불안정할 수 있다. 코스피 결과의 제시 방식은 팀 판단 사항
- 기업 실명은 상장폐지·제재 확정 사례로 한정하고, 현재 상장 기업의 위험 점수는 익명·식별번호로 처리한다
