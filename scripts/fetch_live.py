#!/usr/bin/env python3
"""인천공항 운항 현황에서 전 항공사 편명·노선(여객·화물)을 받아 data/live.json 에 누적 저장한다.

출처: 인천 출발·도착은 인천국제공항공사(공공데이터포털 15140153, 여객·화물), 그 밖의 국내 공항은 한국공항공사(15158949, 여객만).
한국공항공사 자료를 받지 못하면 경고만 남기고 이전에 받은 국내 공항 자료를 그대로 둔다.
항목의 "to"(운항 종료일)는 한국공항공사 스케줄에만 있다.
공동운항(codeshare slave) 편명은 넣지 않고 실제 운항편만 저장한다.
환경변수: DATAGOKR_KEY, LOOKAHEAD_DAYS(기본 7, 이 API는 D+6까지), DRY_RUN=1
"""
import json, os, re, sys
from datetime import datetime, timedelta
from icn_api import KST, call, is_slave, s
from kac_api import KacError, flights as kac_flights

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "live.json")
DAYS = min(int(os.environ.get("LOOKAHEAD_DAYS") or 7), 7)
SOURCE = "인천국제공항공사 (공공데이터포털)"
NUM = re.compile(r"(?!\d\d)([A-Z0-9]{2})0*([1-9]\d{0,3}[A-Z]?)")   # KE081 → KE81 (앱 편명 형식)


def kac(now, names):
    """인천을 뺀 국내 공항 출발·도착 {(편명, 노선): 운항 종료일}. 한 번이라도 실패하면 통째로 버린다."""
    out = {}
    for add in sorted({0, DAYS - 1}):      # 운항 기간으로 조회되므로 첫날과 마지막 날이면 그 주가 다 나온다
        for op in ("dom", "int"):
            for f, a, b, name, to in kac_flights(op, f"{now + timedelta(days=add):%Y%m%d}"):
                m = NUM.fullmatch(f)
                if not m or "ICN" in (a, b) or a == b or not re.fullmatch(r"[A-Z]{3}[A-Z]{3}", a + b): continue
                if name: names.setdefault(m[1], name)
                k = (m[1] + m[2], f"{a}–{b}")
                out[k] = max(out.get(k, ""), to)
    return out


def main():
    now, found, names = datetime.now(KST), {}, {}
    for add in range(DAYS):
        day = f"{now + timedelta(days=add):%Y%m%d}"
        for d in "DA":
            for kind in "PC":
                for i in call(d, day, kind):
                    m = NUM.fullmatch(s(i.get("flightId")).upper())
                    ap = s(i.get("airportCode")).upper()
                    if not m or is_slave(i) or not re.fullmatch(r"[A-Z]{3}", ap): continue
                    if s(i.get("airline")): names[m[1]] = s(i.get("airline"))
                    k = (m[1] + m[2], f"ICN–{ap}" if d == "D" else f"{ap}–ICN")
                    found[k] = found.get(k, False) or kind == "C"
    if not any(f.startswith("KE") for f, _ in found): sys.exit("KE 편이 한 건도 없음 — 저장하지 않음")
    try: dom = kac(now, names)
    except KacError as e: dom = {}; print(f"::warning::한국공항공사 자료를 받지 못해 이전 자료를 유지함 — {e}")
    stamp = f"{now:%Y-%m-%d}"
    try:
        old = json.load(open(OUT, encoding="utf8"))
        if old.get("source") != SOURCE: old = {}      # 다른 출처의 자료와 섞지 않는다
    except (OSError, ValueError):
        old = {}
    db, new = {(x["f"], x["r"]): x for x in old.get("flights", [])}, 0
    for (f, r), cargo in found.items():
        x = db.get((f, r))
        if x is None: db[(f, r)] = {"f": f, "r": r, "first": stamp, "last": stamp, "cargo": cargo}; new += 1
        else: x["last"] = stamp; x["cargo"] = x["cargo"] or cargo
    for (f, r), to in dom.items():
        x = db.get((f, r))
        if x is None: db[(f, r)] = {"f": f, "r": r, "first": stamp, "last": stamp, "cargo": False, "to": to}; new += 1
        else: x["last"] = stamp; x["to"] = to
    fl = sorted(db.values(), key=lambda x: (x["r"], int(re.sub(r"\D", "", x["f"][2:])), x["f"]))
    print(f"days={DAYS} found={len(found)} kac={len(dom)} cargo={sum(found.values())} new={new} total={len(fl)} airlines={len({x['f'][:2] for x in fl})} names={len(names)}")
    if os.environ.get("DRY_RUN"): return
    head = json.dumps({"generated": f"{now:%Y-%m-%dT%H:%M}+09:00", "source": SOURCE, "airports": ["ICN"] + (["KAC"] if any("to" in x for x in fl) else []), "lookahead_days": DAYS,
                       "airlines": dict(sorted({**old.get("airlines", {}), **names}.items()))}, ensure_ascii=False)
    rows = ",\n".join(json.dumps(x, ensure_ascii=False, separators=(",", ":")) for x in fl)
    with open(OUT, "w", encoding="utf8") as o: o.write(head[:-1] + ', "flights": [\n' + rows + "\n]}\n")


if __name__ == "__main__":
    main()
