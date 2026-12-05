# 实验规模、独立参照与统计口径总表（TS2 增补版：SR1–FP2）

2026-12-05。本表在不修改已封存 [TS1 原表](../thesis-evidence-2026-12-04/experiment-ledger.md) 的前提下，增补纳入 `TS1`、`TA1` 与 `FP2` 阶段，覆盖截至 `revision 63` 的全部 **36 个研究阶段**。表内数字均由脚本从封存回执与受控汇总字段直接提取，严禁跨行直接相加。

| 阶段 | 契约族 | 回执字段与计数 | 参照/验证范围 |
|---|---|---|---|
| [SR1](../../results/semantic-reference/2026-11-24/verification.json) | snapshot-v1 | manual_expected_labels_passed=26; rule_safe_groups=12 | 独立完整快照/全部顺序；R1开发集 |
| [SR2](../../results/semantic-v2/2026-11-24/delivery-verification.json) | snapshot-v2 | benchmark_samples=225; heldout_cases=484; primary_cases=7528 | 独立重放、保留集；与响应式语义分列 |
| [RR1](../../results/reactive-v1/2026-11-25/delivery-verification.json) | reactive-same-context | blend_files=28; reactive_fresh=2000; reactive_reinterpreted=7544; smt_queries=3263 | 精确SMT、旧集重解释、新生成、宿主 |
| [HC1](../../results/history-v1/2026-11-25/delivery-verification.json) | history-before-takeover-revision | cases=1236; generated=1200; manual=36 | 独立base/parent生成视图及合法顺序 |
| [RC1](../../results/reuse-coordination-v1/2026-11-25/delivery-verification.json) | HC1-reuse | blend_files=48; certificate_queries=547; fresh_cases=256; regression_cases=1236 | 无缓存对照、协议单测及原生步骤 |
| [RW1](../../results/reuse-workloads-v1/2026-11-25/delivery-verification.json) | HC1-reuse | attribution_comparisons=2444; matrix_queries=2304; timed_calls=27648 | 完整轨迹配对与键构造归因 |
| [PC1](../../results/prefix-reuse-v1/2026-11-26/delivery-verification.json) | HC1-prefix | fresh_models=96; new_negative_checks=832; primary_comparisons=1324 | 从头重算、前缀确认和否定边界 |
| [PR1](../../results/protocol-reuse-v1/2026-11-26/delivery-verification.json) | HC1-prefix | adapter_comparisons=1104; independent_queries=184; timed_classifier_calls=4680 | 协议查询与日志重放，区分规划内命中 |
| [HP1](../../results/host-prefix-v1/2026-11-26/delivery-verification.json) | HC1-prefix | blend_files=168; reopened_blend_files=168 | 跨轮双宿主、保存场景独立重开 |
| [CF1](../../results/component-reuse-v1/2026-11-27/delivery-verification.json) | HC1-components | comparisons=2442; inherited_queries=119; main_queries=144; new_negative_queries=144 | 独立参照；同分解无缓存公平对照 |
| [IB1](../../results/incremental-baselines-v1/2026-11-27/delivery-verification.json) | HC1-components | comparisons=5621; inherited_queries=407; new_main_queries=288; new_negative_queries=108; timed_queries=10080 | 构造轨迹强基线；重复末查询另计 |
| [HC2](../../results/binding-semantics-v2/2026-11-30/delivery-verification.json) | HC2-S1 | actual_source_queries=300; blend_files=48; comparisons=9275; timed_queries=5325 | 同值绑定接管修订；独立参照/真实调用重解释 |
| [HS1](../../results/hc2-smt-v1/2026-11-30/delivery-verification.json) | HC2-S1 | ordering_inputs=77; timed_calls=1800; validation_inputs=1335; validation_source_entries=1752 | 独立有限SMT与全历史重放 |
| [OS1](../../results/order-search-v1/2026-11-30/delivery-verification.json) | HC2-S1 | inputs=277; mode_comparisons=1108; smt_inputs=708; timed_calls=5540 | 独立全边集/顺序、SMT核验 |
| [OS2](../../results/order-search-v2/2026-12-01/delivery-verification.json) | HC2-S1 | inputs=535; mode_comparisons=2140; smt_inputs=1671; timed_calls=10700 | 受限边集最优性、反向必要边、SMT |
| [OS3](../../results/order-search-v3/2026-12-01/delivery-verification.json) | HC2-S1 | inputs_from_four_modes=794; mode_comparisons=3176; observed_calls=340; smt_inputs=3015; timed_calls=15880 | 独立源值/绑定值覆盖；保护提交前缀归约 |
| [OS4](../../results/order-search-v4/2026-12-01/delivery-verification.json) | HC2-S1 | inputs_from_four_modes=1057; mode_comparisons=4228; observed_calls=340; smt_inputs=3813; timed_calls=21140 | 独立入口/原子字段覆盖和消融 |
| [FG1](../../results/fallback-gap-v1/2026-12-01/verification.json) | HC2-S1 | 诊断与文件核验，不新增主样本 | 遗留回退诊断；不与JE1叠加 |
| [JE1](../../results/joint-entry-v1/2026-12-01/delivery-verification.json) | HC2-S1 | mode_comparisons=2424; observed_calls=340; timing_samples=7272; unique_inputs=1212 | 联合入口覆盖、独立SMT和原生宿主 |
| [SV1](../../results/servois2-bridge-v1/2026-12-02/delivery-verification.json) | HC2-limited-author-bridge | final_external_calls=258; final_inputs=86; retained_failed_attempt_calls=24 | 作者verify实际执行；非参数化synth |
| [OC1](../../results/order-constraints-v1/2026-12-02/delivery-verification.json) | HC2-S1 | mode_comparisons=5556; smt_executed=857; smt_unique=881; unique_inputs=1389 | 独立顺序/SMT/双宿主 |
| [AE1](../../results/active-entry-v1/2026-12-03/delivery-verification.json) | HC2-S1 | baseline_supplement_comparisons=1653; main_comparisons=4959; new_inputs=264; unique_inputs=1653 | 独立边集、SMT；精简N2补充比较不算新输入 |
| [SV2](../../results/servois2-multievent-v1/2026-12-03/delivery-verification.json) | HC2-limited-author-bridge | new_inputs=64; supplemental_reference_prefixes=1091; unique_inputs=150 | 作者多事件verify；2–3事件无观察历史片段 |
| [PO1](../../results/protocol-opportunities-v1/2026-12-03/delivery-verification.json) | HC2-S1 | actual_detector_calls=831; planner_uses=120; traces=52; unique_detector_inputs=374 | 脚本化持续编辑、独立边集；非新宿主 |
| [NH1](../../results/n2-host-v1/2026-12-03/delivery-verification.json) | HC2-S1 | unique_detector_queries=28; unique_root_queries=9 | 双版本原生三端TCP与故障，独立重开 |
| [SV3](../../results/servois2-history-v1/2026-12-03/delivery-verification.json) | HC2-limited-history-bridge | ablation_cases=4; guarded=11; unique_inputs=116 | 作者base/parent有限桥接；六事件仍域外 |
| [NB1](../../results/necessity-baseline-v1/2026-12-03/delivery-verification.json) | HC2-S1 | comparisons=5343; new_distinct=12; unique_inputs=1781 | 通用前提保护、独立全边集与Free投影 |
| [CB1](../../results/c10-baseline-v1/2026-12-03/delivery-verification.json) | HC2-S1 | comparisons=7188; new_distinct=16; servois2_author_calls=1102; unique_inputs=1797 | 通用O1–O4、独立边集、作者verify |
| [SS1](../../results/servois2-synth-v1/2026-12-03/delivery-verification.json) | parameterized-pairwise | online_instances=240; online_timing_samples=6000; specs=12; synth_runs=38; verify_calls=88 | 作者synth/verify，词表与结构盲区分列 |
| [ME1](../../results/multievent-scale-v1/2026-12-03/delivery-verification.json) | HC2-M1 | detect_timing_samples=2640; detection_queries=240; manual_witnesses=24; plan_timing_samples=540; planning_queries=90 | 独立trace SMT、ideal BFS、规划最优性 |
| [MH1](../../results/multievent-host-v1/2026-12-03/delivery-verification.json) | HC2-M1 | unique_detector_queries=46; unique_root_queries=23 | 独立预检、原生三端故障网络与重开 |
| [IS1](../../results/prefix-checkpoint-v1/2026-12-04/delivery-verification.json) | HC2-M1 | boundary_checks=25; inherited_unique=2106; new_unique=60; timed_calls=540 | 60新查询独立拓扑重放；继承回归；反例差异复验 |
| [FP1](../../results/float-boundary-v1/2026-12-04/delivery-verification.json) | native-numerical-domain | final_totals={"accepted":464,"cases":1452,"numeric_guard":262,"objects":17904,"reopened":32,"unsupported_mapping":726}; unique_scenes=363 | Fraction误差/条件上界；双版本两映射及只读重开 |
| [TS1](../../results/thesis-evidence-v1/2026-12-04/delivery-verification.json) | evidence-synthesis-v1 | hash_references=193236; historical_version_gap_references=8; matched_references=193228; receipts=35; stages=33 | 35份回执只读扫描、WSL核验与ME1分母重算 |
| [TA1](../../results/me1-theory-audit-v1/2026-12-04/delivery-verification.json) | HC2-M1 | detection_inputs=2056; inherited_planning_inputs=90; planning_inputs=12; subset_sum_reductions=40; unknown_injected_positions=59 | 独立前缀重放、49152显式边集穷举、归约与UNKNOWN注入 |
| [FP2](../../results/float-protocol-v1/2026-12-05/delivery-verification.json) | HC2-M1-FP2 | category_counts={"ACCEPTED":68,"BUDGET_UNKNOWN":4,"NUMERIC_GUARD":16,"SEMANTIC_CONFLICT":12,"UNSUPPORTED_FCURVE":8}; reopened_files=324; resolved_chains_per_mode=6; unique_non_injected_detector_queries=29; unique_root_queries=23 | 三检查点无映射+逐步FP1守卫+TA1预算+重提链与324重开 |

