# ME1 证明笔记：序理想相位链归约、复杂度二分与理想阻断子句规划

本笔记给出 `HC2-M1-unbounded-same-value-binding-v1` 下突破 $O(2^k)$ 子集动态规划与 $O(2^{p(p-1)})$ 边集穷举的三项核心性质及其文献边界。

## 0. 已有理论基础归属（不单独主张原创）

- 偏序执行前缀与向下闭合子集（order ideal）的一一对应源自 **Birkhoff（1937）有限分配格表示定理** 与 **Mazurkiewicz 迹理论**；
- 有向无环图上的区间/有限值域传播源自 **Cousot & Cousot（POPL 1977）抽象解释**；
- 基于反例见证生成阻断子句并求解最小命中集（minimum hitting set）属于经典 **惰性约束生成 / CEGAR** 框架。

本阶段的领域理论工作是刻画 `HC2`“响应式重求值 + 因果替代 + 显式解绑捕获 + 同值绑定接管”语义在上述框架下的**精确多项式可解边界与 `co-NP` 难解边界**。

---

## 1. 定理 1（前缀汇合冗余性与单对象相位链坍缩）

设输入 $(S^{(0)}, H, P, E_{\text{sched}})$ 已通过信封、生成上下文及单事件生成步校验，且执行偏序 $(E, \prec_{\text{exec}})$ 无环。对每个 $u \in E$，记 $\downarrow_{\text{exec}}\{u\} = \{d \in E \mid d \preceq_{\text{exec}} u\}$，$\uparrow_{\text{exec}}\{u\} = \{z \in E \mid u \preceq_{\text{exec}} z\}$，$I_{\min}(u) = \downarrow_{\text{exec}}\{u\} \setminus \{u\}$，$I_{\max}(u) = E \setminus \uparrow_{\text{exec}}\{u\}$。

定义三组 $O(k^2)$ 位掩码条件：

1. **定义效果一致性 `O_expr`**：对每个对象 $v$ 及写入 `v.expr` 的事件 $u \in W_{\text{expr}}(v)$（效果值 $E_u$，因果替代集 $R_{\text{expr}}(u, v) = \{z \in W_{\text{expr}}(v) \mid u \prec_{\text{causal}} z\}$），不存在 $w \in W_{\text{expr}}(v)$ 使得：
   $$E_w \ne E_u \;\land\; w \not\prec_{\text{exec}} u \;\land\; (\downarrow_{\text{exec}}\{u\} \cup \downarrow_{\text{exec}}\{w\}) \cap R_{\text{expr}}(u, v) = \emptyset.$$
2. **自由前置步合法性 `O_step_free`**：在 `O_expr` 成立下，任意序理想 $I$ 上 $S(I)[v].\text{expr}$ 由 $I \cap W_{\text{expr}}(v)$ 的 $\prec_{\text{exec}}$-极大元唯一决定。对每个要求执行前 $v$ 处于自由态的事件 $e$（即仅写 `v.x` 的普通赋值，或未附带 `x` 的 `v.expr = None`），满足：
   - $S(I_{\min}(e))[v].\text{expr} = \text{None}$；且
   - 对所有满足 $E_b \ne \text{None}$ 的 $b \in I_{\max}(e) \cap W_{\text{expr}}(v)$，令 $I_b = I_{\min}(e) \cup \downarrow_{\text{exec}}\{b\}$，均有 $S(I_b)[v].\text{expr} = \text{None}$（等价于存在 $u \in I_{\min}(e) \cap W_{\text{expr}}(v)$ 使 $b \prec_{\text{exec}} u$ 且 $E_u = \text{None}$）。
3. **自由态数值一致性 `O_free_x`**：对每个写入 `v.x`（值 $c_u$，因果替代集 $R_x(u, v)$）的事件 $u \in W_x(v)$，不存在 $w \in W_x(v)$ 使得：
   $$c_w \ne c_u \;\land\; w \not\prec_{\text{exec}} u \;\land\; (\downarrow_{\text{exec}}\{u\} \cup \downarrow_{\text{exec}}\{w\}) \cap R_x(u, v) = \emptyset.$$

**结论**：
- **(a) 充要性**：若 `O_expr`、`O_step_free`、`O_free_x` 中任一条违背，则对应的显式极小序理想（$\downarrow_{\text{exec}}\{u\}\cup\downarrow_{\text{exec}}\{w\}$ 或 $I_{\min}(e)$ 或 $I_b$）必在某条合法拓扑序下触发 `HC2` 冲突；
- **(b) 状态唯一性与相位链**：若三者同时成立，则对**任意**无定义环的序理想 $I \subseteq E$，$I$ 的所有线性扩展只要不触发 `binding_takeover_value_mismatch` 即产生**完全相同的状态 $S(I)$**（故 `subset_order_difference` 不可能作为首个失败出现）；且每个对象 $v$ 在全体 $2^k$ 个序理想上的 `expr` 取值与自由 `x` 取值坍缩为沿 $\prec_{\text{exec}}$ 严格全序排列的至多 $k+1$ 个相位区间。

