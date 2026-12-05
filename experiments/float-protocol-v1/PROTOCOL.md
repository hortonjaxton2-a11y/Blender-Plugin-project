# FP2：FP1 数值/映射守卫与 TA1 预算边界接入双版本 Blender 隔离宿主协议

日期：2026-12-05（Asia/Shanghai）。冻结时间以 `results/float-protocol-v1/2026-12-05/prepared/plan.lock.json` 为准。范围：新建隔离实验目录 `experiments/float-protocol-v1/`，不修改 `plugin/`、`dist/CoDesign-0.1.0.zip` 及任何已封存历史阶段文件。

## 1. 实验目标与验证设计

接续 `rev62` 交接断点，在新建隔离协议与双版本 Blender（`4.5.15 LTS` / `5.2.3 LTS`）三客户端（`alice, bob, charlie`）后台进程中，端到端验证：

1. **非整数有理数持续多轮协同（放行正例非空）**：在含 `1/3, 1/6, 2/7, -2/7, 5/3` 等非终止浮点分式权重、偏置、自由值与阈值的多轮会话中，验证本地连续修订同值接管、响应式源跟随、跨阈值安全分支翻转、零权重兼容与标准有理数意图冻结。
2. **四类非提交原因精确分流（反例与控制组均非空）**：
   - `NUMERIC_GUARD`：覆盖 ① 阈值保护带内（$\tau + 10^{-9}$）、② 阈值精确等值（$c = \tau$）、③ 分支稳定但大尺度输入导致输出误差界 $> 10^{-5}$、④ **仅中间提交步落入保护带而终态表面安全**四类情形；
   - `UNSUPPORTED_FCURVE`：覆盖 ① 提案按 Blender `default` 驱动创建（`4.5.15` 产生 `GENERATOR`、`5.2.3` 产生两点 `BEZIER`）在准入前拦截，② 预演阶段客户端注入未清理映射在 `Pre-COMMIT` 拦截，以及 ③ 重放旧轮过期 `mapping_attestation` 被 `INVALID_ACK` 拦截；
   - `SEMANTIC_CONFLICT`：覆盖 ① 宿主 `binary32` 二进有理数冻结（$11184811/2^{25}$）与精确 $1/3$ 绑定接管的严格语义不等冲突，以及 ② 多端同目标异值写/绑冲突及原封保留重试继续拒收；
   - `BUDGET_UNKNOWN`：对接 `TA1` [guarded.py](../me1-theory-audit-v1/guarded.py)，在已知 1 边可修复批次上确定性注入求解器 `UNKNOWN`，核验 `staged_enum` 与 `cegar_plan` 均保守返回 `BUDGET_UNKNOWN`（无伪造无解证书），下一轮预算恢复后原封携带提交。
3. **Sidecar 拒绝→重提→最终处置全链路核验**：验证从被拒原操作 ID、原因证书、新 ID 重提（调整控制量/尺度/映射/有理数冻结意图）到最终提交版本号的完整可追溯链，同时叠加 TCP 7 字节分片、逆序/重复提交、半途断线重连 `REPLAY`、回滚断线重连保留及 `PREPARE` 迟到提案 `DEFER_NEXT_ROUND`。
4. **双层独立核验与 324 份 `.blend` 独立进程只读重开**：
   - `prepared` 阶段：纯 Python 独立比对 `trace_smt_oracle`、`ideal_bfs`、零信任规划最优性核验器及独立编写的逐步误差包络核验器；
   - `native` 阶段：双版本 Blender 各运行 `7 任务 × 2 规划模式 = 14 会话`（每版本 `54` 轮、共 `108` 轮），每轮三端保存 `.blend` 并由全新的对应版本 Blender 后台进程只读重开全部 **`324`** 份 `.blend`，核对 `binary32` 读数、精确差值 $\le E_k$（提交态受保护对象同时 $\le 10^{-5}$）、激活分支、驱动源、表达式、无映射状态及文件 SHA-256 不变。

## 2. 预注册七项多轮场景矩阵

全部场景受保护输出集合固定为场景内**全体对象**（`protected_outputs = sorted(initial.keys())`），容差固定为 `EPS = 1/100000`（`1e-5`），不按运行结果调宽。

