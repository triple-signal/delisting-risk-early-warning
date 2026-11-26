"""기업-연도 패널 구성 (research_design.md 2·3·7절). 강태욱 담당

한 줄 = 기업 1곳 × 사업연도 1년 (2018~2025, 기준표 data/filing_index.csv).
재무(M-Score·발생액) + 감사(A1·A2·A4·A5, T1·T2) + 텍스트(T3~T5) + 라벨 + 표시 열을 합친다.
다른 담당 모듈은 import만 하고 고치지 않는다.

실행 (터미널, 프로젝트 폴더에서):
    python -m src.panel                 # 전체. 연도별 중간 저장 → 끊겨도 다시 실행하면 이어서
    python -m src.panel --limit 30      # 연도별 30개 기업만 시험 (data/panel_test.csv)
    python -m src.panel --rebuild       # 연도별 중간 저장을 지우고 처음부터
결과: data/panel.csv (GitHub 미업로드)
"""
import argparse
import time
import warnings
from concurrent.futures import ProcessPoolExecutor, as_completed

import numpy as np
import pandas as pd

from src.audit import audit_vars
from src.collect import load_index
from src.dart import DATA_DIR
from src.disclosure import text_vars
from src.labels import load_delisted
from src.mscore import extract_items
from src.pilot import firm_year, load_financials, prior_mismatch

YEARS = range(2018, 2026)                 # 재무제표 기간 (research_design.md 2절)
HORIZONS = (1, 2)                         # 예측 기간 1년·2년 둘 다 생성 ([미정] 팀 결정 전)
FINANCE_INDUSTRY = ("64", "65", "66")     # 금융 및 보험업 (업종코드 앞 2자리). 제외하지 않고 표시만
MARKET = {"Y": "유가증권", "K": "코스닥"}
PARTS_DIR = DATA_DIR / "panel_parts"
OUT_PATH = DATA_DIR / "panel.csv"
TEST_PATH = DATA_DIR / "panel_test.csv"
ID_COLS = ["corp_code", "회사명", "종목코드", "연도", "시장", "업종코드", "결산월",
           "최초_rcept_no", "최초공시일", "정정횟수"]


# ---------------- 한 기업·한 연도 ----------------

def _fs_file(corp_code, year):
    """재무제표 캐시 파일. 패널은 전달받은 자료로만 만든다 (파일이 없으면 DART를 부르지 않음) [구현]"""
    return DATA_DIR / "dart_fs" / f"{corp_code}_{year}.csv"


def _doc_exists(rcept_no):
    """사업보고서 원문 파일이 data/dart_doc/에 있는지 (없으면 DART를 부르지 않기 위해 먼저 확인)"""
    d = DATA_DIR / "dart_doc" / str(rcept_no)
    return any((d / f"{rcept_no}{ext}").exists() for ext in (".xml", ".xml.gz"))


def _audit_exists(corp_code, year):
    return all((DATA_DIR / "dart_audit" / f"{k}_{corp_code}_{year}.json").exists()
               for k in ("opinion", "service"))


def _total_assets(fs):
    """당기 자산총계 (전기 열이 없는 재무제표에서도 읽히도록 직접 찾는다) [구현]"""
    bs = fs[fs["sj_div"] == "BS"]
    hit = bs[(bs["account_id"] == "ifrs-full_Assets")
             | (bs["account_nm"].str.replace(r"\s", "", regex=True) == "자산총계")]
    if hit.empty:
        return np.nan
    value = hit["thstrm_amount"].iloc[0]
    return pd.to_numeric(str(value).replace(",", ""), errors="coerce") if pd.notna(value) else np.nan


