# ME1：突破五事件子集穷举与三提案边集穷举边界的可扩展冲突判定与顺序规划

日期：2026-12-03（Asia/Shanghai）。接续 [SS1：Servois2参数化谓词合成与静态O1–O4对照](research-progress-2026-12-03-servois2-synth.md)。

前序 `HC1` 至 `SS1` 的全部研究实验均受限于两道指数硬上限：冲突判定要求总事件数 $k = |H| + |P| \le 5$（因独立参照枚举 $k!$ 全排列、候选引擎遍历 $2^k$ 子集位掩码，连双轮三客户端共 6 个事件亦返回 `UNKNOWN`），顺序协调规划要求并发提案数 $p = |P| \le 3$（因边子集空间为 $2^{p(p-1)}$）。本轮升级契约标识为 `HC2-M1-unbounded-same-value-binding-v1`（见 [契约说明](../experiments/multievent-scale-v1/CONTRACT.md)，保持 `HC2-S1` 全部语义规则 100% 不变，仅解除 $k \le 5$ 与 $p \le 3$ 基数上限并严格分列统计口径），按预注册 [实验协议](../experiments/multievent-scale-v1/PROTOCOL.md) 完成理论复杂度刻画、非阶乘独立参照对齐、$k = 6..32$ 检测扩展验证与 $p = 4..6$ 规划扩展验证。

---

## 1. 三项核心理论结果与文献归属边界

详细推导见 [证明笔记](../experiments/multievent-scale-v1/PROOF_NOTES.md)。遵循不夸大原创的一贯准则：偏序理想表示归属 **Birkhoff（1937）/ Mazurkiewicz 迹理论**，区间传播归属 **Cousot & Cousot（1977）**，阻断子句最小命中集归属**惰性约束生成 / CEGAR**；本阶段确立的是 `HC2` 协同依赖模型下的**精确复杂度二分与领域归约定理**：

1. **定理 1（前缀汇合冗余性与相位链坍缩）**：给出三组 $O(k^2)$ 位掩码充要条件 `O_expr`、`O_step_free`、`O_free_x`。一旦三者满足，任意无环序理想 $I \subseteq E$ 的全部合法拓扑序必收敛到同一状态 $S(I)$（`subset_order_difference` 不可能作为最小反例出现），且每个对象的表达式与自由值演化从 $2^k$ 子集坍缩为沿 $\prec_{\text{exec}}$ 全序排列的至多 $k+1$ 个相位。
2. **定理 2（`HC2-M1` 冲突判定的 `co-NP` 完全性与多项式/单状态完备分解）**：
   - **难解边界**：通过从 `SUBSET-SUM` 到含 2-输入 `affine` 与两个 `select` 阈值节点的固定依赖图上 `binding_takeover_value_mismatch` 的多项式归约，证明一般 `HC2-M1` 安全性判定为 **`co-NP`-完全**；同时构造纯 `affine` 下的多写幂等重叠抵消反例（`b2_multiwrite_overlap_cancel_conflict`），证明仅做单事件探针而不检验线性型系数零变差是不健全的。
   - **可解片段与完备兜底**：`poly_summary` 通过 $O(|V|+|E_\cup|)$ Tarjan 强连通分量检查无环性，并沿依赖锥自底向上传播**坍缩线性型** $\beta_v + \sum_r \alpha_{v,r} r$（自动消去菱形共享源 $s - s = 0$ 与零权重传递链）及单事件边界探针；对耦合抵消或跨越 `select` 阈值的未决守卫诚实返回 `UNKNOWN_GUARD`，由完备模式 `exact_summary` 转化为仅含 $\le k$ 个布尔变量与单状态实数变量的**单状态序理想 Z3 查询**精确求解，彻底消除 $2^k$ 子集枚举。
3. **定理 3（顺序规划的理想阻断子句充要性与跨分量捷径保持）**：因附加调度边 $\Delta E \subseteq P \times P$ 仅收缩序理想族 $\mathcal{I}(E, \prec)$ 而不改变因果观察集，任何经核实的极小失败跃迁 $I^* \xrightarrow{e^*} I^* \cup \{e^*\}$ 均强制任意 `SAFE` 扩展直接命中阻断子句 $C(I^*, e^*)$，且由于 $\mathcal{I}(\prec_{\text{rel}}) \subseteq \mathcal{I}(\prec_0)$，搜索中途学到的子句对整棵搜索树**全局有效**，天然保留跨对象分量的同客户端 `parent` 传递捷径（避免按对象分量独立规划导致的非最优多加边）。

---

## 2. 四组语料全量正确性核验与四项必要性消融

汇总见 [主验证汇总](../results/multievent-scale-v1/2026-12-03/validated/summary.json)。完全不导入候选定理的独立符号步迹参照 `trace_smt_oracle` 在 $k$ 步轨迹上直接编码单步合法性、有向环子集见证与活跃效果/接管检查：

