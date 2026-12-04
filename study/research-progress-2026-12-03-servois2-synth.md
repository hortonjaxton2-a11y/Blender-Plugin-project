# SS1：Servois2 参数化谓词合成（synth）与静态 O1–O4 义务分析对照

日期：2026-12-03（Asia/Shanghai）。接续 [CB1：C10证明义务归属与基线对照](research-progress-2026-12-03-c10-baseline.md)。

前序 `SV1–SV3` 与 `CB1` 仅调用了 Servois2 原作者程序的实例级 `verify` 接口，尚未检验其核心**参数化交换条件合成（`synth`，TACAS 2018 / ATVA 2023）**在 `HC2` 操作语义下的真实表达边界、离线合成代价与在线摊销收益。本轮按预注册 [实验协议](../experiments/servois2-synth-v1/PROTOCOL.md) 完成 `T1–T6` 六类参数化规格、两套词表（`G_atomic` / `G_domain`）、四种启发式共 **38** 次 WSL 原作者 `synth` 运行（含 **88** 次 `verify` 形式化核验与 **12** 次非空 `SAT` 检查），并在 **240** 个精确有理数实例（**6,000** 次配对计时）与 **3** 类多事件结构边界上同标准对比静态 `generic_c10`（`O1–O4`）。

核心结论双向明确且不夸大任何一方：
1. **词表先验依赖**：不预先提供领域仿射求值项时（`G_atomic`），Servois2 在全部含绑定接管/源值域的任务（`T4–T6`）上完备率为 **0 / 9（0%）**，在线直接覆盖率仅 **50.0%（120 / 240）**；显式注入领域仿射求值项（`G_domain`）后，ATVA 2023 的 `poke2` 启发式达到 **6 / 6（100%）** 完备合成，在线直接覆盖率达 **100.0%（240 / 240）**。通用 CEGAR 合成并不能免除对 `HC2` 表达式求值语义的领域建模。
2. **离线非线性合成开销 vs. 在线摊销收益**：在 `G_domain` 下，双输入原子双源规格 `T6` 产生 **105** 个实数非线性候选谓词，`simple`、`poke` 与 `--lattice` 构造均触发 `8.0s` 超时，唯独 `poke2` 在 `5.53s`（53 次 Z3 `NRA` 查询）内合成精确析取守卫；因此将 `synth` 用于动态依赖图的在线即时合成并不可行。但对离线预合成成功的固定双操作模板，内存直接求值合成公式的中位耗时仅 **11.05–11.20 µs**（`generic_c10` 为 **446.90 µs**，配对比值中位数 **0.0190**）。
3. **两两合成的结构盲区**：3 个手算多事件/控制边界证实，即便双操作模板 100% 完备，两两交换性仍对**三绑定局部两两 `SAFE` 但整体成环**、**跨 `base`/`parent` 的因果观察替代链**以及**分段 `select` 控制不等式**存在结构盲区，必须依赖 `generic_c10` 的多事件图/前沿分析统一处理。

## 1. 离线合成矩阵：词表表达力与启发式扩展性

汇总见 [离线合成汇总](../results/servois2-synth-v1/2026-12-03/synthesized-final/summary.json)、[逐次运行记录](../results/servois2-synth-v1/2026-12-03/synthesized-final/records.json) 与 [前提非空检查](../results/servois2-synth-v1/2026-12-03/synthesized-final/nonvacuity.json)。12 份规格（`T1–T6 × {G_atomic, G_domain}`）全部通过作者 `parse` 与 Z3 `(and oper (not err) precondition)` `SAT` 非空核验；38 次合成共触发 **1,666** 次内部 Z3 查询（总墙钟 `176.24s`，硬超时 `0` 次），全部 `38 / 38` 组 `(phi, phi_tilde)` 均通过作者 `verify` 可靠性核验（`all_phi_sound = true`，`all_phi_tilde_sound = true`）。

