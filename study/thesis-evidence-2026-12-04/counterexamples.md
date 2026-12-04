# 消融、反例与负结果证据索引

2026-12-04。本表给出可定位入口，不把开发反例当成独立保留集，也不把故障诊断次数累计为主实验样本。

| 问题/消融 | 观察与用途 | 可复核位置 |
|---|---|---|
| 快照效果与正常联动契约不同 | SR1/SR2 的标签不能直接当作 RR1/HC2 的真值；语义修订须重解释 | [RR1报告](../research-progress-2026-11-25.md)、[HC2报告](../research-progress-2026-11-30.md) |
| 缓存类型键反例 | 编码折叠类型可能导致错误复用；HC2 已有隔离修复，IS1 再测 float/bool/同形字典 | [HC2报告](../research-progress-2026-11-30.md)、[IS1边界记录](../../results/prefix-checkpoint-v1/2026-12-04/validated-final/records.jsonl) 的 boundary 行 |
| 跨上下文缓存无净收益 | IB1 前三次增长 CF1/同分量无缓存中位约1.024；末次重复收益可被普通缓存获得 | [IB1报告](../research-progress-2026-11-27-incremental.md)、[追加整请求缓存核验](../../results/incremental-baselines-v1/2026-11-27/memo-control-verification.json) |
| 归约改变语义 | 删除历史边可能使无解原因漂移；OS3改用保护已提交前缀归约 | [OS2报告](../research-progress-2026-12-01-order-search.md)、[OS3报告](../research-progress-2026-12-01-variable-input.md) |
| 规则有理论机会，实际调用无触发 | C5/C6/C7/C10 的合成样本收益不能替代旧340调用或PO1主负载的机会统计 | [CB1报告](../research-progress-2026-12-03-c10-baseline.md)、[PO1报告](../research-progress-2026-12-03-protocol-opportunities.md) |
| N2 忽略解绑恢复者 | 误删1个合法顺序，说明“普通赋值必须先于绑定”需要无恢复者前提 | [NB1消融](../../results/necessity-baseline-v1/2026-12-03/validated/ablation.json)、[总计字段ablation_false_rejection_orders](../../results/necessity-baseline-v1/2026-12-03/validated/summary.json) |
| C10 忽略恢复者 | O3/O4 各有1个误拒 | [CB1消融](../../results/c10-baseline-v1/2026-12-03/validated/ablation.json)，ignore_restorer_in_O3 / O4 |
| C10 忽略真实因果替代/观察 | O2消融120误拒，O4绑定观察消融2误拒；执行边不能当观察边 | 同一[CB1消融](../../results/c10-baseline-v1/2026-12-03/validated/ablation.json)，ignore_intra_raw_retirement_in_O2 / ignore_binder_observation_in_O4 |
| C10 任一绑定失败就整体排除 | 1个误拒；应检查所有可能首绑定的覆盖条件 | 同一[CB1消融](../../results/c10-baseline-v1/2026-12-03/validated/ablation.json)，exclude_if_any_binder_fails_in_O4 |
| 外部工具映射过窄 | SV2只查初态、只查操作对会漏冲突；SV3的base/parent错误映射产生过拒/漏拒 | [SV2报告](../research-progress-2026-12-03-servois2-multievent.md)、[SV3消融](../../results/servois2-history-v1/2026-12-03/validated/ablations.json) |
| 两两检查不能代表多事件 | 三绑定两两SAFE、整体成环；因果替代和select也超出简单操作对条件 | [SS1报告](../research-progress-2026-12-03-servois2-synth.md)，结构边界部分 |
| ME1 忽略调度下非因果覆盖 | CONFLICT误报SAFE | [ME1消融](../../results/multievent-scale-v1/2026-12-03/validated/ablations.json)，b4_scheduled_noncausal_expr_overwrite_conflict |
| ME1 只查最小理想的自由前提 | CONFLICT误报SAFE | 同一[ME1消融](../../results/multievent-scale-v1/2026-12-03/validated/ablations.json)，b4_concurrent_binder_before_raw_conflict |
| ME1 仅单事件探针 | 多写共享节点抵消使单探针均通过、联合失效 | 同一[ME1消融](../../results/multievent-scale-v1/2026-12-03/validated/ablations.json)，b2_multiwrite_overlap_cancel_conflict |
| ME1 按对象分量独立规划 | 忽略跨分量parent链捷径，最少1边变成2边 | 同一[ME1消融](../../results/multievent-scale-v1/2026-12-03/validated/ablations.json)，b5_cross_component_parent_shortcut |
| IS1 完整输出字节断言失败 | SMT可给不同合法反例；不能删掉差异伪称100%完整相同 | [首轮failure](../../results/prefix-checkpoint-v1/2026-12-04/validated/failure.json)、[原算法重复与独立重放诊断](../../results/prefix-checkpoint-v1/2026-12-04/witness-diagnostic.json) |
| FP1 漏建模默认FCurve | 5.2.3 affine-21超界；最终默认模式13/363场景超出原表达式界 | [初轮failure](../../results/float-boundary-v1/2026-12-04/failure.json)、[映射诊断](../../results/float-boundary-v1/2026-12-04/precision-diagnostic-5.2.3.json) |
| FP1 全拒收的空验证 | 第二轮4.5.15仍带GENERATOR，不能算双版非空放行成功 | [第二轮保留记录](../../results/float-boundary-v1/2026-12-04/verified/summary.json)、[最终协议修订](../../experiments/float-boundary-v1/PROTOCOL.md) |
| FP1 阈值翻转与大尺度误差 | 无映射每版42次分支翻转，12个大尺度仿射输出超过1e-5；放行必须同时满足分支与误差界 | [最终结果](../../results/float-boundary-v1/2026-12-04/verified-final/summary.json)、[FP1报告](../research-progress-2026-12-04-float-boundary.md) |

以上证据既支持必要前提，也限制外推。缓存开关、摘要返回UNKNOWN、映射域外或原生失败，应出现在论文实验说明中。
哈希总账负责可追踪性；它不会自动判断消融覆盖是否充分。
