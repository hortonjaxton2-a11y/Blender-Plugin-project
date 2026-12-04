# Blender-Plugin-project 跨会话交接文档（`revision 53 -> 57`，交接回 Codex）

> **当前交接基线（2026-12-03，Asia/Shanghai）**：项目状态总账 [STATE.md](../.research/STATE.md) 已从接手时的 **`revision 53`（`NB1` 之后）** 推进并封存至 **`revision 57`（`MH1` 完成）**。本文档供 Codex 在工作区直接读取并无缝接续后续研究与实验。

---

## 1. 交接全貌与不变红线

### 1.1 四阶段推进总览（`revision 53 -> 57`）

| 修订跃迁 | 阶段代号 | 核心解决的问题 | 实验源码目录 | 阶段研究报告 | 封存回执与受控哈希数 |
|---|---|---|---|---|---|
| `53 -> 54` | **`CB1`** | `C10`（含 `N1/C4/C9/N2`）拆解为通用义务 `O1–O4`，映射经典文献并对照通用基线与 WSL Servois2 | [c10-baseline-v1](../experiments/c10-baseline-v1/README.md) | [research-progress-2026-12-03-c10-baseline.md](research-progress-2026-12-03-c10-baseline.md) | [delivery-verification.json](../results/c10-baseline-v1/2026-12-03/delivery-verification.json)（`24,443` 项） |
| `54 -> 55` | **`SS1`** | 测试 Servois2 原作者参数化交换条件合成（`synth`）在 `HC2` 下的词表依赖、离线开销、在线摊销与结构盲区 | [servois2-synth-v1](../experiments/servois2-synth-v1/README.md) | [research-progress-2026-12-03-servois2-synth.md](research-progress-2026-12-03-servois2-synth.md) | [delivery-verification.json](../results/servois2-synth-v1/2026-12-03/delivery-verification.json)（`25,141` 项） |
| `55 -> 56` | **`ME1`** | 升级契约 `HC2-M1` 解除 $k \le 5, p \le 3$ 硬上限，证明 `co-NP` 完全性、相位链/线性型摘要与理想阻断最小边规划 | [multievent-scale-v1](../experiments/multievent-scale-v1/README.md) | [research-progress-2026-12-03-multievent-scale.md](research-progress-2026-12-03-multievent-scale.md) | [delivery-verification.json](../results/multievent-scale-v1/2026-12-03/delivery-verification.json)（`25,506` 项） |
| `56 -> 57` | **`MH1`** | 零改动复用原生客户端，在双版本 Blender 三客户端真实 TCP 与故障网络下完成连续 3–5 轮（最高 `rev=15, p=5`）宿主与重开验证 | [multievent-host-v1](../experiments/multievent-host-v1/README.md) | [research-progress-2026-12-03-multievent-host.md](research-progress-2026-12-03-multievent-host.md) | [delivery-verification.json](../results/multievent-host-v1/2026-12-03/delivery-verification.json)（`26,174` 项） |

### 1.2 严格遵守并移交的项目红线

1. **日常插件保持冻结**：`plugin/`（[ALGORITHM.md](../plugin/ALGORITHM.md)）与安装包 [CoDesign-0.1.0.zip](../dist/CoDesign-0.1.0.zip) 零字节改动；所有新算法与协议均在 `experiments/` 隔离研究目录内验证。
2. **总计划勾选纪律**：[research-progress-2026-11-24.md](research-progress-2026-11-24.md) 中 `P0–P3`、`P4a` 为 `[x]`，**`P4b` 与 `P5–P9` 仍全部保持 `- [ ]` 开放状态**，不在正式收束前提前勾选完成。
3. **契约与统计口径分列**：`HC2-M1-unbounded-same-value-binding-v1`（解除基数上限）与前序 `HC2-S1-same-value-binding-v1`（$k \le 5, p \le 3$）严格分列统计，不跨契约混合计数；独特算法查询数与跨模式/跨 Blender 版本会话运行次数严格分列。
4. **全链路防篡改回执与异常留存**：每阶段在修改 `STATE.md` 与总计划前均在 `.research/verification/` 保存前一修订字节级备份（`rev53`、`rev54`、`rev55`、`rev56`），每份 `delivery-verification.json` 均逐级锁定前序全部非可变产物 SHA-256；运行过程中发现的序列化差异或上游工具 CLI 缺陷（`CB1`、`SS1`）均原封保留 `failure.json` 并写入 `RUN_NOTES.md`。

