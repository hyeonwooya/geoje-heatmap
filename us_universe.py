#!/usr/bin/env python3
"""미국 히트맵 종목 목록 만들기 (주 1회).
위키백과 S&P 500·나스닥 100 구성 종목 표 + 야후 발행주식수 → us_universe.json
"""
import io, json, time, datetime as dt
import pandas as pd, requests, yfinance as yf

UA = {"User-Agent": "Mozilla/5.0 (geoje-heatmap; +https://github.com/hyeonwooya/geoje-heatmap)"}
SECTOR_KO = {"Information Technology": "정보기술", "Health Care": "헬스케어", "Financials": "금융",
             "Consumer Discretionary": "경기소비재", "Communication Services": "커뮤니케이션",
             "Industrials": "산업재", "Consumer Staples": "필수소비재", "Energy": "에너지",
             "Utilities": "유틸리티", "Real Estate": "부동산", "Materials": "소재"}


def tables(url):
    html = requests.get(url, headers=UA, timeout=60).text
    return pd.read_html(io.StringIO(html))


def main():
    sp = tables("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies")[0]
    sp = sp.rename(columns={"Symbol": "t", "Security": "name", "GICS Sector": "sector", "GICS Sub-Industry": "ind"})
    rows = {r.t: {"t": r.t, "name": r.name, "sector": SECTOR_KO.get(r.sector, r.sector), "ind": r.ind, "sp500": True, "ndx": False}
            for r in sp.itertuples()}
    ndx = None
    for tb in tables("https://en.wikipedia.org/wiki/Nasdaq-100"):
        cols = [str(c) for c in tb.columns]
        if any(c in ("Ticker", "Symbol") for c in cols) and len(tb) >= 90:
            ndx = tb; break
    if ndx is not None:
        tcol = "Ticker" if "Ticker" in ndx.columns else "Symbol"
        ncol = "Company" if "Company" in ndx.columns else ndx.columns[0]
        scol = next((c for c in ndx.columns if "Sector" in str(c)), None)
        for r in ndx.to_dict("records"):
            t = str(r[tcol]).strip()
            if t in rows:
                rows[t]["ndx"] = True
            else:
                sec = str(r.get(scol, "")) if scol else ""
                rows[t] = {"t": t, "name": str(r[ncol]), "sector": SECTOR_KO.get(sec, sec or "기타"), "ind": "", "sp500": False, "ndx": True}
    out = []
    for i, (t, r) in enumerate(rows.items()):
        sym = t.replace(".", "-")
        sh = None
        for _ in range(2):
            try:
                sh = yf.Ticker(sym).fast_info.get("shares")
                break
            except Exception:
                time.sleep(1)
        r["shares"] = float(sh) if sh else None
        out.append(r)
        if i % 50 == 0:
            print("주식수", i, len(rows), flush=True)
    json.dump({"built": dt.date.today().isoformat(), "items": out}, open("us_universe.json", "w", encoding="utf-8"), ensure_ascii=False)
    print("us_universe.json", len(out), "S&P", sum(r["sp500"] for r in out), "NDX", sum(r["ndx"] for r in out), flush=True)


if __name__ == "__main__":
    main()
