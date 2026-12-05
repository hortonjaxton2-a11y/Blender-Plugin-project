# HC2-M1-FP2：有理数语义与原生 binary32 数值/映射/预算守卫宿主协议子契约

日期：2026-12-05（Asia/Shanghai）。契约标识：`HC2-M1-FP2-rational-guarded-host-v1`。

本子契约在**不修改** `HC2-M1-unbounded-same-value-binding-v1` 精确数学语义的前提下，明确规定其接入双版本 Blender（`4.5.15 LTS` / `5.2.3 LTS`）多轮三客户端 TCP 协议时的数值包络、驱动映射前提、显式冻结语义对齐、求解预算边界及拒绝→重提关联规则。本阶段计数与前序 `HC2-S1`、`HC2-M1` 纯整数宿主实验（`MH1`）严格分列。

## 1. 严格事件信封与精确有理数语义不变性

1. **严格信封结构保持不变**：每个协同事件信封仅包含五个标准字段 `{'id', 'client', 'base', 'parent', 'writes'}`，不向事件信封内部塞入驱动映射标记、容差或重提元数据。
2. **精确有理数编码与零 $\epsilon$ 偷换**：
   - 状态与事件中的自由值 `x`、仿射权重 `terms`、偏置 `bias` 与选择阈值 `threshold` 均为精确有理数 `Fraction`，网络传输使用 `experiments/semantic-v2/codec.py` 无损编码（分母为 1 时编码为整数，否则编码为 `{"$q": [num, den]}`）。
   - `HC2-M1` 冲突判定（`exact_summary`）与协调规划（`TA1` `guarded.plan`）**严格按精确有理数相等与结构相等执行**，绝不用 $\epsilon$ 近似相等替代活跃效果保持或同值绑定接管判定。

## 2. 显式捕获冻结（`expr = None`）的精确意图与宿主 `binary32` 对应

在非整数域中，绑定对象的理想有理数值 $v_{\text{ideal}} \in \mathbb{Q}$（如 $1/3$）与 Blender 求值图读出的 IEEE-754 单精度浮点数 $v_{\text{f32}} = \mathrm{f32}(v_{\text{ideal}}) \in \mathbb{Q}_{2}$（如 $11184811 / 2^{25}$）通常不相等。本子契约显式区分并固定两类捕获策略（通过 sidecar 元数据声明，不改信封结构）：

1. **标准有理数意图冻结（`capture_freeze_policy = 'rational_intent'`）**：
   - 客户端基于本地已同步的精确有理数模型状态生成 `writes[k] = {'expr': None, 'x': v_ideal}`；
   - 本地捕获时须同时验证：① `v_ideal` 与生成视图下对象的精确模型值严格相等；② 移除驱动前宿主实测 `before_f32` 为合法 `binary32` 且满足 $|\mathrm{Fraction.from\_float}(\text{before\_f32}) - v_{\text{ideal}}| \le E_k$（落在 `FP1` 推导误差包络内）；③ 移除驱动并写入 `float(v_ideal)` 后，宿主实测值等于 $\mathrm{f32}(v_{\text{ideal}})$，且自由根转换误差上界满足 $\le \epsilon = 10^{-5}$。
   - 该策略保证同值绑定接管（如并发绑定到同一有理数值 $1/3$）在精确 `HC2-M1` 语义下仍精确成立。
2. **原始宿主 `binary32` 量化冻结对照（`capture_freeze_policy = 'host_f32_dyadic'`）**：
   - 若客户端直接将宿主实测 `before_f32` 转为二进有理数 $\mathrm{Fraction.from\_float}(\text{before\_f32})$ 写入信封，而另一客户端并发绑定到精确有理数 $1/3 \neq 11184811 / 2^{25}$，精确 `HC2-M1` 必判定为 `SEMANTIC_CONFLICT`（`binding_takeover_value_mismatch`），验证协议未暗中用容差掩盖语义不等。

