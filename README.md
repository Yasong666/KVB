# KVB · KV 缓存选择性重算

KVB 研究一个具体问题：在检索增强生成（RAG）中，把独立编码过的文档放进新的上下文后，能否只重算少量 token，就让模型的输出接近完整预填充？

项目以 CacheBlend 为起点，在同系列的 Qwen2.5-1.5B-Instruct 和 Qwen2.5-3B-Instruct 上做配对实验。每道题使用同一组文档和问题，比较原生完整预填充、直接拼接缓存、随机重算、按 V 偏差重算，以及自实现的 100% 重算。[阅读完整报告](survey/KVB-report.md) · [下载逐题结果与实验代码](survey/KVB-evidence.zip) · [CacheBlend 原论文](https://arxiv.org/abs/2405.16444)

**GLM‑5.4 实验方案。** 针对双循环和 128-token 局部窗口，比较按浅层偏差选连续块、散点修复和固定块首修复，给出窗口访问量测算、白盒验证步骤与验收指标。[阅读实验方案](survey/GLM-5.4-experiment-plan.md)

## 重算哪些位置

文档 B 单独预填充时看不到排在它前面的文档 A。把 B 的缓存移到正确的位置后，其深层表示仍可能缺少来自 A 的信息。原型先对全部位置计算一层因果注意力，在第二层比较每个文档位置的新旧 V 向量，按 L2 距离选出偏差最大的 12.5%。后续层仅更新入选位置和问题后缀，注意力仍可读取全部合法前缀位置。各段预计算使用已知的目标位置，实验未覆盖任意偏移下的落盘缓存重定位。

## 实验结果

在 WikiMQA 原顺序前 12 题上，按 V 偏差选择在两个模型上都比等预算随机选择更接近原生模型的首步预测。KL 按完整词表计算，越小表示分布越接近。

| 模型 | 随机重算平均 KL | 按偏差重算平均 KL | 偏差选择胜出题数 | 完整 / 按偏差预填充中位耗时 |
| --- | ---: | ---: | ---: | ---: |
| Qwen2.5-1.5B-Instruct | 0.630 | 0.238 | 11/12 | 78.4 / 51.4 ms |
| Qwen2.5-3B-Instruct | 0.525 | 0.154 | 12/12 | 418.2 / 348.2 ms |

- **质量。** 每题取前四段，每段最多 96 个 token。原序 12 题中只有 1 题的截断文档含标准答案字串。另选 6 道字串可见的题，使用聊天模板与短答指令；3B 的平均词级 F1 分别为完整预填充 0.667、随机重算 0.500、按偏差重算 0.667。两组题有交集，共产生 180 条“模型 × 题目 × 策略”记录。
- **设备和计时。** 使用 Windows 11、RTX 3060 Laptop 6 GiB、PyTorch 1.13.0、CUDA 11.7 和 Transformers 4.38.2。3B 约有 2.48 GiB 权重按需从主机调入。表中是每题单次测量的预填充耗时，不含分词、离线缓存构建和服务排队。
- **精度勘误。** 历史报告标注 FP16，归档代码中实际加载权重的语句指定了 BF16。逐题记录没有保存运行时 dtype，无法据此独立确认当次精度；引用结果时请保留这一限制。Colab 笔记本显式指定并检查 FP16，属于后续实验配置。

## 仓库导航

| 材料 | 内容 |
| --- | --- |
| [综合报告（Markdown）](survey/KVB-report.md) · [HTML 版](survey/KVB-report.html) | 12 篇被引超过 20 次的主研究，含算法、实现来源、适用范围、实验效果和限制。5 篇直接面向非前缀 RAG 缓存修复。 |
| [跨文档缓存调查](survey/A.md) · [系统与卸载调查](survey/B.md) | 两份独立调研原稿，综合报告在此基础上去重和交叉核对。 |
| [OpenAlex 快照 A](survey/A-citations.json) · [快照 B](survey/B-openalex.json) · [仓库核查](survey/repo-audit.json) | 引用计数及公开实现的可追溯记录。 |
| [实验证据包](survey/KVB-evidence.zip) | 四份逐题 JSONL、指标汇总、运行脚本、数据样本及模型来源清单。权重另行下载。 |
| [报告生成器](survey/build_report.py) | 从实验原始记录重新生成表格、Markdown 与 HTML。 |

## 复核与运行

**复核已发表的数字**只需 Python，不需要 GPU。克隆仓库后，在根目录运行以下命令。证据包解压后，四份原始记录位于 kvb-work/scale，每条记录含题号、策略、生成答案、KL、F1、计时和显存。

~~~sh
python -m zipfile -e survey/KVB-evidence.zip kvb-work
python -m json.tool kvb-work/scale/summary-paired.json
~~~

**重跑模型推理**时，先查看证据包内的 scale/README.md，并按 models/qwen15/source.json 或 models/qwen3/source.json 核对权重。下载脚本沿用原实验的 Windows 路径，改用其他工作目录时需调整。新的 GPU 实验优先使用 Colab；其实际 GPU 型号、软件版本、权重精度和驻留方式应随结果一起记录。[Colab 实验笔记本](https://colab.research.google.com/drive/17gJ26qfHAR30ptcrDJi7mCNjnLARLER2)