---

## 2. 接手后完成的四阶段工作详述

### 2.1 `CB1`（`revision 53 -> 54`）：`C10` 证明义务分解、文献归属与通用基线对照

- **研究动机**：接手时项目的首要断点是核验 `AE1` 中的活跃赋值与绑定入口规则 `C10` 究竟构成新算法贡献，还是像 `NB1` 中的 `N2` 一样已被经典规划/并发/抽象解释文献覆盖。
- **执行内容**：
  1. **证明义务拆解与原文页码核对**（见 [CLAIM_AUDIT.md](c10-overlap-2026-12-03/CLAIM_AUDIT.md) 与 [PROOF_OBLIGATIONS.md](../experiments/c10-baseline-v1/PROOF_OBLIGATIONS.md)）：将对初态自由目标 $t$ 的 `N1/C4–C10/N2` 完整拆解为四项不硬编码操作基数的通用状态义务：
     - `O1`（无恢复动作时所有普通写先于所有非空绑定）$\leftarrow$ `PP91`（AAAI-91，PDF p.3–4 因果链接保护）；
     - `O2`（普通写仅被观察它的后续同目标写或非空绑定因果替代，形成丢弃前沿 $M_{\text{free}}(t)$）$\leftarrow$ `P13`（CSCW 2013，PDF p.4）与 `P26`（PaPoC 2026，PDF p.3, 5 `entails`/`discards`）；
     - `O3`（无恢复动作时自由前沿取值唯一 $|\{v_a \mid a \in M_{\text{free}}(t)\}| \le 1$）$\leftarrow$ `P26`（PDF p.6 §4.1 并发寄存器冲突）+ `O1`；
     - `O4`（若所有极小首绑定 $b \in B_t^{\min}$ 均存在未观察自由写且共同自由值 $v^* \notin D(b,t)$，则无解）$\leftarrow$ `CC77`（POPL 1977，PDF p.2, 7 具体取值集过近似转移守卫）。
  2. **全语料四模式验证与必要性消融**（[validated/summary.json](../results/c10-baseline-v1/2026-12-03/validated/summary.json)）：在继承 `NB1` 的 `1,781` 例 + 新增手算 `16` 例 = **`1,797` 个互异输入**上对比 `oc1`、`nb1_prereq`、`ae1_c10` 与完全不导入基数特判的 `generic_c10`（`7,188` 次比较 / `44,291` 次独立边集尝试全部一致）。`generic_c10` **100%（`942 / 942`）** 覆盖 `AE1` 全部直接无解证书，并额外覆盖 `4` 例多绑定/非传递历史边界（回退数 `15 -> 11`，总检测调用 `2,796 -> 2,760`）；`5` 项破坏单一前提的错误消融在 `781` 个 `PLANNED` 样本上全部复现误拒绝见证。
  3. **WSL Servois2 外部核验与配对成本**（[servois2-verified-final/summary.json](../results/c10-baseline-v1/2026-12-03/servois2-verified-final/summary.json)、[measured/summary.json](../results/c10-baseline-v1/2026-12-03/measured/summary.json)）：对新增样本中 `14` 个域内根查询（`148` 个顺序闭包代表）执行 `1,102` 次主 `verify` + `22` 次错误桥接消融（共 `1,124` 次前提 `SAT`、`1,087` 个前缀符号等价一致；首次 `Fraction` 键序列化异常原样保留于 `servois2-verified/failure.json`）。回放既有 `340` 历史调用、`PO1` `120` 次规划与 `NH1` `52` 轮宿主主集发现 `C10/O3/O4` 触发均为 `0`；`21,564` 次语料计时与 `960` 次轨迹计时中 `generic_c10 / ae1_c10` 中位数为 `1.0068` 与 `1.0016`。
- **阶段结论**：按预注册否证准则，**将 `C10` 与 `N2` 同一定位为已有通用方法在 `HC2` 语义下的领域实现，不再单独主张原创检测规则**。