| 任务 | 词表 | 候选谓词数 | `simple`（完备 / Z3次数 / 耗时） | `poke`（完备 / Z3次数 / 耗时） | `poke2`（完备 / Z3次数 / 耗时） | `poke2` 合成的 `phi` 核心形式 |
|---|---|---:|---|---|---|---|
| `T1_raw_vs_raw` | `G_atomic` | 6 | 是 / 6 / 0.89s | 是 / 9 / 1.24s | **是** / 8 / 0.97s | `vq = vp` |
| `T1_raw_vs_raw` | `G_domain` | 6 | 是 / 6 / 0.67s | 是 / 9 / 1.07s | **是** / 8 / 0.92s | `vq = vp` |
| `T2_bind_vs_bind` | `G_atomic` | 15 | 是 / 21 / 2.13s | 否 / 82 / 8.16s (超时) | **是** / 48 / 4.77s | `wq = wp /\ bq = bp` |
| `T2_bind_vs_bind` | `G_domain` | 28 | 是 / 21 / 2.27s | 否 / 83 / 8.14s (超时) | **是** / 74 / 7.36s | `wq = wp /\ bq = bp` |
| `T3_raw_vs_bind_unordered` | `G_atomic` | 10 | 是 / 3 / 0.32s | 是 / 3 / 0.41s | **是** / 3 / 0.35s | `false`（`phi_tilde = true`） |
| `T3_raw_vs_bind_unordered` | `G_domain` | 15 | 是 / 3 / 0.38s | 是 / 3 / 0.40s | **是** / 3 / 0.39s | `false`（`phi_tilde = true`） |
| `T4_takeover_1input` | `G_atomic` | 10 | 否 / 68 / 7.91s | 否 / 71 / 8.15s (超时) | 否 / 72 / 8.15s (超时) | 仅退化零值特例（如 `xb=0 /\ latchp=bq`） |
| `T4_takeover_1input` | `G_domain` | 15 | 否 / 70 / 8.16s (超时) | 是 / 49 / 5.58s | **是** / 28 / 3.16s | `latchp = wq * xb + bq` |
| `T5_takeover_var_source` | `G_atomic` | 15 | 否 / 70 / 7.10s | 否 / 23 / 2.34s (穷尽) | 否 / 15 / 1.67s (穷尽) | `false`（原子谓词无区分力提前终止） |
| `T5_takeover_var_source` | `G_domain` | 28 | 否 / 80 / 8.17s (超时) | 是 / 77 / 7.57s | **是** / 35 / 3.46s | `latchp = wq*xba+bq \/ latchp = wq*xbb+bq` |
| `T6_takeover_2input_atomic` | `G_atomic` | 36 | 否 / 81 / 8.14s (超时) | 否 / 83 / 8.15s (超时) | 否 / 83 / 8.15s (超时) | 仅全零/全等退化合取项 |
| `T6_takeover_2input_atomic` | `G_domain` | 105 | 否 / 81 / 8.17s (超时) | 否 / 84 / 8.17s (超时) | **是** / 53 / 5.53s | `latchp = wq*xba+uq*xca+bq \/ latchp = wq*xbb+uq*xcb+bq` |

另对 `T5/T6` 的 `G_domain` 运行 `poke2_lattice`（`--poke2 --lattice --lattice-timeout 8.0`）：`T5` 构建 56 节点蕴含格使总耗时由 `3.46s` 增至 `4.42s`（Z3 查询 `35 → 43`）；`T6` 在 105 个非线性实数谓词上的格构造直接耗尽 `8.0s` 格超时（`predicates_in_lattice = 0`）后回退 `poke2`，总墙钟达 `13.26s`（Z3 查询 `107` 次）。整体完备率为 `G_atomic` **8 / 18**、`G_domain` **15 / 20**。

## 2. 上游 Servois2 ATVA 2023 CLI 缺陷定位与留存

首次执行 `ss_wsl_synth.py` 时，第 0 号任务虽正确合成 `phi = (= m2_rawq_vq m1_rawp_vp)` 与 `phi-tilde = (not (= m2_rawq_vq m1_rawp_vp))`，但调用作者 `verify --ncom` 核验 `phi-tilde` 时返回 `Valid: false`。核查固定源码 `references/algorithm-baselines/servois2-atva2023-v1/source/servois2/src/run.ml` 第 183–209 行确认：`RunVerify` 解析 `--ncom` 存入 `let ncom = ref false`，但在第 207 行构造 `verify_options` 时遗漏了 `ncom = !ncom`，导致 `verify --ncom` 实际退化为检验正交换性；而第 219–220 行 `--complete` 分支显式传入 `ncom = true` 与 `EUop(Not, cond_smt)`。

遵循严格留存原则，首次异常原封保存于 [首次运行异常记录](../results/servois2-synth-v1/2026-12-03/synthesized/failure.json)（详见 [运行记录](../experiments/servois2-synth-v1/RUN_NOTES.md)），不修改原作者二进制，在 `ss_wsl_synth_final.py` 中对 `(not <phi_tilde>)` 调用 `verify --complete`，直接触发第 220 行的原作者 `ncom = true` 检验路径完成双向核验。

## 3. 在线实例覆盖率、配对耗时与多事件结构边界

在同一 Windows Python 3.12 环境中对固定种子生成的 **240** 个精确有理数实例（每族 40 例，含正反例、分式权重、零权重解绑 `R1` 与多源取值）求值 `poke2` 合成出的 `(phi, phi_tilde)`，并与 `generic_c10`、`nb1_prereq` 及独立全边集参照比对（见 [在线测量汇总](../results/servois2-synth-v1/2026-12-03/online-measured/summary.json) 与 [结构边界记录](../results/servois2-synth-v1/2026-12-03/online-measured/structural_boundaries.json)）。严格将离线 WSL 进程级秒级耗时与在线 Windows 内存微秒级求值分列，不作跨系统相除：