*证明要点*：若 $u, w \in W_{\text{expr}}(v)$ 写入不同表达式且在 $\prec_{\text{exec}}$ 下不可比，则任何 $z \in \downarrow_{\text{exec}}\{u\}\cup\downarrow_{\text{exec}}\{w\}$ 若满足 $u \prec_{\text{causal}} z$ 必导出 $u \prec_{\text{exec}} z \preceq_{\text{exec}} w$ 矛盾，故交集必空，违反 `O_expr`。因此不同表达式写事件全序可比，$S(I)[v].\text{expr}$ 仅取决于 $I$。当 $S(I)[v].\text{expr}=\text{None}$ 时，由 `O_step_free` 知任何曾发生过的绑定必被带显式 `x` 的解绑恢复，再由 `O_free_x` 知所有在 $I$ 中未被因果替代的 `x` 写事件必具相同常数 $c_u$，故自由节点 $x$ 值唯一；有向无环派生节点的 $x$ 值由自由节点唯一决定，从而 $S(I)$ 对 $I$ 内部排列完全不变。$\square$

---

## 2. 定理 2（绑定接管守卫的 `co-NP` 完全性与多项式摘要可解片段）

在 `O_expr`、`O_step_free`、`O_free_x` 通过后，剩余判定等价于检查**无可达定义环 `O_acyclic`** 与**绑定接管同值条件 `O_takeover`**：对每个普通写 $(u, v, c_u)$ 与非空绑定 $(b, v, E_b)$（$b \notin R_x(u,v)$），在使 $S(I)[v].\text{expr}=\text{None}$ 的凸子格区间 $I \in [I_{\text{low}}, I_{\text{high}}]$ 上是否恒有 $S(I \cup \{b\})[v].x = c_u$。

### 2.1 一般情况的 `co-NP` 完全性（`SUBSET-SUM` 归约）

给定正整数集合 $\{a_1, \dots, a_m\}$ 与目标和 $T > 0$（设 $\sum_{i \in \emptyset} a_i = 0 \ne T$）：
- 构造自由源节点 $s_1, \dots, s_m$（初值 $0$）、常值自由节点 $c_0=0, c_1=1$、串联 2-输入 `affine` 求和节点 $u_1=s_1, u_i = u_{i-1}+s_i$，以及两个 `select` 阈值节点：
  $$g_{\ge T} = \text{select}(u_m, T, c_0, c_1), \quad g_{\ge T+1} = \text{select}(u_m, T+1, c_0, c_1), \quad eq_T = g_{\ge T} - g_{\ge T+1} \in \{0, 1\};$$
- 构造并发提案：$p_i$ 写 $s_i.x = a_i$（$i=1\dots m$），普通写 $r$ 写 $t.x = 0$，绑定 $b$（带调度边 $r \prec_{\text{exec}} b$）写 $t.\text{expr} = 1 \cdot eq_T + 0$。
- 该批次满足 `O_expr`、`O_step_free`、`O_free_x` 与 `O_acyclic`；当 $I \subseteq \{p_1, \dots, p_m\}$ 变化时，$S(I \cup \{b\})[t].x = 1 \iff \sum_{p_i \in I} a_i = T$。因此该 `HC2-M1` 批次为 **`SAFE` 当且仅当 `SUBSET-SUM` 实例无解**。结合单反例序理想多项式可验证性，一般 `HC2-M1` 安全性判定为 **`co-NP`-完全**。

此外，即便**不含 `select` 节点**，若允许单个事件原子更新多个自由节点且不同事件在共享节点上做等值幂等写入（见手算见证 `B2_multiwrite_overlap_cancel_conflict`：$w_1$ 写 $\{s_1:1, s_2:-1\}$，$w_2$ 写 $\{s_1:1, s_3:-1\}$，$z=s_1+s_2+s_3$），单事件探针 $I_{w_1}, I_{w_2}$ 均可使 $z=0$，而联合理想 $I_{w_1,w_2}$ 使 $z=-1 \ne 0$。因此仅做单事件探针而不检验系数零变差是**不可靠**的（由消融 `ablate_single_probe_only_in_O_takeover` 验证）。

### 2.2 多项式摘要算法 `poly_summary` 与单状态序理想完备兜底 `exact_summary`

