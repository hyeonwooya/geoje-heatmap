#!/usr/bin/env python3
"""히트맵에 없는 개인 관심 종목 시세 수집 -> data_extra.json"""
import json, datetime as dt
import yfinance as yf

KST = dt.timezone(dt.timedelta(hours=9))
symbols = json.load(open("extra.json"))
out = {}
for sym in symbols:
    try:
        h = yf.Ticker(sym).history(period="5d", interval="1d", auto_adjust=False).dropna(subset=["Close"])
        if h.empty:
            print(sym, "빈 응답")
            continue
        out[sym] = {"p": round(float(h["Close"].iloc[-1]), 4), "d": h.index[-1].strftime("%Y-%m-%d")}
    except Exception as e:
        print(sym, type(e).__name__, e)

if out:
    data = {"updatedAt": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"),
            "source": "Yahoo Finance (yfinance, 지연 시세)", "prices": out}
    json.dump(data, open("data_extra.json", "w"), ensure_ascii=False, indent=1)
print(len(out), "/", len(symbols), "종목 수집")
