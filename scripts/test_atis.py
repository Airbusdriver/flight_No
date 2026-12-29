"""airframes.io D-ATIS 시험. 본문은 저장·출력하지 않고 수신 여부와 경과 시간만 적는다."""
import json, os, urllib.request, urllib.error, urllib.parse
from datetime import datetime, timezone
AP = "RKSI RKSS RKPC RKPK RJAA RJTT RJBB RJGG RJFF ZSPD RCTP VHHH VTBS WIII WSSS NZAA LEBL LEMD LIRF LIMC EDDF EGLL LFPG CYYZ KJFK KLAX KORD KONT PHNL".split()
KEY = os.environ.get("AIRFRAMES_API_KEY", "").strip()
now = datetime.now(timezone.utc)
out = [f"시험 {now:%Y-%m-%d %H:%MZ} · 키 {'있음' if KEY else '없음'}"]
def get(path, q):
    r = urllib.request.Request("https://api.airframes.io/v1" + path + "?" + urllib.parse.urlencode(q),
        headers={"X-API-Key": KEY, "Accept": "application/json", "User-Agent": "ofp-summary-atis-test"})
    try:
        with urllib.request.urlopen(r, timeout=60) as x:
            return x.status, dict(x.headers), json.load(x)
    except urllib.error.HTTPError as e:
        return e.code, dict(e.headers), e.read(400).decode("utf8", "replace")
    except Exception as e:
        return 0, {}, repr(e)
def age(s):
    try: return (now - datetime.fromisoformat(s.replace("Z", "+00:00"))).total_seconds() / 60
    except Exception: return None
if KEY:
    c, h, b = get("/atis/latest", {"airport": ",".join(AP), "hours": 72})
    out.append(f"latest 72h: HTTP {c}")
    out += [f"  {k}: {v}" for k, v in h.items() if "ratelimit" in k.lower()]
    if c == 200:
        rows = b.get("data", [])
        if rows: out.append("  필드: " + ", ".join(rows[0]))
        for a in AP:
            m = [r for r in rows if r.get("airport") == a]
            if not m: out.append(f"{a} 없음")
            for r in m:
                t = age(r.get("issuedAt") or ""); u = age(r.get("lastReceivedAt") or "")
                f = lambda v: "?" if v is None else f"{v:.0f}분 전"
                out.append(f"{a} {r.get('type')} {r.get('letter')} 발행 {f(t)} · 수신 {f(u)} · CRC {r.get('crcOk')} · 유효 {r.get('available')} · 본문 {len(r.get('text') or '')}자")
    else: out.append("  " + str(b).replace(KEY, "***"))
    for a in ("RKSI", "RJTT", "VHHH"):
        c, h, b = get("/atis", {"airport": a, "hours": 72, "limit": 200})
        n = len(b.get("data", [])) if c == 200 else str(b).replace(KEY, "***")
        out.append(f"{a} 최근 72시간 이력: HTTP {c} · {n}건" + (" 이상" if c == 200 and b.get("hasMore") else ""))
s = "\n".join(out); print(s)
open("atis-test-report.txt", "w").write(s + "\n")
