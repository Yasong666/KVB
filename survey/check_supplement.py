import urllib.parse as p,json,subprocess,concurrent.futures,pathlib
titles=['CacheSlide: Unlocking','KVCOMM: Online','KVLink: Accelerating','DroidSpeak','InfoFlow KV','Adaptive KV Cache Reuse for Fast','Learning to Recompute for Efficient','KVSharer','PieBridge','RedKnot','Bidaw: Enhancing']
def get(title):
    url='https://api.openalex.org/works?'+p.urlencode({'filter':'title.search:'+title,'per_page':3,'select':'id,display_name,cited_by_count,doi'})
    try:
        x=json.loads(subprocess.check_output(['curl.exe','-fLsS','--max-time','35',url]))['results']
        print(title,[(a['display_name'][:48],a['cited_by_count']) for a in x],flush=True)
        return title,x
    except Exception as e: return title,{'error':str(e)}
with concurrent.futures.ThreadPoolExecutor(5) as ex: data=dict(ex.map(get,titles))
pathlib.Path(r'C:\KVB\survey\supplement-counts.json').write_text(json.dumps(data,indent=2),encoding='utf8')