---

### 2.2 `SS1`（`revision 54 -> 55`）：Servois2 参数化谓词合成（`synth`）与静态 `O1–O4` 双向对照

- **研究动机**：前序 `SV1–SV3` 与 `CB1` 仅使用了 Servois2 的实例级 `verify`，必须正面回答：“原作者的参数化交换条件合成器 `synth`（TACAS 2018 / ATVA 2023）能否自动合成出 `HC2` 的冲突判定条件并替代静态图分析？”
- **执行内容**：
  1. **离线参数化合成矩阵**（[PROTOCOL.md](../experiments/servois2-synth-v1/PROTOCOL.md)、[synthesized-final/summary.json](../results/servois2-synth-v1/2026-12-03/synthesized-final/summary.json)）：设计 `T1–T6` 六类参数化规格 × 两套谓词词表（纯原子状态变量 `G_atomic` vs. 显式注入仿射求值项 `G_domain`）× 四种搜索启发式（`simple`, `poke`, `poke2`, `poke2_lattice`），在 WSL 中执行 **`38` 次原作者 `synth`** + **`88` 次 `verify` 双向核验**（共 `1,666` 次 Z3 查询，总墙钟 `176.24s`，`38/38` 正反公式可靠）。
  2. **定位并留存上游 Servois2 CLI 源码缺陷**（[RUN_NOTES.md](../experiments/servois2-synth-v1/RUN_NOTES.md)）：核查固定源码 `references/algorithm-baselines/servois2-atva2023-v1/source/servois2/src/run.ml` 第 183–220 行，确认上游 `RunVerify` 在第 207 行构造 `verify_options` 时遗漏 `ncom = !ncom`，导致 `verify --ncom` 退化为正交换性检查；保留首轮异常 [synthesized/failure.json](../results/servois2-synth-v1/2026-12-03/synthesized/failure.json)，不改原作者二进制，改经 `--complete` 分支对 `(not phi_tilde)` 触发第 220 行原生 `ncom = true` 路径完成核验。
  3. **在线有理数实例评估与多事件盲区验证**（[online-measured/summary.json](../results/servois2-synth-v1/2026-12-03/online-measured/summary.json)）：在 `240` 个精确有理数实例（`6,000` 次配对计时）与 `3` 个手算多事件边界上同标准测试。
- **阶段结论**：
  - **词表先验不可省**：不含领域仿射求值项时（`G_atomic`），含绑定接管/可变源的 `T4–T6` 完备率为 **`0 / 9`（0%）**，在线直接覆盖率仅 `50.0%`；注入 `G_domain` 后，`poke2` 达 **`6 / 6`（100%）** 完备合成。
  - **离线成本高 vs. 在线闭式快**：双输入双源任务 `T6` 生成 `105` 个实数非线性候选谓词，`simple`/`poke`/`poke2_lattice` 均 `8.0s` 超时，仅 `poke2` 用 `5.53s`（53 次 Z3 `NRA` 查询）解出，不可用于动态依赖图在线即时合成；但对固定二元模板离线预合成后，内存闭式求值中位仅 **`11.05 µs`**（对比 `generic_c10` `446.90 µs`，配对比值 **`0.0190`**）。
  - **两两合成存在三类结构盲区**：① 三绑定局部两两 `SAFE` 但整体成环、② 跨 `base/parent` 的四事件因果替代、③ 分段 `select` 阈值不等式，均无法由二元交换谓词刻画，必须由多事件图与前沿分析统一处理。

---

### 2.3 `ME1`（`revision 55 -> 56`）：突破五事件与三提案指数边界的可扩展冲突判定与顺序规划

