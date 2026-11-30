# KV 缓存选择性重算：从跨文档修复到显存卸载

**研究问题**　独立预填充过的文档放进新的提示词后，哪些 KV 值值得重新计算？本报告合并两份独立调查，并以同系列 1.5B 和 3B 指令模型的本机实验检验其中一种选择规则。

## 摘要

本机完整跑通两个尺寸、两种取样与提示设置、五种缓存策略，共 180 条逐题策略记录。原顺序 12 题上，1.5B 的平均首步 KL 从等预算随机的 0.630 降到偏差选择的 0.238，3B 从 0.525 降到 0.154。两种模型的 100% 重算都逐题恢复了原生首步 logits。3B 的原生预填充中位数为 418 ms，偏差重算为 348 ms；其约 2.48 GiB 权重按需调入，搬运仍在关键路径上。

答案字串可见的 6 题上，3B 的平均答案 F1 分别为完整预填充 0.667、随机重算 0.500、偏差重算 0.667。小样本中均值持平；逐题正确性和更长上下文下的表现仍需独立验证。对当前项目，最有信息量的扩展是在相同输入和预算下加上 EPIC 的块边界与 ProphetKV 的问题相关选择，再观察哪些题上三种选择器分歧最大。

## 证据与纳入口径

主表的每篇论文均在 2026-11-30 北京时间查询到一条被引超过 20 次的 OpenAlex 作品记录。同一工作的预印本、会议版不相加。每项附论文、可读代码或实现状态、单条计数记录。公开仓库、第三方实现、作者承诺发布是三种不同的证据；许可信息以本次仓库接口返回值为准。作者报告的最大收益只对原负载与基线有效。两位调查者分别从跨块算法和内存/服务系统入手，按论文而非仓库名字去重。

## 跨块缓存为什么会失真

