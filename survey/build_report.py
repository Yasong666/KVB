"""Build the integrated report from verified paired JSONL files."""
import json
import math
import sys
from collections import Counter
from pathlib import Path
from statistics import mean,median
root = Path(__file__).resolve().parents[1]
folder=root/'survey'
sys.path.insert(0,str(folder/'render-deps'))
import markdown

labels={'full':'HF 完整预填充','reuse':'直接拼接','random':'随机 12.5%','delta':'按 V 偏差 12.5%','all':'自实现 100%'}
names={'qwen15':'1.5B','qwen3':'3B'}
def read(key, suffix, n):
    rows=[json.loads(l) for l in (root/'scale'/(key+suffix+'.jsonl')).read_text(encoding='utf8').splitlines()]
    counts=Counter((r['case'],r['policy']) for r in rows)
    assert len(rows)==5*n and all(v==1 for v in counts.values())
    cases=sorted({r['case'] for r in rows})
    assert len(cases)==n and all((i,p) in counts for i in cases for p in labels)
    assert all(math.isfinite(r[k]) for r in rows for k in ('prefill_ms','kl','f1','peak_mib'))
    return {p:sorted([r for r in rows if r['policy']==p],key=lambda r:r['case']) for p in labels}
def stats(g):
    return dict(kl=max(0,mean(r['kl'] for r in g)), f1=mean(r['f1'] for r in g),
        em=sum(r['em'] for r in g),top=sum(r['top1'] for r in g),greedy=sum(r['greedy_match'] for r in g),
        ms=median(r['prefill_ms'] for r in g),peak=max(r['peak_mib'] for r in g))
body=(folder/'survey-body.md').read_text(encoding='utf-8-sig')
sections=[body, '''
## 本机双模型实验

硬件为 RTX 3060 Laptop 6 GiB、i7-12700H、系统可见内存 15.7 GiB，Windows 11。PyTorch 1.13.0、CUDA 11.7、Transformers 4.38.2，使用同一系列 Qwen2.5 Instruct 发布权重，加载为 FP16，关闭 TF32。充值或云 GPU 均未使用。原始权重文件逐个校验 ModelScope 的 SHA-256。快照见各模型目录的 source.json。[1.5B 模型卡](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct) · [3B 模型卡](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct)

模型权重通过 safetensors 内存映射读取。预算内权重常驻显卡，溢出部分在相应投影运算前调入显卡，运算后释放引用。因此 3B 的墙钟耗时包含权重搬运与格式转换，不代表大显存卡上的原生速度。这里没有测量 Windows 驱动自动共享显存的流量。

每题使用作者仓库 WikiMQA 的真实文档与标准答案。取前四段，每段保留前 96 个模型 token。离线为各段独立建 KV，预先给定它在当前提示中的全局 RoPE 位置。第一层在全部位置计算因果注意力；第二层根据新旧 V 在头维和特征维的 L2 距离选取 12.5% 的缓存位置，此后只更新入选位置及完整问题后缀。随机对照以题号为种子、使用同样预算。原生完整前向单独提供参考；100% 重算检查我们的代码路径。对每种策略贪心生成，最多 12 token，遇到换行或 EOS 停止。[数据与作者代码](https://github.com/YaoJiayi/CacheBlend/tree/55ad02675939f783a38d579393527d218a7fd581/inputs)

计量口径：KL 为首个生成位置完整词表上 KL(原生分布 ‖ 近似分布)，越低越好。EM 是答案归一化后完全匹配的题数；F1 是逐题与最佳标准答案的词重叠分数再取均值。预填充耗时在 CUDA 同步后测量，包含在线选行和调入权重，不含分词、离线建缓存、服务排队及后续解码；固定顺序每题一次，应作为单机观测。峰值是 PyTorch 已分配显存，含常驻权重，排除驱动和其他进程。''']
summary={}
for suffix,n,title in [('',12,'原顺序前 12 题'),('_covered_chat',6,'答案字串可见的 6 题诊断')]:
    sections.append('### '+title)
    if suffix:
        sections.append('取样按数据顺序，检查标准答案是否经归一化后出现在截断文本中；只用这个条件选题，不把标准答案写入提示。对该子集使用 Qwen 聊天模板和短答指令，模板开头也计入第一块缓存预算。子集和提示同时改变，不能与前一组作因果比较；字串出现也不能保证多跳证据齐全。')
    else:
        sections.append('保持原先的 Question/Answer 提示和题序。取两个 tokenizer 分别检查，12 题都只有 1 题的截断文档出现标准答案字串。该组适合比较输出分布保真度，用于估计完整问答质量的能力有限。')
    sections.append('|模型|策略|平均 KL ↓|首 token 相同|整段 token 相同|EM 题数|平均 F1 ↑|预填充中位 ms|峰值 MiB|\n|---|---|---:|---:|---:|---:|---:|---:|---:|')
    cohort_ids=None
    notes=[]
    for key,model in names.items():
        groups=read(key,suffix,n)
        ids=[r['case'] for r in groups['full']]
        if cohort_ids is not None: assert ids==cohort_ids
        cohort_ids=ids
        result={p:stats(g) for p,g in groups.items()}
        lines=[]
        for p,s in result.items():
            lines.append(f"|{model}|{labels[p]}|{s['kl']:.5f}|{s['top']}/{n}|{s['greedy']}/{n}|{s['em']}/{n}|{s['f1']:.3f}|{s['ms']:.1f}|{s['peak']:.0f}|")
        sections[-1]+='\n'+'\n'.join(lines)
        better=sum(a['kl']<b['kl'] for a,b in zip(groups['delta'],groups['random']))
        fullerr=max(r['max_logit_difference'] for r in groups['all'])
        first=groups['full'][0]
        notes.append(f"{model} 的偏差选择在 {better}/{n} 题上比随机选择更接近原生首步分布。100% 重算的首步最大 logit 绝对差为 {fullerr:.5g}。常驻/流式权重约 {first['resident_mib']:.0f}/{first['streamed_mib']:.0f} MiB。")
        summary[key+suffix]=dict(metrics=result,ids=ids,delta_kl_wins=better,max_all_logit_error=fullerr,resident_mib=first['resident_mib'],streamed_mib=first['streamed_mib'])
    sections.extend(['数据文件零基题号为 '+', '.join(map(str,cohort_ids))+'。',*notes])