- **研究动机**：在 `CB1` 与 `SS1` 厘清二元/小规模边界后，课题真正的算法瓶颈暴露无遗——此前所有实验受限于 $k = |H| + |P| \le 5$（$k!$ 排列与 $2^k$ 子集枚举，连双轮 6 个事件都触发 `UNKNOWN`）与 $p = |P| \le 3$（$2^{p(p-1)}$ 边集枚举）。
- **执行内容**：
  1. **定义升级契约 `HC2-M1` 并建立三项核心理论结果**（[CONTRACT.md](../experiments/multievent-scale-v1/CONTRACT.md)、[PROOF_NOTES.md](../experiments/multievent-scale-v1/PROOF_NOTES.md)，严格将序理想归属 Birkhoff 1937、区间传播归属 CC77、阻断子句归属惰性约束生成/CEGAR）：
     - **定理 1（前缀汇合冗余性与相位链坍缩）**：给出 $O(k^2)$ 位掩码充要条件 `O_expr`、`O_step_free`、`O_free_x`，满足时任意无环序理想的全部拓扑序收敛于唯一状态 $S(I)$，每个对象的表达式与自由值演化从 $2^k$ 子集坍缩为沿 $\prec_{\text{exec}}$ 排列的至多 $k+1$ 个相位；
     - **定理 2（`HC2-M1` 冲突判定的 `co-NP` 完全性与双层摘要分解）**：通过从 `SUBSET-SUM` 到含 2-输入 `affine` 与两个 `select` 节点的 `binding_takeover_value_mismatch` 多项式归约，证明一般 `HC2-M1` 冲突判定为 **`co-NP`-完全**，并构造纯 `affine` 下的**多写幂等重叠抵消反例**（`b2_multiwrite_overlap_cancel_conflict`），证明单事件探针若不配线性型系数零变差检验则不健全；据此实现零求解器的坍缩线性型多项式快路径 `poly_summary`（消去菱形共享源 $s-s=0$ 与零权重链，未决守卫诚实返回 `UNKNOWN_GUARD`）与单状态序理想 Z3 完备求解器 `exact_summary`（仅 $\le k$ 个布尔变量 + 单状态实数变量，彻底消除 $2^k$ 枚举）；
     - **定理 3（全局理想阻断子句充要性与跨分量捷径保持）**：证明附加边 $\Delta E \subseteq P \times P$ 仅收缩序理想族而不改变因果观察集，极小失败跃迁生成的阻断子句 $C(I^*, e^*)$ 对整棵搜索树全局有效，据此实现最小命中集引导规划器 `cegar_plan`，天然保留跨对象分量的同客户端 `parent` 传递单边捷径。
  2. **构建独立非阶乘参照 `trace_smt_oracle` 与四组语料全量验证**（[validated/summary.json](../results/multievent-scale-v1/2026-12-03/validated/summary.json)）：
     - **Cohort A（继承 `CB1` 全部 `1,797` 例）**：`1,793` 例原域内 100% 一致且规划底层检测由 `2,760` 进一步降至 **`2,339`**；`4` 例原六事件超限控制（`A2`）首次精确解出并经四方核验；
     - **Cohort B（`24` 例手算理论/小工具/规划见证）+ `4` 项必要性消融**：6 个 `SUBSET-SUM` 归约例（$k=8..12$）、2 个多写重叠例与 2 个动态相位 SCC 例上 `poly_summary` 零误判返回 `UNKNOWN_GUARD`、`exact_summary` 在 `0–30 ms` 内全解（对比 `m10_unsat` 上 `ideal_bfs` 需 `6.77s`）；4 项消融（`O_expr`、`O_step_free`、`O_takeover`、按分量独立规划丢失单边捷径）全部复现错误或次优；
     - **Cohort C（`240` 例，$k \in \{6, 8, 12, 16, 24, 32\}$）与 Cohort D（`90` 例，$p \in \{4, 5, 6\}$）**：`240 / 240` 检测全量匹配独立 `trace_smt_oracle` 与 `ideal_bfs`，且自然协同负载上 **`poly_summary` 直接覆盖率达 `240 / 240`（100%，0 次 Z3 调用）**；`90 / 90` 规划全量通过零信任最优性核验。
  3. **规模扩展配对计时与瓶颈归因**（[measured/summary.json](../results/multievent-scale-v1/2026-12-03/measured/summary.json)，检测 `2,640` 次、规划 `540` 次）：
     - **宽并发 `SAFE` 批次呈指数级加速**：`exact_summary / ideal_bfs` 中位耗时比从 $k=6$ 的 `0.5215` 降至 $k=8$ 的 `0.2208`（快 `4.5×`）、$k=12$ 的 `0.0274`（快 `36.5×`）、**$k=16$ 的 `0.0028`（`14.77 ms` vs `5,241.94 ms`，快 `355×`）**；
     - **多提案搜索显著降阶**：进入多步搜索的复杂规划样本上总检测调用从 `1,415` 降至 **`178`**（$p=6$ 复杂无解例从 `7,715.81 ms` 降至 **`662.27 ms`**，加速 `11.6×`）；
     - **诚实暴露剩余工程瓶颈**：在 $k=32$ 串行持续会话 `R_session` 上，所有模式共享的逐事件从初态重放生成视图 `prepare_effects`（$O(k^2|V|)$）占主导，使 `exact_summary / ideal_bfs` 比值趋近 `0.9860`（`153.91 ms` vs `157.08 ms`）。

