# CB1：C10 证明义务的形式化分解与必要性反例

## 1. 为什么将 C9/N2/C10 统一拆解为 O1–O4

在 `AE1` 中，`C9`（恰好两个普通赋值加唯一绑定）、`N2`（若干普通赋值加唯一绑定）与 `C10`（唯一绑定入口处的仍有效赋值集合 $L$）按目标写入事件的基数形状实现。要回答“已有通用方法直接覆盖了什么、哪些前提真正不可省”，必须把实现拆回状态转移上的最小证明义务。

设目标 $t$ 满足初态自由 $d_t^{(0)} = 0$，全部事件 $E = H \cup P$ 在原始生成视图 $V$ 下各自合法，已提交历史 $H$ 合法。

### 义务 O1（无恢复者时的自由前提顺序保护）
- 普通写 $a \in A_t$（`set(patch) == {'x'}`）要求前置条件 $d_t = 0$；绑定 $b \in B_t$（`set(patch) == {'expr'}` 且 `expr != None`）令 $d_t \neq 0$；仅当存在写 `expr=None` 的动作（$t \in \mathrm{added\_free}$）时，$d_t = 0$ 才可能在被删除后重新成立。
- 当 $t \notin \mathrm{added\_free}$ 时，初态是 $d_t = 0$ 的唯一支持者。任何局部合法完整顺序 $\sigma$ 中，$\forall a \in A_t, \forall b \in B_t : \mathrm{pos}_\sigma(a) < \mathrm{pos}_\sigma(b)$。

### 义务 O2 与 O3（静态因果前沿与自由阶段一致性）
- HC2 中，普通写 $(a, t, x, v_a)$ 在步骤 $k$ 被替代，当且仅当某个已执行事件 $r$ 满足 $a \in V(r)$ 且写 $t.x$ 或非空 $t.\mathrm{expr}$。
- 若 $t \notin \mathrm{added\_free}$ 且 $A_t \neq \emptyset$，由 `O1` 知所有 $a \in A_t$ 均在任意 $b \in B_t$ 之前执行。取 $k^* = \max_{a \in A_t} \mathrm{pos}_\sigma(a)$，在步骤 $k^*$ 执行后的状态上：
  1. $A_t$ 已全部执行，而 $B_t$ 尚未执行，故 $d_t^{(k^*)} = 0$；
  2. 已执行的替代者只能来自 $A_t$，因此每个 $a \in M_{\text{free}}(t) = \{a \in A_t \mid \neg \exists r \in A_t : a \in V(r)\}$ 在步骤 $k^*$ 均处于激活自由态，必须满足 $x_t^{(k^*)} = v_a$。
- 由此直接推出必要条件 $|\{v_a \mid a \in M_{\text{free}}(t)\}| \le 1$。
- **与 C10 的差异见证（`w_nontransitive_free_vs_entry`）**：当并发历史 `[h0(a=1), h1(a=1)]` 提交后，`p(parent=h1, a=2)` 仅替代 `h1` 而不替代 `h0`，`q(base=2, a=b(2))` 观察并替代 `h0, h1`。此时 $L(q) = M_{\text{free}}(a) \setminus V(q) = \{p\}$ 只有单一值 `2` 且匹配 `b=2`，故 `C10` 无法在入口排除；但 $M_{\text{free}}(a) = \{h0, p\}$ 在自由阶段步骤 `p` 处已经因 `{1, 2}` 冲突，通用 `O3` 可直接排除。

### 义务 O4（自由→绑定转移时刻的入口守卫）
- 若 $t \notin \mathrm{added\_free}$，$A_t \neq \emptyset, B_t \neq \emptyset$，且 $M_{\text{free}}(t)$ 具唯一共同值 $v^*$，设 $\sigma$ 中首个执行的绑定为 $b^* = \arg\min_{b \in B_t} \mathrm{pos}_\sigma(b)$。
- $b^*$ 必属于必要顺序闭包下无其他 $b' \in B_t$ 先行的极小绑定集 $B_t^{\min}$。在 $b^*$ 执行时，$d_t$ 从 $0$ 变为非 $0$，$A_t$ 已全部在 `done` 中，而其余 $b' \in B_t \setminus \{b^*\}$ 尚未在 `done` 中，故此时仍有效的普通写效果恰为 $L(b^*) = M_{\text{free}}(t) \setminus V(b^*)$。
- 若 $L(b^*) \neq \emptyset$，HC2 绑定接管规则要求 $b^*$ 执行后的即时值等于 $v^*$，因此 $v^*$ 必须落在 $b^*$ 可达入口状态上的任何安全值集过近似 $D(b^*, t)$ 内。当且仅当 $\forall b \in B_t^{\min}: L(b) \neq \emptyset \land v^* \notin D(b, t)$ 时，不存在合法的首次绑定转移。

## 2. 五项前提不可省的反例见证

| 消融编号 | 被破坏的前提 | 触发误判的 `PLANNED` 见证输入 | 误判机理 |
|---|---|---|---|
| A1 | `O3` 忽略无恢复前提（`t not in added_free`） | `w_restorer_splits_free_epochs` | `h0(a=0) -> b(a=0) -> u(views h0,b; expr=None,x=1) -> q(a=1)` 合法可协调；`u` 分隔两个自由时期并替代 `h0`，忽略恢复者会把 `{h0(0), q(1)}` 误判无解。 |
| A2 | `O4` 忽略无恢复前提（`t not in added_free`） | `w_restorer_avoids_entry_obligation` | `b_op(a=b(0)) -> u(parent=b_op; expr=None,x=1) -> p(a=1)` 合法可协调；`p` 在解绑恢复之后执行，从未经历 `b_op` 的绑定入口，忽略恢复者会因 `1 not in {0}` 误拒。 |
| A3 | `O2` 忽略普通写内部因果替代 | `w_intra_raw_retirement_needed` | `h(a=0) -> p(views h, a=1) -> r(a=1) -> q(a=b(1))` 合法可协调；`h` 已被 `p` 替代，不剔除被替代写会误判 `{0, 1}` 冲突。 |
| A4 | `O4` 忽略绑定自身观察替代（`\setminus V(b)`） | `w_binder_retires_dual_frontier` | `h0(a=1), h1(a=1)` 均在 `V(q)` 中，故 $L(q)=\emptyset$，绑定到 `b=2` 合法可协调；若用 $M_{\text{free}}(a)$ 代替 $L(q)$ 会误拒。 |
| A5 | `O4` 多绑定将 $\forall b \in B_t^{\min}$ 改为 $\exists b \in B_t^{\min}$ | `w_two_binders_one_observes_raw` | `b1` 观察 `h(a=0)` 而同定义的 `b2` 未观察 `h`；顺序 `h -> b1 -> b2` 合法可协调（`b1` 先接管并替代 `h`），存在量词会因 `b2` 不可作首绑定而误拒整题。 |

## 3. 仍然保留的边界

- 上述推导限于固定对象、精确有理数、五事件上限及当前提案排序协议；不修改历史内部顺序（8 个历史交织回退案例保持原口径），也不额外发明跨对象函数逆向求解（3 个来源重定义回退案例保持安全回退）。
- 有限测试与外部有界验证不构成无界形式化机器证明。
