#!/usr/bin/env python3
"""인천공항 KE·OZ 여객편의 터미널·게이트·주기장·기번을 받아 data/gates.json 에 저장한다 (OFP SUMMARY 앱이 읽음).

출처: 인천국제공항공사_항공기 운항 현황 상세 조회 (공공데이터포털 15140153, 이용허락범위 제한 없음)
AeroDataBox 값은 약관상 공개 배포할 수 없으므로 이 파일에 섞지 않는다.
환경변수: DATAGOKR_KEY (GitHub Secret), GATES_MOCK_DIR (시험용), DRY_RUN=1 (저장 안 함)
한 호출이라도 실패하면 기존 파일을 그대로 두고 오류로 끝낸다. 오류에 주소(키 포함)를 찍지 않는다.
"""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "gates.json")
API = "https://apis.data.go.kr/B551177/statusOfAllFltDeOdp"
KST = timezone(timedelta(hours=9))
CARRIERS = ("KE", "OZ")
KEEP_PAST_H = 12      # 지난 편은 12시간까지만 남긴다
MOCK = os.environ.get("GATES_MOCK_DIR")


def call(op, day, key):
    if MOCK:
        p = os.path.join(MOCK, f"{op}_{day}.json")
        d = json.load(open(p, encoding="utf8")) if os.path.exists(p) else {"response": {"header": {"resultCode": "00"}, "body": {"items": []}}}
    else:
        q = urllib.parse.urlencode({"pageNo": 1, "numOfRows": 3000, "type": "json", "searchdtCode": "S", "searchDate": day,
                                    "searchFrom": "0000", "searchTo": "2400", "passengerOrCargo": "P"})
        d, why = None, ""
        for n in range(3):
            try:
                with urllib.request.urlopen(f"{API}/{op}?serviceKey={key}&{q}", timeout=60) as r:
                    d = json.loads(r.read().decode("utf8", "replace")); break
            except urllib.error.HTTPError as e: why = f"HTTP {e.code}"
            except ValueError: why = "JSON 아님"
            except OSError as e: why = f"연결 실패 {type(e).__name__}"
            time.sleep(5 * (n + 1))
        if d is None:
            sys.exit(f"{op} {day}: {why}")
    res = d.get("response") or {}
    code = (res.get("header") or {}).get("resultCode")
    if code != "00":
        sys.exit(f"{op} {day}: 결과코드 {code}")
    body = res.get("body") or {}
    items = body.get("items") or []
    if isinstance(items, dict): items = items.get("item") or []
    if isinstance(items, dict): items = [items]
    if int(body.get("totalCount") or 0) > len(items):
        sys.exit(f"{op} {day}: 전체 {body.get('totalCount')} 중 {len(items)}건만 받음")
    return items


def s(v):
    return str(v).strip() if v not in (None, "") else ""


def main():
    key = os.environ.get("DATAGOKR_KEY", "").strip()
    if not key and not MOCK:
        sys.exit("DATAGOKR_KEY 가 없습니다.")
    key = key if "%" in key else urllib.parse.quote(key, safe="")
    now = datetime.now(KST)
    db, new, stat = {}, 0, {}
    try:
        for x in json.load(open(OUT, encoding="utf8")).get("flights", []):
            db[(x["f"], x["d"], x["t"])] = x
    except (OSError, ValueError):
        pass
    for op, d in (("getFltDeparturesDeOdp", "D"), ("getFltArrivalsDeOdp", "A")):
        for add in (0, 1):
            day = f"{now + timedelta(days=add):%Y%m%d}"
            for k in [k for k in db if k[1] == d and k[2].startswith(day)]: del db[k]   # 새로 받은 날짜는 통째로 교체
            for i in call(op, day, key):
                f, t = s(i.get("flightId")), s(i.get("scheduleDatetime"))[:12]
                if not f.startswith(CARRIERS) or s(i.get("codeshare")).lower() == "slave" or len(t) != 12: continue
                x = {"f": f, "d": d, "t": t, "e": s(i.get("estimatedDatetime"))[:12], "ap": s(i.get("airportCode")),
                     "tm": s(i.get("terminalId")), "g": s(i.get("gateNumber")), "s": s(i.get("fstandPosition")),
                     "r": s(i.get("aircraftRegNo"))}
                db[(f, d, t)] = x; new += 1
                c = stat.setdefault(("출발" if d == "D" else "도착") + (" 오늘" if add == 0 else " 내일"), [0, 0, 0, 0])
                c[0] += 1; c[1] += bool(x["g"]); c[2] += bool(x["s"]); c[3] += bool(x["r"])
    if not new:
        sys.exit("KE·OZ 편이 한 건도 없음 — 저장하지 않음")
    lim = f"{now - timedelta(hours=KEEP_PAST_H):%Y%m%d%H%M}"
    fl = sorted((x for x in db.values() if max(x["t"], x["e"]) >= lim), key=lambda x: (x["t"], x["f"], x["d"]))
    for k, c in stat.items(): print(f"{k}: {c[0]}편 · 게이트 {c[1]} · 주기장 {c[2]} · 기번 {c[3]}")
    print(f"저장 {len(fl)}편")
    if os.environ.get("DRY_RUN"): return
    head = json.dumps({"v": 1, "generated": f"{now:%Y-%m-%dT%H:%M}+09:00", "source": "인천국제공항공사 (공공데이터포털)", "airport": "RKSI"}, ensure_ascii=False)
    rows = ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in fl)
    with open(OUT, "w", encoding="utf8") as o: o.write(head[:-1] + ', "flights": [\n' + rows + "\n]}\n")


if __name__ == "__main__":
    main()
