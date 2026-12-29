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
N=int(os.environ.get("N","100"))
def show(*a): print(*[str(x).replace(K,"***") for x in a],flush=True)

for n in (100,200,300,500,999):
    s,x=g("dom",pageNo=1,numOfRows=n,schDate="20261230"); show("SIZE",n,s,len(x),x[:160].replace("\n"," "))
from collections import Counter
W=["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]
for op,p in (("dom","domestic"),("int","international")):
    for day,wd in (("20261230","Wed"),("20270102","Sat")):
        A=[];pg=1
        while True:
            s,x=g(op,pageNo=pg,numOfRows=N,schDate=day)
            try: b=json.loads(x)["response"]["body"]
            except Exception: show("ERR",s,x[:300]); raise SystemExit
            i=b.get("items") or {}; i=i.get("item") or [] if isinstance(i,dict) else i
            i=[i] if isinstance(i,dict) else i
            A+=i; 
            if not i or len(A)>=b["totalCount"]: break
            pg+=1
        iso=f"{day[:4]}-{day[4:6]}-{day[6:]}"
        show("##",op,day,"total",b["totalCount"],"got",len(A),"pages",pg,"pagesize",b["numOfRows"])
        show("in-range",sum(r[p+"Stdate"][:10]<=iso<=r[p+"Eddate"][:10] for r in A),"weekdayY",sum(r[p+wd]=="Y" for r in A))
        show("purpose",Counter(r["flightPurpose"] for r in A)); show("codes",Counter((r.get("startcityCode") or r.get("cityCode")) for r in A).most_common(20))
        show("carriers",Counter(r[p+"Num"][:2] for r in A).most_common(40))
        if op=="int": show("io",Counter((r["internationalIoType"],r["cityCode"]) for r in A).most_common(40))
        if day=="20261230":
            for r in [r for r in A if (r.get("cityCode")or"")!="ICN"][:45 if op=="int" else 12]:
                show("ROW",r[p+"Num"],r.get("internationalIoType"),r.get("startcityCode")or r.get("cityCode"),r.get("arrivalcityCode")or r.get("airportCode"),r.get("internationalTime")or r.get("domesticStartTime"),r["flightPurpose"],r["airlineKorean"],r[p+"Stdate"][:10],r[p+"Eddate"][:10])
            show("NOCODE",[r for r in A if not (r.get("startcityCode") or r.get("cityCode")) or not (r.get("arrivalcityCode") or r.get("airportCode"))][:3])
            show("ODDNUM",[r[p+"Num"] for r in A if not __import__("re").fullmatch(r"[A-Z0-9]{2}\d{1,4}",r[p+"Num"] or "")][:20])
