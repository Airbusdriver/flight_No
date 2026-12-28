#!/usr/bin/env python3
"""AeroDataBox 공항 현황판에서 KE 편명·노선을 받아 data/live.json 에 누적 저장한다.

환경변수
  AEDBX_KEY        API 키 (GitHub Secret 으로만 주입. 저장소에 넣지 말 것)
  AEDBX_BASE       기본 https://prod.api.market/api/v1/aedbx/aerodatabox  (API.market)
  AEDBX_KEY_HEADER 기본 x-api-market-key   (RapidAPI 면 x-rapidapi-key 와 AEDBX_HOST 사용)
  AEDBX_HOST       RapidAPI 호스트 헤더가 필요할 때만
  AIRPORTS         기본 ICN,GMP,CJU,PUS
  LOOKAHEAD_DAYS   기본 7  (오늘부터 며칠치)
  WINDOW_HOURS     기본 12 (1회 호출 조회 시간 — 요금제 한도 이내로)
  AEDBX_MOCK_DIR   테스트용: 이 폴더의 <AIRPORT>_<n>.json 을 HTTP 대신 읽음
  DRY_RUN=1        파일을 쓰지 않고 요약만 출력
"""
import json, os, sys, time, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone

OUT = os.path.join(os.path.dirname(__file__), "..", "data", "live.json")
KST = timezone(timedelta(hours=9))
AIRPORTS = [a.strip().upper() for a in os.environ.get("AIRPORTS", "ICN,GMP,CJU,PUS").split(",") if a.strip()]
DAYS = int(os.environ.get("LOOKAHEAD_DAYS", "7"))
WIN = int(os.environ.get("WINDOW_HOURS", "12"))
BASE = os.environ.get("AEDBX_BASE", "https://prod.api.market/api/v1/aedbx/aerodatabox").rstrip("/")
HDR = os.environ.get("AEDBX_KEY_HEADER", "x-api-market-key")
KEY = os.environ.get("AEDBX_KEY", "").strip()
MOCK = os.environ.get("AEDBX_MOCK_DIR")


def fetch(airport, t0, t1, direction, n):
    if MOCK:
        p = os.path.join(MOCK, f"{airport}_{n}.json")
        return json.load(open(p, encoding="utf8")) if os.path.exists(p) else {}
    q = f"direction={direction}&withLeg=true&withCancelled=false&withCodeshared=false&withCargo=true&withPrivate=false"
    url = f"{BASE}/flights/airports/iata/{airport}/{t0:%Y-%m-%dT%H:%M}/{t1:%Y-%m-%dT%H:%M}?{q}"
    headers = {HDR: KEY, "accept": "application/json"}
    if os.environ.get("AEDBX_HOST"):
        headers["x-rapidapi-host"] = os.environ["AEDBX_HOST"]
    for attempt in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503) and attempt < 2:
                time.sleep(5 * (attempt + 1)); continue
            body = e.read()[:200].decode("utf8", "ignore")
            sys.exit(f"HTTP {e.code} {airport} {t0:%m-%d %H:%M}: {body}")
    return {}


def iata(node):
    return ((node or {}).get("airport") or {}).get("iata")


def extract(resp, airport):
    """응답에서 (편명, 출발, 도착, 화물여부) 목록을 뽑는다. KE 운항편만."""
    out = []
    for side in ("departures", "arrivals"):
        for f in resp.get(side) or []:
            air = (f.get("airline") or {})
            num = (f.get("number") or "").replace(" ", "")
            if air.get("iata") != "KE" and not num.startswith("KE"):
                continue
            cs = f.get("codeshareStatus")
            if cs and cs not in ("IsOperator", "Unknown"):
                continue
            dep = iata(f.get("departure")) or (airport if side == "departures" else iata(f.get("movement")))
            arr = iata(f.get("arrival")) or (airport if side == "arrivals" else iata(f.get("movement")))
            if not (dep and arr and num.startswith("KE")):
                continue
            out.append((num, dep, arr, bool(f.get("isCargo"))))
    return out


def main():
    if not KEY and not MOCK:
        sys.exit("AEDBX_KEY 가 없습니다 (GitHub Secret 에 등록하세요).")
    if KEY and (not KEY.isascii() or len(KEY) > 200 or any(c.isspace() for c in KEY)):
        sys.exit("AEDBX_KEY 값이 API 키 형식이 아닙니다(공백·한글·이모지 포함 또는 너무 김). 키 문자열만 다시 등록하세요.")
    today = datetime.now(KST).replace(hour=0, minute=0, second=0, microsecond=0)
    found, calls = {}, 0
    for ap in AIRPORTS:
        direction = "Both" if ap == "ICN" else "Departure"   # 국내공항은 출발만(도착편은 상대 공항 출발로 잡힘)
        n = 0
        for d in range(DAYS):
            for h in range(0, 24, WIN):
                t0 = today + timedelta(days=d, hours=h)
                t1 = t0 + timedelta(hours=WIN) - timedelta(minutes=1)
                resp = fetch(ap, t0, t1, direction, n); n += 1; calls += 1
                for num, dep, arr, cargo in extract(resp, ap):
                    k = (num, f"{dep}–{arr}")
                    found[k] = found.get(k, False) or cargo
                if not MOCK: time.sleep(1.2)
    stamp = datetime.now(KST).strftime("%Y-%m-%d")
    try:
        old = json.load(open(OUT, encoding="utf8"))
    except Exception:
        old = {"flights": []}
    db = {(x["f"], x["r"]): x for x in old.get("flights", [])}
    new = 0
    for (num, r), cargo in found.items():
        x = db.get((num, r))
        if x is None:
            db[(num, r)] = {"f": num, "r": r, "first": stamp, "last": stamp, "cargo": cargo}; new += 1
        else:
            x["last"] = stamp
            if cargo: x["cargo"] = True
    flights = sorted(db.values(), key=lambda x: (x["r"], int(x["f"][2:]) if x["f"][2:].isdigit() else 0, x["f"]))
    data = {"generated": datetime.now(KST).strftime("%Y-%m-%dT%H:%M+09:00"), "source": "AeroDataBox",
            "airports": AIRPORTS, "lookahead_days": DAYS, "flights": flights}
    print(f"calls={calls} found={len(found)} new={new} total={len(flights)}")
    if os.environ.get("DRY_RUN"): return
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(data, open(OUT, "w", encoding="utf8"), ensure_ascii=False, indent=0)

if __name__ == "__main__":
    main()
