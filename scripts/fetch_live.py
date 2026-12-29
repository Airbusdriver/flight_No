import os,json,urllib.request,urllib.parse,urllib.error,time
K=os.environ["DATAGOKR_KEY"].strip(); K=K if "%" in K else urllib.parse.quote(K,safe="")
B="https://apis.data.go.kr/B551178/flight-schedule"
def g(op,**q):
    for n in range(4):
        try:
            with urllib.request.urlopen(f"{B}/{op}?serviceKey={K}&"+urllib.parse.urlencode({"type":"json",**q}),timeout=30) as r: return r.status,r.read().decode("utf8","replace")
        except urllib.error.HTTPError as e: return e.code,e.read().decode("utf8","replace")
        except Exception as e: x=type(e).__name__; time.sleep(5)
    return 0,x
def show(*a): print(*[str(x).replace(K,"***") for x in a],flush=True)
for op in ("dom","int","intl","inter","international","dom-dutyfree","int-dutyfree"):
    s,t=g(op,pageNo=1,numOfRows=3); show("##",op,s,t[:1800])
for op in ("dom","int"):
    s,t=g(op,pageNo=1,numOfRows=3,schDate="20261230"); show("##date",op,s,t[:900])
    s,t=g(op,pageNo=1,numOfRows=3,schDate="20261230",schDeptCityCode="GMP"); show("##gmp",op,s,t[:900])
