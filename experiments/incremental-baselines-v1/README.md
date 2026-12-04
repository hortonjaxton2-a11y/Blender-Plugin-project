# IB1：已有增量机制、基线与启用条件

入口：[本轮报告](../../study/research-progress-2026-11-27-incremental.md)、[原始文献对照](../../study/incremental-review-2026-11-27/README.md)、[运行前方案](PROTOCOL.md)、[启动记录与来源定位勘误](RUN_NOTES.md)。

这里实现项目内的增量求值基线与CF1启用候选；没有运行原版Adapton／DBSP，也不宣称新算法成立。原CF1和HC1语义均保留。新增基线的七模式共用现行冲突标准，独立参照使用完整历史和合法顺序重放。

| 文件 | 职责 |
|---|---|
| [trace_eval.py](trace_eval.py) | 独立加载冻结检测器，只替换其求值内核；拓扑缓存与节点结果轨迹 |
| [gated.py](gated.py) | 多分量且分区稳定时尝试CF1；证据不匹配仍重算 |
| [fixtures.py](fixtures.py) | 固定72个新流、108个边界变形，继承407个回归查询 |
| [guards.py](guards.py) | 标记字典、返回值突变、契约、结构合法性和容量专项 |
| [run.py](run.py) | 独立验证、隔离计时、增长／完整／回访分开配对分析 |
| [memory_probe.py](memory_probe.py) | 非计时条件下的缓存对象持有量估计 |
| [audit_delivery.py](audit_delivery.py) | 源码快照、输入、逐例结果、成本比值、引用与旧交付核验 |
| [memo_control.py](memo_control.py)、[补充方案](MEMO_CONTROL.md) | 主结果后追加普通整请求缓存对照，不算新独立语料 |
| [audit_memo.py](audit_memo.py) | 单独审查追加模式与配对计时 |

验证入口：[validated/summary.json](../../results/incremental-baselines-v1/2026-11-27/validated/summary.json)；计时与分析：[measured](../../results/incremental-baselines-v1/2026-11-27/measured)；缓存估计：[memory](../../results/incremental-baselines-v1/2026-11-27/memory)；[最终核验](../../results/incremental-baselines-v1/2026-11-27/delivery-verification.json)。

事后整请求缓存补充：[memo-control](../../results/incremental-baselines-v1/2026-11-27/memo-control)。803次追加比较、4专项、1080流执行／4320计时查询与主集分列。补充核验文件为同结果目录的memo-control-verification.json，先运行主audit，再运行audit_memo.py。

## 复现

在项目根目录，Python 3.12及标准库。每次使用新run-id，依次执行；不要把计时与内存探针并行。

```powershell
$researchPython = 'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe'
& $researchPython -X utf8 experiments/incremental-baselines-v1/run.py validate --run-id repeat-validation-01
& $researchPython -X utf8 experiments/incremental-baselines-v1/run.py measure --run-id repeat-timing-01 --validation repeat-validation-01
& $researchPython -X utf8 experiments/incremental-baselines-v1/run.py analyze --run-id repeat-timing-01
& $researchPython -X utf8 experiments/incremental-baselines-v1/memory_probe.py --run-id repeat-memory-01 --validation repeat-validation-01
```

audit_delivery.py核对本次固定交付，不自动改为复跑目录。候选持有的分量键含原始上下文；求值轨迹只记纯求值输入，不自行决定冲突。布局缓存上限64，节点轨迹按节点保留一个最近结果；本轮固定节点集，尚无长会话对象删除／ID复用的资源回收验证。所有方法总事件上限仍为5；本轮不新增Blender、网络或插件包运行。