另纳入跨会话交接回执：[rev62交接回执](../../.research/verification/2026-12-04-antigravity-handoff-rev62.json)（`new_experiments=0`，补齐 `CoDesign-0.1.0.zip` 与 4 个插件源码相对 [2026-11-24准备审计](../../.research/verification/2026-11-24-preparation-audit.json) 的哈希锚定）。

## 必须遵守的十条分母与口径纪律

1. `SR1/SR2`（快照效果）、`RR1`（同上下文响应式）、`HC1`、`HC2-S1`（$k\le 5, p\le 3$）、`HC2-M1`（解除基数上限）与 `HC2-M1-FP2`（有理数值/映射/预算宿主子契约）分属不同契约族；即使操作载荷相同，也不合并为同口径样本。
2. 继承输入、语义重解释、消融对照、多模式比较、底层求解器调用与配对计时重复均不是新增独立输入；实验内随机/规则生成输入亦不代表真实用户建模分布。
3. `HC2` 的 `9275` 为五模式比较次数（含继承与预热），对应 `1855` 条调用、`1186` 个互异输入，严禁将 `9275` 写为样本量。
4. `UNKNOWN`、`UNKNOWN_GUARD`、`BUDGET_UNKNOWN`、`UNSUPPORTED_FCURVE`、`NUMERIC_GUARD` 与确定性 `SEMANTIC_CONFLICT` 严格分列；`SAFE` 占比不是系统成功率，协议拒收也不等于过度协调。
5. 网络 TCP 事件、去重提案、提交轮、原生求值步、保存与只读重开 `.blend` 文件分别计量；只读重开文件（如 `MH1` 288 份、`FP2` 324 份）用于持久化核验，不计作新增协同会话。
6. `ME1` 的约 `354.8` 倍加速仅对应 `k=16` 宽并发组 `20` 个输入中的 **1 个 `SAFE` 单例**；该组 `20` 个输入整体 `exact_summary / ideal_bfs` 配对比值中位数为 `0.781748`，严禁将单例加速写成整组中位加速。
7. `ME1` 的检测调用 `1415 -> 178` 分母为全部 **90 个规划输入**；其中需多步搜索的 **7 个输入子集**为 `1332 -> 95`。
8. `IS1` 的 `0.06718` 中位耗时比来自 `12` 条持续增长 `SAFE` 流，仅代表单链前缀状态重放次数线性化（`k=128` 准备求值 `8376–8384 -> 129`），不代表全算法时间复杂度线性；继承集中有 `3` 例 `CONFLICT` 因非唯一 SMT 反例见证不同，不能写“2106 例完整输出逐字节一致”。
9. `TA1` 的 `11447` 次成功前缀访问（对应按输入计数的 `8929` 个事件集）与 `49152` 个显式边子集（`5018` 无环、`1618` 闭包）是状态/边集遍历规模，不是新增独立输入数；`70` 条全局阻断子句须分列为 `43` 条有 `SAFE` 方案可作非空检查（`3562` 对）与 `27` 条来自无解输入。
10. `FP1`（`363` 不同场景、`1452` 最终执行）与 `FP2`（`7` 个多轮场景、去重 `23` 根规划 / `29` 非注入检测、`28` 会话 / `108` 轮 / `324` 重开）均须严格分列 `identity` 无映射与 `default` 映射域外；观测最大误差（`FP1` 仿射叶约 `0.00661`、`FP2` 已提交态 `1/12582912 ≈ 7.95e-8`）仅为有限样本观测值，不能写成普遍误差上界。