def _financial(corp_code, year):
    """재무 신호. 재무제표가 없으면 결측으로 둔다 (0으로 채우지 않음).
    전기 금액 열이 없는 재무제표(첫 사업보고서 등)는 M-Score를 계산할 수 없어 결측 + '전기 자료 없음' 표시 [구현]"""
    if not _fs_file(corp_code, year).exists():
        raise FileNotFoundError(f"재무제표 파일 없음 {corp_code}_{year}")
    fs = load_financials(corp_code, year)
    if fs.empty:
        return {"재무제표 있음": 0.0}
    out = {"재무제표 있음": 1.0, "자산총계": _total_assets(fs)}  # A3·A4 회귀용 규모 변수, 원값 유지
    if "frmtrm_amount" not in fs.columns:
        out["전기 자료 없음"] = 1.0
        out["연결/별도"] = "연결" if fs["fs_div"].iloc[0] == "CFS" else "별도"
        return out
    out["전기 자료 없음"] = 0.0
    res = firm_year(corp_code, year)
    out.update(res.to_dict())
    out["경보"] = float(out["경보"])
    # 전기 불일치: 전년 파일이 있을 때만 (2018년의 전년 2017년 재무제표는 수집 범위 밖 → 결측)
    mismatch = np.nan
    if _fs_file(corp_code, year - 1).exists():
        try:
            mismatch = prior_mismatch(corp_code, year)
        except KeyError:  # 전년 재무제표에 전기 열이 없는 경우
            pass
    out["전기 불일치"] = float(mismatch) if pd.notna(mismatch) else np.nan
    return out


def _audit(corp_code, year):
    if not _audit_exists(corp_code, year):
        raise FileNotFoundError(f"감사 파일 없음 {corp_code}_{year}")
    return audit_vars(corp_code, year).to_dict()


def _text(rcept_no, prev_rcept):
    """텍스트 신호. 당해 원문이 없으면 오류, 전년 원문만 없으면 T3·T4만 결측 (T5는 계산)"""
    if not _doc_exists(rcept_no):
        raise FileNotFoundError(f"원문 파일 없음 {rcept_no}")
    prev = prev_rcept if prev_rcept and _doc_exists(prev_rcept) else None
    return text_vars(rcept_no, prev).to_dict()


def firm_year_row(rec, prev_rcept):
    """기준표 한 줄(rec)로 패널 한 줄을 만든다. 단계별 오류는 멈추지 않고 '오류' 열에 남긴다"""
    row, errors = {}, []
    steps = [
        ("재무", lambda: _financial(rec["corp_code"], rec["사업연도"])),
        ("감사", lambda: _audit(rec["corp_code"], rec["사업연도"])),
        ("텍스트", lambda: _text(rec["최초_rcept_no"], prev_rcept)),
    ]
    for name, fn in steps:
        try:
            row.update(fn())
        except Exception as e:  # noqa: BLE001  자료 한 건의 문제로 전체가 멈추지 않게
            errors.append(f"{name}: {str(e)[:120]}")
    row["오류"] = " | ".join(errors) if errors else ""
    return row


def build_year(year, index, limit=None):
    """한 사업연도의 패널 부분. 전년 원문 접수번호는 같은 기업의 직전 사업연도 최초 공시본"""
    warnings.filterwarnings("ignore")
    cur = index[index["사업연도"] == year]
    if limit:
        cur = cur.head(limit)
    prev = (index[index["사업연도"] == year - 1]
            .set_index("corp_code")["최초_rcept_no"].to_dict())
    rows = []
    for rec in cur.to_dict("records"):
        row = {"corp_code": rec["corp_code"], "연도": year}
        row.update(firm_year_row(rec, prev.get(rec["corp_code"])))
        rows.append(row)
    return pd.DataFrame(rows)


# ---------------- 식별·라벨·표시 열 ----------------

def attach_ids(panel, index, company):
    """기준표·기업개황의 식별 열을 붙인다. 시장은 기업개황(현재 상장) → 없으면 KIND 폐지 목록의 시장"""
    idx = index.rename(columns={"사업연도": "연도", "corp_name": "회사명", "stock_code": "종목코드"})
    keep = ["corp_code", "연도", "회사명", "종목코드", "결산월", "최초_rcept_no", "최초공시일", "정정횟수"]
    out = panel.merge(idx[keep], on=["corp_code", "연도"], how="left")
    comp = company[["corp_code", "corp_cls", "induty_code"]].rename(columns={"induty_code": "업종코드"})
    out = out.merge(comp, on="corp_code", how="left")
    out["시장"] = out["corp_cls"].map(MARKET)
    out = out.drop(columns="corp_cls")
    out["정정횟수"] = pd.to_numeric(out["정정횟수"], errors="coerce")
    out["최초공시일"] = pd.to_datetime(out["최초공시일"], format="%Y%m%d")
    return out


