# C10 状态/证明义务分解与文献归属核验（2026-12-03）

本文件承接 [NB1审查](../n2-overlap-2026-12-03/CLAIM_AUDIT.md) 第 4 节，严格区分**原文陈述**、**本项目在 HC2 语义下的推导**与**受限实验边界**。它不是穷尽性查新认证，也不替代缺失全文。
本地文献 SHA-256 与页数见 [local-sources.json](local-sources.json)；缺失全文复查记录见 [retrieval.json](retrieval.json)。

## 1. C10 的精确状态表示与四项证明义务

对齐 [HC2契约](../../experiments/binding-semantics-v2/CONTRACT.md)、[AE1条件说明](../../experiments/active-entry-v1/PROOF_NOTES.md) 与 [SV3映射说明](../../experiments/servois2-history-v1/CORRESPONDENCE.md)，固定批次 $E = H \cup P$ 上的状态与上下文由以下四部分组成：

- **场景状态**：每个对象 $t \in \mathcal{O}$ 含精确有理数值 $x_t \in \mathbb{Q}$ 与定义状态 $d_t \in \{0\} \cup \mathcal{D}_t$，其中 $d_t = 0 \iff \mathrm{Free}(t)$（即 `expr is None`）。
- **静态观察视图**：每个事件 $e \in E$ 的生成视图 $V(e)$ 仅由历史 `base` 前缀与同客户端 `parent` 链决定；协调规划追加的执行边 $E_{\text{extra}}$ 只约束拓扑执行先后，**绝不扩充 $V(e)$**。
- **单调前缀记录**：已执行集合 $\mathrm{seen} \subseteq E$ 与单调非法标志 $\mathrm{bad} \in \mathbb{B}$；后续因果替代不能修复已经变为 $\mathrm{bad}$ 的中间前缀。

对初态自由（$d_t^{(0)} = 0$）的目标 $t$，记仅写 `x` 的普通赋值集合为 $A_t$，写非空 `expr` 的绑定集合为 $B_t$，写 `expr=None`（显式冻结/解绑或裸解绑）的恢复相关动作集合为 $R_t^{\text{free}}$。原 `C9/C10` 隐含依赖以下**四项可分离的证明义务**：

1. **`O1`（执行先后必要条件）**：每个 $a \in A_t$ 以 $\mathrm{Free}(t)$ 为执行前提，每个 $b \in B_t$ 删除 $\mathrm{Free}(t)$。当批次中不存在恢复 $\mathrm{Free}(t)$ 的动作（$R_t^{\text{free}} = \emptyset$）时，初态 `START` 是 $\mathrm{Free}(t)$ 的唯一支持者，故任何局部合法完整顺序 $\sigma$ 必满足 $\forall a \in A_t, \forall b \in B_t : \mathrm{pos}_\sigma(a) < \mathrm{pos}_\sigma(b)$（无需限制 $|B_t| = 1$）。
2. **`O2`（因果观察替代与可见性前沿）**：普通赋值 $(a, t, x, v_a)$ 在前缀 $\pi$ 后失效，当且仅当存在 $r \in \pi$ 满足 $a \in V(r)$ 且 $r$ 写 $t.x$ 或非空绑定 $t.\mathrm{expr}$。在纯普通赋值集合 $A_t$ 内部，未被其他普通赋值因果替代的静态前沿为：
   $$M_{\text{free}}(t) = \{ a \in A_t \mid \neg \exists r \in A_t : a \in V(r) \}.$$