1. **Cohort A（继承 `CB1` 全部 1,797 个互异查询）**：
   - **`A1` 原域内 1,793 例**：`exact_summary` 与 `cegar_plan` 在 `status`、`base_label`、`min_edges` 及接受终态上与 `CB1` 的 `exact` / `generic_c10` **100% 一致**；且全集规划底层检测调用由 `generic_c10` 的 `2,760` 次进一步降至 **`2,339` 次**。
   - **`A2` 原五事件超限控制 4 例**（[a2_lifted_controls.json](../results/multievent-scale-v1/2026-12-03/validated/a2_lifted_controls.json)）：在不回写旧契约统计的前提下，4 例 $k=6$ 控制样本首次获得精确判定与规划结果（`six_events_remain_unknown` 基底 `SAFE`/`min_edges=0`；`os3:os2:six_events` 与 `six_event_cap_rejected` 均为 `PLANNED`/`min_edges=2`；`os3:os2:os1:hs1:six_events` 为 `UNRESOLVED`），全部经 `exact_summary == ideal_bfs == trace_smt_oracle` 及零信任规划核验器四方确认。
2. **Cohort B（24 个手算理论、小工具与多提案见证，[manual_records.json](../results/multievent-scale-v1/2026-12-03/validated/manual_records.json)）**：
   - 24/24 例全部满足 `exact_summary == ideal_bfs == trace_smt_oracle == 预期标签`（$k \le 7$ 同时匹配 `topo_replay_oracle`）；
   - 6 个 `SUBSET-SUM` `co-NP` 归约样本（$k \in \{8, 10, 12\}$）、2 个多写幂等重叠样本与 2 个动态相位 SCC 样本上，`poly_summary` 全部保守返回 `UNKNOWN_GUARD`（**0 误判**），`exact_summary` 全部在 `0–30 ms` 内精确解出（对比 `m10_unsat` 上 `ideal_bfs` 耗时 `6.77s`）；其余 14 例（含菱形共享源抵消、零权重深链、已决分支 `select`）均由 `poly_summary` 零求解器调用直接判出；
   - 8 个 `B5` 规划见证（含 `NH1` 双轮六事件协同及 $p = 3..6$ 多提案场景）全部达到精确最优 `min_edges`。
3. **四项必要性消融（[ablations.json](../results/multievent-scale-v1/2026-12-03/validated/ablations.json)）**：
   - 忽略 `O_expr` 非因果调度覆盖误放 `b4_scheduled_noncausal_expr_overwrite_conflict` 为 `SAFE`；
   - `O_step_free` 仅查极小理想 $I_{\min}(e)$ 误放 `b4_concurrent_binder_before_raw_conflict` 为 `SAFE`；
   - `O_takeover` 仅做单事件探针误放 `b2_multiwrite_overlap_cancel_conflict` 为 `SAFE`；
   - 按对象分量独立规划再合并在 `b5_cross_component_parent_shortcut` 上给出 `2` 条边，劣于全局 `cegar_plan` 的最优单边 `[['p2', 'q1']]`（`min_edges = 1`）。
4. **Cohort C（240 个 $k \in \{6, 8, 12, 16, 24, 32\}$ 分层检测样本）与 Cohort D（90 个 $p \in \{4, 5, 6\}$ 规划样本）**：
   - Cohort C **全部 240 / 240 例（100%）**同时通过独立 `trace_smt_oracle`、`ideal_bfs` 与 `exact_summary` 核验（`bitmask_2k` 在 $k \le 16$ 的 160 例上一致，$k \ge 24$ 超 $2^{16}$ 上限）；且在非人为构造小工具的 240 例协同负载上，**`poly_summary` 直接覆盖率达 `240 / 240`（100.0%，0 次 Z3 调用）**。
   - Cohort D **全部 90 / 90 例（100%）**（`35` `PLANNED` / `55` `UNRESOLVED`）通过零信任独立最优性核验（其中 $p=4$ 的 30 例同时与全边集偏序闭包枚举完全一致）。

---

## 3. 规模扩展配对计时与诚实归因分析

独立计时会话（Cohort C 检测 `2,640` 次运行、Cohort D 规划 `540` 次运行，随机打乱模式顺序；见 [配对计时汇总](../results/multievent-scale-v1/2026-12-03/measured/summary.json)）：

### 3.1 多事件冲突检测（$k = 6..32$）

| 档位与负载模式（每组 20 例） | `bitmask_2k` 中位 (ms) | `ideal_bfs` 中位 (ms) | `poly_summary` 中位 (ms) | `exact_summary` 中位 (ms) | `exact / ideal_bfs` 中位数 |
|---|---:|---:|---:|---:|---:|
| `k=6` `R_session` / `R_concurrent` | 3.91 / 7.27 | 4.01 / 7.06 | 3.19 / 4.30 | 3.13 / 4.33 | 0.8003 / **0.6012** |
| `k=8` `R_session` / `R_concurrent` | 6.86 / 8.45 | 7.29 / 7.72 | 5.78 / 5.93 | 5.78 / 5.95 | 0.8282 / **0.7886** |
| `k=12` `R_session` / `R_concurrent` | 17.84 / 15.72 | 17.67 / 14.26 | 15.28 / 10.48 | 15.59 / 10.70 | 0.9233 / **0.7226** |
| `k=16` `R_session` / `R_concurrent` | 33.22 / 19.59 | 30.69 / 19.53 | 28.48 / 15.70 | 28.20 / 15.44 | 0.9128 / **0.7817** |
| `k=24` `R_session` / `R_concurrent` | 超上限 ($2^{24}$) | 81.43 / 40.38 | 78.94 / 30.45 | 78.94 / 29.68 | 0.9606 / **0.7340** |
| `k=32` `R_session` / `R_concurrent` | 超上限 ($2^{32}$) | 157.08 / 50.92 | 149.88 / 39.53 | 153.91 / 39.05 | 0.9860 / **0.7825** |