| 任务族（每族 40 例） | `G_atomic` 直接判定 / 回退 | `G_domain` 直接判定 / 回退 | `nb1_prereq` 中位 (µs) | `generic_c10` 中位 (µs) | `synth_atomic_hybrid` 中位 (µs) | `synth_domain_hybrid` 中位 (µs) | `synth_domain_pure` 中位 (µs) |
|---|---|---|---:|---:|---:|---:|---:|
| `T1_raw_vs_raw` | 40 / 0（100%） | 40 / 0（100%） | 223.00 | 222.80 | 4.50 | 4.10 | 4.20 |
| `T2_bind_vs_bind` | 40 / 0（100%） | 40 / 0（100%） | 335.55 | 334.05 | 8.30 | 7.40 | 7.25 |
| `T3_raw_vs_bind_unordered` | 40 / 0（100%） | 40 / 0（100%） | 589.75 | 569.95 | 1.70 | 1.60 | 1.40 |
| `T4_takeover_1input` | 0 / 40（0%） | 40 / 0（100%） | 475.45 | 504.85 | 492.85 | 14.50 | 14.30 |
| `T5_takeover_var_source` | 0 / 40（0%） | 40 / 0（100%） | 735.25 | 722.75 | 957.50 | 32.30 | 31.40 |
| `T6_takeover_2input_atomic` | 0 / 40（0%） | 40 / 0（100%） | 1402.05 | 1441.65 | 1400.35 | 39.50 | 37.85 |
| **全体 240 例汇总** | **120 / 120（50.0%）** | **240 / 0（100.0%）** | **434.20** | **446.90** | **189.05** | **11.20** | **11.05** |

- **零误判验证**：在全部 `240 × 2 = 480` 次纯公式求值与 `6,000` 次配对计时采样中，错误判定数为 **0**（`G_atomic` 在 `T4–T6` 未命中正反公式时诚实返回 `UNKNOWN_INCOMPLETE` 并回退 `generic_c10`）。
- **配对比值中位数**：全体 240 例上 `synth_domain_hybrid / generic_c10` 中位数为 **0.0190**，`synth_atomic_hybrid / generic_c10` 为 **0.4525**，`generic_c10 / nb1_prereq` 为 **1.0023**。这表明预编译闭式守卫适合加速高频固定二元操作对，但一旦词表不足回退，其开销即退回完整图分析。
- **三类两两合成结构盲区全部复现**：
  1. `three_binding_cycle_pairwise_blind`：3 个初态同值绑定（`a <- b, b <- c, c <- a`）的**全部 3 个二元子集均为 `SAFE`**，但三元批次因成环 `UNRESOLVED`（`generic_c10` 经 `forced_definition_cycle` 仅 1 次检查直接检出）；
  2. `causal_history_retirement_four_events`：孤立看历史写 `h(a=0)` 与并发写 `r(a=1)` 冲突，但观察 `h` 的 `p(a=1)` 因果替代了 `h`，使四事件整体 `PLANNED`（`generic_c10` 经 `O2/O3/O4` 2 次检查解出）；
  3. `select_threshold_control_guard`：分段阈值条件 `<` 超出纯仿射等式词表，由 `generic_c10` 经 `transition_entry_exclusion` 1 次检查直接排除。

## 4. 对课题定位与下一步研究路线的收束

至此，外部通用条件合成工具（`SV1–SV3`、`CB1`、`SS1`）的对照链已完整闭合：
- 通用参数化合成（Servois2 `poke2`）与静态义务分析（`O1–O4`）并非简单替代关系：前者依赖手工注入 `G_domain` 仿射求值项且受限于双方法局部模板与秒级离线 `NRA` 求解成本，后者无需离线合成即可统一处理任意 `base`/`parent` 因果前沿、动态多对象图与多操作成环，但在当前实现中仍受限于 **五事件（$k \le 5$）子集/边集穷举上限**。
- 下一阶段主线重点明确转向：**研究突破五事件子集穷举边界的多事件可扩展冲突检测与顺序规划方法**（先构造避免 $k!$ 全排列爆炸的独立参照与可证明安全的多项式图/摘要判定条件，验证真实规模复杂度优势后再讨论宿主接入），或评估备选的**并发重设父级坐标系意图保持**；同时继续通过合规渠道跟进 `P12/P18` 全文。`CoDesign 0.1` 日常插件保持冻结，`P4b–P9` 总体继续开放。

## 5. 复核入口

- [源码与复核说明](../experiments/servois2-synth-v1/README.md)
- [交付审查回执](../results/servois2-synth-v1/2026-12-03/delivery-verification.json)
