# PC1：确认推进证书研究原型

本目录研究一个受限问题：同一批操作已经判为 SAFE，部分操作从待确认进入已提交历史后，是否必须完整重算。候选保留原始 base／parent，不改变冲突语义或可接纳集合，只尝试沿用原来的安全证明。

阅读顺序：[本轮报告](../../study/research-progress-2026-11-26-prefix-reuse.md) → [充分条件与冻结协议](PROTOCOL.md) → [当前实现](cache.py) → [类型身份修正记录](CORRECTION.md)。当前内部证书版本为 `PC1-confirmation-prefix-v2-typed`。

规则要求：完整初态和事件载荷按类型严格相同；生成视图和真实因果相同；旧历史原样保留且向前增长；执行关系只能收紧；新历史是允许顺序的合法前缀。任一条件不成立就回退原区域缓存／全量判定。只有保存完整 SAFE 证明时才能直接复用完整最终状态，不能拿某个局部结论代替全局证明。

| 文件 | 用途 |
|---|---|
| [cache.py](cache.py) | 类型身份、确认推进条件、完整 SAFE 证据，以及区域证书同步 |
| [cases.py](cases.py) | 固定种子 2026112601 的 96 个新小模型及预定变形 |
| [validate.py](validate.py) | 独立全历史参照、原缓存与新候选的逐例比较 |
| [guards.py](guards.py)、[专项协议](GUARD_PROTOCOL.md) | 三操作多项确认、约束、版本与返回对象隔离等 8 项检查 |
| [encoding_guard.py](encoding_guard.py) | 两个输入类型反例的原样重构与修复后验证 |
| [artifacts.py](artifacts.py)、[audit_delivery.py](audit_delivery.py) | 源码／输入冻结、结果保存和交付核验 |

## 已验证范围

修正后主运行 [corrected](../../results/prefix-reuse-v1/2026-11-26/corrected/summary.json) 共 1,324 次比较，无差异：96 个冷输入、256 次确认、32 次约束收紧、832 个新边界变形，以及继承的 48 个历史阶段／60 个边界回归。96 个新模型按三类各 32 个构造，不是自然任务样本。

继承历史阶段的新缓存命中 28／48，旧缓存为 4／48；新增的 24 次均为确认推进。256 次新确认与 32 次约束收紧都满足预定条件并命中；边界例均回退。语义求值次数下降不等于实际耗时下降，类型树、元数据检查和复制仍有成本。

[guards-corrected](../../results/prefix-reuse-v1/2026-11-26/guards-corrected/summary.json) 有 7 项独立语义比较及 1 项接口契约隔离检查；[key-collision-fixed](../../results/prefix-reuse-v1/2026-11-26/key-collision-fixed/summary.json) 的 2 个异常数值类型输入均返回 UNKNOWN，不再误用 SAFE。初版两个反例和修正前通过的模型内记录全部保留，不累计为新增成绩。

## 复现

在项目根目录使用标准库 Python，run-id 必须全新：

```powershell
$researchPython = 'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe'
& $researchPython -X utf8 experiments/prefix-reuse-v1/validate.py --run-id repeat-primary-01
& $researchPython -X utf8 experiments/prefix-reuse-v1/guards.py --run-id repeat-guards-01
& $researchPython -X utf8 experiments/prefix-reuse-v1/encoding_guard.py --run-id repeat-types-01 --expect fixed
& $researchPython -X utf8 experiments/prefix-reuse-v1/audit_delivery.py
```

最后一项审查本次固定交付目录。当前版本不应使用 `--expect counterexample` 重现旧实现；该模式仅用于已经归档的修正前源码快照。

## 接入边界

当前仍是纯 Python、最多 5 个事件的研究模块，没有修改可安装插件或原宿主协议。原 [Round 构造](../reuse-coordination-v1/protocol.py) 会对已有历史调用全量检测，可能是接入点；原 [规划器](../reuse-coordination-v1/planner.py) 的普通新提案查询则会增加事件，未必满足 PC1。需要先记录真实调用轨迹和证书可用时机，再测整体收益，不能将构造的确认查询命中率当作现有协议已经加速。

最终核验：[delivery-verification.json](../../results/prefix-reuse-v1/2026-11-26/delivery-verification.json)。最终新颖性、与已有历史复用方法的区别、一般证明、性能及 Blender 集成仍未完成。
