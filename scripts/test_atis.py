"""airframes.io API를 브라우저(앱 주소)에서 직접 읽을 수 있는지(CORS) 확인. 본문은 출력하지 않는다."""
import os, urllib.request, urllib.error
U = "https://api.airframes.io/v1/atis/latest?airport=RKSI&hours=12"
O = "https://airbusdriver.github.io"
out = []
def go(m, h):
    r = urllib.request.Request(U, method=m, headers={"Origin": O, "User-Agent": "ofp-summary-atis-test", **h})
    try: x = urllib.request.urlopen(r, timeout=60)
    except urllib.error.HTTPError as e: x = e
    out.append(f"{m}: HTTP {x.status}")
    out.extend(f"  {k}: {v}" for k, v in x.headers.items() if k.lower().startswith("access-control"))
go("OPTIONS", {"Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": "x-api-key"})
go("GET", {"X-API-Key": os.environ["AIRFRAMES_API_KEY"].strip()})
s = "\n".join(out); print(s); open("atis-cors-report.txt", "w").write(s + "\n")
