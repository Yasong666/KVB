# 跨块 KV 选择性重算文献核查

核查日为北京时间 2026-11-30。下表使用 OpenAlex 单个作品的 cited_by_count，同题不同版本不相加。A-citations.json 保存查询 URL 和原始条目，A-repos.json 保存 GitHub 接口与 README 的核查摘录。作者的性能数字均保留原基线；不同实验环境下的峰值没有统一排序意义。

|候选|引用|在线计算、实验结果与局限|代码与来源|
|---|---:|---|---|
|CacheBlend|469|浅层比较新旧 KV 值，选偏差较高的行继续算；支持逐层加载与融合。相对完整预填充，作者报告首 token 加速 2.2–3.3 倍。问题无关的浅层信号可能漏掉答案证据。|[论文](https://arxiv.org/abs/2405.16444) · [作者所指 LMCache](https://github.com/LMCache/LMCache) · [计数](https://openalex.org/W4408848702)|
|EPIC|121|LegoLink 在文档起始位置修复注意力汇聚，索引静态，无需运行请求相关的 top-k。作者报告相对论文所测系统最高 TTFT 加速 8 倍、吞吐 7 倍。文件内部若有强跨块依赖，固定窗口可能漏选；公开仓库自述以功能演示为目标。|[ICML 定稿及 Software](https://proceedings.mlr.press/v267/hu25j.html) · [作者代码](https://github.com/DerekHJH/epic) · [计数](https://openalex.org/W4404088579)|
|Cache-Craft|94|复用先前请求留下的上下文化块缓存，依据块间依赖和问题相关性决定修复量，配合淘汰与加载。生产负载连续批处理，相对前缀缓存吞吐 1.6 倍、端到端时延约一半。依赖缓存历史，单次预填充无法重现系统收益。|[Adobe](https://research.adobe.com/publication/cache-craft-managing-chunk-caches-for-efficient-retrieval-augmented-generation/) · [论文](https://arxiv.org/abs/2502.15734) 仅说明计划开源，本轮未核实作者实现 · [计数](https://openalex.org/W4411403197)|
|KVShare|70|以 2503.16525v2 为准，DHD 在预填充和解码两阶段选取高偏差 KV，并按缓存命中率调度。三种 7–9B 模型，相对全量重算 TTFT 最高加速 9.39 倍，吞吐 1.2 倍；调度收益须与算法耗时分开。|[v2 原文](https://arxiv.org/abs/2503.16525v2) · 未核实匹配作者代码；同名数据库和 KVSharer 均不匹配 · [计数](https://openalex.org/W4417092586)|
|ProphetKV|24|先通过问题探测获取多层注意力证据，再聚合选中的位置做第二遍修复；需计入探测的读 KV 成本。RULER、LongBench 实验，20% 重算下达到完整预填充得分的 96%–101%，这一比例是相对分数。|[论文](https://arxiv.org/abs/2602.02579) · [第三方 selector，ACache 适配版](https://github.com/sands-lab/ACache/blob/main/prophetkv_selector.py) · 未核实作者仓库 · [计数](https://openalex.org/W7127607560)|
|MEPIC|13|以块首页为重算单位，剩余页共享，位置变换融入注意力内核。相对其他 PIC 方案，作者报告 HBM 用量最高降至约一半，长输入最高约五分之一。优势针对并发请求共享，需页对齐与专用内核。|[论文](https://arxiv.org/abs/2512.16822) · 未核实作者仓库 · [计数](https://openalex.org/W4417531184)|
|QCFuse|6|用少数块锚点形成压缩视图，结合查询和关键层挑选重算行，以减少全层探测成本。在匹配质量的设置下，论文报告平均 prefill 相对全量加速 1.7 倍、相对 ProphetKV 1.5 倍。关键层选择与模型、任务有关。|[论文](https://arxiv.org/abs/2606.05875) · [作者仓库](https://github.com/uYanJX/QCFuse) · [计数](https://openalex.org/W7163638869)|
|RelaxKV|2|分别选择需修复的位置和重算时可读取的稀疏上下文，针对逐层需求分配资源。论文在 Qwen3-14B 的 5%–30% 锚点扫描中比较 ProphetKV，并在 16K/32K 评测；上下文范围也是控制变量。|[论文](https://arxiv.org/abs/2609.33503) · 未核实作者仓库 · [计数](https://openalex.org/W7214770294)|

严格同时要求切题、被引超过 20、有可访问的作者仓库，本轮确认 CacheBlend 与 EPIC。ProphetKV 有第三方代码，可作为附加实验，ACache 的代码服务于不同的推理架构，应验证与原算法一致性。QCFuse 公开实现可用于研究新方法，但目前引用数未达到门槛。另以 Fuser 检索到 ICLR 2026 Cache-to-Cache 的可学习跨模型投影器，研究对象不同，未将其计入。QCFuse 有相近标题的两条 OpenAlex 记录，表中按 2606.05875 的准确题名取其中一条。