1. **`O_acyclic`**：构造全体可达非空相位的兼容并图 $G_\cup$ 并运行 $O(|V|+|E_\cup|)$ Tarjan 强连通分量分解；无非平凡 SCC 时直接证明全体 $2^k$ 序理想无环。
2. **`O_takeover` 坍缩线性型与边界探针**：
   - 先检验格区间端点 $I_{\text{low}}, I_{\text{high}}$ 及单事件生成理想 $I_w = I_{\text{low}} \cup (\downarrow_{\text{exec}}\{w\} \setminus I_{\text{low}})$（$w \in \Delta_{\text{cone}}$），命中不等即返回经精确有理数核实的 `CONFLICT` 见证；
   - 自底向上对固定表达式 `affine` 与分支已决（$U_{\text{ctrl}} < \theta$ 或 $L_{\text{ctrl}} \ge \theta$）的 `select` 传播**精确坍缩线性型** $v = \beta_v + \sum_{r \in \text{Free}} \alpha_{v,r} \cdot r$（自动消去菱形共享源 $s - s = 0$ 与零权重传递链）；若所有 $\alpha_{v,r} \ne 0$ 的自由源在 $[I_{\text{low}}, I_{\text{high}}]$ 上取值唯一且等于 $c_u$，则在 $O(k + |\text{Cone}|^2)$ 多项式时间内直接证明 `SAFE`。
3. **单状态序理想 SMT 兜底（仅在 `exact_summary` 下对未决守卫触发）**：仅需为可变事件引入 $\le k$ 个布尔变量 $\text{in}_e$（满足偏序向下闭合）及单状态节点实数变量，求解单状态可满足性 $S(I \cup \{b\})[v].x \ne c_u$，完全消除 $2^k$ 子集枚举与 $k$ 步时间展开。

---

## 3. 定理 3（顺序规划的理想阻断子句充要性与跨分量捷径保持）

设基础偏序 $\prec_0$ 的历史前缀合法，当前扩展 $\prec = (\prec_0 \cup \Delta E_0)^+$ 在极小序理想跃迁 $I^* \xrightarrow{e^*} I^* \cup \{e^*\}$ 处触发 `HC2` 冲突（且存在 $I^*$ 的某条拓扑序无冲突执行至 $I^*$ 后在 $e^*$ 处失败）。

**结论**：对任意能使整批达到 `SAFE` 的提案有向边集 $\Delta E \subseteq P \times P$，$\Delta E$ **必然直接包含**至少一条属于下述阻断子句的有向边：
$$C(I^*, e^*) = \Big((P \setminus (I^* \cup \{e^*\})) \times (P \cap (I^* \cup \{e^*\}))\Big) \;\cup\; \Big((\{e^*\} \cap P) \times (P \cap I^*)\Big).$$

*证明*：反设 $\Delta E \cap C(I^*, e^*) = \emptyset$ 且 $\prec' = (\prec_0 \cup \Delta E)^+$ 为 `SAFE`。因 $I^*$ 与 $I^* \cup \{e^*\}$ 在 $\prec$（从而在 $\prec_0 \subseteq \prec$）下向下闭合，且 $\Delta E$ 无任何直接边从集合外跨入 $I^*$ 或跨入 $I^* \cup \{e^*\}$，由路径归纳知 $I^*$ 与 $I^* \cup \{e^*\}$ 在传递闭包 $\prec'$ 下**依然同时为序理想**。取 $\prec'$ 的一条依次枚举 $I^*$、$e^*$、$E \setminus (I^* \cup \{e^*\})$ 的线性扩展 $\pi'$：因 $\prec'$ 为 `SAFE`，$\pi'$ 在 $I^*$ 段无冲突；由定理 1(b) 知无论 $\prec'$ 如何在 $I^*$ 内部重排，因因果观察集不变，其到达 $I^*$ 末的状态必与原失败前缀到达 $I^*$ 末的状态完全相同，故下一步执行 $e^*$ 必重现同一失败，矛盾！$\square$

**跨分量客户端链捷径注记**：当同一客户端的本地 `parent` 链跨越两个不相交对象分量时（如 Alice 提交 $p_1 \prec_{\text{causal}} p_2$，Bob 提交 $q_1 \prec_{\text{causal}} q_2$，分量 1 需 $p_1 \prec q_2$、分量 2 需 $p_2 \prec q_1$），单条跨客户端边 $(p_2, q_1)$ 即可借传递性 $p_1 \prec_{\text{causal}} p_2 \to q_1 \prec_{\text{causal}} q_2$ 同时消解两分量冲突（`min_edges = 1`），而按对象分量独立规划再合并会退化为 2 条边（见消融 `ablate_naive_component_split_in_plan`）。全局理想阻断子句搜索天然保留全部跨分量传递捷径。
