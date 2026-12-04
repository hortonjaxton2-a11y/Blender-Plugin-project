# 相关区域与失效频度的扩展实验

本目录沿用 [HC1-S1](../reuse-coordination-v1/README.md) 的检测器、完整参照与缓存，扩大图结构和查询负载。唯一新增的判定实现是用于归因的“每次分区重算”对照；它不保存跨请求结果，也不替代独立参照。原插件及旧实验不修改。

先读 [冻结实验协议](PROTOCOL.md) 和 [计时前增补的归因对照](ATTRIBUTION_PROTOCOL.md)。最终结论与验收入口见 [本轮报告](../../study/research-progress-2026-11-25-reuse-workloads.md)。

| 文件 | 作用 |
|---|---|
| [workloads.py](workloads.py) | 固定种子的图／消息配置、离线查询流、有限向前历史轨迹；不按判定结果选样本 |
| [support.py](support.py) | 导入冻结基线、输入／源码快照、序列化和状态摘要 |
| [validate.py](validate.py) | 原三种实现与完整独立参照逐例比较；保留反例并停止 |
| [partition_baseline.py](partition_baseline.py) | 无缓存区域分解对照；单独核验与已保存独立参照一致 |
| [measure.py](measure.py) | 四模式计时；每条流完整重复 3 次，查询内部样本不当作独立重复 |
| [resume_measure.py](resume_measure.py) | 只在完整流边界续跑；验证原次序、原样保存样本前缀并标记两个会话 |
| [exterior_negative.py](exterior_negative.py) | 单列 24 个真正外部非法历史案例；首次断言失败与修正保留 |
| [benchmark.py](benchmark.py) | 原三模式计时计划的脚本，保留但未执行；由增补协议中的四模式测量取代 |
| [analyze.py](analyze.py)、[audit_delivery.py](audit_delivery.py) | 聚合原始记录、核验计数／比值／源码／旧交付 |

矩阵预定 32 个配置、192 条流、每流 12 查询。轴为 32／128 节点，名义区域 1/4、1/2、N-2、N，链／扇出，两用户独立提案／同用户 parent 链，六种变化频度与类型。跨区域桥会改变实际区域大小，不能只按名义值解释。精确数值和所有引用无环规则与旧版本相同，总事件仍最多 5。

离线流中的各查询代表不同完整历史分支，不是允许服务器改写已提交操作，也不是 12 次真实持续提交。另列 12 个向前增长的轨迹，保留前驱确认、第三方新提交及所有原始载荷，检查与离线矩阵不同的协议语义边界；没有新 Blender／TCP 测试。

## 复现

在项目根目录运行，Python 标准库与项目已有文件足够。每个 run-id 使用全新名称，已有目录拒绝覆盖。

```powershell
$researchPython = 'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe'
& $researchPython -X utf8 experiments/reuse-workloads-v1/validate.py --run-id repeat-validation-01
& $researchPython -X utf8 experiments/reuse-workloads-v1/partition_baseline.py --run-id repeat-partition-01 --validation-run repeat-validation-01
& $researchPython -X utf8 experiments/reuse-workloads-v1/measure.py --run-id repeat-measure-01 --validation-run repeat-validation-01 --partition-run repeat-partition-01
& $researchPython -X utf8 experiments/reuse-workloads-v1/exterior_negative.py --run-id repeat-exterior-01
& $researchPython -X utf8 experiments/reuse-workloads-v1/analyze.py
& $researchPython -X utf8 experiments/reuse-workloads-v1/audit_delivery.py
```

前面三项按依赖顺序运行，计时期间不与其他本项目实验并行。外部补测读取本次固定主验证输入；最后两项也处理固定交付目录，不自动累计重跑结果。实际运行记录位于 [results/reuse-workloads-v1/2026-11-25](../../results/reuse-workloads-v1/2026-11-25/)。运行完成须同时有 `summary.json` 的 `status=pass` 且该子运行无 `failure.json`；仅目录存在不代表成功。

本次主计时中断于 168 条完整流，原目录保留为 `benchmark-interrupted`，续跑只补剩余 24 条，合计 27,648 次调用。绝对时间来自两个会话，主要解读同配置同重复的成对成本。原外部补测因过严的原因字符串断言中止，保留 `exterior-negative/failure.json`；修正后的 24 例在 `exterior-negative-fixed` 通过。详细边界见 [RUN_NOTES.md](RUN_NOTES.md)。

这里验证的是受限合成依赖模型的安全一致性与成本构成。与通用增量框架、实际锁策略、持续协作延迟及最终论文新颖性的比较仍须另外完成。