3. **`O3`（自由阶段前沿值一致性义务）**：若 $R_t^{\text{free}} = \emptyset$ 且 $A_t \neq \emptyset$，由 `O1` 知全部 $A_t$ 均在任何 $b \in B_t$ 之前（即 $d_t = 0$ 期间）执行。取 $\sigma$ 中最后一个执行的普通赋值 $a^* = \arg\max_{a \in A_t} \mathrm{pos}_\sigma(a)$，在紧随 $a^*$ 的状态上，$A_t$ 已全部执行而 $B_t$ 尚未执行，此时仍有效的 $t.x$ 效果恰为 $M_{\text{free}}(t)$，故必有：
   $$|\{ v_a \mid a \in M_{\text{free}}(t) \}| \le 1.$$
   注意：由于 $L(b) = M_{\text{free}}(t) \setminus V(b) \subseteq M_{\text{free}}(t)$，该通用自由阶段义务**同时覆盖**了 `C9`（$|A_t|=2, |B_t|=1$）与 `C10` 的 `live_binding_values_disagree`（$|\{v_a : a \in L(b)\}| > 1$），且在历史并发提交导致 $V$ 非传递时比仅看 $L(b)$ 更强（无需假设存在绑定 $b$）。
4. **`O4`（自由→绑定接管入口守卫义务）**：若 $R_t^{\text{free}} = \emptyset$ 且 $A_t \neq \emptyset, B_t \neq \emptyset$，设 $b^* = \arg\min_{b \in B_t} \mathrm{pos}_\sigma(b)$ 为首个使 $d_t : 0 \to \mathrm{code}(b^*) \neq 0$ 的绑定动作。在 $b^*$ 执行瞬间，$A_t$ 已全部执行而其余 $b' \in B_t \setminus \{b^*\}$ 尚未执行，故仍未失效的普通赋值效果集合恰为：
   $$L(b^*) = M_{\text{free}}(t) \setminus V(b^*).$$
   当 $L(b^*) \neq \emptyset$ 时，HC2 同值绑定接管规则要求 $\mathrm{eval}(\mathrm{expr}_{b^*}, S_{\text{before } b^*}) = v^*$（其中 $v^*$ 为 $M_{\text{free}}(t)$ 的唯一共同值）。对可达入口求值集合取安全有限值集过近似 $D(b^*, t)$，必有 $v^* \in D(b^*, t)$；若所有可能成为首个绑定的候选 $b^*$ 均满足 $L(b^*) \neq \emptyset \land v^* \notin D(b^*, t)$，则输入无解。

## 2. 逐项文献对应与可主张边界

已渲染并目视核对以下原文页：
[PP91-3](pages/PP91-3.png)、[PP91-4](pages/PP91-4.png)、[P13-4](pages/P13-4.png)、[P13-13](pages/P13-13.png)、
[P26-3](pages/P26-3.png)、[P26-5](pages/P26-5.png)、[P26-6](pages/P26-6.png)、
[CC77-2](pages/CC77-2.png)、[CC77-7](pages/CC77-7.png)、
[PC18-6](pages/PC18-6.png)、[PC23-10](pages/PC23-10.png)、[PC23-12](pages/PC23-12.png)、
[PL24-13](pages/PL24-13.png)、[PL24-14](pages/PL24-14.png)、[PI14-5](pages/PI14-5.png)。