**关键机制归因（不掩盖基线有利情况）**：
- 在宽并发 `CONFLICT` 样本上，`ideal_bfs` 往往在第 14–17 个可达理想处即遇到浅层双事件冲突提前返回，此时 `exact_summary` 仍稳定快约 `21%–40%`；在持续会话 `R_session` 上，因所有模式共享 $O(k^2 |V|)$ 的生成视图前缀重放 `prepare_effects`，两者耗时比随 $k \to 32$ 趋近 `0.96–0.99`。
- 真正的**指数分水岭**出现在**宽并发 `SAFE` 批次**（`ideal_bfs` 无法提前终止，必须遍历全部 $2^w$ 个可达理想）：在 Cohort C 的 `R_concurrent` `SAFE` 子集上，`exact_summary / ideal_bfs` 配对比值中位数随规模呈指数级下降：
  - `k=6`（13 例，最大理想数 21）：`4.36 ms` vs `7.79 ms`（比值 **0.5215**）；
  - `k=8`（7 例，最大理想数 69）：`6.67 ms` vs `29.23 ms`（比值 **0.2208**，快 **4.5×**）；
  - `k=12`（4 例，最大理想数 773）：`12.16 ms` vs `425.66 ms`（比值 **0.0274**，快 **36.5×**）；
  - `k=16`（1 例，最大理想数 4,613）：**`14.77 ms` vs `5,241.94 ms`**（`bitmask_2k` 为 `5,775.97 ms`，比值 **0.0028**，快 **355×**）。

### 3.2 多提案顺序协调规划（$p \in \{4, 5, 6\}$）

| 提案规模 | 总样本数 | `staged_enum` 总检测调用 | `cegar_plan` 总检测调用 | 全体中位比值 | 触发多步搜索样本表现（`staged` → `cegar`） |
|---|---:|---:|---:|---:|---|
| `p = 4`（12 候选边） | 30 | 67 | **39** | 1.0092 | 2 例：检测 `39 → 11` 次，最慢例 `321.43 ms → 78.53 ms`（比值 **0.2443**） |
| `p = 5`（20 候选边） | 30 | 179 | **52** | 0.9982 | 2 例：检测 `151 → 24` 次，最慢例 `1,203.52 ms → 198.95 ms`（比值 **0.1653**） |
| `p = 6`（30 候选边） | 30 | 1,169 | **87** | 1.0018 | 3 例：检测 `1,142 → 60` 次，最慢例 `7,715.81 ms → 662.27 ms`（比值 **0.0858**） |

- 诚实区分静态单次检出与实际搜索：90 例中 83 例（`92.2%`）在首轮基底检查或静态 `O1–O4` 证书处 1 次调用即结束，两规划器做完全相同工作故全体中位比值约 `1.00`；一旦进入静态规则未覆盖的多步搜索区域（共 7 例），总检测调用从 `1,415` 次压缩至 **`178` 次**，在 $p=6$ 无解复杂交织样本上耗时从 `5.42–7.72 s` 降至 **`0.48–0.66 s`**（加速 **11.2×–11.6×**）。

---

## 4. 下一步研究收束

1. **算法内核层面**：至此，`HC2` 主线已完成从五事件子集穷举到任意规模相位链/锥区间摘要（`exact_summary`）与全局理想阻断子句规划（`cegar_plan`）的升级，同时发现当历史长度 $k$ 增至 32 时，剩余耗时主要来自逐事件从初态重放生成上下文 `prepare_effects`（$O(k^2 |V|)$，这也是经典增量快照检查点可以线性化至 $O(k |V|)$ 的工程/算法环节）。
2. **宿主与总清单推进建议（对应 `P8` / `P9`）**：
   - 将已验证的 `exact_summary` + `cegar_plan` 接入**隔离的多轮持续编辑双版本 Blender（4.5.15 / 5.2.3）三客户端宿主测试**（直接解除 `NH1` 中的五事件轮次限制，在连续 3–5 轮、总事件 $k = 9..15+$ 及含网络乱序/重连/拒绝保留的真实 TCP 会话中端到端验证 `P8`）；
   - 或开展备选的**并发重设父级坐标系意图保持**语义与判定对照；同时继续合规跟进 `P12/P18` 全文。日常插件 `CoDesign 0.1` 保持冻结，`P4b–P9` 总体继续开放。

## 5. 复核入口

- [源码与复核说明](../experiments/multievent-scale-v1/README.md)
- [交付审查回执](../results/multievent-scale-v1/2026-12-03/delivery-verification.json)
