import re, feedparser
from urllib.parse import quote
from .config import C
def clean(s): return re.sub(r"\s+"," ",re.sub(r"<[^>]+>"," ",s or "")).strip()
def trends_rss():
    url = f"https://trends.google.com/trending/rss?geo={quote(C['geo'])}"
    feed = feedparser.parse(url)
    return [{"topic":clean(e.get("title","")), "url":e.get("link",""), "source":"Google Trends RSS"}
            for e in feed.entries[:30] if clean(e.get("title",""))]
def custom_rss(url):
    f=feedparser.parse(url)
    return [{"topic":clean(e.get("title","")), "url":e.get("link",""), "source":url}
            for e in f.entries[:20] if clean(e.get("title",""))]
def discover():
    rows=trends_rss()
    for u in C["feeds"]: rows += custom_rss(u)
    seen=set(); out=[]
    for r in rows:
        k=r["topic"].casefold()
        if k and k not in seen: seen.add(k); out.append(r)
    return out
def score(r):
    t=r["topic"]; s=45
    if "google trends" in r["source"].lower(): s+=25
    if len(t.split())<=7: s+=8
    if re.search(r"\d|پاکستان|دنیا|سائنس|ٹیکنالوجی",t,re.I): s+=7
    if len(t)>100: s-=15
    return max(0,min(100,s))
def ranked():
    rows=discover()
    for r in rows: r["score"]=score(r)
    return sorted(rows,key=lambda x:x["score"],reverse=True)
