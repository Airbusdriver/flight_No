#!/usr/bin/env python3
"""게이트·주기장 채움 비율 시험. 파일을 만들지 않고 집계만 로그에 출력한다(편명별 값은 출력하지 않음).

1) AeroDataBox 인천 현황판 12시간 x 2회 (AEDBX_KEY, 약 4유닛): 출발·도착 양쪽 공항의 터미널·게이트
2) 인천공항공사 '항공기 운항 현황 상세 조회'(공공데이터포털 15140153, DATAGOKR_KEY, 무료): 주기장·게이트·기번
키가 없는 쪽은 건너뛴다. 오류를 출력할 때 주소(키 포함)는 찍지 않는다.
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from collections import defaultdict
from datetime import datetime, timedelta, timezone

KST = timezone(timedelta(hours=9))
UTC = timezone.utc
MOCK = os.environ.get("PROBE_MOCK_DIR")
ADB = os.environ.get("AEDBX_BASE", "https://prod.api.market/api/v1/aedbx/aerodatabox").rstrip("/")
ICN = "https://apis.data.go.kr/B551177/statusOfAllFltDeOdp"
A350 = {"JFK", "LAX", "YYZ", "BCN", "MAD", "MXP", "FCO", "AKL", "TPE", "NRT", "KIX", "FUK", "NGO", "HND", "HKG", "BKK", "CGK", "PVG"}


def get(url, headers, mock):
    """(데이터, 오류문구) 반환"""
    if MOCK:
        p = os.path.join(MOCK, mock)
        return (json.load(open(p, encoding="utf8")), None) if os.path.exists(p) else (None, "mock 없음")
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
            raw = r.read().decode("utf8", "replace")
    except urllib.error.HTTPError as e:
        return None, f"HTTP {e.code}"
    except (urllib.error.URLError, TimeoutError) as e:
        return None, f"연결 실패 {type(e).__name__}"
    try:
        return json.loads(raw), None
    except ValueError:
        return None, "JSON 아님 (키 미승인·미등록일 때 XML 오류가 옴)"


def show(title, tally):
    print(f"\n[{title}]")
    for k in sorted(tally):
        c = tally[k]
        n = c["n"]
        print(f"  {k}: {n}편 · " + " · ".join(f"{f} {c[f]}/{n}" for f in sorted(c) if f != "n"))


def bump(tally, key, **have):
    c = tally[key]
    c["n"] += 1
    for f, v in have.items():
        c[f] += 1 if v not in (None, "") else 0


def band(h):
    for lim in (0, 3, 6, 12, 24):
        if h < lim:
            return f"~{lim:02d}h" if lim else "지난편"
    return "24h+"


def aerodatabox(now):
    key = os.environ.get("AEDBX_KEY", "").strip()
    if not key and not MOCK:
        print("AeroDataBox: AEDBX_KEY 없음 — 건너뜀"); return
    icn, far, a350 = (defaultdict(lambda: defaultdict(int)) for _ in range(3))
    for i in range(2):
        t0 = now + timedelta(hours=12 * i)
        t1 = t0 + timedelta(hours=12) - timedelta(minutes=1)
        q = "direction=Both&withLeg=true&withCancelled=false&withCodeshared=false&withCargo=false&withPrivate=false"
        d, err = get(f"{ADB}/flights/airports/iata/ICN/{t0:%Y-%m-%dT%H:%M}/{t1:%Y-%m-%dT%H:%M}?{q}",
                     {"x-api-market-key": key, "accept": "application/json"}, f"adb_{i}.json")
        if err:
            print(f"AeroDataBox {i + 1}번째 호출: {err}"); continue
        for side in ("departures", "arrivals"):
            for f in d.get(side) or []:
                if not (f.get("number") or "").replace(" ", "").startswith("KE"):
                    continue
                dep, arr = f.get("departure") or {}, f.get("arrival") or {}
                near, other = (dep, arr) if side == "departures" else (arr, dep)
                u = ((near.get("scheduledTime") or {}).get("utc") or "").replace("Z", "").strip()
                try:
                    h = (datetime.fromisoformat(u).replace(tzinfo=UTC) - now).total_seconds() / 3600
                except ValueError:
                    h = 99
                nm = "출발" if side == "departures" else "도착"
                bump(icn, f"인천 {nm} {band(h)}", 터미널=near.get("terminal"), 게이트=near.get("gate"))
                code = (other.get("airport") or {}).get("iata") or "?"
                on = "도착지" if side == "departures" else "출발지"
                bump(far, f"상대 공항({on})", 터미널=other.get("terminal"), 게이트=other.get("gate"))
                if code in A350:
                    bump(a350, f"{code} ({on})", 터미널=other.get("terminal"), 게이트=other.get("gate"))
        if not MOCK:
            time.sleep(1.5)
    show("AeroDataBox — 인천 쪽, 예정시각까지 남은 시간별", icn)
    show("AeroDataBox — 상대 공항 쪽", far)
    show("AeroDataBox — A350 취항지", a350)


def incheon(now):
    key = os.environ.get("DATAGOKR_KEY", "").strip()
    if not key and not MOCK:
        print("\n인천공항공사: DATAGOKR_KEY 없음 — 건너뜀"); return
    key = key if "%" in key else urllib.parse.quote(key, safe="")   # 인코딩·디코딩 키 모두 허용
    out = defaultdict(lambda: defaultdict(int))
    for op, nm in (("getFltDeparturesDeOdp", "출발"), ("getFltArrivalsDeOdp", "도착")):
        q = urllib.parse.urlencode({"pageNo": 1, "numOfRows": 2000, "type": "json", "searchdtCode": "S",
                                    "searchDate": f"{now:%Y%m%d}", "searchFrom": "0000", "searchTo": "2400",
                                    "passengerOrCargo": "P"})
        d, err = get(f"{ICN}/{op}?serviceKey={key}&{q}", {"accept": "application/json"}, f"icn_{op}.json")
        if err:
            print(f"\n인천공항공사 {nm}: {err}"); continue
        res = d.get("response") or {}
        head = res.get("header") or {}
        body = res.get("body") or {}
        items = body.get("items") or []
        if isinstance(items, dict):
            items = items.get("item") or []
        if isinstance(items, dict):
            items = [items]
        print(f"\n인천공항공사 {nm}: 결과코드 {head.get('resultCode')} · 전체 {body.get('totalCount')} · 받음 {len(items)}")
        if items:
            print("  항목 이름:", ", ".join(sorted(items[0])))
        for f in items:
            if not str(f.get("flightId") or "").startswith("KE") or str(f.get("codeshare") or "").lower() == "slave":
                continue
            try:
                t = datetime.strptime(str(f.get("scheduleDatetime") or f.get("scheduleDateTime"))[:12], "%Y%m%d%H%M")
                h = (t.replace(tzinfo=KST) - now).total_seconds() / 3600
            except ValueError:
                h = 99
            bump(out, f"{nm} {band(h)}", 주기장=f.get("fstandPosition"), 게이트=f.get("gateNumber"), 기번=f.get("aircraftRegNo"))
    show("인천공항공사 — 예정시각까지 남은 시간별", out)


if __name__ == "__main__":
    now = datetime.now(KST).replace(second=0, microsecond=0)
    print(f"시험 시각 {now:%Y-%m-%d %H:%M} KST")
    aerodatabox(now)
    incheon(now)
