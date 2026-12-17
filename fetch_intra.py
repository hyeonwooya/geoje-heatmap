#!/usr/bin/env python3
"""하루 흐름(5분봉) 수집 -> data_intra.json
- kr      : 국내 직전 '완료된' 거래일 (코스피·코스닥·원/달러, 09:00~15:30 KST)
- kr_live : 국내 장중이면 오늘 지금까지 흐름 (코스피·코스닥)
- us      : 미국 직전 정규장 (다우·S&P 500·나스닥·러셀 2000·필라델피아 반도체·VIX)
- etc     : 24시간 거래 자산, 미국장 마감 시각까지 24시간 (미 국채 10년·달러인덱스·WTI·브렌트·금·비트코인·이더리움)
- stocks  : 미국 개별 종목(data_us.json 의 S&P 500·나스닥 100 전체) 직전 정규장 10분 흐름 — 새 미국 거래일일 때만 새로 받음
- kstocks : 국내 개별 종목(data.json 의 코스피·코스닥·ETF 전체) 직전 완료 거래일 10분 흐름 — 새 국내 거래일일 때만 새로 받음
- kstocks_live : 국내 장중이면 같은 종목들의 오늘 지금까지 10분 흐름 (실행할 때마다)
받기에 실패한 항목은 이전 값을 그대로 둔다."""
import json, datetime as dt
import pandas as pd
import yfinance as yf

KST = dt.timezone(dt.timedelta(hours=9))
NOW = dt.datetime.now(KST)
TODAY = NOW.strftime("%Y-%m-%d")
KR_CLOSED = NOW.strftime("%H:%M") >= "15:40"

try:
    old = json.load(open("data_intra.json"))
except Exception:
    old = {}
out = {"updatedAt": NOW.strftime("%Y-%m-%d %H:%M KST"), "source": "Yahoo Finance 5분봉 (지연 시세)"}


def bars(sym, tz, op, cl):
    h = yf.Ticker(sym).history(period="5d", interval="5m", auto_adjust=False, prepost=False).dropna(subset=["Close"])
    if h.empty:
        return None
    h = h.tz_convert(tz)
    hm = h.index.strftime("%H:%M")
    return h[(hm >= op) & (hm < cl)]


def by_day(h):
    days = sorted(set(h.index.strftime("%Y-%m-%d")))
    return days, (lambda d: h[h.index.strftime("%Y-%m-%d") == d])


def prev_daily_close(sym, d):
    h = yf.Ticker(sym).history(period="15d", interval="1d", auto_adjust=False).dropna(subset=["Close"])
    rows = [(i.strftime("%Y-%m-%d"), float(c)) for i, c in zip(h.index, h["Close"])]
    rows = [r for r in rows if r[0] < d]
    return rows[-1][1] if rows else None


def pack(sym, name, d, cur, pc, nd=2):
    t = [i.astimezone(KST).strftime("%H:%M") for i in cur.index]
    v = [round(float(x), nd) for x in cur["Close"]]
    return {"sym": sym, "name": name, "d": d, "pc": round(pc, nd), "c": v[-1],
            "hi": round(float(cur["High"].max()), nd), "lo": round(float(cur["Low"].min()), nd), "t": t, "v": v}


def olds(group):
    return {it["sym"]: it for it in (old.get(group) or {}).get("items", [])}


# ---------- 국내 ----------
KR = [("^KS11", "코스피"), ("^KQ11", "코스닥"), ("KRW=X", "원/달러")]
oi, kr, live, kday = olds("kr"), [], [], None
for sym, name in KR:
    try:
        h = bars(sym, "Asia/Seoul", "09:00", "15:35")
        if h is None or h.empty:
            raise ValueError("빈 응답")
        days, day = by_day(h)
        done = [d for d in days if d < TODAY or KR_CLOSED]
        if kday is None:
            kday = done[-1] if done else None
        d = kday if kday in days else None
        if d is None:
            raise ValueError("완료된 거래일 없음")
        cur = day(d)
        before = [x for x in days if x < d]
        prev_last = float(day(before[-1])["Close"].iloc[-1]) if before else float(cur["Open"].iloc[0])
        pc = prev_last if sym.endswith("=X") else (prev_daily_close(sym, d) or prev_last)
        kr.append(pack(sym, name, d, cur, pc))
        print(sym, d, len(cur))
        # 장중이면 오늘 지금까지 흐름 (지수만)
        if not KR_CLOSED and TODAY in days and not sym.endswith("=X"):
            lc = day(TODAY)
            if len(lc) >= 2:
                lpc = prev_daily_close(sym, TODAY) or float(cur["Close"].iloc[-1])
                live.append(pack(sym, name, TODAY, lc, lpc))
                print(sym, "장중", len(lc))
    except Exception as e:
        print(sym, type(e).__name__, e)
        if sym in oi:
            kr.append(oi[sym])
if kr:
    out["kr"] = {"date": kday or kr[0]["d"], "items": kr}
elif old.get("kr"):
    out["kr"] = old["kr"]
