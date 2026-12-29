"""한국공항공사_항공기 운항 스케줄 정보_GW (공공데이터포털 15158949, 이용허락범위 제한 없음) 호출 모듈.
김포·김해·제주 등 14개 공항의 국내선(dom)·국제선(int) 여객 스케줄. 화물편은 없다. 인천 노선도 섞여 있으나 인천은 icn_api 를 쓴다.
한 쪽 100건까지만 받을 수 있다(500 이상은 HTTP_ERROR). 키·오류 처리 원칙은 icn_api 와 같다."""
import json, os, time, urllib.error, urllib.parse, urllib.request

API = "https://apis.data.go.kr/B551178/flight-schedule"
TRIES, ROWS = 10, 100
MOCK = os.environ.get("KAC_MOCK_DIR")   # 시험용: <dom|int>_<날짜>.json (항목 목록)
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


class KacError(Exception): pass


def page(op, day, no):
    key = os.environ.get("DATAGOKR_KEY", "").strip()
    if not key: raise KacError("DATAGOKR_KEY 없음")
    key, why = key if "%" in key else urllib.parse.quote(key, safe=""), ""
    q = urllib.parse.urlencode({"type": "json", "pageNo": no, "numOfRows": ROWS, "schDate": day})
    for n in range(TRIES):
        try:
            with urllib.request.urlopen(f"{API}/{op}?serviceKey={key}&{q}", timeout=15) as r:
                b = json.loads(r.read().decode("utf8", "replace"))["response"]
            if b["header"]["resultCode"] == "00": return b["body"]
            why = f"결과코드 {b['header']['resultCode']}"
        except urllib.error.HTTPError as e: why = f"HTTP {e.code}"
        except (ValueError, KeyError, TypeError): why = "응답 형식 다름"
        except OSError as e: why = f"연결 실패 {type(e).__name__}"
        time.sleep(min(3 * (n + 1), 15))
    raise KacError(f"{op} {day} {no}쪽: {why}")   # 주소(키 포함)는 찍지 않는다


def flights(op, day):
    """그 날짜가 운항 기간에 들어가는 편: [(편명, 출발, 도착, 항공사 이름, 종료일)]. 국내선은 startcity→arrivalcity.
    국제선은 city→airport 로 적혀 있으나 IoType 이 OUT(한국 출발)이면 반대로 airport→city 다 (KE 내장 자료와 대조해 확인, 2026-12-29)"""
    if MOCK: rows = json.load(open(os.path.join(MOCK, f"{op}_{day}.json"), encoding="utf8"))
    else:
        rows, no = [], 1
        while True:
            b = page(op, day, no)
            i = (b.get("items") or {})
            i = i.get("item") or [] if isinstance(i, dict) else i
            rows += [i] if isinstance(i, dict) else i
            if len(rows) >= int(b.get("totalCount") or 0): break
            if not i: raise KacError(f"{op} {day}: 전체 {b.get('totalCount')} 중 {len(rows)}건만 받음")
            no += 1
    p, a, b = ("domestic", "startcityCode", "arrivalcityCode") if op == "dom" else ("international", "cityCode", "airportCode")
    out = []
    for r in rows:
        if not any(r.get(p + d) == "Y" for d in DAYS): continue
        g = lambda k: str(r.get(k) or "").strip()
        o, d = g(a).upper(), g(b).upper()
        if op == "int" and g("internationalIoType").upper() == "OUT": o, d = d, o
        out.append((g(p + "Num").upper(), o, d, g("airlineKorean"), g(p + "Eddate")[:10]))
    return out