## 3. 三阶段映射前提核验与逐步数值保护带判据

1. **无映射（`identity`）前提与三处强制检查点**：
   - 支持域要求场景中所有驱动满足 `driver.is_valid == True`、`driver.is_simple_expression == True`、`len(fc.keyframe_points) == 0` 且 `len(fc.modifiers) == 0`（排除 `4.5.15` 默认 `GENERATOR` 与 `5.2.3` 默认两点 `BEZIER` 曲线）。
   - **检查点 A（会话初态与提案采集 `COLLECT/PREPARE`）**：`start` 时全体客户端核验初态无残留映射；提案提交附带客户端实时驱动映射检查，若采用 `default` 映射（含非空点或 modifier），服务端在 `PREPARE` 入口即拒收为 `UNSUPPORTED_FCURVE`。
   - **检查点 B（`PREPARE` 客户端预演）**：收到 `prepare` 包后，各客户端在本地复原 `base` 并按计划顺序逐步预演全部候选事件，实测每步驱动有效性、简单表达式标记与无映射前提，生成绑定当前 `(epoch, round_id, digest)` 的实时 `mapping_attestation` 随 `ready` 上报。
   - **检查点 C（`Pre-COMMIT` 服务端提交前复核）**：服务端在写入 `journal` 前核验全员 `mapping_attestation` 的 `(epoch, round_id, digest)` 与当前轮完全一致（重放旧轮证明直接按 `INVALID_ACK` 拒收，绝不信任过期客户端报告）；若任一客户端预演发现非空映射/modifier，立即中止本轮并记为 `UNSUPPORTED_FCURVE`。
2. **逐步（含全部中间提交态）`FP1` 误差包络与选择保护带**：
   - 沿用 `FP1` 条件推导（`EPS = 1/100000`，`U32 = 2^-24`，`U64 = 2^-53`，`TINY = 2^-149`）。
   - 对轮初状态 $S_0$ 及计划执行序 $e_1, \dots, e_m$ 产生的**每一个中间状态 $S_1, \dots, S_m$**（而非仅检查终态 $S_m$），逐对象计算精确值 $V_k$、误差上界 $E_k$ 与 `select` 节点间隙 $|V_c - \tau|$：
     - 任一步存在 `select` 节点满足 $|V_c - \tau| \le E_c + |\mathrm{float}(\tau) - \tau|$（含严格等值与带内），或任一受保护输出对象满足 $E_k > 10^{-5}$，整轮拒收为 `NUMERIC_GUARD`。

## 4. 四类非提交处置原因与 Sidecar 拒绝→重提关联链

1. **四类互斥处置分类**（不再笼统合并为无区分 `ABORTED`）：
   - `SEMANTIC_CONFLICT`：确定性 `HC2-M1` 语义冲突/无解（`UNRESOLVED` 或语义非法）；
   - `NUMERIC_GUARD`：通过语义规划，但初始/中间/最终某步违反阈值保护带或 $10^{-5}$ 误差上界；
   - `UNSUPPORTED_FCURVE`：提案声明或客户端 `PREPARE` 预演检出非空 FCurve 关键帧点或 modifier；
   - `BUDGET_UNKNOWN`：`TA1` 隔离规划包装器遇到 `UNKNOWN / UNKNOWN_GUARD / BUDGET_EXCEEDED` 保守中止（`certificate = None`，绝不伪造无解证书）。
2. **Sidecar 处置与重提关联规则**：
   - 原始被拒信封不可变保留；同一信封同轮重复投递记为 `DUPLICATE`，跨轮原封保留重试记为 `CARRIED_RETRY`（若根因未消除必须继续拒绝，若以原 ID 篡改载荷则按 `INVALID` 拦截）；
   - 修改参数、映射策略或生成上下文后的重提必须使用**新操作 ID**，并在协议 sidecar `lineage` 日志中显式记录：`original_id -> round_id / category / certificate -> new_id (supersedes, remediation, base, parent) -> final_committed_revision`。
