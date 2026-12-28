#!/usr/bin/env python3
"""인천공항 KE·OZ 여객편의 터미널·게이트·주기장·기번을 받아 data/gates.json 에 저장한다 (OFP SUMMARY 앱이 읽음).

출처: 인천국제공항공사_항공기 운항 현황 상세 조회 (공공데이터포털 15140153, 이용허락범위 제한 없음)
AeroDataBox 값은 약관상 공개 배포할 수 없으므로 이 파일에 섞지 않는다.
환경변수: DATAGOKR_KEY (GitHub Secret), DRY_RUN=1 (저장 안 함)
한 호출이라도 실패하면 기존 파일을 그대로 두고 오류로 끝낸다. 오류에 주소(키 포함)를 찍지 않는다.
"""
import json, os, sys
from datetime import datetime, timedelta
from icn_api import KST, call, is_slave, s

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "gates.json")
CARRIERS = ("KE", "OZ")
KEEP_PAST_H = 12      # 지난 편은 12시간까지만 남긴다


def main():
    now = datetime.now(KST)
    db, new, stat = {}, 0, {}
    try:
        for x in json.load(open(OUT, encoding="utf8")).get("flights", []):
            db[(x["f"], x["d"], x["t"])] = x
    except (OSError, ValueError):
        pass
    for d in "DA":
        for add in (0, 1):
            day = f"{now + timedelta(days=add):%Y%m%d}"
            for k in [k for k in db if k[1] == d and k[2].startswith(day)]: del db[k]   # 새로 받은 날짜는 통째로 교체
            for i in call(d, day):
                f, t = s(i.get("flightId")), s(i.get("scheduleDatetime"))[:12]
                if not f.startswith(CARRIERS) or is_slave(i) or len(t) != 12: continue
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