if live:
    out["kr_live"] = {"date": TODAY, "asOf": max(it["t"][-1] for it in live), "items": live}

# ---------- 미국 지수 ----------
US = [("^DJI", "다우"), ("^GSPC", "S&P 500"), ("^IXIC", "나스닥"), ("^RUT", "러셀 2000"),
      ("^SOX", "필라델피아 반도체"), ("^VIX", "VIX")]
oi, us, uday = olds("us"), [], None
et_now = pd.Timestamp.now(tz="America/New_York")
for sym, name in US:
    try:
        h = bars(sym, "America/New_York", "09:30", "16:00")
        if h is None or h.empty:
            raise ValueError("빈 응답")
        days, day = by_day(h)
        done = [d for d in days if d < et_now.strftime("%Y-%m-%d") or et_now.strftime("%H:%M") >= "16:05"]
        if uday is None:
            uday = done[-1] if done else None
        d = uday if uday in days else None
        if d is None:
            raise ValueError("완료된 거래일 없음")
        cur = day(d)
        pc = prev_daily_close(sym, d) or float(cur["Open"].iloc[0])
        us.append(pack(sym, name, d, cur, pc))
        print(sym, d, len(cur))
    except Exception as e:
        print(sym, type(e).__name__, e)
        if sym in oi:
            us.append(oi[sym])
if us:
    out["us"] = {"date": uday or us[0]["d"], "items": us}
elif old.get("us"):
    out["us"] = old["us"]

# ---------- 24시간 거래 자산: 미국장 마감 시각까지 24시간 ----------
ETC = [("^TNX", "미 국채 10년"), ("DX-Y.NYB", "달러인덱스"), ("CL=F", "WTI"), ("BZ=F", "브렌트"),
       ("GC=F", "금"), ("BTC-USD", "비트코인"), ("ETH-USD", "이더리움")]
COIN = {"BTC-USD", "ETH-USD"}   # 코인 타일은 한국 날짜(05시 기준)로 표시
ud = (out.get("us") or {}).get("date")
end = pd.Timestamp(ud + " 16:00", tz="America/New_York") if ud else None
oi, et = olds("etc"), []
for sym, name in ETC:
    try:
        if end is None:
            raise ValueError("미국장 날짜 없음")
        h = yf.Ticker(sym).history(period="5d", interval="5m", auto_adjust=False).dropna(subset=["Close"])
        if h.empty:
            raise ValueError("빈 응답")
        h = h.tz_convert("America/New_York")
        cur = h[(h.index >= end - dt.timedelta(hours=24)) & (h.index < end)]   # 06:00~05:55 KST
        if len(cur) < 12:
            raise ValueError("24시간 데이터 부족")
        before = h[h.index < end - dt.timedelta(hours=24)]
        pc = float(before["Close"].iloc[-1]) if not before.empty else float(cur["Open"].iloc[0])
        d = end.astimezone(KST).strftime("%Y-%m-%d") if sym in COIN else ud
        et.append(pack(sym, name, d, cur, pc, 4 if sym == "^TNX" else 2))
        print(sym, d, len(cur))
    except Exception as e:
        print(sym, type(e).__name__, e)
        if sym in oi:
            et.append(oi[sym])
if et:
    out["etc"] = {"date": ud or et[0]["d"], "items": et}
elif old.get("etc"):
    out["etc"] = old["etc"]

# ---------- 미국 개별 종목 (10분 간격, 새 미국 거래일일 때만) ----------
os_ = old.get("stocks")
if ud and (not os_ or os_.get("date") != ud):
    try:
        us_json = json.load(open("data_us.json"))
        tick = sorted({x["n"] for m in us_json.get("markets", {}).values() for x in m if x.get("n")})
        yt = [t.replace(".", "-") for t in tick]
        raw = yf.download(yt, period="5d", interval="5m", auto_adjust=False, prepost=False,
                          group_by="ticker", threads=True, progress=False)
        dly = yf.download(yt, period="10d", interval="1d", auto_adjust=False,
                          group_by="ticker", threads=True, progress=False)
        tt, S = None, {}
        for t in yt:
            try:
                c = raw[t]["Close"].dropna().tz_convert("America/New_York")
                hm = c.index.strftime("%H:%M")
                c = c[(c.index.strftime("%Y-%m-%d") == ud) & (hm >= "09:30") & (hm < "16:00")]
                c = c[c.index.minute % 10 == 0]
                if len(c) < 30:
                    continue
                dc = dly[t]["Close"].dropna()
                prev = [float(v) for i, v in zip(dc.index, dc) if i.strftime("%Y-%m-%d") < ud]
                if not prev:
                    continue
                ts = [i.astimezone(KST).strftime("%H:%M") for i in c.index]
                if tt is None:
                    tt = ts
                if ts != tt:
                    continue
                S[t.replace("-", ".")] = {"pc": round(prev[-1], 2), "v": [round(float(x), 2) for x in c]}
            except Exception:
                continue
        if len(S) > 100:
            out["stocks"] = {"date": ud, "t": tt, "s": S}
            print("stocks", ud, len(S))
        elif os_:
            out["stocks"] = os_
    except Exception as e:
        print("stocks", type(e).__name__, e)
        if os_:
            out["stocks"] = os_
