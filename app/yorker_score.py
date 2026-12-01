"""Server-side live SCORE reader for the Live Sports Data API (score endpoint only).
The key stays in the YORKER_API_KEY environment variable and never reaches the browser.
Odds, bookmaker and session-line endpoints are deliberately never called."""
import json,os,re,threading,time,urllib.error,urllib.request
BASE=os.getenv("YORKER_BASE_URL","https://yorker99.com/feed-api/v1").rstrip("/")
TTL=float(os.getenv("YORKER_CACHE_SECONDS","20"))
_lock=threading.Lock();_cache={}
def _fetch(mid,key,part="score"):
    r=urllib.request.Request(BASE+"/matches/"+mid+"/"+part+("?limit=25" if part=="commentary" else ""),headers={"X-API-Key":key,"Accept":"application/json","User-Agent":"SH-PREDICTION/1.0"})
    try:
        with urllib.request.urlopen(r,timeout=10) as x:return x.status,json.loads(x.read(2_000_000))
    except urllib.error.HTTPError as e:
        try:return e.code,json.loads(e.read(100_000))
        except Exception:return e.code,{"error":"UPSTREAM_ERROR"}
    except Exception:return 503,{"error":"FEED_UNAVAILABLE"}
def shape(raw):
    d=raw.get("data") or {}
    teams=[{"name":t.get("name"),"short":t.get("short"),"batting":bool(t.get("batting")),"winner":bool(t.get("winner")),"innings":[{"score":i.get("score"),"overs":i.get("overs")} for i in t.get("innings") or []]} for t in d.get("teams") or []]
    n=d.get("now") or {}
    return {"match_id":d.get("match_id"),"state":d.get("state"),"status":d.get("status"),"pause":d.get("pause"),"toss":d.get("toss"),"format":d.get("format"),"teams":teams,
            "now":{k:n.get(k) for k in ("team","innings","runs","wickets","overs","run_rate","target","need","balls_left","required_rate")},
            "batters":[{k:b.get(k) for k in ("name","runs","balls","striker")} for b in d.get("batters") or []],
            "bowler":{k:(d.get("bowler") or {}).get(k) for k in ("name","overs","maidens","runs","wickets")},
            "this_over":d.get("this_over") or [],"last_overs":[{"over":o.get("over"),"runs":o.get("runs"),"balls":o.get("balls")} for o in d.get("last_overs") or []],
            "last_ball":d.get("last_ball"),"updated_at":d.get("updated_at"),"source":"Live Sports Data API (test key)"}
def score(mid):
    """Return (http_status, body). Only numeric match ids; cached so a busy page cannot burn the key's hit quota."""
    if not re.fullmatch(r"[0-9]{1,20}",str(mid)):return 400,{"error":"BAD_MATCH_ID"}
    allowed={x.strip() for x in os.getenv("YORKER_MATCH_IDS","36377690").split(",") if x.strip()}
    if str(mid) not in allowed:return 403,{"error":"MATCH_NOT_ENABLED","message":"This match is not enabled on this server."}
    key=os.getenv("YORKER_API_KEY","")
    if not key:return 503,{"error":"NOT_CONFIGURED","message":"Live score feed key is not set on the server."}
    now=time.time()
    with _lock:
        hit=_cache.get(mid)
        if hit and now-hit[0]<TTL:return hit[1],hit[2]
        st,raw=_fetch(mid,key)
        body=shape(raw) if st==200 else {"error":raw.get("error") or "UPSTREAM_ERROR","message":raw.get("message")}
        if st==200:body["quota"]=raw.get("quota")
        _cache[mid]=(now,st,body);return st,body

def _shape_lines(raw):
    d=raw.get("data") or {}
    out=[]
    for l in (d.get("commentary") or [])[:25]:
        x={k:l.get(k) for k in ("id","type","innings","over","text","score","value","runs","four","six","wicket","bowler","batter","team")}
        dm=l.get("dismissal") or {}
        if dm:x["dismissal"]={k:dm.get(k) for k in ("batter","how","bowler","fielder","runs","balls")}
        if l.get("type")=="over":x["bowler_figures"]=l.get("bowler_figures")
        out.append(x)
    return {"match_id":d.get("match_id"),"updated_at":d.get("updated_at"),"total":d.get("total"),"lines":out,"source":"Live Sports Data API (test key)"}
_ccache={}
def commentary(mid):
    """Newest lines first, cached longer than the score so the hit quota lasts."""
    if not re.fullmatch(r"[0-9]{1,20}",str(mid)):return 400,{"error":"BAD_MATCH_ID"}
    allowed={x.strip() for x in os.getenv("YORKER_MATCH_IDS","36377690").split(",") if x.strip()}
    if str(mid) not in allowed:return 403,{"error":"MATCH_NOT_ENABLED","message":"This match is not enabled on this server."}
    key=os.getenv("YORKER_API_KEY","")
    if not key:return 503,{"error":"NOT_CONFIGURED","message":"Live score feed key is not set on the server."}
    now=time.time()
    with _lock:
        hit=_ccache.get(mid)
        if hit and now-hit[0]<TTL*1.5:return hit[1],hit[2]
        st,raw=_fetch(mid,key,"commentary")
        body=_shape_lines(raw) if st==200 else {"error":raw.get("error") or "UPSTREAM_ERROR","message":raw.get("message")}
        _ccache[mid]=(now,st,body);return st,body