## 全链路 39 份封存回执扫描与补核结果

- 扫描范围：`36` 个研究阶段主回执 + `2` 份补充验证回执 + `1` 份 `rev62` 交接回执 = **39 份封存回执**，共解析 **299710** 条 SHA-256 哈希引用；最新 `FP2` 链继承的 **26943** 项不可变文件逐字节通过。
- 首次扫描：当前路径直接匹配 `299642` 条，已封存同字节历史副本（含 `rev59–rev62` 备份）匹配 `50` 条，初始待补核 `18` 条。
- 补核结论（见 [reconciliation.json](../../results/thesis-evidence-v2/2026-12-05/reconciliation.json)）：`10` 条经现有 WSL Ubuntu 只读哈希核对匹配；其余 **8 条**仍为 `TS1` 已公开披露的早期历史版本引用缺口（`5` 条早期可变总账未定位历史字节、`3` 条指向同一旧 `SV1` 辅助脚本 `closeout.py` 版本差异），`TS1 -> TA1 -> rev62 -> FP2` 新增阶段**零新增缺口**。
- 机器可读数据：[catalog.json](../../results/thesis-evidence-v2/2026-12-05/catalog.json)、[inventory.json](../../results/thesis-evidence-v2/2026-12-05/inventory.json)、[recomputations.json](../../results/thesis-evidence-v2/2026-12-05/recomputations.json)、[reconciliation.json](../../results/thesis-evidence-v2/2026-12-05/reconciliation.json)。
