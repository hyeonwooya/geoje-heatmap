#!/usr/bin/env python3
"""미국 히트맵 시세 (Yahoo Finance) → data_us.json
시가총액 = 발행주식수 × 현재가 (10억 달러 단위)
"""
import json, sys, datetime as dt
from fetch import returns, download

ET = dt.timezone(dt.timedelta(hours=-5))
KST = dt.timezone(dt.timedelta(hours=9))


def main():
    uni = json.load(open("us_universe.json", encoding="utf-8"))["items"]
    syms = [u["t"].replace(".", "-") for u in uni]
    series = download(syms)
    miss = [s for s in syms if s not in series]
    for m in miss[:60]:
        series.update(download([m]))
    rows, dates = [], []
    for u in uni:
        s = u["t"].replace(".", "-")
        res = returns(*series[s]) if s in series else None
        if not res:
            continue
        price, d, one_d, r = res
        if abs(one_d) > 40:
            continue
        cap = (u["shares"] or 0) * price / 1e9
        if cap <= 0:
            continue
        rows.append({"n": u["t"], "code": u["name"], "sec": u["sector"], "ind": u.get("ind", ""), "cap": round(cap, 2),
                     "p": round(price, 2), "c": one_d, "d": d.isoformat(), "r": r, "sp": u["sp500"], "nq": u["ndx"]})
        dates.append(d.isoformat())
    date = max(set(dates), key=dates.count) if dates else None
    now_et = dt.datetime.now(ET)
    live = now_et.weekday() < 5 and dt.time(9, 30) <= now_et.time() <= dt.time(16, 0) and date == now_et.date().isoformat()
    data = {"date": date, "updatedAt": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"), "live": live,
            "source": "Yahoo Finance (yfinance, 지연 시세)",
            "markets": {"sp500": [x for x in rows if x["sp"]], "ndx": [x for x in rows if x["nq"]]}}
    n = {k: len(v) for k, v in data["markets"].items()}
    print("date", date, "counts", n, "missing", len(uni) - len(rows), flush=True)
    if not date or n["sp500"] < 400:  # 나스닥100이 비어도 S&P 500은 저장
        print("검사 실패: data_us.json 을 바꾸지 않습니다", flush=True)
        sys.exit(1)
    json.dump(data, open("data_us.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print("data_us.json 저장", flush=True)


if __name__ == "__main__":
    main()
