#!/usr/bin/env python3
"""직전 거래일 하루 동안의 장중 흐름(5분봉) 수집 -> data_intra.json
국내: 코스피·코스닥·원/달러 (09:00~15:30 KST)
미국: 다우·S&P 500·나스닥·필라델피아 반도체 (정규장 09:30~16:00 ET)
장 마감 후 한 번 실행하면 그날 하루 흐름이 저장된다. 받기에 실패한 종목은 이전 값을 그대로 둔다."""
import json, datetime as dt
import yfinance as yf

KST = dt.timezone(dt.timedelta(hours=9))
GROUPS = {
    "kr": {"tz": "Asia/Seoul", "open": "09:00", "close": "15:30",
           "items": [("^KS11", "코스피"), ("^KQ11", "코스닥"), ("KRW=X", "원/달러")]},
    "us": {"tz": "America/New_York", "open": "09:30", "close": "16:00",
           "items": [("^DJI", "다우"), ("^GSPC", "S&P 500"), ("^IXIC", "나스닥"), ("^SOX", "필라델피아 반도체")]},
}

try:
    old = json.load(open("data_intra.json"))
except Exception:
    old = {}


def session(sym, g, day=None):
    """sym의 5분봉에서 정규장 구간만 날짜별로 나눈다. day를 주면 그 날짜, 아니면 마지막 날짜."""
    h = yf.Ticker(sym).history(period="5d", interval="5m", auto_adjust=False, prepost=False).dropna(subset=["Close"])
    if h.empty:
        return None, None, None
    h = h.tz_convert(g["tz"])
    hm = h.index.strftime("%H:%M")
    h = h[(hm >= g["open"]) & (hm <= g["close"])]
    if h.empty:
        return None, None, None
    days = sorted(set(h.index.strftime("%Y-%m-%d")))
    d = day if day in days else days[-1]
    cur = h[h.index.strftime("%Y-%m-%d") == d]
    before = [x for x in days if x < d]
    prev_last = None
    if before:
        p = h[h.index.strftime("%Y-%m-%d") == before[-1]]
        if not p.empty:
            prev_last = float(p["Close"].iloc[-1])
    return d, cur, prev_last


def prev_daily_close(sym, d):
    """일봉 기준 d 직전 거래일 종가 (지수 등락률 계산용)."""
    h = yf.Ticker(sym).history(period="15d", interval="1d", auto_adjust=False).dropna(subset=["Close"])
    rows = [(i.strftime("%Y-%m-%d"), float(c)) for i, c in zip(h.index, h["Close"])]
    rows = [r for r in rows if r[0] < d]
    return rows[-1][1] if rows else None


out = {"updatedAt": dt.datetime.now(KST).strftime("%Y-%m-%d %H:%M KST"), "source": "Yahoo Finance 5분봉 (지연 시세)"}
for gk, g in GROUPS.items():
    olditems = {it["sym"]: it for it in (old.get(gk) or {}).get("items", [])}
    items, base_day = [], None
    for sym, name in g["items"]:
        try:
            d, cur, prev_last = session(sym, g, base_day)
            if cur is None or len(cur) < 6:
                raise ValueError("장중 데이터 부족")
            if base_day is None:
                base_day = d          # 같은 그룹은 첫 종목(지수)의 거래일에 맞춘다
            pc = None if sym.endswith("=X") else prev_daily_close(sym, d)
            if pc is None:
                pc = prev_last if prev_last is not None else float(cur["Open"].iloc[0])
            t = [i.astimezone(KST).strftime("%H:%M") for i in cur.index]
            v = [round(float(x), 2) for x in cur["Close"]]
            items.append({"sym": sym, "name": name, "d": d, "pc": round(pc, 2), "c": v[-1],
                          "hi": round(float(cur["High"].max()), 2), "lo": round(float(cur["Low"].min()), 2),
                          "t": t, "v": v})
            print(sym, d, len(v), "봉", v[-1])
        except Exception as e:
            print(sym, type(e).__name__, e)
            if sym in olditems:
                items.append(olditems[sym])
    if items:
        out[gk] = {"date": base_day or items[0]["d"], "items": items}
    elif old.get(gk):
        out[gk] = old[gk]

json.dump(out, open("data_intra.json", "w"), ensure_ascii=False, separators=(",", ":"))
print("saved", {k: len(v["items"]) for k, v in out.items() if isinstance(v, dict) and "items" in v})
