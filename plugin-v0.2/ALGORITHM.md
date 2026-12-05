# CoDesign 0.2 的操作契约、协同撤销语义与算法边界

日期：2026-12-05（Asia/Shanghai）。契约标识：`CoDesign-0.2-HC2-M1-FP2-Undo-v1`。
本目录与安装包 `dist/CoDesign-0.2.0.zip` 为新建独立版本；初版 `plugin/` 与 `dist/CoDesign-0.1.0.zip` 保持零字节改动冻结基线。

## 1. 共享状态与支持操作

共享状态为稳定对象 ID（`oid`）到对象记录的映射，支持两层正交属性：
1. **基础场景与几何层（兼容 `v0.1`）**：`name`、`color`、局部坐标整块 `mesh`（`vertices / edges / faces`）及非驱动轴绝对变换 `location.y/z`、`rotation.x/y/z`、`scale.x/y/z`；支持共享对象的原子创建（`creates`）、修改（`changes`）与无悬空引用删除（`deletes`）。
2. **参数化依赖与控制层（升级至 `HC2-M1-FP2`）**：对象 `location.x` 支持自由有理数值（`expr = None`）或原生 Blender 简单脚本驱动表达式 `expr`：
   - **1–2 输入仿射依赖（`affine`）**：`terms = [[s_1, w_1], ...]`（$1 \le |\text{terms}| \le 2$，源互异且存在），`bias = b`，求值 $x = b + \sum_i w_i x_{s_i}$；
   - **条件阈值分支（`select`）**：`control = c`, `threshold = \tau`, `low = lo`, `high = hi`，求值 $x = x_{\text{lo}} \text{ if } x_c < \tau \text{ else } x_{\text{hi}}$；
   - 结构有向图严格无环（零权重边亦禁止成环）；绑定状态下禁止直接对 `location.x` 普通赋值，显式解除绑定（`expr = None`）必须同时携带显式冻结数值 `location.x`（默认采用精确有理意图值 `rational_intent`）。

每条提案携带唯一 `id`、生成时服务端版本 `base`、可选同客户端本地未确认前驱 `parent`（构成 `base + parent` 原始生成观察视图）以及动作载荷。参数驱动层数值在协议中采用精确有理数 `Fraction`（`$q` 无损编码），绝不用 $\epsilon$ 近似偷换 `HC2-M1` 精确效果相等。

## 2. 双模式求解器打包策略与三策略对照接口

`CoDesign-0.2.0.zip` 遵循**零外部依赖开箱即用 + 可选 Z3 完备增强**设计：
1. **默认开箱路径（纯 Python 标准库）**：内置不可变提交前缀状态检查点（`IS1` 记忆化，窗口 `128` 版本）、Tarjan 无环检测、基础义务 `O_expr / O_step_free / O_free_x` 位掩码检验与坍缩线性型传播 `poly_summary`；对耦合多写抵消或未决阈值守卫诚实返回 `UNKNOWN_GUARD` 并映射为协议层 `BUDGET_UNKNOWN`（绝不误放行或伪造无解证书）。
2. **可选 Z3 增强路径**：当服务端 Python 环境可导入 `z3`（或通过环境变量 `CODESIGN_Z3_PATH` 指向固定 Z3 依赖目录）时，自动启用单状态序理想 SMT 求解器 `exact_summary`（环检查 `10s`、接管检查 `15s` 超时预算），对 `UNKNOWN_GUARD` 进行精确兜底求解。
3. **协调规划与对比策略开关**：批次窗口内多提案通过见证引导最少显式边规划器 `cegar_plan`（含 `TA1` 保守预算边界）自动寻找最小附加顺序约束并保留跨分量同客户端 `parent` 捷径；同时服务端支持切换 `object_lock`（对象/依赖分量锁基线）、`rw_v01`（`CoDesign 0.1` 历史读写集校验基线）与 `hc2_v02`（本版默认引擎），供同环境公平 A/B 实验对照。

