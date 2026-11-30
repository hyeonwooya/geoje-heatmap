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

NDX_FALLBACK = """AAPL MSFT NVDA AMZN META AVGO GOOGL GOOG TSLA COST NFLX TMUS ASML CSCO AMD PEP LIN INTU ADBE PLTR TXN QCOM ISRG AMGN
BKNG HON AMAT CMCSA ARM GILD PANW ADP MU LRCX VRTX ADI KLAC SBUX MELI INTC CRWD APP MSTR CEG MDLZ CTAS DASH ORLY
FTNT SNPS CDNS PDD ABNB MAR REGN PYPL MRVL ROP WDAY ADSK AXON CSX CHTR NXPI PAYX AEP MNST FAST PCAR ROST KDP CPRT
DDOG TTWO EA EXC ZS BKR VRSK XEL FANG CCEP IDXX CTSH ODFL KHC LULU GEHC TEAM CSGP DXCM ANSS ON TTD CDW BIIB WBD GFS MDB""".split()


def tables(url):
    html = requests.get(url, headers=UA, timeout=60).text
    return pd.read_html(io.StringIO(html))


def main():
    sp = tables("https://en.wikipedia.org/wiki/List_of_S%26P_500_companies")[0]
    sp = sp.rename(columns={"Symbol": "t", "Security": "name", "GICS Sector": "sector", "GICS Sub-Industry": "ind"})
    rows = {r.t: {"t": r.t, "name": r.name, "sector": SECTOR_KO.get(r.sector, r.sector), "ind": r.ind, "sp500": True, "ndx": False}
            for r in sp.itertuples()}
    # 나스닥 100: 위키백과 표(열 이름이 바뀌어도 찾도록) → 실패하면 아래 기본 목록
    ndx_t = {}
    try:
        for tb in tables("https://en.wikipedia.org/wiki/Nasdaq-100"):
            if isinstance(tb.columns, pd.MultiIndex):
                tb.columns = [" ".join(map(str, c)) for c in tb.columns]
            tcol = next((c for c in tb.columns if "ticker" in str(c).lower() or "symbol" in str(c).lower()), None)
            if tcol is None or not (90 <= len(tb) <= 110):
                continue
            ncol = next((c for c in tb.columns if "company" in str(c).lower() or "security" in str(c).lower()), tb.columns[0])
            scol = next((c for c in tb.columns if "sector" in str(c).lower()), None)
            for r in tb.to_dict("records"):
                t = str(r[tcol]).strip().upper()
                if t and t != "NAN":
                    ndx_t[t] = (str(r[ncol]), str(r.get(scol, "")) if scol else "")
            break
    except Exception as e:
        print("나스닥100 위키 표 실패", e, flush=True)
    if len(ndx_t) < 90:
        print("나스닥100 기본 목록 사용", len(ndx_t), flush=True)
        ndx_t = {t: (t, "") for t in NDX_FALLBACK}
    for t, (nm, sec) in ndx_t.items():
        if t in rows:
            rows[t]["ndx"] = True
        else:
            rows[t] = {"t": t, "name": nm, "sector": SECTOR_KO.get(sec, sec or "기타"), "ind": "", "sp500": False, "ndx": True}
    print("S&P", sum(r["sp500"] for r in rows.values()), "NDX", sum(r["ndx"] for r in rows.values()), flush=True)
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