---

### 2.4 `MH1`（`revision 56 -> 57`）：超五事件多轮持续编辑双版本 Blender 三客户端宿主与故障网络验证

- **研究动机**：推进 `P8`，验证解除五事件/三提案上限后的 `exact_summary + cegar_plan` 能否在不修改既有原生客户端代码的前提下，驱动双版本 Blender 真实三客户端跨越五事件壁垒，并在复杂网络故障注入下保持场景求值与 `.blend` 持久化完全一致。
- **执行内容**（[PROTOCOL.md](../experiments/multievent-host-v1/PROTOCOL.md)、[mh_common.py](../experiments/multievent-host-v1/mh_common.py)、[mh_host.py](../experiments/multievent-host-v1/mh_host.py)）：
  1. **零字节改动复用客户端**：直接调用冻结的 [peer.py](../experiments/n2-host-v1/peer.py) 与只读重开脚本 [reopen_peer.py](../experiments/host-prefix-v1/reopen_peer.py)，通过隔离服务端 `Session` 将 `protocol.Round` 绑定至 `HC2-M1` 的 `exact_summary` + `cegar_plan`（对照 `staged_enum`）。
  2. **6 项连续 3–5 轮任务（最高 `rev = 15`，单轮最高 `p = 5`）**：
     - `five_round_sustained_modeling`（5 轮，`rev=15, p=5`）：前三轮原样跑穿 `NH1` 的 `six_event_bound` 六事件屏障，第 4、5 轮完成本地链同值接管与显式捕获冻结，全程开启 **7 字节 TCP 分片 + 逆序/重复 `commit` 投递**；
     - `four_round_cross_component_shortcut`（4 轮，`rev=12, p=4`）：复现定理 3 单边跨分量捷径 `c2-p2 -> c2-q1`，并在 `alice` 仅应用第 1 条提交后**强制断开 TCP 重连补发剩余 3 条**，第 4 轮注入 **`bob` 过期 `READY`**；
     - `frozen_late`（4 轮，`rev=11, p=3`）：含原生 `select` 阈值脚本驱动（`v1 if v0 < 5.0 else v2`）从 `<5` 切换至 `>=5`；首轮 `PREPARE` 后注入 **`charlie` 迟到捕获提案 `DEFER_NEXT_ROUND`**，携原 `base=0` 跨过六事件边界在第 2 轮安全合入，第 3、4 轮检验零权重与重绑定；
     - `three_round_five_proposal_coordination`（3 轮，`rev=13, p=5`）：连续两轮 `p=5` 批次，第 2 轮双边协调中 `cegar_plan` 搜索检测由 `staged_enum` 的 `3` 次降至 `2` 次；
     - 控制组 `four_round_abort_retain_and_recover`（`rev=7`，第 3 轮 `k=10` `ABORTED` + `bob` 断线重连保留 `base=7` 原待处理信封，第 4 轮原封重试仍安全拒绝）与 `four_round_five_proposal_cycle_guard`（`rev=9`，第 4 轮 `p=5, k=14` 四绑定成环单次检出 `ABORTED`）。
  3. **定量结果**（[prepared/summary.json](../results/multievent-host-v1/2026-12-03/prepared/summary.json)、[native/summary.json](../results/multievent-host-v1/2026-12-03/native/summary.json)）：
     - 纯 Python 预检 `48` 次规划 / `103` 次检测（去重 `23 / 46`）100% 匹配 `trace_smt_oracle`、`ideal_bfs` 与零信任最优性核验；
     - **Blender 4.5.15 LTS** 与 **5.2.3 LTS** 共 `24` 会话、`96` 轮（`84` 提交 / `12` 回滚）、`804` 步原生依赖图求值、`5,584` 条 TCP 事件（去重提案 `112`、重复 `READY` `84`、分片乱序 `20` 轮/客户端吸收重复提交 `60`、断线重连 `8`、过期 `READY` `4`、迟到延期 `4`）；
     - 独立进程只读重开 **`288 / 288`** 份 `.blend` 文件（每版本 `144` 份）数值、驱动源、表达式与文件 SHA-256 全部通过，全部 `8` 个 Blender 进程退出码为 `0`、监听端口全关。