def attach_labels(panel, delisted):
    """라벨 [가정 2026-11-26, 팀 확인 필요]
    - 기준 시점 = 그 사업연도 사업보고서의 최초공시일
    - 사건_{h}년 = 최초공시일 다음 날부터 h년 안에 부실 사유로 상장폐지 (공시일 < 폐지일 <= 공시일 + h년)
    - 보류_{h}년 = 같은 기간에 '보류'(시가총액 미달·해산) 사유로 폐지. [미정]이라 사건과 따로 둔다
    - 폐지 후 공시 = 부실·보류 사유로 폐지된 기업의 폐지일 이후 공시 보고서 (미래 정보 누출 → 입력으로 쓰지 않음).
      '제외' 사유(이전상장 등)는 종목코드가 그대로 상장 유지되는 경우가 있어 표시하지 않는다 [구현]
    상장폐지 기록은 종목코드로 연결한다 (KIND 목록에 종목코드 중복 없음)."""
    d = delisted[["종목코드", "폐지일자", "분류", "시장"]].rename(columns={"시장": "폐지시장"})
    out = panel.merge(d, on="종목코드", how="left")
    out["시장"] = out["시장"].fillna(out["폐지시장"])
    out = out.drop(columns="폐지시장").rename(columns={"분류": "폐지분류"})
    filed, gone = out["최초공시일"], out["폐지일자"]
    is_event = out["폐지분류"].str.startswith("부실", na=False)
    is_hold = out["폐지분류"].str.startswith("보류", na=False)
    for h in HORIZONS:
        within = (gone > filed) & (gone <= filed + pd.DateOffset(years=h))
        out[f"사건_{h}년"] = (within & is_event).astype(int)
        out[f"보류_{h}년"] = (within & is_hold).astype(int)
    out["폐지 후 공시"] = ((is_event | is_hold) & (filed >= gone)).astype(int)
    return out


def attach_flags(panel):
    """표시 열
    - 사유 발생 후: 비적정 의견·강조사항 상폐절차(audit_vars) 또는 XI장 상폐절차 기재(T5) (research_design 3절)
    - 사유 발생 후_감사: 위 중 감사보고서 근거만
    - 다음연도_비적정: 다음 사업연도 감사의견 비적정. 라벨 후보로만 두는 열 (라벨 포함 여부는 팀 결정)
    - 금융업: 업종코드 앞 2자리 64~66
    - 텍스트 결측: MD&A도 XI장도 못 찾은 보고서 (원문 형식 문제 점검용)"""
    out = panel.sort_values(["corp_code", "연도"]).reset_index(drop=True)
    out["사유 발생 후_감사"] = out["사유 발생 후"]  # 감사보고서 근거만 (XI장 규칙과 비교용) [구현]
    audit_flag = out["사유 발생 후"] == 1
    text_flag = out.get("T5_상폐절차기재", pd.Series(np.nan, index=out.index)) == 1
    known = out["사유 발생 후"].notna() | out.get("T5_상폐절차기재", pd.Series(np.nan, index=out.index)).notna()
    out["사유 발생 후"] = np.where(audit_flag | text_flag, 1.0, np.where(known, 0.0, np.nan))
    nxt = out[["corp_code", "연도", "비적정"]].copy()
    nxt["연도"] -= 1
    out = out.merge(nxt.rename(columns={"비적정": "다음연도_비적정"}), on=["corp_code", "연도"], how="left")
    out["금융업"] = out["업종코드"].astype(str).str[:2].isin(FINANCE_INDUSTRY).astype(int)
    out["텍스트 결측"] = (out["MD&A 분량"].isna() & (out["MD&A 생략"] != 1)
                       & (out["T5_XI장있음"] != 1)).astype(int)
    return out


def finalize(raw, index, company, delisted):
    """연도별 부분을 합친 원표에 식별·라벨·표시 열을 붙이고 열 순서를 정리"""
    out = attach_ids(raw, index, company)
    out = attach_labels(out, delisted)
    out = attach_flags(out)
    first = ID_COLS + [c for c in out.columns if c.startswith(("사건_", "보류_"))] + [
        "폐지일자", "폐지분류", "폐지 후 공시", "사유 발생 후", "사유 발생 후_감사", "다음연도_비적정", "금융업"]
    rest = [c for c in out.columns if c not in first]
    return out[first + rest].sort_values(["연도", "corp_code"]).reset_index(drop=True)


