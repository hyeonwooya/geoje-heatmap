#!/usr/bin/env python3
"""히트맵에 없는 개인 관심 종목 시세 수집 -> data_extra.json
야후가 가끔 이전 날짜 가격을 내려주므로, 기존 값보다 날짜가 오래되면 덮어쓰지 않는다."""
import json, datetime as dt
import yfinance as yf

KST = dt.timezone(dt.timedelta(hours=9))
symbols = json.load(open("extra.json"))
try:
    old = json.load(open("data_extra.json")).get("prices", {})
except Exception:
    old = {}

out = {}
for sym in symbols:
    try:
        h = yf.Ticker(sym).history(period="5d", interval="1d", auto_adjust=False).dropna(subset=["Close"])
        if h.empty:
            print(sym, "빈 응답")
        else:
            new = {"p": round(float(h["Close"].iloc[-1]), 4), "d": h.index[-1].strftime("%Y-%m-%d")}
            if len(h) >= 2:
                new["pc"] = round(float(h["Close"].iloc[-2]), 4)   # 직전 거래일 종가 (등락률 계산용)
            prev = old.get(sym)
            if prev and prev.get("d", "") > new["d"]:
                print(sym, "더 오래된 날짜", new["d"], "-> 기존", prev["d"], "유지")
                new = prev
            out[sym] = new
    except Exception as e:
        print(sym, type(e).__name__, e)
    if sym not in out and sym in old:
        out[sym] = old[sym]

if out:
    data = {"updatedAt": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"),
            "source": "Yahoo Finance (yfinance, 지연 시세)", "prices": out}
    json.dump(data, open("data_extra.json", "w"), ensure_ascii=False, indent=1)
print(len(out), "/", len(symbols), "종목")