---

## 3. 当前论文贡献边界清晰盘点（供论文提纲与实验收束直接对照）

- **明确不单独主张原创算法的部分（定位于背景基线或领域工程实现）**：
  1. 有界历史、属性依赖图、粗粒度读写集冲突或移植 CoMaya 架构（`CoDesign 0.1` 基础层）；
  2. 跨请求增量分量缓存 `PC1 / CF1 / IB1`（已由 `IB1` 证实与构造轨迹重叠且持续编辑中位数无净收益，作严谨阴性对照呈现）；
  3. 孤立的 `R1`、`N2`、`C10` 固定基数规则（已由 `NB1` 与 `CB1` 证实完全落在 `PP91` 因果链接保护、`P13/P26` 因果丢弃前沿与 `CC77` 入口值集抽象组合之内）；
  4. 偏序理想、区间抽象与最小命中集框架的一般概念本身（分别归属 Birkhoff、Cousot & Cousot、CEGAR）。
- **已有完整理论与实验支撑的候选核心贡献（面向最终论文主体）**：
  1. **协同参数化驱动建模语义形式化（`HC2-M1`）**：刻画含历史生成上下文（`base/parent`）、多输入仿射驱动、条件选择控制（`select`）、同值绑定接管联动与显式捕获冻结（`expr=None`）的精确状态与活跃效果保持契约；
  2. **多事件依赖冲突判定的复杂度二分与双层摘要算法（`poly_summary + exact_summary`）**：证明 `HC2-M1` 冲突判定的一般 `co-NP` 完全性（`SUBSET-SUM` 归约）与纯仿射多写幂等重叠抵消反例，提出相位链坍缩条件（定理 1）与坍缩线性型传播 + 单状态序理想 SMT 完备分解（定理 2），在自然协同负载上实现 100% 多项式零求解器覆盖并在宽并发 `SAFE` 批次上消除 $2^k$ 指数爆炸（$k=16$ 快 `355×`）；
  3. **保持跨分量客户端链捷径的见证引导最小协调边规划（`cegar_plan`）**：证明序理想收缩下极小失败跃迁阻断子句的全局充要性（定理 3），在避免分量拆分次优加边的同时将 $p=4..6$ 复杂搜索调用压缩约一个数量级；
  4. **外部参数化合成器（Servois2 `synth`）双向实证定界（`SS1`）与多轮双宿主故障网络闭环验证（`MH1`）**。

---

## 4. 接下来需要推进的实验与收尾清单（建议执行顺序 `E1 -> E5`）

### `E1`（优先推荐 1，补齐 `ME1` 暴露的唯一复杂度尾项，推进 `P6 / P7 / P9`）：生成视图增量快照检查点线性化实验（`IS1` / Snapshot Checkpoint）
- **问题来源**：`ME1` 第 3.1 节实测发现，当持续会话历史增长至 $k = 24..32$ 时，虽然冲突摘要判定本身极快，但 `prepare_effects` 仍对每个事件从 `initial` 逐步重放前缀（$O(k^2 |V|)$），导致 $k=32$ `R_session` 中位耗时达 `153.91 ms`。
- **实验目标与定位**：
  - **严格定性**：明确归属经典的**不可变已提交前缀快照检查点 / 增量求值（Incremental Prefix Snapshot）**，绝不与 `IB1` 已否定的“跨上下文判定证书缓存”混淆，也不包装成新缓存理论，而是完成多轮长会话时间复杂度从 $O(k^2 |V|)$ 到 $O(k |V|)$ 的闭环。
  - **实验内容**：在新建隔离目录（如 `experiments/prefix-checkpoint-v1/`）对已提交历史前缀维护不可变版本状态索引，使新轮次仅重放 `base_revision` 之后的未观察差分步骤；在 $k \in \{8, 16, 32, 64, 128\}$ 持续多轮会话轨迹上对比无检查点 `exact_summary` 与带前缀检查点的 `exact_summary_ckpt`，要求语义输出与 `state` 100% 字节一致，并给出完整配对计时曲线。

