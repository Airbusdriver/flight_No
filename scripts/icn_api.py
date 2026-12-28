"""인천국제공항공사_항공기 운항 현황 상세 조회 (공공데이터포털 15140153, 이용허락범위 제한 없음) 호출 공용 모듈.
키는 GitHub Secret DATAGOKR_KEY 로만 주입한다. 오류에 주소(키 포함)를 찍지 않는다."""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import timedelta, timezone

API = "https://apis.data.go.kr/B551177/statusOfAllFltDeOdp"
OPS = {"D": "getFltDeparturesDeOdp", "A": "getFltArrivalsDeOdp"}
TRIES = 6             # 공공데이터포털 연결이 자주 끊겨 짧게 여러 번 시도한다
KST = timezone(timedelta(hours=9))
MOCK = os.environ.get("ICN_MOCK_DIR")   # 시험용: <오퍼레이션>_<날짜>_<P|C>.json 을 HTTP 대신 읽음


def call(d, day, kind="P"):
    """d: D 출발 / A 도착, day: YYYYMMDD, kind: P 여객 / C 화물. 실패하면 오류로 끝낸다."""
    op, key = OPS[d], os.environ.get("DATAGOKR_KEY", "").strip()
    where = f"{op} {day} {kind}"
    if MOCK:
        p = os.path.join(MOCK, f"{op}_{day}_{kind}.json")
        res = json.load(open(p, encoding="utf8")) if os.path.exists(p) else {"response": {"header": {"resultCode": "00"}, "body": {}}}
    else:
        if not key: sys.exit("DATAGOKR_KEY 가 없습니다 (GitHub Secret 에 등록하세요).")
        key = key if "%" in key else urllib.parse.quote(key, safe="")
        q = urllib.parse.urlencode({"pageNo": 1, "numOfRows": 3000, "type": "json", "searchdtCode": "S", "searchDate": day,
                                    "searchFrom": "0000", "searchTo": "2400", "passengerOrCargo": kind})
        res, why = None, ""
        for n in range(TRIES):
            try:
                with urllib.request.urlopen(f"{API}/{op}?serviceKey={key}&{q}", timeout=20) as r:
                    res = json.loads(r.read().decode("utf8", "replace")); break
            except urllib.error.HTTPError as e: why = f"HTTP {e.code}"
            except ValueError: why = "JSON 아님"
            except OSError as e: why = f"연결 실패 {getattr(e, 'reason', None) or type(e).__name__}"
            print(f"{where}: {n + 1}차 실패 — {why}", flush=True); time.sleep(min(10 * (n + 1), 30))
        if res is None: sys.exit(f"{where}: {why}")
    res = res.get("response") or {}
    code = (res.get("header") or {}).get("resultCode")
    if code != "00": sys.exit(f"{where}: 결과코드 {code}")
    body = res.get("body") or {}
    items = body.get("items") or []
    if isinstance(items, dict): items = items.get("item") or []
    if isinstance(items, dict): items = [items]
    if int(body.get("totalCount") or 0) > len(items):
        sys.exit(f"{where}: 전체 {body.get('totalCount')} 중 {len(items)}건만 받음")
    return items


def s(v):
    return str(v).strip() if v not in (None, "") else ""


def is_slave(i):
    return s(i.get("codeshare")).lower() == "slave"
