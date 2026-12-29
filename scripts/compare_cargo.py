#!/usr/bin/env python3
"""화물기 SKD(index.html BASE 의 화물 항목)와 현황판 수집 결과(data/live.json)를 대조해 data/cargo_report.md 를 만든다.
- SKD에만 있음: 일정표에는 있는데 현황판에 안 잡힌 편(조회 기간·운항요일 때문에 정상일 수도 있음)
- 현황판에만 있음: 화물로 표시됐는데 SKD에 없는 편 (임시편 등)
- 인천 구간 불일치: SKD 노선에 현황판의 인천 상대 공항이 없음
"""
import json, os, re
HERE = os.path.dirname(__file__)
html = open(os.path.join(HERE, "..", "index.html"), encoding="utf8").read()
BASE = json.loads(re.search(r"var BASE = (\[\[.*?\]\]);", html, re.S).group(1))
live = json.load(open(os.path.join(HERE, "..", "data", "live.json"), encoding="utf8"))

skd = {}   # 편명 -> {"routes": [...], "meta": ...}
for x in BASE:
    if len(x) > 2:
        skd.setdefault(x[1], {"routes": [], "meta": x[2]})["routes"].append(x[0])
pax = {x[1] for x in BASE if len(x) <= 2}
seen = {}
for x in live["flights"]:
    if not x["f"].startswith("KE"): continue   # SKD는 KE 화물기만 — 다른 항공사는 대조하지 않는다
    seen.setdefault(x["f"], []).append(x)

def codes(route):
    return set(re.findall(r"\b[A-Z]{3}\b", route))

only_skd = sorted((f for f in skd if f not in seen), key=lambda f: int(re.sub(r"\D","",f)))
only_live = sorted((f for f, v in seen.items() if f not in skd and f not in pax and any(i.get("cargo") for i in v)),
                   key=lambda f: int(re.sub(r"\D","",f)))
mismatch = []
for f, v in seen.items():
    if f not in skd: continue
    allc = set().union(*[codes(r) for r in skd[f]["routes"]])
    for i in v:
        far = [c for c in i["r"].split("–") if c != "ICN"]
        if far and not (set(far) & allc):
            mismatch.append((f, i["r"], skd[f]["routes"]))

L = [f"# 화물편 대조 리포트", "", f"- 현황판 수집: {live.get('generated','')} · 공항 {','.join(live.get('airports',[]))} · {live.get('lookahead_days','?')}일치",
     f"- SKD 화물 편명 {len(skd)}개 / 현황판 KE {len(seen)}개", "",
     f"## SKD에만 있음 ({len(only_skd)})", ""]
L += [f"- {f}  {' | '.join(skd[f]['routes'])}  ({skd[f]['meta'].get('d','')})" for f in only_skd] or ["- 없음"]
L += ["", f"## 현황판에만 있음 — 화물 표시된 편 ({len(only_live)})", ""]
L += [f"- {f}  {', '.join(i['r'] + (' [화물]' if i.get('cargo') else '') for i in seen[f])}" for f in only_live] or ["- 없음"]
L += ["", f"## 인천 구간 상대 공항이 SKD 노선에 없음 ({len(mismatch)})", ""]
L += [f"- {f}  현황판 {r}  /  SKD {' | '.join(sk)}" for f, r, sk in mismatch] or ["- 없음"]
L += ["", "※ SKD 다구간 노선은 인천 인접 구간만 대조됩니다. 조회 기간(1주)에 운항하지 않는 요일의 편은 '현황판에 안 잡힘'으로 나올 수 있습니다."]
out = os.path.join(HERE, "..", "data", "cargo_report.md")
open(out, "w", encoding="utf8").write("\n".join(L) + "\n")
print(f"skd_only={len(only_skd)} live_only={len(only_live)} mismatch={len(mismatch)}")
