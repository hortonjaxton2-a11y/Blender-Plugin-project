# HC1：历史上下文接纳原型

本阶段从“同一 base 的操作是否兼容”推进到“不同 base 与本地未确认链能否安全接纳”。效果仍遵循用户选择的正常联动／显式冻结；因果后继可以替代已观察效果，未观察并发修改不能由到达顺序决定胜者。

首先阅读 [CONTRACT.md](CONTRACT.md)，理解本轮比只检查最终状态更强的前缀要求，以及 **总事件数最多 5** 的边界。日常插件、RR1 和 SR2 文件均未修改。

## 源码入口

| 文件 | 作用 |
|---|---|
| [oracle.py](oracle.py) | 单独重建每个生成视图；从初态重放全部因果允许排列，不复用候选子集 |
| [admission.py](admission.py) | 独立构建前驱／效果替代位集；无缓存子集探索；检查历史与新消息 |
| [coordinator.py](coordinator.py) | 内存接纳队列：WAIT、重试、同 ID 去重、拒绝保留、SAFE 提交 |
| [corpus.py](corpus.py) | 36 个预先标记的手算例和固定种子的 1,200 组生成输入；不按候选结果筛选 |
| [run.py](run.py) | 冻结输入／源码、逐例比较、诊断性消融、保存差异即停止 |
| [test_coordinator.py](test_coordinator.py)、[queue_run.py](queue_run.py) | 8 个测试方法、6 种兼容消息到达顺序、4 段到达轨迹 |
| [PROOF_NOTES.md](PROOF_NOTES.md) | 前缀合法性、效果生存范围、子集算法推理及仍缺的保证 |

参照与候选分别复用冻结的 SR2 完整解释器和 Kahn 求值内核，但不共享生成上下文／效果／冲突判定代码。同项目实现不等于独立团队复核。

## 已完成验证

[主实验摘要](../../results/history-v1/2026-11-25/initial/summary.json)：36 个手算期望全部通过；1,200 组生成案例中 570 SAFE、242 CONFLICT、350 INVALID、38 WAIT。标签、SAFE 完整状态、双方均提供的生成视图及输入未被修改检查均未发现差异。合法兼容比较的生成案例为 812 组，不能把 INVALID 和 WAIT 混入。

[接纳队列摘要](../../results/history-v1/2026-11-25/queue-initial/summary.json)：8 个测试方法通过，含 6 种消息到达排列；4 个保存场景共接收 13 条消息（包含重发），每次接收后用完整参照核对已提交历史。没有启动 TCP 或 Blender，也没有替换原安装包。

原始 JSONL／轨迹、输入哈希与源码哈希保存在以上目录中。交付完整性核验见 [delivery-verification.json](../../results/history-v1/2026-11-25/delivery-verification.json)。

## 复现

在项目根目录执行，Python 标准库即可：

```powershell
$py = 'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe'
& $py -X utf8 experiments/history-v1/run.py --run-id local-check
& $py -X utf8 experiments/history-v1/queue_run.py --run-id local-queue
```

输出目录必须不存在。结果根目录 `2026-11-25` 为本轮实验标识；实际重跑应另取 run-id。当前没有跨请求缓存、历史截断、自动冲突转换、持久化队列或网络服务。

## 一个消息例子

```json
{"id":"alice-2","client":"alice","base":0,"parent":"alice-1","writes":{"t":{"expr":null,"x":3}}}
```

它表示 Alice 基于版本 0 和本地操作 alice-1 生成了冻结值为 3 的解绑操作。服务器即使已经提交了其他修改，也不能改它的 base 或把 x 重新读取为当前值。若 alice-1 尚未收到就等待；如果其前驱最终被拒绝，后继继续保留等待，不擅自删掉 parent 来提交。

下一阶段优先建立 HC1 的证据失效规则，并补充包含多次已提交结构编辑的独立保留集。当前生成器的已提交历史主要是自由输入赋值；结构历史的验证覆盖来自手算例，仍需扩大。