因果 Transformer 的文档 B 单独预填充时，其每个 token 都看不到未来会排在它前面的文档 A。标准固定频率 RoPE 的 key 可以由块内位置旋转到拼接位置；但旋转不能补出 B 的隐藏状态对 A 的依赖。即使 B 的 token ID 与原文逐字相同，深层 K、V 也可能有偏差。相同前缀缓存可作为精确参照，跨前缀复用需要衡量近似误差。[CacheBlend 正式论文](https://www.microsoft.com/en-us/research/wp-content/uploads/2024/09/eurosys25-final999.pdf)

工程上要分别决定三件事：怎样为位置打分、哪些行继续前向、被选中的 query 能读哪些 key。以原始位置施加因果掩码，保留全部合法旧 KV 供读取，只对选中位置写回。新问题 token 必须单列，它们是首次计算。选择 12.5% 文档行并不等于总预填充计算量只剩 12.5%，还要加上检查层、选择器、问题和读写成本。[CacheBlend 作者代码](https://github.com/YaoJiayi/CacheBlend/blob/55ad02675939f783a38d579393527d218a7fd581/vllm_blend/vllm/attention/backends/xformers.py#L201-L219)

## 针对非前缀 RAG 的五篇核心论文

|论文与被引次数|重算位置怎样确定|实现可得性|最适合检验的假设|
|---|---|---|---|
|CacheBlend · 469|用浅层新旧 V 的偏差选择文档行|作者原型、LMCache|浅层局部失真是否预示深层失真|
|EPIC · 121|修复每个文档开头的固定位置|作者功能演示|主要误差是否集中在块边界|
|Cache-Craft · 94|利用块的历史前缀、块间影响与当前请求决定修复|第三方独立实现|历史缓存和文档次序能否帮助分配预算|
|KVShare · 70|根据偏差与命中状态动态修复|未确认匹配原论文的作者实现|多租户调度与修复的联合收益|
|ProphetKV · 24|用当前问题探测多层注意力，再选择修复位置|第三方选择器|答案相关位置是否比高偏差位置更值得修复|

### CacheBlend：按当前上下文下的 KV 偏差选行

离线保存各文档的逐层缓存。在线将缓存与位置对齐，在检查层为候选文档行计算新 V。作者原型将每个位置的新旧 V 差平方对 KV 头与头维求和，取 top-k，再按原位置排序并加上未缓存后缀。后续层只更新这些行。其优势是能在请求时发现文档内部的异常位置，并能把逐层缓存读取与重算重叠。代价包括首层计算、散列行的读写和数据传输；高偏差也可能出现在与答案无关的位置。作者在其模型、负载与优化系统上报告，相对完整预填充，首 token 延迟加速 2.2–3.3 倍、吞吐提升至 2.8–5 倍。对应本机实验是下文的“按偏差”行。[论文](https://www.microsoft.com/en-us/research/wp-content/uploads/2024/09/eurosys25-final999.pdf) · [作者原型](https://github.com/YaoJiayi/CacheBlend) · [LMCache](https://github.com/LMCache/LMCache) · [被引记录](https://openalex.org/W4408848702)

### EPIC：固定修复文档开头

单独编码每个文档时，文档开头容易吸收过多注意力。LegoLink 在拼接阶段重新计算各块开头的一组 token，让这些位置能够看到真实前文，其余位置复用。选区只依赖边界，便于预生成索引和连续访存，适合重复文档或可组合的 few-shot 示例。若答案位于块中部并依赖前一文档，固定窗口没有请求相关信号来扩大修复范围。作者报告相对所测服务系统最高 8 倍 TTFT 加速、7 倍吞吐；公开仓库目标是逻辑验证，不能直接把演示代码的耗时当作论文端到端结果。[ICML 论文](https://proceedings.mlr.press/v267/hu25j.html) · [作者实现](https://github.com/DerekHJH/epic) · [被引记录](https://openalex.org/W4404088579)

### Cache-Craft：利用块缓存的生成历史

相同文档块可以来自此前不同前缀。系统维护上下文化块缓存，先由前缀重叠和块间依赖估计每块的修复比例，按块长换算为行数，优先更新与前文注意力交互较强的位置，并依据当前问题调整修复工作，并联合安排加载和淘汰。优势是热门文档的历史计算能跨请求积累；首次访问、缓存历史单一或文档顺序经常改变时，这种优势会下降。在 LLaMA-3-8B 与 70B 上测试；生产负载连续批处理下，相对前缀缓存，作者报告吞吐约 1.6 倍，端到端延迟约减半。第三方仓库提供块哈希、完整重算和前缀缓存等对照。GitHub 接口未识别该第三方仓库的许可证，且它与作者系统的性能需分别验证。[原文](https://arxiv.org/abs/2502.15734) · [作者项目介绍](https://research.adobe.com/publication/cache-craft-managing-chunk-caches-for-efficient-retrieval-augmented-generation/) · [第三方实现](https://github.com/WhybeBubble/cachecraft-reproduction) · [被引记录](https://openalex.org/W4411403197)

### KVShare：把偏差修复与服务调度联动

本文采用 arXiv v2 描述的 DHD，在预填充与解码阶段考虑高偏差位置，并用缓存命中状态安排多租户请求。适用于重复内容与并发请求同时存在的服务。优点是可随请求状态调整修复；局限是只有把命中率、排队时间和前向时间分开，才能判断效果来自哪一部分。作者在三种 7–9B 模型上报告，相对完整重算，TTFT 最高加速 9.39 倍，吞吐约 1.2 倍。本次未确认与该论文匹配的作者代码；同名项目及跨层共享的 KVSharer 不能作为本项的实现证据。[论文 v2](https://arxiv.org/abs/2503.16525v2) · [被引记录](https://openalex.org/W4417092586)

### ProphetKV：根据问题分配修复预算

相同的文档集合可以回答不同的问题。ProphetKV 先让查询探测拼接缓存，聚合多层注意力，优先刷新当前问题依赖的位置，再执行修复前向。它能发现文档中部的任务相关位置；当问题探测必须读取长上下文或提取注意力矩阵时，选择开销也会增加。RULER 与 LongBench 上，20% 的预算达到完整预填充分数的 96%–101%，这是相对分数，不能解释成准确率百分点。ACache 提供可读的第三方选择器，便于移植打分逻辑；选择器自身无法复现原系统。[ICML 论文](https://proceedings.mlr.press/v306/wang26y.html) · [第三方选择器](https://github.com/sands-lab/ACache/blob/main/prophetkv_selector.py) · [被引记录](https://openalex.org/W7127607560)

## 有公开实现的相关方案：重算粒度决定能否横向比较

|论文 · 被引次数|实现方法与适用范围|优势与局限|原论文效果与材料|
|---|---|---|---|
|KVLink · 109|独立文档的 KV 重定位后，在线计算训练过的连接 token，把不同块的信息交给查询；训练时用混合数据微调。|同样针对非前缀 RAG，但更新的是新连接位置而非选择原文行。需训练及匹配的模型权重，适合作为可训练方案的对照。|相对标准推理，作者报告 TTFT 最高降低 96%。[NeurIPS 论文](https://proceedings.neurips.cc/paper_files/paper/2025/hash/c217d123885341853cecbdd2be809983-Abstract-Conference.html) · [作者代码](https://github.com/UCSB-NLP-Chang/KVLink) · [计数](https://openalex.org/W4414836780)|
|KVCOMM · 89|多 agent 共享段落，保存不同前缀下的 KV 偏移作为锚点；匹配时校正缓存，缺乏可靠锚点时计算实际 KV 并补充锚点。|对反复出现的上下文有效；冷启动和锚点失配要另测。适合作段级决策对照。|多任务复用率超过 70%；5 个全连接 agent 的特定设置中预填充最高加速 7.8 倍。[论文](https://papers.nips.cc/paper_files/paper/2025/file/1a074a28c3a6f2056562d00649ae6416-Paper-Conference.pdf) · [作者代码](https://github.com/FastMAS/KVCOMM) · [计数](https://openalex.org/W4415273654)|
|DroidSpeak · 62|对同架构微调模型对离线剖析，找出接收方必须重新计算的层组；其他层复用发送方缓存，层计算与传输可流水化。|不必全面重跑长前缀；需要相容的模型和按模型对校准。1.5B 与 3B 之间不能据此直接交换缓存。|NSDI 正式版相对完全不跨模型共享，TTFT 最高约 3.1 倍、吞吐最高 4 倍。第三方只验证了单进程机制。计数来自预印本。[正式版](https://www.usenix.org/conference/nsdi26/presentation/liu-yuhan) · [第三方实现与验证](https://knlp.io/droidspeak.html) · [计数](https://openalex.org/W4404432441)|
|KVPR · 38|CPU 存历史激活和部分 KV；按 I/O 与算力划分工作，一部分 KV 直接传，另一部分由 GPU 从激活重建。|可降低 PCIe 压力且无需故意改变上下文语义；需要额外激活、剖析和重叠调度。适合显存紧张的解码。|对所测缓存卸载方案，解码延迟最多降低 35.8%，吞吐最多提升 46.2%。本机实验卸载的是权重，机制不同。[ACL 论文](https://aclanthology.org/2025.findings-acl.997/) · [作者代码](https://github.com/chaoyij/KVPR) · [计数](https://openalex.org/W4412887830)|
|ShadowKV · 188|预填充生成低秩 key 表示并将大部分 value 卸载。解码按 query 与块代表特征挑块，重建所需 key、调入对应 value。|减少长上下文解码的 KV 带宽和 GPU 常驻量；有分解、索引、近似和专用内核成本。不能补回跨文档缺失的隐藏状态。|A100 上作者报告可用 batch 最大提高到 6 倍、吞吐最高 3.04 倍，评估含 RULER 和 LongBench。[ICML 论文](https://proceedings.mlr.press/v267/sun25b.html) · [作者代码](https://github.com/ByteDance-Seed/ShadowKV) · [计数](https://openalex.org/W4404340748)|
|dKV-Cache · 215|在双向扩散语言模型的多次去噪中延迟缓存已解码位置，按版本和更新范围重算仍在变化的位置。|无需每步全量刷新；激进窗口降低计算但可能降低质量。适用于 LLaDA、Dream 等扩散模型，不能直接装入因果 Qwen2.5。|论文两种策略在所测负载上推理加速 2–10 倍；高端值伴随更激进的缓存。[NeurIPS 论文](https://papers.nips.cc/paper_files/paper/2025/hash/db0ee27cb50dd9087b133f6e7d28a90e-Abstract-Conference.html) · [作者代码](https://github.com/horseee/dKV-Cache) · [计数](https://openalex.org/W4415329327)|
|CacheGen · 466|通常压缩、传输并解码分段 KV，带宽差时可改传文本、在本地重算。|对网络受限的预填充有价值；压缩和回退效果依赖带宽，不能解释 token 选择器的收益。|作者报告缓存体积缩小 3.5–4.3 倍，上下文加载和处理加速 3.2–3.7 倍。[论文](https://arxiv.org/abs/2310.07240) · [作者代码](https://github.com/UChi-JCL/CacheGen) · [计数](https://openalex.org/W4401176373)|

十二项主研究均超过引用门槛。其中五项直接讨论非前缀 RAG 的修复，核实到两项作者实现、一项第三方复现和一项第三方选择器，一项未找到匹配代码。其余七项分别覆盖段、层、I/O 与扩散步等粒度。有些代码仓库的 GitHub API 未返回 SPDX 许可标识；这里将其记作公开可读代码。已核实 LMCache、EPIC、ACache、ShadowKV 的仓库标识为 Apache-2.0。

## 两份调查的共同结论与分歧

跨块调查关注“重算哪里能恢复答案”，服务系统调查关注“重算何时比加载便宜”。二者都需要同一组原生全量输出作校验，但性能分母不同。在单卡 RAG 上可以同预算比较随机、EPIC 边界、CacheBlend 偏差和 ProphetKV 查询相关四类选择；KVPR 应单独测卸载路径的传输与重建，DroidSpeak 应使用同架构模型对。把这些论文的最大加速倍数按大小排名没有实验意义。

两条调查线都命中了 ProphetKV。论文中依赖完整前向的理想选择器适合给出研究上界，在线实现必须使用可获得的查询特征并计入探测开销。原作者仓库缺失时，能够阅读第三方实现与能够复现原作者性能是两项不同证据。权重卸载和 KV 卸载也应分别记录；本机 3B 实验检验的是前者。[ProphetKV](https://arxiv.org/abs/2602.02579) · [KVPR](https://aclanthology.org/2025.findings-acl.997/)

近期 QCFuse 的公开实现通过压缩文档视图降低查询探测成本，值得用来检验“同等质量下选择器本身耗时多少”。快照中的 6 次被引没有达到主表门槛。系统方向的 InferCept 则在工具等待期间选择保留、换出或恢复时重算请求，属于请求级调度；其收益不能直接用于解释文档位置的选择。[QCFuse 论文](https://arxiv.org/abs/2606.05875) · [QCFuse 代码](https://github.com/uYanJX/QCFuse) · [InferCept 论文](https://proceedings.mlr.press/v235/abhyankar24a.html) · [InferCept 代码](https://github.com/WukLab/InferCept)