sections.append('''
## 从结果到下一轮设计

首步分布偏差衡量算法有没有保留原生模型的行为；标准答案 F1 衡量这个行为对具体问题是否正确。两者可以反向变化。原生参考逐步重跑完整前缀，自实现路径按增量 KV 解码，FP16 计算顺序存在差异；即使首步 logits 相等，后续贪心序列仍可能分叉。100% 行是解释整段一致率的参照。

如要建立可发表的质量与速度结论，优先扩大天然包含证据的样本量并覆盖完整检索上下文，冻结数据划分及提示；所有选择器使用相同的端到端预算和解码实现。先在显存可全驻的 1.5B 上比较随机、边界、V 偏差和查询相关四种打分，报告各题配对差、不同块长和乱序敏感性。随后在 3B 单独控制权重驻留与 KV 驻留，重复测量并拆出权重传输、KV 加载、选择和计算时间。当前表格支持该输入和运行路径上的观测，不支持宣称复现论文吞吐倍数。

## 可复核材料

项目根目录为 C:/KVB。两份原始调查保存在 survey/A.md 和 survey/B.md，OpenAlex 与仓库证据存入 survey 下的 JSON。模型目录为 models/qwen15 和 models/qwen3，实验代码位于 scale/run.py 和 scale/placement.py。四个 JSONL 记录题号、问题、标准答案、输出、分数和计时；scale/summary-paired.json 保存本报告的配对汇总。原 CPU 随机权重实验未参与本报告统计。''')
text='\n\n'.join(sections).replace('充值或云 GPU 均未使用。','')
(root/'scale'/'summary-paired.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
(folder/'KVB-report.md').write_text(text,encoding='utf8')
html=markdown.markdown(text,extensions=['tables','toc'])
css='body{font:16px/1.75 system-ui,"Microsoft YaHei",sans-serif;color:#203039;max-width:1120px;margin:40px auto;padding:0 28px}h1,h2,h3{line-height:1.35;color:#153c54}h2{margin-top:2.5em;border-bottom:2px solid #a4bec9;padding-bottom:.4em}h3{margin-top:1.8em}a{color:#07567a}table{border-collapse:collapse;width:100%;font-size:14px}td,th{padding:8px;border:1px solid #c6d5dc;vertical-align:top}th{background:#e8f1f4}tr:nth-child(even){background:#f6f9fa}@media print{body{margin:0;font-size:10pt}thead{display:table-header-group}tr{break-inside:avoid}h2,h3{break-after:avoid}}'
(folder/'KVB-report.html').write_text('<!DOCTYPE html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>KV 选择性重算文献与实验报告</title><style>'+css+'</style><main>'+html+'</main></html>',encoding='utf8')
