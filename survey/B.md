# 专题 B · 哪些系统真的重算 KV

检索日 2026-11-30。下列数字为作者实验。OpenAlex 的单条 work 引用数在 B-openalex.json 中留档，未把预印本与正式版相加。FastServe 的引用数对应旧题名记录，性能取 NSDI 版本。

| 工作与引用 | 重算触发条件、粒度和适用范围 | 作者测得的指标与基线 | 原始资料 |
|---|---|---|---|
| KVPR，38 | 解码时，CPU 向 GPU 传一部分历史激活，由 GPU 精确重建部分 KV；同时传剩余 KV。Profiler 按 PCIe 带宽、计算与输入确定比例。可借鉴计算传输重叠。 | 对论文所测先进卸载方案，解码延迟最多降 35.8%，吞吐最多升 46.2%。 | [ACL](https://aclanthology.org/2025.findings-acl.997/) · [代码](https://github.com/chaoyij/KVPR) |
| InferCept，110 | 工具调用中断生成，按预估等待时间和资源在保留、换出、丢弃重算间选择；恢复时沿原上下文重新前向。 | 论文测得重复计算占原始前向时间的 37–40%，优化后服务吞吐为既有系统的 1.6–2×。 | [ICML](https://proceedings.mlr.press/v235/abhyankar24a.html) · [代码](https://github.com/WukLab/InferCept) |
| vLLM / PagedAttention，11598 | KV 块不足时可抢占请求，恢复时重新处理已丢弃的历史；V1 默认重算抢占。KV 分页是另一项内存管理机制。 | 论文整套系统在相同延迟下相对 FasterTransformer、Orca 等有 2–4× 吞吐，作者未将该收益单独归因给抢占重算。 | [论文](https://arxiv.org/abs/2309.06180) · [代码](https://github.com/vllm-project/vllm) · [运行文档](https://docs.vllm.ai/en/stable/configuration/optimization/) |
| CacheGen，466 | 网络带宽波动时分段选择压缩等级，低带宽可退回传文本、本地重算；通常路径是编码、传输、解码已有 KV。 | 对其他 KV 复用系统，缓存体积小 3.5–4.3 倍，上下文读取与处理总延迟加速 3.2–3.7×。 | [论文](https://arxiv.org/abs/2310.07240) · [代码与评估脚本](https://github.com/UChi-JCL/CacheGen) |
| FastServe，367 | 每生成一个输出 token 可抢占，调度器配合中间状态卸载和预取。这里的 token 粒度指抢占时机。 | NSDI 版本报告相比 vLLM 最高 6.1× 吞吐。使用同一版本的基线与指标比较。 | [NSDI](https://www.usenix.org/system/files/conference/nsdi26/nsdi26spring_wu-bingyang_prepub.pdf) · [代码](https://github.com/LLMServe/FastServe) |
| DéjàVu，101 | KV 流式搬运支持预填充与解码拆分、微批换入换出和状态复制；容错的主要收益来自保留进度，免去失败后的重复前向。 | 无故障、流水线并行设置下，相比 FasterTransformer 最高 2× 吞吐。 | [ICML](https://proceedings.mlr.press/v235/strati24a.html) · [代码](https://github.com/msr-fiddle/dejavu) |
| RAGCache，325 | 用知识树记录有序文档前缀的中间状态，GPU 和主存分层缓存，未命中后缀按正常因果前向计算，动态重叠检索与推理。 | 相比 vLLM + Faiss，TTFT 最多加速 4×，吞吐最多增加至 2.1×。原作者仓库未核实。 | [论文](https://arxiv.org/abs/2404.12457) |
| ALISA，102 | 面向资源受限的解码，通过稀疏窗口注意力选重要 token，三阶段调度在缓存和重算之间分配工作。 | 单 GPU–CPU 环境，相比 FlexGen 和 vLLM 吞吐最高分别为 3×、1.9×。原作者仓库未核实。 | [ISCA](https://ieeexplore.ieee.org/abstract/document/10609626) |
| ProphetKV，24 | 直接的跨块选择性重算。两阶段融合多层查询注意力，优先修复和当前问题相关的文档 token。论文另列需要完整前向的理想选择器，仅适合计算参照上界。 | 20% 重算下准确度为完整预填充的 96–101%；这个范围是相对值。公开仓库归属有待核实。 | [ICML](https://proceedings.mlr.press/v306/wang26y.html) · [附录 F](https://arxiv.org/html/2602.02579v1) |

## 新近直接方法

KVFocus（2026-11-26 首发）在一个检查层用“缓存偏差 × 后缀分配的注意力质量”对文档 token 排序，后续层重算最高风险的位置。作者在三个 7B/8B 模型和七个数据集上，相对完整重算报告平均 TTFT 加速 2.22×、质量下降 18%。可用同一个检查层对比仅按偏差排序和加入后缀注意力两种方法，并分别计入计算 query attention 的代价。此次未核实作者仓库和引用达标情况。[预印本](https://arxiv.org/abs/2611.36349)

## 引用数复核

各记录可直接查询 OpenAlex 的 cited_by_count。记录分别为 [KVPR](https://openalex.org/W4412887830)、[InferCept](https://openalex.org/W4391591762)、[vLLM](https://openalex.org/W4387321091)、[CacheGen](https://openalex.org/W4401176373)、[FastServe 预印本](https://openalex.org/W4376167141)、[DéjàVu](https://openalex.org/W4392488876)、[RAGCache](https://openalex.org/W4414371540)、[ALISA](https://openalex.org/W4401211590)、[ProphetKV](https://openalex.org/W7127607560)。其中前六项均已找到公开代码；用于算法对照时，分开画解码吞吐、上下文加载延迟和查询级 TTFT，跨场景倍数不能互换。