| 义务 / 项目机制 | 原文依据与核读位置 | 原文支持的事实 | 本项目的归属结论 |
|---|---|---|---|
| `O1`：无恢复者时普通赋值先于绑定（原 `N1/N2`） | `PP91`（McAllester & Rosenblitt, AAAI-91），PDF 3–4 / 纸面 636–637 | `START` 添加初始命题；威胁因果链接 `START --P--> w` 的删除动作 `v` 在 `v < START` 不可行时必满足 `w < v`；顺序约束成环即无拓扑解。 | 已在 NB1 确认覆盖全部 `N1/N2` 证据；放宽 $|B_t|=1$ 后自然覆盖多绑定情形，不单列创新。 |
| `O2`：仅真实因果后继可替代旧赋值效果，执行边不替代观察 | `P13`（CSCW 2013）PDF 4 定义 4；`P26`（Semenov & Aksenov, PaPoC 2026）PDF 3 §3.1、PDF 5 定义 3.1 | `P13` 以操作生成上下文界定依赖；`P26` 定义不可变前提 $\Gamma \vdash o$、单调非增可见性 $vis(a, \mathcal{H})$ 与丢弃关系 $a_1 \ll a_2 \iff a_1 \vdash a_2 \land vis(a_1, \mathcal{H}\setminus\{a_2\}) \land \neg vis(a_1, \mathcal{H})$，只有包含前提的操作才能丢弃旧效果。 | `M_free(t)` 与 `L(b)` 的因果替代来自已有上下文/丢弃模型（`entails`/`discards`）在 HC2 字段上的实例化，不是新发明的因果消除算子。 |
| `O3`：自由阶段并发未替代不同赋值冲突（原 `C9` 及 `C10` 值矛盾分支） | `P26` PDF 6 §4.1 Register；`PI14`（PVLDB 2014）PDF 5 §4.1–4.2 | `P26` §4.1 寄存器模型中未构成因果丢弃的并发不同 `mov` 违反可见性/兼容条件；结合 `O1` 可知所有 $A_t$ 在自由阶段汇合。 | `C9` 的“两赋值特例”与 `C10` 的“多有效值不一致”均可归约为同一条无恢复自由阶段因果前沿一致性检查，不宜拆成新规则主张创新。 |
| `O4`：自由→绑定接管时的入口值守卫与有限集过近似（原 `C4–C7` + `C10` 入口域排除） | `CC77`（Cousot & Cousot, POPL 1977）PDF 2 §1–2、PDF 7 §7；`PC18` PDF 6 §3 / `PC23` PDF 10, 12 §5；`PL24` PDF 13–14 §4.1–4.2 | `CC77` 用具体取值集合/区间对可达程序状态抽象过近似以排除不可达断言；`PC18/PC23` 与 `PL24` 用前后置条件/返回值编码状态转移合法性与交换守卫。 | HC2 的“同值绑定接管后正常联动”是本项目的**领域契约选择**；一旦契约固定，把接管时刻的等式守卫 `eval(expr_b) == v*` 交给已提交前缀/原子写入条件化的有限值集过近似检查，属于经典前提保护 + 因果前沿归约 + 抽象值域传播的组合实例化。 |

## 3. 全文缺口复核（P12 / P18）

2026-12-03 再次检索公开渠道（见 [retrieval.json](retrieval.json)）：
- **P12**（CSCW 2012，DOI `10.1145/2145204.2145412`）：DR-NTU 与 HKU 机构库仍仅公开元数据与许可文件，ACM 正文需机构订阅。
- **P18**（AEI 2018，DOI `10.1016/j.aei.2018.08.008`）：ScienceDirect 与 ResearchGate 仅公开摘要/书目，PDF 正文需订阅或向作者申请。

遵循学术与合规边界，未尝试绕过访问控制，也不根据摘要推断其内部不存在前提保护或入口检查。

## 4. 对 C10 定位的判定准则

本轮建立不含 `N1/C9/N2/C10` 固定基数特判的**通用义务基线**（`PP91` 前提保护 `O1` + 因果前沿一致性 `O2/O3` + 自由→绑定转移守卫与 `CC77` 有限值集过近似 `O4`），并同时用独立全排列/全边集参照与 WSL 中的 **Servois2** 原作者 `verify` 程序核验：
1. 若通用义务基线在全部继承语料与新增边界反例上**完整覆盖 `C9` 与 `C10` 的全部排除证据**，且完整配对耗时不劣于 `AE1`；
2. 同时在既有 `340` 条历史调用、`PO1` 持续编辑主轨迹（114 次规划）与 `NH1` 原生双版宿主主任务中复核实际触发机会；
3. 则按预先固定的否证准则，**将 `C10` 与 `N2` 一并降格为已有通用方法在 HC2 建模语义下的领域特化与工程实现**，不再声称 `C10` 为独立原创算法，也不围绕剩余 11 个合成回退案例继续堆叠特判规则。
