# CF1：新增事件的分量证据复用实验

承接 PC1 与跨轮宿主阶段。PC1 要求完整事件集合不变，主要用于确认推进；CF1 允许新事件加入后继续使用未改变分量的 SAFE 证据，受影响／合并分量重算。没有改变 HC1-S1 的标签标准，也没有接入日常插件。

阅读入口：[本轮报告](../../study/research-progress-2026-11-27-components.md)、[条件与实验方案](PROTOCOL.md)、[无缓存对照修正](CORRECTION.md)。这是一般分量缓存的受限实现／基线，尚不作为已确认论文创新。

| 文件 | 职责 |
|---|---|
| [cf_cache.py](cf_cache.py) | 全引用／原子写集的闭合分量、类型保真证据键、局部复用、完整回退 |
| [fixtures.py](fixtures.py) | 固定48增长流、144个上下文／结构变形，不按结果筛选 |
| [shared.py](shared.py) | 冻结基线导入和输入／源码记录 |
| [run.py](run.py) | 独立参照、六模式验证、四项专项、计时及配对分析 |
| [audit_delivery.py](audit_delivery.py) | 输入／源代码／逐例状态／计时顺序与比值／旧交付核验 |

候选每次仍全局检查元数据和初态。局部证据键包括完整局部事件、原始 base／parent、生成视图、因果／执行可达关系和历史角色；不能仅凭当前最终状态相同来复用。select 未选分支与零权重边参与结构连接，一次操作的多目标写集不拆开。任何局部非 SAFE 都回退完整分类器，保持标签优先级；命中不代表整个查询免检。

## 结果入口与口径

最终结果使用 [validated-fair](../../results/component-reuse-v1/2026-11-27/validated-fair/summary.json) 和 [measured-fair](../../results/component-reuse-v1/2026-11-27/measured-fair/summary.json)。早期 validated／measured 保留，但其无缓存消融有无用缓存准备开销，性能结论弃用；见 CORRECTION。

- 48 个固定流，每个由1→2→3个提案增长，主查询144个；总事件仍最多5。
- 新上下文／结构变形144个，旧宿主查询和新增事件见证回归119个，合计407查询；六种实现共2442次比较与独立参照一致。
- 另四项检查：初态／提案的 Fraction 标记字典、契约隔离、调用方修改返回状态。三项使用独立语义参照，错误契约一项核对 UNKNOWN 接口行为。
- CF1 在主查询中有72次部分复用，共复用180个分量；48冷查询与24全连通增长查询未命中。旧区域缓存及PC1在这些事件增长流里均无命中。
- 完整计时为48流×6模式×5重复=1440流执行、4320次检测；每流冷启动，包含冷查询及两个增长查询。缓存实例分配在计时外，判定内的全局检查／键构造／结果复制全部计入。

详细成本以 [analysis.json](../../results/component-reuse-v1/2026-11-27/measured-fair/analysis.json) 及本轮报告为准；不以节点求值减少替代完整耗时。不累计两次验证／计时为新独立样本，不作真实用户误报率、网络性能、一般正确性或新颖性声明。

## 复现

项目根目录，Python 3.12，仅标准库和已固定本地模块；每次换新 run-id。

```powershell
$researchPython = 'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe'
& $researchPython -X utf8 experiments/component-reuse-v1/run.py validate --run-id repeat-validated-01
& $researchPython -X utf8 experiments/component-reuse-v1/run.py measure --run-id repeat-measured-01 --validation repeat-validated-01
& $researchPython -X utf8 experiments/component-reuse-v1/run.py analyze --run-id repeat-measured-01
& $researchPython -X utf8 experiments/component-reuse-v1/audit_delivery.py
```

最后一项审查本次固定交付，不自动把复跑计入成绩。计时单独执行。旧算法、PC1、插件、跨轮宿主结果及输入哈希都保留；宿主场景重开收尾见 [host-prefix-v1](../host-prefix-v1/README.md)。绑定接管后的冲突语义澄清仍未答，本轮未修改该边界。