## 3. 原生驱动无映射前提、逐步数值保护带与四类拒收关联链

1. **原生驱动 `identity` 无映射强制清理与核验**：客户端为 `affine / select` 创建 Blender `SCRIPTED` 驱动后，立即清除默认关键帧点与修改器（消除 `4.5.15` 默认 `GENERATOR` 与 `5.2.3` 默认两点 `BEZIER` 曲线），并在会话连接、提交预演与落盘前核验 `is_valid == True`、`is_simple_expression == True` 且映射为空；含非空映射的对象触发 `UNSUPPORTED_FCURVE`。
2. **逐步（含全部中间提交态）`FP1` 误差包络与选择保护带**：对批次内每一步提交状态逐对象计算 `binary64 -> binary32` 传播误差界 $E_k$ 与 `select` 间隙 $|V_c - \tau|$；任一步违反 $|V_c - \tau| > E_c + |\mathrm{float}(\tau) - \tau|$（等值与带内拒收）或任一共享对象 `location.x` 误差界 $> 10^{-5}$，整批拒收为 `NUMERIC_GUARD`。
3. **四类非提交原因与重提关联日志**：非提交操作精确分为 `SEMANTIC_CONFLICT`、`NUMERIC_GUARD`、`UNSUPPORTED_FCURVE`、`BUDGET_UNKNOWN`（及撤销专用的 `UNDO_CONFLICT`）；客户端按新上下文或调整参数重提时分配新操作 ID，服务端 sidecar 审计日志完整记录 `original_id -> category/certificate -> resubmitted_id (supersedes, base, parent) -> final_committed_revision`。

## 4. 受限协同撤销（Restricted Collaborative Undo）精确反事实语义

针对用户撤销本人历史已提交版本 $r$（事件 $e_r$，当前最新提交版本为 $n \ge r$）的请求，不采用可能破坏下游依赖前提的盲目逆操作覆盖，而是定义严格的**反事实后缀重放等价判据（Counterfactual Suffix Equivalence）**：

1. **前置合法性**：$r$ 仍在服务端保留的历史快照窗口内（$S_{r-1}$ 与后续已提交事件序列 $e_{r+1}, \dots, e_n$ 完整可查），$e_r$ 由请求客户端提交（或显式授权），且 $r$ 尚未被撤销。
2. **反事实后缀重放检验**：从不可变历史快照 $S_{r-1}$（即剔除 $e_r$ 后的状态）依次重放后续已提交事件序列 $e_{r+1}, \dots, e_n$：
   - 每一步必须合法、无定义环，且满足后缀内所有事件的 `HC2-M1` 活跃效果保持与同值绑定接管入口条件（例如：若 $e_r$ 将 `a.x` 改为 `3`，而后继 $e_j$ 因观察到 `a.x == 3` 才成功完成对 `t` 的同值绑定接管或显式冻结，则剔除 $e_r$ 后重放 $e_j$ 必因值失配失败，从而精准拦截该不安全撤销！）；
   - 重放得到的反事实终态 $S^*_n$ 必须可通过在当前状态 $S_n$ 上应用唯一补偿编辑 $\delta_{\text{undo}}$ 精确到达，且 $S^*_n$ 通过 `FP1/FP2` 数值与分支保护带检验。
3. **原子提交或带见证拒绝**：
   - 同时满足上述条件时，将 $\delta_{\text{undo}}$ 作为新版本 $n + 1$ 原子提交广播，并在审计日志中记录 `undo_of_revision = r -> committed_revision = n + 1`；
   - 若在某后继事件 $e_j$（$j > r$）处失败或属性已被后继覆盖，拒绝该撤销并返回 `UNDO_CONFLICT` 及精确阻断见证 `(blocking_revision = j, blocking_event = e_j.id, reason)`，绝不破坏已提交协同历史的一致性。
