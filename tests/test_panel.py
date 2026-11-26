"""기업-연도 패널: 라벨·표시 열 규칙 (src/panel.py, research_design.md 3절). 자료·API 키 없이 실행"""
import numpy as np
import pandas as pd

from src.panel import attach_flags, attach_labels


def _panel(rows):
    df = pd.DataFrame(rows, columns=["종목코드", "연도", "최초공시일"])
    df["최초공시일"] = pd.to_datetime(df["최초공시일"])
    df["시장"] = np.nan
    return df


def _delisted(rows):
    return pd.DataFrame(rows, columns=["종목코드", "폐지일자", "분류", "시장"]).assign(
        폐지일자=lambda d: pd.to_datetime(d["폐지일자"]))


def test_label_window_starts_after_filing_date():
    p = _panel([("000001", 2021, "2022-03-31"), ("000001", 2022, "2023-03-31"),
                ("000001", 2023, "2024-03-29")])
    d = _delisted([("000001", "2024-01-15", "부실:감사의견", "코스닥")])
    out = attach_labels(p, d).set_index("연도")
    assert out.loc[2022, "사건_1년"] == 1          # 2023-03-31 다음 날 ~ 1년 안
    assert out.loc[2021, "사건_1년"] == 0 and out.loc[2021, "사건_2년"] == 1
    assert out.loc[2023, "사건_1년"] == 0          # 폐지일 이후 공시
    assert out.loc[2023, "폐지 후 공시"] == 1
    assert out.loc[2022, "시장"] == "코스닥"        # 기업개황에 없으면 KIND 시장


def test_hold_and_excluded_are_not_events():
    p = _panel([("000002", 2022, "2023-03-31"), ("000003", 2022, "2023-03-31")])
    d = _delisted([("000002", "2023-10-01", "보류:해산", "유가증권"),
                   ("000003", "2023-01-01", "제외:비부실", "코스닥")])   # 이전상장 등
    out = attach_labels(p, d).set_index("종목코드")
    assert out.loc["000002", "사건_1년"] == 0 and out.loc["000002", "보류_1년"] == 1
    assert out.loc["000003", "폐지 후 공시"] == 0   # 제외 사유는 상장 유지 가능 → 표시 안 함


def test_flags_next_year_opinion_and_reason_known():
    p = pd.DataFrame({
        "corp_code": ["A", "A", "B"], "연도": [2021, 2022, 2021], "업종코드": ["649", "264", "C26"],
        "비적정": [0.0, 1.0, np.nan], "사유 발생 후": [0.0, 1.0, np.nan],
        "T5_상폐절차기재": [1.0, 0.0, np.nan], "MD&A 분량": [100, np.nan, np.nan],
        "MD&A 생략": [0.0, 1.0, 0.0], "T5_XI장있음": [1.0, 1.0, 0.0]})
    out = attach_flags(p).set_index(["corp_code", "연도"])
    assert out.loc[("A", 2021), "다음연도_비적정"] == 1
    assert np.isnan(out.loc[("A", 2022), "다음연도_비적정"])
    assert out.loc[("A", 2021), "사유 발생 후"] == 1 and out.loc[("A", 2021), "사유 발생 후_감사"] == 0
    assert np.isnan(out.loc[("B", 2021), "사유 발생 후"])
    assert out.loc[("A", 2021), "금융업"] == 1 and out.loc[("A", 2022), "금융업"] == 0
    assert out.loc[("B", 2021), "텍스트 결측"] == 1 and out.loc[("A", 2022), "텍스트 결측"] == 0
