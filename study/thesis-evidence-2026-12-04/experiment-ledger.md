# 实验规模、独立参照与统计口径总表

2026-12-04。表内数字来自各阶段封存回执的指定字段；本轮核验字节与引用，没有重跑所有历史语义实验。字段名是可机器追踪的统计单位，不得跨行直接求和。

| 阶段 | 契约族 | 回执字段与计数 | 参照/验证范围 |
|---|---|---|---|
| [SR1](../../results/semantic-reference/2026-11-24/verification.json) | snapshot-v1 | manual_expected_labels_passed=26; rule_safe_groups=12 | 独立完整快照/全部顺序；R1开发集 |
| [SR2](../../results/semantic-v2/2026-11-24/delivery-verification.json) | snapshot-v2 | primary_cases=7528; heldout_cases=484; benchmark_samples=225 | 独立重放、保留集；与响应式语义分列 |
| [RR1](../../results/reactive-v1/2026-11-25/delivery-verification.json) | reactive-same-context | reactive_reinterpreted=7544; reactive_fresh=2000; smt_queries=3263; blend_files=28 | 精确SMT、旧集重解释、新生成、宿主 |
| [HC1](../../results/history-v1/2026-11-25/delivery-verification.json) | history-before-takeover-revision | cases=1236; manual=36; generated=1200 | 独立base/parent生成视图及合法顺序 |
| [RC1](../../results/reuse-coordination-v1/2026-11-25/delivery-verification.json) | HC1-reuse | regression_cases=1236; fresh_cases=256; certificate_queries=547; blend_files=48 | 无缓存对照、协议单测及原生步骤 |
| [RW1](../../results/reuse-workloads-v1/2026-11-25/delivery-verification.json) | HC1-reuse | matrix_queries=2304; attribution_comparisons=2444; timed_calls=27648 | 完整轨迹配对与键构造归因 |
| [PC1](../../results/prefix-reuse-v1/2026-11-26/delivery-verification.json) | HC1-prefix | fresh_models=96; primary_comparisons=1324; new_negative_checks=832 | 从头重算、前缀确认和否定边界 |
| [PR1](../../results/protocol-reuse-v1/2026-11-26/delivery-verification.json) | HC1-prefix | independent_queries=184; adapter_comparisons=1104; timed_classifier_calls=4680 | 协议查询与日志重放，区分规划内命中 |
| [HP1](../../results/host-prefix-v1/2026-11-26/delivery-verification.json) | HC1-prefix | blend_files=168; reopened_blend_files=168 | 跨轮双宿主、保存场景独立重开 |
| [CF1](../../results/component-reuse-v1/2026-11-27/delivery-verification.json) | HC1-components | main_queries=144; new_negative_queries=144; inherited_queries=119; comparisons=2442 | 独立参照；同分解无缓存公平对照 |
| [IB1](../../results/incremental-baselines-v1/2026-11-27/delivery-verification.json) | HC1-components | new_main_queries=288; new_negative_queries=108; inherited_queries=407; comparisons=5621; timed_queries=10080 | 构造轨迹强基线；重复末查询另计 |
| [HC2](../../results/binding-semantics-v2/2026-11-30/delivery-verification.json) | HC2-S1 | actual_source_queries=300; comparisons=9275; timed_queries=5325; blend_files=48 | 同值绑定接管修订；独立参照/真实调用重解释 |
| [HS1](../../results/hc2-smt-v1/2026-11-30/delivery-verification.json) | HC2-S1 | validation_source_entries=1752; validation_inputs=1335; ordering_inputs=77; timed_calls=1800 | 独立有限SMT与全历史重放 |
| [OS1](../../results/order-search-v1/2026-11-30/delivery-verification.json) | HC2-S1 | inputs=277; mode_comparisons=1108; smt_inputs=708; timed_calls=5540 | 独立全边集/顺序、SMT核验 |
| [OS2](../../results/order-search-v2/2026-12-01/delivery-verification.json) | HC2-S1 | inputs=535; mode_comparisons=2140; smt_inputs=1671; timed_calls=10700 | 受限边集最优性、反向必要边、SMT |
| [OS3](../../results/order-search-v3/2026-12-01/delivery-verification.json) | HC2-S1 | mode_comparisons=3176; smt_inputs=3015; observed_calls=340; timed_calls=15880; inputs_from_four_modes=794 | 独立源值/绑定值覆盖；保护提交前缀归约 |
| [OS4](../../results/order-search-v4/2026-12-01/delivery-verification.json) | HC2-S1 | mode_comparisons=4228; smt_inputs=3813; observed_calls=340; timed_calls=21140; inputs_from_four_modes=1057 | 独立入口/原子字段覆盖和消融 |
| [FG1](../../results/fallback-gap-v1/2026-12-01/verification.json) | HC2-S1 | 诊断与文件核验，不新增主样本 | 遗留回退诊断；不与JE1叠加 |
| [JE1](../../results/joint-entry-v1/2026-12-01/delivery-verification.json) | HC2-S1 | unique_inputs=1212; mode_comparisons=2424; observed_calls=340; timing_samples=7272 | 联合入口覆盖、独立SMT和原生宿主 |
| [SV1](../../results/servois2-bridge-v1/2026-12-02/delivery-verification.json) | HC2-limited-author-bridge | final_inputs=86; final_external_calls=258; retained_failed_attempt_calls=24 | 作者verify实际执行；非参数化synth |
| [OC1](../../results/order-constraints-v1/2026-12-02/delivery-verification.json) | HC2-S1 | unique_inputs=1389; mode_comparisons=5556; smt_unique=881; smt_executed=857 | 独立顺序/SMT/双宿主 |
| [AE1](../../results/active-entry-v1/2026-12-03/delivery-verification.json) | HC2-S1 | unique_inputs=1653; new_inputs=264; main_comparisons=4959; baseline_supplement_comparisons=1653 | 独立边集、SMT；精简N2补充比较不算新输入 |
| [SV2](../../results/servois2-multievent-v1/2026-12-03/delivery-verification.json) | HC2-limited-author-bridge | unique_inputs=150; new_inputs=64; supplemental_reference_prefixes=1091 | 作者多事件verify；2–3事件无观察历史片段 |
| [PO1](../../results/protocol-opportunities-v1/2026-12-03/delivery-verification.json) | HC2-S1 | traces=52; planner_uses=120; actual_detector_calls=831; unique_detector_inputs=374 | 脚本化持续编辑、独立边集；非新宿主 |
| [NH1](../../results/n2-host-v1/2026-12-03/delivery-verification.json) | HC2-S1 | unique_root_queries=9; unique_detector_queries=28 | 双版本原生三端TCP与故障，独立重开 |
| [SV3](../../results/servois2-history-v1/2026-12-03/delivery-verification.json) | HC2-limited-history-bridge | unique_inputs=116; ablation_cases=4; guarded=11 | 作者base/parent有限桥接；六事件仍域外 |
| [NB1](../../results/necessity-baseline-v1/2026-12-03/delivery-verification.json) | HC2-S1 | unique_inputs=1781; new_distinct=12; comparisons=5343 | 通用前提保护、独立全边集与Free投影 |
| [CB1](../../results/c10-baseline-v1/2026-12-03/delivery-verification.json) | HC2-S1 | unique_inputs=1797; new_distinct=16; comparisons=7188; servois2_author_calls=1102 | 通用O1–O4、独立边集、作者verify |
| [SS1](../../results/servois2-synth-v1/2026-12-03/delivery-verification.json) | parameterized-pairwise | specs=12; synth_runs=38; verify_calls=88; online_instances=240; online_timing_samples=6000 | 作者synth/verify，词表与结构盲区分列 |
| [ME1](../../results/multievent-scale-v1/2026-12-03/delivery-verification.json) | HC2-M1 | manual_witnesses=24; detection_queries=240; planning_queries=90; detect_timing_samples=2640; plan_timing_samples=540 | 独立trace SMT、ideal BFS、规划最优性 |
| [MH1](../../results/multievent-host-v1/2026-12-03/delivery-verification.json) | HC2-M1 | unique_root_queries=23; unique_detector_queries=46 | 独立预检、原生三端故障网络与重开 |
| [IS1](../../results/prefix-checkpoint-v1/2026-12-04/delivery-verification.json) | HC2-M1 | inherited_unique=2106; new_unique=60; boundary_checks=25; timed_calls=540 | 60新查询独立拓扑重放；继承回归；反例差异复验 |
| [FP1](../../results/float-boundary-v1/2026-12-04/delivery-verification.json) | native-numerical-domain | unique_scenes=363; final_totals={"accepted":464,"cases":1452,"numeric_guard":262,"objects":17904,"reopened":32,"unsupported_mapping":726} | Fraction误差/条件上界；双版本两映射及只读重开 |

