import subprocess,json,concurrent.futures
from pathlib import Path
from urllib.parse import urlencode
d=Path(__file__).resolve().parent
def get(url):
    return json.loads(subprocess.check_output(['curl.exe','-fLsS','--max-time','35',url]))
def repo(name):
    try:
        data=get('https://api.github.com/repos/'+name)
        return name,dict(url=data['html_url'],branch=data['default_branch'],license=(data.get('license') or {}).get('spdx_id'))
    except Exception as e: return name,dict(error=str(e))
names=['LMCache/LMCache','DerekHJH/epic','sands-lab/ACache','WhybeBubble/cachecraft-reproduction','FastMAS/KVCOMM','chaoyij/KVPR','ByteDance-Seed/ShadowKV','horseee/dKV-Cache','UChi-JCL/CacheGen','SJTU-Storage-Lab/CacheSlide']
with concurrent.futures.ThreadPoolExecutor(6) as ex: repos=dict(ex.map(repo,names))
(d/'repo-audit.json').write_text(json.dumps(repos,indent=2),encoding='utf8')
print(repos)
works={}
for term in ['ShadowKV: KV Cache','dKV-Cache: The Cache','Fast State Restoration in LLM Serving']:
    works[term]=get('https://api.openalex.org/works?'+urlencode({'filter':'title.search:'+term,'per_page':3,'select':'id,display_name,doi,cited_by_count'}))['results']
(d/'additional-counts.json').write_text(json.dumps(works,indent=2),encoding='utf8')
print(works)