### `E2`（优先推荐 2，回应宿主数值模型边界，推进 `P5 / P8`）：Blender 原生浮点驱动求值与有理数模型容差边界实验（`FP1` / Float Tolerance Boundary）
- **问题来源**：`SS1` 与 `ME1` 在纯 Python/Z3 中支持任意精确有理数（`Fraction`，如 `1/3`, `1/7`），但 `MH1` 的 Blender 原生驱动实验仍使用精确可表示整数域（`PROTOCOL.md` 与报告第 3 节均诚实声明了该局限）。Blender `depsgraph` 内部对象变换采用 `float32`、Python 驱动采用 `float64`。
- **实验内容**：
  - 在双版本 Blender（`4.5.15 LTS` / `5.2.3 LTS`）后台进程中构造含非终止小数权重（`1/3`, `1/6`, `2/7`）、多层驱动级联与 `select` 阈值临界点（$\text{ctrl} = \tau \pm 10^{-k}$）的受控测试集；
  - 实测精确有理数模型预测值与 Blender `evaluated_depsgraph_get()` 实测 `float32` 读数之间的最大绝对偏差上界，明确哪些情形在 $\epsilon = 10^{-5}$ 容差内安全一致、哪些阈值边界可能因 `float32` 截断引发分支翻转，并据此在协议层给出保守阈值保护带（guard band）拒收判据。

### `E3`（核心必做收束项，直接面向 `P9` 结项）：全课题正式证据总账、统计口径冻结与论文贡献定界总表（`TS1` / Thesis Evidence Synthesis）
- **实验/整理内容**：
  - 编写只读汇总核验脚本，一次性扫描并交叉校验从 `SR1`、`RR1`、`HC1`、`PC1/CF1/IB1`、`HC2`、`HS1/OS1–OS4/JE1/OC1/AE1`、`SV1–SV3`、`PO1/NH1`、`NB1/CB1`、`SS1` 到 `ME1/MH1`（及 `E1/E2`）的全部封存回执；
  - 生成正式论文可直接引用的结构化《实验规模、独立参照与统计口径总表》《消融与反例证据索引表》《原创贡献 vs. 既有文献/工程实现边界定界表》；
  - 对照 `study/research-progress-2026-11-24.md` 中 `P5–P9` 各项验收条件逐项核实，在满足条件且向用户汇报确认后再决定总清单状态更新与开题/论文汇报材料同步。

### `E4`（可选研究支线 A，对应 `STATE.md` 备选假设）：并发重设父级（Reparenting）坐标系意图保持小规模探针
- **判断建议**：目前 `HC2-M1` 主线故事链已高度完整内聚。若需补充层级变换讨论，仅建议构建一个最小受控模型（父对象位移与子对象重挂接并发时的世界矩阵保持 vs. 局部矩阵保持语义冲突探针）验证概念边界即可。

### `E5`（可选工程与文献支线 B，对应 `PCOMP` 延伸与 `P4b` 收口）
1. **处置链路关联日志（`PCOMP` 支线延伸）**：在不改动冻结 `dist/CoDesign-0.1.0.zip` 的前提下，可在隔离宿主协议中增加“原提案 ID — `ABORTED/DEFER` 原因证书 — 后续重提/合入版本”结构化审计追踪验证，呼应与 `c1_collab` 对比报告中的工程改进项。
2. **`P4b` 最近邻文献缺口收口**：继续检查学校图书馆/作者主页等合规公开渠道是否能获取 `P12`（2012）与 `P18`（2018）全文；若最终仍不可得，在论文相关工作与 `P4b` 说明中如实声明检索渠道与公开摘要边界（严禁越权抓取或根据摘要臆断对方缺失某机制）。