# ---------------- 실행 ----------------

def build(limit=None, workers=3, rebuild=False):
    index = load_index()
    company = pd.read_csv(DATA_DIR / "company_info.csv", dtype=str)
    delisted = load_delisted()
    PARTS_DIR.mkdir(parents=True, exist_ok=True)
    tag = f"_test{limit}" if limit else ""

    def part_path(y):
        return PARTS_DIR / f"{y}{tag}.csv"

    if rebuild:
        for y in YEARS:
            part_path(y).unlink(missing_ok=True)
    todo = [y for y in YEARS if not part_path(y).exists()]
    print(f"연도별 저장 있음: {len(YEARS) - len(todo)}개 / 이번에 만들 연도: {todo}", flush=True)

    t0 = time.time()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs = {pool.submit(build_year, y, index, limit): y for y in todo}
        for job in as_completed(jobs):
            y = jobs[job]
            part = job.result()
            tmp = part_path(y).with_suffix(".tmp")  # 다 쓴 뒤 이름 변경 → 저장 중 끊겨도 반쪽 파일이 남지 않음
            part.to_csv(tmp, index=False, encoding="utf-8-sig")
            tmp.replace(part_path(y))               # 연도 단위로 저장 → 끊겨도 이어서
            print(f"  {y}년 완료: {len(part)}줄 ({(time.time() - t0) / 60:.1f}분)", flush=True)

    raw = pd.concat([pd.read_csv(part_path(y), dtype={"corp_code": str}, encoding="utf-8-sig")
                     for y in YEARS], ignore_index=True)
    panel = finalize(raw, index, company, delisted)
    path = TEST_PATH if limit else OUT_PATH
    tmp = path.with_suffix(".tmp")
    panel.to_csv(tmp, index=False, encoding="utf-8-sig")
    tmp.replace(path)
    print(f"저장: {path} ({len(panel)}줄, {panel.shape[1]}열)", flush=True)
    return panel


def report(panel):
    """패널 점검 요약: 규모, 라벨 수, 결측 비율, 오류"""
    lines = [f"기업-연도 {len(panel):,}줄 · 기업 {panel['corp_code'].nunique():,}개 · 열 {panel.shape[1]}개"]
    for h in HORIZONS:
        lines.append(f"사건_{h}년 = 1: {int(panel[f'사건_{h}년'].sum())}줄 "
                     f"(기업 {panel.loc[panel[f'사건_{h}년'] == 1, 'corp_code'].nunique()}개), "
                     f"보류_{h}년 = 1: {int(panel[f'보류_{h}년'].sum())}줄")
    for c in ["폐지 후 공시", "사유 발생 후", "사유 발생 후_감사", "다음연도_비적정", "금융업", "텍스트 결측"]:
        lines.append(f"{c} = 1: {int((panel[c] == 1).sum())}줄")
    lines.append(f"재무제표 없음: {int((panel['재무제표 있음'] != 1).sum())}줄 · "
                 f"전기 자료 없음(M-Score 계산 불가): {int((panel['전기 자료 없음'] == 1).sum())}줄")
    errors = panel["오류"].dropna().astype(str).str.strip()  # CSV에서 빈 칸은 결측으로 읽힘
    lines.append(f"오류 있는 줄: {int((errors != '').sum())}줄")
    miss = panel[["M-Score", "발생액", "A1_감사인교체", "A2_감사시간변화", "A4_감사보수변화",
                  "A5_시간초과율", "T3_서술변화", "T4_삭제비율", "T5_XI장있음"]].isna().mean()
    lines.append("결측 비율: " + ", ".join(f"{k} {v:.1%}" for k, v in miss.items()))
    return "\n".join(lines)


def main():
    p = argparse.ArgumentParser(description="기업-연도 패널 구성")
    p.add_argument("--limit", type=int, help="연도별 앞 N개 기업만 (시험용)")
    p.add_argument("--workers", type=int, default=3, help="동시에 처리할 연도 수 (M1 발열 때문에 기본 3; 급하면 6)")
    p.add_argument("--rebuild", action="store_true", help="연도별 중간 저장을 지우고 처음부터")
    a = p.parse_args()
    panel = build(limit=a.limit, workers=a.workers, rebuild=a.rebuild)
    print(report(panel), flush=True)


if __name__ == "__main__":
    main()