## 必须保留的分母与口径

1. SR1/SR2 的快照效果、RR1 的响应式、HC1、HC2-S1、HC2-M1 不属于同一契约；即使载荷相同也不能混为一次验证。
2. 继承、重解释、消融、模式比较、solver调用与计时重复都不是新增独立样本。实验内独立生成输入也不代表统计独立或真实用户代表性。
3. HC2 的9275是比较次数，包含继承和重复；早先A1已核对对应1855条调用、1186个不同输入。不要把9275写成样本量。
4. UNKNOWN、UNKNOWN_GUARD、范围外、预算停止、正常拒绝和运行失败分列。SAFE比例不是成功率，拒绝也不自动是过度协调。
5. 网络消息、去重提案、提交轮、原生求值步骤、保存/重开文件分别计量；重开文件不是新增协同会话。
6. ME1 的约354.8倍对应 k=16 宽并发组仅1个SAFE输入（该组共20输入）；全组配对比值中位数为0.781748，不能把单例提升写成全组提升。
7. ME1 的1415→178是全部90规划输入的检测总调用；7个需多次检查的子集为1332→95。规划调用数、单次耗时与完整搜索时间不能混写。
8. IS1新集60个均SAFE；三次重复只用于配对计时。FP1为363不同场景、1452最终执行，另有保留的失败/修订轮次，不叠加成独立样本。

