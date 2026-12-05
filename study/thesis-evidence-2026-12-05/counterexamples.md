# 消融、反例、边界缺陷与负结果证据索引（TS2 增补版）

2026-12-05。在不修改已封存 [TS1 索引](../thesis-evidence-2026-12-04/counterexamples.md) 的前提下，增补纳入 `TA1`（理论审查与求解预算边界）与 `FP2`（有理数值/映射/预算隔离宿主协议）确认的边界反例与缺陷记录。开发反例、消融与注入实验用于界定必要前提，不混计为主实验独立样本。

| 问题 / 消融 / 边界反例 | 观察结论与科学用途 | 可复核文件入口 |
|---|---|---|
| 快照效果与正常联动契约不同 | `SR1/SR2` 标签不能直接当作 `RR1/HC2` 真值；语义修订须独立重解释 | [RR1报告](../research-progress-2026-11-25.md)、[HC2报告](../research-progress-2026-11-30.md) |
| 缓存类型键折叠反例 | 类型折叠会导致错误复用；`HC2` 隔离修复，`IS1` 再测 `float/bool/同形字典` | [HC2报告](../research-progress-2026-11-30.md)、[IS1边界记录](../../results/prefix-checkpoint-v1/2026-12-04/validated-final/records.jsonl) |
| 跨上下文判定缓存无净收益 | `IB1` 前三次增长 `CF1/同分量无缓存` 中位约 `1.024`；末次重复收益可被普通整请求缓存覆盖 | [IB1报告](../research-progress-2026-11-27-incremental.md)、[整请求缓存核验](../../results/incremental-baselines-v1/2026-11-27/memo-control-verification.json) |
| 删历史边归约导致无解原因漂移 | 删已提交历史边可改变冲突根因；`OS3` 改用保护提交前缀归约 | [OS2报告](../research-progress-2026-12-01-order-search.md)、[OS3报告](../research-progress-2026-12-01-variable-input.md) |
| 局部剪枝规则在主协议负载零触发 | `C5/C6/C7/C10` 在合成集有效，但在旧 `340` 调用及 `PO1/NH1` 主工作流触发为 `0` | [CB1报告](../research-progress-2026-12-03-c10-baseline.md)、[PO1报告](../research-progress-2026-12-03-protocol-opportunities.md) |
| `N2` 忽略解绑恢复者（`O1` 前提） | 误删 `1` 条合法执行顺序，证明“普通写先于绑定”依赖无恢复动作前提 | [NB1消融](../../results/necessity-baseline-v1/2026-12-03/validated/ablation.json)、[NB1汇总](../../results/necessity-baseline-v1/2026-12-03/validated/summary.json) |
| `C10` 忽略恢复者 / 因果替代 / 全称量词 | `5` 项单一前提破坏消融分别复现 `1, 1, 120, 2, 1` 例误拒，证伪简化版入口守卫 | [CB1消融](../../results/c10-baseline-v1/2026-12-03/validated/ablation.json) |
| 外部工具错误桥接消融 | `SV2` 仅查初态/操作对漏检冲突；`SV3/CB1` 将调度边误当观察边产生过拒与漏拒 | [SV2报告](../research-progress-2026-12-03-servois2-multievent.md)、[SV3消融](../../results/servois2-history-v1/2026-12-03/validated/ablations.json) |
| 上游 Servois2 `verify --ncom` 死参数缺陷 | `run.ml` 第 207 行遗漏 `ncom = !ncom` 致反交换核验退化；首轮失败留存并改用 `--complete` | [SS1首轮failure](../../results/servois2-synth-v1/2026-12-03/synthesized/failure.json)、[SS1运行记录](../../experiments/servois2-synth-v1/RUN_NOTES.md) |
| 二元参数化合成的词表依赖与多事件盲区 | `G_atomic` 在 `T4–T6` 完备率 `0/9`；且二元交换无法识别三绑定成环、四事件因果替代与 `select` | [SS1报告](../research-progress-2026-12-03-servois2-synth.md)、[结构边界记录](../../results/servois2-synth-v1/2026-12-03/online-measured/structural_boundaries.json) |
| `ME1` 忽略调度下非因果覆盖 / 最小理想自由前提 | 分别放过 `b4_scheduled_noncausal_expr_overwrite_conflict` 与 `b4_concurrent_binder_before_raw_conflict` | [ME1消融](../../results/multievent-scale-v1/2026-12-03/validated/ablations.json) |
| `ME1` 仅单事件探针漏检多写重叠抵消 | 两个单写探针各自通过但联合系数抵消致接管值失配（`b2_multiwrite_overlap_cancel_conflict`） | [ME1消融](../../results/multievent-scale-v1/2026-12-03/validated/ablations.json) |
| `ME1` 按对象分量拆分规划丢失单边捷径 | 忽略跨分量同客户端 `parent` 传递链，最少边数从最优 `1` 退化为 `2` | [ME1消融](../../results/multievent-scale-v1/2026-12-03/validated/ablations.json) |
| `IS1` 非唯一 SMT 反例致字节相等断言停止 | 3 例 `CONFLICT` 返回不同但均合法的理想见证；保留首轮失败并修订协议口径 | [IS1首轮failure](../../results/prefix-checkpoint-v1/2026-12-04/validated/failure.json)、[见证诊断](../../results/prefix-checkpoint-v1/2026-12-04/witness-diagnostic.json) |
| `FP1` 默认 FCurve 额外误差与空放行修订 | `5.2.3` 默认两点 `BEZIER` 超原表达式界（13 例）；`4.5.15` 默认 `GENERATOR` 致第二轮全拒空验证 | [FP1首轮failure](../../results/float-boundary-v1/2026-12-04/failure.json)、[5.2.3映射诊断](../../results/float-boundary-v1/2026-12-04/precision-diagnostic-5.2.3.json)、[第二轮保留](../../results/float-boundary-v1/2026-12-04/verified/summary.json) |
| `FP1` 阈值翻转与大尺度超 `1e-5` 误差 | 无映射每版 `42` 次分支翻转、`54` 例输出超 `1e-5`；必须同时守卫分支稳定与输出误差上界 | [FP1最终汇总](../../results/float-boundary-v1/2026-12-04/verified-final/summary.json) |
| **`TA1` 同值表达式非凸理想与瞬态成环见证** | `E -> None -> E` 非连续、并发同定义 `{a},{b},{a,b}` 无唯一最小元、终态解绑不消除中间步成环；收窄“单一相位格区间”过强表述 | [TA1理论审查](../../experiments/me1-theory-audit-v1/THEORY_REVIEW.md)、[TA1主结果](../../results/me1-theory-audit-v1/2026-12-04/primary/summary.json) |
| **`TA1` 命中单条阻断子句仍冲突反例** | 阻断第一对象失败前缀的一条边仍使第二对象冲突，证明全局阻断子句仅为**必要条件**而非充分证书 | [TA1理论审查 §6](../../experiments/me1-theory-audit-v1/THEORY_REVIEW.md)、[TA1报告](../research-progress-2026-12-04-me1-theory-audit.md) |
| **`TA1` 旧 `staged_enum` 将 `UNKNOWN` 误判为无解** | 在已知 `1` 边可修复实例上注入检测 `UNKNOWN`，旧 `staged_enum_unbounded` 总序门误报 `UNRESOLVED (all_total_orders_fail)`；由 `guarded.py` 保守隔离修复 | [未知反例原件](../../results/me1-theory-audit-v1/2026-12-04/primary/unknown-counterexample.json)、[guarded.py](../../experiments/me1-theory-audit-v1/guarded.py) |
| **`FP2` 终态表面安全但中间提交步落入保护带** | `s3-b-band (1/3 - 10^-9) -> s3-b-safe (2)` 轮末状态安全，但第 2 步中间态分支不稳定；证明协议必须检查每一步中间态而非仅查终态 | [FP2预检汇总](../../results/float-protocol-v1/2026-12-05/prepared/summary.json)、[FP2报告 §2](../research-progress-2026-12-05-float-protocol.md) |
| **`FP2` 宿主二进有理数冻结与精确 `1/3` 接管冲突** | `f32(1/3) = 11184811/2^25` 与精确 `1/3` 仅差 `9.93e-9 < 1e-5`，但未采用有理意图时仍触发 `SEMANTIC_CONFLICT`，证明未用容差偷换语义相等 | [FP2子契约 §2](../../experiments/float-protocol-v1/CONTRACT.md)、[FP2原生汇总](../../results/float-protocol-v1/2026-12-05/native/summary.json) |
| **`FP2` 预演阶段未清理 FCurve 与重放旧轮映射证明** | `Pre-COMMIT` 关卡捕获实时 `4.5.15 GENERATOR` / `5.2.3 BEZIER` 并中止提交；夹带旧轮 `mapping_attestation` 的 `ready` 被 `INVALID_ACK` 拒收 | [FP2回执 fcurve_empirical](../../results/float-protocol-v1/2026-12-05/delivery-verification.json)、[FP2报告 §2–3](../research-progress-2026-12-05-float-protocol.md) |
