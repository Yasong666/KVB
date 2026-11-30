import concurrent.futures as cf,urllib.request as u,urllib.parse as p,json,pathlib
names=["CacheBlend","Cache-Craft: Managing Chunk-Caches","EPIC: Efficient Position-Independent","ProphetKV","RelaxKV","MEPIC: Memory Efficient Position Independent","KVShare: Efficient","QCFuse","Fuser:","FusionRAG"]
def fetch(n):
 url="https://api.openalex.org/works?"+p.urlencode({"filter":"title.search:"+n,"per_page":8,"select":"id,display_name,doi,cited_by_count"})
 try:
  d=json.load(u.urlopen(url,timeout=20));return n,{"url":url,"works":d["results"]}
 except Exception as e:return n,{"error":str(e)}
d=dict(cf.ThreadPoolExecutor(10).map(fetch,names));pathlib.Path(r"C:\KVB\survey\A-citations.json").write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding="utf-8")
for n,v in d.items():print(n,[(x['display_name'][:75],x['cited_by_count'],x['id']) for x in v.get('works',[])][:4],v.get('error',''))