elif os_:
    out["stocks"] = os_

# ---------- 국내 개별 종목 (10분 간격, 새 국내 거래일일 때만) ----------
ok_ = old.get("kstocks")
kd = (out.get("kr") or {}).get("date")
if kd and (not ok_ or ok_.get("date") != kd):
    try:
        kj = json.load(open("data.json"))
        sym = {}
        for mk, arr in kj.get("markets", {}).items():
            for x in arr:
                c = str(x.get("code") or "")
                if len(c) == 6:
                    sym[c] = c + (".KQ" if mk == "kosdaq" else ".KS")
        yt = sorted(set(sym.values()))
        raw = yf.download(yt, period="5d", interval="5m", auto_adjust=False, prepost=False,
                          group_by="ticker", threads=True, progress=False)
        dly = yf.download(yt, period="10d", interval="1d", auto_adjust=False,
                          group_by="ticker", threads=True, progress=False)
        tt = [f"{h:02d}:{m:02d}" for h in range(9, 16) for m in range(0, 60, 10) if f"{h:02d}:{m:02d}" <= "15:20"]
        S = {}
        for code, t in sym.items():
            try:
                c = raw[t]["Close"].dropna().tz_convert("Asia/Seoul")
                c = c[c.index.strftime("%Y-%m-%d") == kd]
                c = c[c.index.minute % 10 == 0]
                c.index = c.index.strftime("%H:%M")
                c = c[~c.index.duplicated()]
                if len(c) < 20:
                    continue
                dc = dly[t]["Close"].dropna()
                rows = [(i.strftime("%Y-%m-%d"), float(v)) for i, v in zip(dc.index, dc)]
                prev = [v for d, v in rows if d < kd]
                close = [v for d, v in rows if d == kd]
                if not prev:
                    continue
                v = c.reindex(tt).ffill().bfill()
                vals = [round(float(x), 2) for x in v]
                if close:
                    vals[-1] = round(close[-1], 2)     # 마지막 점은 그날 종가
                S[code] = {"pc": round(prev[-1], 2), "v": vals}
            except Exception:
                continue
        if len(S) > 50:
            out["kstocks"] = {"date": kd, "t": tt, "s": S}
            print("kstocks", kd, len(S))
        elif ok_:
            out["kstocks"] = ok_
    except Exception as e:
        print("kstocks", type(e).__name__, e)
        if ok_:
            out["kstocks"] = ok_
elif ok_:
    out["kstocks"] = ok_

# ---------- 국내 개별 종목 장중 (오늘 지금까지, 10분 간격) ----------
if out.get("kr_live"):
    try:
        kj = json.load(open("data.json"))
        sym = {}
        for mk, arr in kj.get("markets", {}).items():
            for x in arr:
                c = str(x.get("code") or "")
                if len(c) == 6:
                    sym[c] = c + (".KQ" if mk == "kosdaq" else ".KS")
        yt = sorted(set(sym.values()))
        raw = yf.download(yt, period="1d", interval="5m", auto_adjust=False, prepost=False,
                          group_by="ticker", threads=True, progress=False)
        prevc = {}
        okk = out.get("kstocks") or {}
        if okk.get("date") == (out.get("kr") or {}).get("date"):
            prevc = {c: v["v"][-1] for c, v in okk.get("s", {}).items()}   # 어제 종가 = 오늘의 전일 종가
        full = [f"{h:02d}:{m:02d}" for h in range(9, 16) for m in range(0, 60, 10) if f"{h:02d}:{m:02d}" <= "15:20"]
        S, last = {}, "09:00"
        for code, t in sym.items():
            try:
                c = raw[t]["Close"].dropna().tz_convert("Asia/Seoul")
                c = c[c.index.strftime("%Y-%m-%d") == TODAY]
                c = c[c.index.minute % 10 == 0]
                c.index = c.index.strftime("%H:%M")
                c = c[~c.index.duplicated()]
                if len(c) < 2 or code not in prevc:
                    continue
                last = max(last, c.index[-1])
                S[code] = (c, prevc[code])
            except Exception:
                continue
        tt = [x for x in full if x <= last]
        SS = {}
        for code, (c, pc) in S.items():
            v = c.reindex(tt).ffill().bfill()
            SS[code] = {"pc": round(pc, 2), "v": [round(float(x), 2) for x in v]}
        if len(SS) > 50:
            out["kstocks_live"] = {"date": TODAY, "asOf": last, "t": tt, "s": SS}
            print("kstocks_live", last, len(SS))
    except Exception as e:
        print("kstocks_live", type(e).__name__, e)

json.dump(out, open("data_intra.json", "w"), ensure_ascii=False, separators=(",", ":"))
print("saved", {k: len(v.get("items", v.get("s", []))) for k, v in out.items() if isinstance(v, dict)})