## 首次文件扫描

扫描35份研究回执，解析193236条哈希引用；最新链的26424项不可变文件逐字节通过。
当前路径匹配193178，封存同字节副本匹配16，未定位42。后两类不能表述为原路径全部一致。细项见 inventory.json；总账按启动时rev59备份核验。

数据：[catalog.json](../../results/thesis-evidence-v1/2026-12-04/catalog.json)、[inventory.json](../../results/thesis-evidence-v1/2026-12-04/inventory.json)、[ME1口径重算](../../results/thesis-evidence-v1/2026-12-04/corrections.json)。

## 补核后的最终口径

上述42条初始未定位引用已逐项处理：24条定位到字节一致的文件/历史副本，
10条经现有WSL Ubuntu直接读取运行时文件后匹配；剩余8条不冒充字节通过：

- 5条属于旧版可变总账，未在本轮限定备份路径找到完全一致的历史字节。
- 3条指向同一旧版SV1交付辅助脚本closeout.py；原回执哈希与当前脚本不同，
  该差异在OC1/AE1就已记录。本轮不修改脚本或旧回执，不猜测差异成因。

因此193236条哈希引用中，193228条有匹配的当前文件或留存内容，8条为披露的历史版本缺口；
这不是193236个实验输入。FP1最新链的26424项非可变产物全部匹配。
补核见[reconciliation.json](../../results/thesis-evidence-v1/2026-12-04/reconciliation.json)；
逐项缺口指针也保存在其中。旧总账不是最新研究状态的权威来源。

统计字段约定：unique/input/case须结合该行契约理解；comparison是模式比较，
smt_query/check是求解/检测调用，timed_*是含重复的成本样本，blend/reopened是文件/重开次数，
new与inherited分列。FP1的scene是数值场景，不是一次多用户会话。
