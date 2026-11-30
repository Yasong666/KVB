from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import json,os
p=Path(r'C:\KVB')
out=Path(r'C:\Users\yasong\Documents\Codex\2026-11-30\wo\outputs')
out.mkdir(parents=True,exist_ok=True)
archive=p/'survey'/'KVB-evidence.zip'
files=['survey/A.md','survey/B.md','survey/A-citations.json','survey/A2-citations.json','survey/B-openalex.json','survey/additional-counts.json','survey/supplement-counts.json','survey/repo-audit.json','survey/KVB-report.md','survey/build_report.py','survey/survey-body.md','scale/run.py','scale/placement.py','scale/download.py','scale/README.md','scale/evidence.py','models/qwen15/source.json','models/qwen3/source.json','sources/revision.json','data/wikimqa_s_sample.json','scale/summary-paired.json']
with ZipFile(archive,'w',ZIP_DEFLATED) as z:
    for name in files: z.write(p/name,name)
    for path in sorted((p/'scale').glob('*.jsonl')): z.write(path,'scale/'+path.name)
    for path in sorted((p/'scale').glob('*-evidence.json')): z.write(path,'scale/'+path.name)
with ZipFile(archive) as z: assert z.testzip() is None
for name in ('KVB-report.html','KVB-evidence.zip'):
    target=out/name
    if not target.exists(): os.link(p/'survey'/name,target)
    assert target.samefile(p/'survey'/name)
html=(p/'survey/KVB-report.html').read_text(encoding='utf8')
assert html.count('<table>')==4
for s in ('CacheBlend','ProphetKV','3B','418.2','348.2','首步分布'): assert s in html,s
report=json.loads((p/'scale/summary-paired.json').read_bytes())
for model,v in report.items():
    print(model,v['ids'],v['delta_kl_wins'],[(k,round(v['metrics'][k]['f1'],3),round(v['metrics'][k]['kl'],4)) for k in ['full','random','delta']])