| 场景名称 | 轮数 | 各轮预期结果序列 | 核心检验点与异常/故障注入 |
|---|---:|---|---|
| `rational_sustained_multistep_workflow` | 4 | `COMMITTED × 4` (`rev=12`) | 非整数链、本地链同值接管（1 协调边）、跨阈值安全翻转、零权重、`69/98` 有理意图冻结；全程 **TCP 分片 + 逆序/重复 `commit`** |
| `select_guard_band_reject_and_resubmit` | 4 | `COMMITTED` → `NUMERIC_GUARD`（带内）→ `NUMERIC_GUARD`（等值）→ `COMMITTED` (`rev=6`) | `1/3 + 10^-9` 与 `1/3` 等值两次拒收及三跳重提链；第 4 轮注入 **`bob` 过期 `READY` + `alice` 半途断线重连 `REPLAY`** |
| `intermediate_step_and_scale_bound_guard` | 4 | `COMMITTED` → `NUMERIC_GUARD`（大尺度 `>1e-5`）→ `NUMERIC_GUARD`（仅中间步违规）→ `COMMITTED` (`rev=5`) | 分支稳定但 `1000000/3` 超容差拒收；`bob` 两步链终态安全但中间步入保护带被逐步守卫拦截；重提为单步安全值后提交 |
| `default_fcurve_mapping_reject_and_resubmit` | 5 | `COMMITTED` → `UNSUPPORTED_FCURVE`（提案 `default`）→ `COMMITTED` → `UNSUPPORTED_FCURVE`（`PREPARE` 预演故障）→ `COMMITTED` (`rev=6`) | 实测 `4.5.15 GENERATOR` 与 `5.2.3 BEZIER` 两处拦截点；第 3 轮注入**重放第 1 轮过期 `mapping_attestation`** 被 `INVALID_ACK` 拒收 |
| `dyadic_freeze_vs_rational_takeover_and_late_defer` | 4 | `COMMITTED`（含迟到延期）→ `COMMITTED`（二进量化冻结）→ `SEMANTIC_CONFLICT`（`f32(1/3) != 1/3`）→ `COMMITTED` (`rev=6`) | 第 1 轮 `PREPARE` 后迟到提案 `DEFER_NEXT_ROUND` 携 `base=0` 与第 2 轮宿主 `f32(1/3)` 二进量化冻结共同合入；第 3 轮二进量化自由写与精确 `1/3` 接管触发 `SEMANTIC_CONFLICT` + **`bob` 回滚断线重连**；第 4 轮重提精确 `1/3` 后 1 边提交 |
| `budget_unknown_conservative_abort_and_recover` | 3 | `COMMITTED` → `BUDGET_UNKNOWN`（确定性注入）→ `COMMITTED` (`rev=5`) | 在 1 边可修复批次注入求解器 `UNKNOWN`，验证 `staged_enum` 与 `cegar_plan` 均保守返回 `BUDGET_UNKNOWN` 且保留待处理信封，第 3 轮原封恢复提交 |
| `unresolvable_conflict_carried_retry_guard` | 3 | `COMMITTED` → `SEMANTIC_CONFLICT` → `SEMANTIC_CONFLICT` (`rev=3`) | 多端同目标异值写/绑确定性冲突；第 3 轮原信封 `CARRIED_RETRY` 不伪装新 ID 且继续被拒收 |

## 3. 边界声明

本实验在受控后台 `--factory-startup` 进程与本机回环 TCP 下验证数值/映射/预算协议状态机与重提关联日志：
1. `FP1/FP2` 误差包络是有条件推导（依赖有限无溢出、IEEE 最近舍入、指定简单表达式求值及经核验的 `identity` 无映射前提），不等同对全部 Blender 动画曲线、任意 Python 驱动或网格几何编辑的普遍保证；
2. 确定性 `UNKNOWN` 注入用于检验预算边界控制流安全性，不代表真实求解器超时频率测量；
3. Sidecar 处置关联日志与未提交信封驻留于协议内存与结果日志中，不宣称从 `.blend` 文件反推恢复或具备服务端崩溃持久化；日常插件 `CoDesign 0.1` 保持冻结。