---

## 5. Codex 环境速查与操作防踩坑规范

> **切勿编辑任何已封存实验目录下的源码或 `PROTOCOL.md`！** 每个实验目录（如 `experiments/multievent-scale-v1/`、`experiments/multievent-host-v1/`）均已被各自 `results/.../plan.lock.json`、`snapshot/` 以及最新回执 [delivery-verification.json](../results/multievent-host-v1/2026-12-03/delivery-verification.json) 锁定 SHA-256。开展新阶段实验时，务必新建独立的 `experiments/<new-stage>-v1/` 与 `results/<new-stage>-v1/<date>/` 目录。

### 5.1 本机已核验工具链路径

- **Windows Python 3.12（含 `z3-solver`）**：
  `C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe`
- **双版本 Blender 可执行文件（`D:\Blender`）**：
  - `D:/Blender/blender-4.5.15-windows-x64/blender.exe`（`sha256: 935e4bed28e51d08b8e1fbcc31dcccc000cc1c3dd065d82dcb1da813e75db795`）
  - `D:/Blender/blender-5.2.3-windows-x64/blender.exe`（`sha256: e546b2a0d81ae19bd5b306b668733102d91d23db2e2be02d68b7ecbe548af0a1`）
- **WSL Servois2 固定作者程序**：源码固定在 `references/algorithm-baselines/servois2-atva2023-v1/source/servois2/`，在 WSL Ubuntu 中构建运行；调用方式不要自行重写，直接参照 `experiments/servois2-multievent-v1/` 的桥接辅助代码与 `experiments/servois2-synth-v1/ss_wsl_synth_final.py`（`verify --complete` 双向核验，避开上游 `--ncom` 缺陷）。

### 5.2 Codex 接手后的一键基线复核命令

```powershell
& 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe' -X utf8 experiments/multievent-host-v1/mh_audit.py
```

### 5.3 新阶段更新总账时的必备操作顺序

1. 修改 `.research/STATE.md` 与 `study/research-progress-2026-11-24.md` **之前**，先将二者当前版本（`rev 57`）原字节复制到 `.research/verification/STATE-before-<date>-<stage>-rev57.md` 与 `plan-before-<date>-<stage>-rev57.md`，并核对其 SHA-256 与 `results/multievent-host-v1/2026-12-03/delivery-verification.json` 中的记录完全一致；
2. 保持 `.research/STATE.md` 中 `- 比较支线状态：`（及历史 `- 本对话的比较学习支线：`）行原字不动；
3. 新阶段审计脚本 `--seal` 时继承 `MH1` 回执中除上述两份可变总账外的全部 `26,172` 份非可变产物 + `MH1` 回执本身（共 `26,173` 份历史保留哈希），并在 `--seal` 后立即无参数复跑一次确认幂等通过。

---

## 6. 可直接复制给 Codex 的启动交接指令

```text
我在其他会话中从 revision 53（NB1 之后）连续推进完成了四个阶段并封存到 revision 57（CB1 -> SS1 -> ME1 -> MH1）。
请先按顺序读取以下文件恢复完整上下文，并运行一次只读复核确认基线：
1. 跨会话交接文档：study/codex-handoff-2026-12-03-rev57.md
2. 项目状态总账（revision 57）：.research/STATE.md（第 1–35 行）
3. 总计划最新进展：study/research-progress-2026-11-24.md（第 1–16 行与第 54–70 行）
4. 运行只读审计确认 26,174 份受控产物完好：python -X utf8 experiments/multievent-host-v1/mh_audit.py

核对通过后，请简要向我确认你已接手 revision 57 状态，并按交接文档第 4 节的实验清单（优先 E1 生成视图前缀检查点线性化 -> E2 Blender 原生浮点容差边界 -> E3 论文全链路证据收束总表）询问或开始推进下一步工作。
```

> 说明：本交接文档为新增说明文件，不在 `MH1` 回执的受控产物列表内；新增后已重跑 `mh_audit.py` 只读复核，`status: pass`、`26,174` 项产物不变。
