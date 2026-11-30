#!/usr/bin/env python3
"""거제WM 한국 히트맵 데이터 수집 (Yahoo Finance, yfinance).

universe.json 의 종목을 야후에서 일봉으로 받아 data.json 을 만든다.
- 1D: 직전 거래일 종가 대비
- 1W~10Y: 기준일에서 달력 기준 N기간 전(그날 또는 그 이전 마지막 거래일) 종가 대비
- 시가총액: universe 의 기준 시총 × (현재가 / 기준 가격)
사용: python fetch.py            (data.json 갱신)
      python fetch.py --self-test (네트워크 없이 계산 검사)
"""
import json, sys, datetime as dt

KST = dt.timezone(dt.timedelta(hours=9))
PERIODS = {"1W": 7, "1M": 30, "3M": 91, "6M": 182, "1Y": 365, "3Y": 1095, "5Y": 1825, "10Y": 3650}
SUFFIX = {"kospi": ".KS", "kosdaq": ".KQ", "etf": ".KS"}


def returns(dates, closes):
    """dates 오름차순 date 목록, closes 같은 길이. (가격, 날짜, 1D, {기간:수익률})"""
    pts = [(d, float(c)) for d, c in zip(dates, closes) if c == c and c and float(c) > 0]
    if len(pts) < 2:
        return None
    last_d, last = pts[-1]
    one_d = round((last / pts[-2][1] - 1) * 100, 2)
    r = {}
    for k, days in PERIODS.items():
        tgt = last_d - dt.timedelta(days=days)
        base = None
        for d, c in reversed(pts):
            if d <= tgt:
                base = c
                break
        if base is None:          # 상장 기간이 짧으면 그 기간 수익률은 비움
            continue
        r[k] = round((last / base - 1) * 100, 2)
    return last, last_d, one_d, r


def download(symbols):
    import time
    import pandas as pd
    import yfinance as yf
    out = {}
    for i in range(0, len(symbols), 40):
        batch = symbols[i:i + 40]
        df = None
        for attempt in range(1, 4):
            try:
                df = yf.download(batch, period="11y", interval="1d", auto_adjust=False,
                                 group_by="ticker", progress=False, threads=False, timeout=60)
                if df is not None and not df.empty:
                    break
                print(f"batch {i//40+1}: 빈 응답 (시도 {attempt})", flush=True)
            except Exception as e:  # 일시 오류 재시도
                print(f"batch {i//40+1}: {type(e).__name__} {e} (시도 {attempt})", flush=True)
            time.sleep(3 * attempt)
        if df is None or df.empty:
            continue
        for s in batch:
            ser = None
            try:
                if isinstance(df.columns, pd.MultiIndex):
                    if (s, "Close") in df.columns:
                        ser = df[(s, "Close")]
                    elif ("Close", s) in df.columns:
                        ser = df[("Close", s)]
                elif "Close" in df.columns and len(batch) == 1:
                    ser = df["Close"]
            except Exception:
                ser = None
            if ser is None:
                continue
            ser = ser.dropna()
            if ser.empty:
                continue
            out[s] = ([d.date() if hasattr(d, "date") else d for d in ser.index], [float(v) for v in ser.values])
        print(f"받은 종목 {len(out)}/{len(symbols)}", flush=True)
    return out


def build(series, uni, now):
    markets, ref_date = {}, None
    for mk, items in uni["markets"].items():
        rows = []
        for it in items:
            sym = it["code"] + SUFFIX[mk]
            res = returns(*series[sym]) if sym in series else None
            if not res:
                rows.append({"n": it["name"], "code": it["code"], "sec": it["sector"], "cap": it["cap"],
                             "p": it["price"], "c": None, "d": None, "r": {}})
                continue
            price, d, one_d, r = res
            ratio = price / it["price"] if it.get("price") else 1
            cap = it["cap"] * ratio if 0.25 <= ratio <= 4 else it["cap"]
            rows.append({"n": it["name"], "code": it["code"], "sec": it["sector"], "cap": round(cap, 2),
                         "p": round(price, 2), "c": one_d, "d": d.isoformat(), "r": r})
            if it["code"] == "005930":
                ref_date = d.isoformat()
        markets[mk] = rows
    if not ref_date:  # 삼성전자가 없으면 가장 많이 나온 날짜
        ds = [x["d"] for v in markets.values() for x in v if x["d"]]
        ref_date = max(set(ds), key=ds.count) if ds else None
    open_now = now.weekday() < 5 and dt.time(9, 0) <= now.time() <= dt.time(15, 30) and ref_date == now.date().isoformat()
    return {"date": ref_date, "updatedAt": now.strftime("%Y-%m-%d %H:%M KST"), "live": open_now,
            "source": "Yahoo Finance (yfinance, 지연 시세)", "markets": markets}


def check(data):
    # 하루 ±30% 넘는 값은 야후 데이터 오류로 보고 그 종목만 회색(지연) 처리 — 전체 저장은 막지 않음
    bad = []
    for v in data["markets"].values():
        for x in v:
            if x["c"] is not None and abs(x["c"]) > 30:
                bad.append(f'{x["n"]} {x["c"]}%')
                x["c"], x["d"], x["r"] = None, None, {}
    n = {k: sum(1 for x in v if x["c"] is not None) for k, v in data["markets"].items()}
    same = {k: sum(1 for x in v if x["d"] == data["date"]) for k, v in data["markets"].items()}
    ok = bool(data["date"]) and n["kospi"] >= 120 and n["kosdaq"] >= 90 and n["etf"] >= 25
    print("시세 있는 종목", n, "기준일과 같은 날짜", same, "이상치 제외", bad, flush=True)
    return ok, n, bad


def self_test():
    days = [dt.date(2016, 1, 4) + dt.timedelta(days=i) for i in range(0, 3700)]
    closes = [100 + i * 0.1 for i in range(len(days))]
    p, d, one, r = returns(days, closes)
    assert abs(one - round((closes[-1] / closes[-2] - 1) * 100, 2)) < 1e-9
    assert "10Y" in r and "1W" in r and r["1W"] > 0
    print("self-test ok", p, d, one, r)


if __name__ == "__main__":
    if "--self-test" in sys.argv:
        self_test(); sys.exit(0)
    uni = json.load(open("universe.json", encoding="utf-8"))
    syms = [it["code"] + SUFFIX[mk] for mk, v in uni["markets"].items() for it in v]
    series = download(syms)
    miss = [x for x in syms if x not in series]
    if miss:
        print("다시 받기", miss, flush=True)
        for m in miss:
            series.update(download([m]))
    data = build(series, uni, dt.datetime.now(KST))
    ok, n, bad = check(data)
    print("date", data["date"], "counts", n, "bad", bad, flush=True)
    if not ok:
        print("검사 실패(받은 종목이 너무 적음): data.json 을 바꾸지 않습니다", flush=True)
        sys.exit(1)
    json.dump(data, open("data.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("data.json 저장", flush=True)
