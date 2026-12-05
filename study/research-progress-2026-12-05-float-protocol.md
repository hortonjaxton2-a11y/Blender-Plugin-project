# FP2：FP1 数值/映射守卫与 TA1 保守预算边界接入双版本 Blender 隔离宿主协议

日期：2026-12-05（Asia/Shanghai）。接续 [rev62 跨会话交接](antigravity-handoff-2026-12-04-rev62.md)、[FP1：浮点、驱动映射与阈值保护带](research-progress-2026-12-04-float-boundary.md) 与 [TA1：ME1 理论审查与求解预算边界](research-progress-2026-12-04-me1-theory-audit.md)。

前序 `MH1` 的“客户端零改动”仅适用于精确整数域，且未区分语义冲突、浮点阈值/容差越界、默认 FCurve 映射域外与求解器预算未知四类非提交原因；`FP1` 的无映射误差包络与 `TA1` 的保守预算规划包装器亦仅在静态单场景或离线控制流中单独验证。本轮新建隔离目录 `experiments/float-protocol-v1/`，先冻结子契约 [CONTRACT.md](../experiments/float-protocol-v1/CONTRACT.md)（`HC2-M1-FP2-rational-guarded-host-v1`，与前序 `HC2-S1` 及纯整数 `HC2-M1` 统计严格分列）与 [实验协议](../experiments/float-protocol-v1/PROTOCOL.md)，在不改动 `plugin/`、[CoDesign-0.1.0.zip](../dist/CoDesign-0.1.0.zip) 及任何历史封存文件的前提下，完成了非整数有理数多轮协同、三阶段映射前提核验、逐步（含中间态）误差保护带、四类互斥原因分流、Sidecar「原操作 ID → 重提新 ID → 最终提交版本」可追溯关联链及 **324** 份 `.blend` 独立进程只读重开的端到端验证（推进 `P5 / P8`）。

---

## 1. 四项前序集成障碍的隔离解决方式

1. **对接 `TA1` 预算边界并消除笼统 `ABORTED`**：适配层显式包装 [guarded.py](../experiments/me1-theory-audit-v1/guarded.py) 的不确定返回结构（`detector_calls / interrupted_decision`），将非提交结果精确拆分为四类互斥原因：`SEMANTIC_CONFLICT`、`NUMERIC_GUARD`、`UNSUPPORTED_FCURVE`、`BUDGET_UNKNOWN`（`certificate = None`，绝不将预算未知升级为无解证明）。
2. **逐步中间态数值守卫与显式冻结精确契约**：保持严格事件信封 `id/client/base/parent/writes` 不塞未知字段，不以 $\epsilon$ 近似偷换 `HC2-M1` 精确有理数相等；对轮初状态 $S_0$ 及提交序列的**每一个中间态 $S_1, \dots, S_m$** 逐对象核对 `FP1` 误差上界（受保护输出全体对象上界 $\le 10^{-5}$）与 `select` 分支保护带 $|V_c - \tau| > E_c + |\mathrm{float}(\tau) - \tau|$；显式区分标准有理数意图冻结（`rational_intent`）与原始宿主 `binary32` 二进有理数冻结（`host_f32_dyadic`）。
3. **三处映射前提强制检查点（防陈旧报告）**：在 ① `COLLECT/PREPARE` 提案入口、② `PREPARE` 客户端复原 `base` 逐步预演并生成绑定当前 `(epoch, round_id, digest)` 的实时 `mapping_attestation`、③ `Pre-COMMIT` 服务端写日志前复核三处共同强制无映射（`len(keyframe_points) == 0` 且 `len(modifiers) == 0`）与 `valid / simple` 驱动前提；重放旧轮证明直接按 `INVALID_ACK` 拒收。
4. **隔离非整数客户端与只读重开器**：新建 [fp2_peer.py](../experiments/float-protocol-v1/fp2_peer.py) 与 [fp2_reopen.py](../experiments/float-protocol-v1/fp2_reopen.py)，通过 `codec.py` 无损传输精确 `Fraction`，逐提交步与重开后同步核对 `binary32` 可表示性、精确差值 $|\mathrm{Fraction.from\_float}(x_{\text{actual}}) - V_k| \le E_k \le 10^{-5}$、激活分支、驱动源、表达式与无映射状态。

---

## 2. 七项多轮场景表现与重提关联链结果

每项场景在 **Blender 4.5.15 LTS** 与 **5.2.3 LTS** 上分别以 `staged_enum` 与 `cegar_plan` 完整执行，两规划模式的轮末状态、处置分类、历史与已解析重提链 100% 一致：

| 场景名称 | 轮数 | 轮次处置轨迹 | 最终 `rev` | 检测调用（`staged / cegar`） | 已解析重提链（`原ID → … → 终提交rev`） |
|---|---:|---|---:|---|---|
| `rational_sustained_multistep_workflow` | 4 | `ACCEPTED × 4` | 12 | 5 / 5 | 无被拒操作（含 `69/98` 有理意图冻结与 1 边同值接管） |
| `select_guard_band_reject_and_resubmit` | 4 | `ACCEPTED` → `NUMERIC_GUARD`（带内）→ `NUMERIC_GUARD`（等值）→ `ACCEPTED` | 6 | 4 / 4 | `g2-ctrl-band → g3-ctrl-eq → g4-ctrl-safe`（`rev=5`） |
| `intermediate_step_and_scale_bound_guard` | 4 | `ACCEPTED` → `NUMERIC_GUARD`（大尺度）→ `NUMERIC_GUARD`（中间步违规）→ `ACCEPTED` | 5 | 4 / 4 | `s2-scale → s3-a-safe`（`rev=4`）；`s3-b-band / s3-b-safe → s4-b-clean`（`rev=5`） |
| `default_fcurve_mapping_reject_and_resubmit` | 5 | `ACCEPTED` → `UNSUPPORTED_FCURVE`（入口）→ `ACCEPTED` → `UNSUPPORTED_FCURVE`（预演）→ `ACCEPTED` | 6 | 4 / 4 | `f2-bind-default → f3-bind-identity`（`rev=4`） |
| `dyadic_freeze_vs_rational_takeover_and_late_defer` | 4 | `ACCEPTED`（含迟到延期）→ `ACCEPTED`（`f32` 冻结）→ `SEMANTIC_CONFLICT` → `ACCEPTED` | 6 | 8 / **6** | `d3-keep-f32 → d4-align-exact`（`rev=5`，1 边接管） |
| `budget_unknown_conservative_abort_and_recover` | 3 | `ACCEPTED` → `BUDGET_UNKNOWN`（确定性注入）→ `ACCEPTED`（原封恢复） | 5 | 5 / 5 | 原信封保留恢复（`u2-raw-d`, `u2-bind-d` → `rev=4, 5`） |
| `unresolvable_conflict_carried_retry_guard` | 3 | `ACCEPTED` → `SEMANTIC_CONFLICT` → `SEMANTIC_CONFLICT`（`CARRIED_RETRY`） | 3 | 3 / 3 | 原信封重试仍不安全，持续拒收并保留于 `pending` |

代表性机制验证细节：
- **仅中间步违规拦截（`intermediate_step_and_scale_bound_guard` 第 3 轮）**：`bob` 提交两步本地链 `s3-b-band`（$\text{ctrl} = 1/3 - 10^{-9}$）$\to$ `s3-b-safe`（$\text{ctrl} = 2$）；若仅检查轮末状态（`final_state_accepted = True`）会漏放中间提交态的分支不稳定性，逐步守卫准确在 `failed_step = 2`（`s3-b-band`）拦截并标记 `intermediate_only_violation = True`。
- **双版本真实默认 FCurve 差异在两道关卡实测捕获（`default_fcurve_mapping_reject_and_resubmit`）**：第 2 轮提案入口与第 4 轮 `PREPARE → Pre-COMMIT` 预演关卡中，`4.5.15 LTS` 实测捕获 `modifiers = [{'type': 'GENERATOR', 'coefficients': [0.0, 1.0]}]`，`5.2.3 LTS` 实测捕获 `2` 个默认 `BEZIER` 关键帧点，均阻断提交且不推进历史；第 3 轮注入带当前轮 `digest` 但夹带第 1 轮旧 `mapping_attestation` 的 `ready` 消息，被服务端以 `stale_or_mismatched_mapping_attestation`（`INVALID_ACK`）准确拒收。
- **拒绝用 $\epsilon$ 掩盖二进量化语义偏差（`dyadic_freeze_vs_rational_takeover_and_late_defer`）**：第 2 轮捕获宿主实测 $\mathrm{f32}(1/3) = 11184811 / 2^{25}$ 显式冻结；第 3 轮尽管 $|11184811/2^{25} - 1/3| \approx 9.93 \times 10^{-9} < 10^{-5}$，并发绑定到精确 $1/3$ 仍按精确 `HC2-M1` 判定为 `SEMANTIC_CONFLICT`，直至第 4 轮以新 ID `d4-align-exact` 显式对齐为精确 $1/3$ 后经 1 条协调边安全提交。

---

## 3. 预检、双版本 TCP 故障注入与 324 份 `.blend` 重开统计

预检汇总见 [prepared/summary.json](../results/float-protocol-v1/2026-12-05/prepared/summary.json)，双版本原生宿主与重开汇总见 [native/summary.json](../results/float-protocol-v1/2026-12-05/native/summary.json)、[4.5.15 详情](../results/float-protocol-v1/2026-12-05/native/blender-4.5.15-windows-x64/summary.json) 与 [5.2.3 详情](../results/float-protocol-v1/2026-12-05/native/blender-5.2.3-windows-x64/summary.json)（跨模式与跨宿主版本重跑用于系统一致性核验，与去重查询数严格分列）：

| 核验维度 | 统计结果 | 口径说明 |
|---|---:|---|
| 纯 Python 预检轮次 / 规划 / 检测调用 | 每模式 27 轮 / 52 次规划 / 64 次检测 | 去重后 **23** 个根规划查询、**29** 个非注入检测查询；44 组逐步误差包络全部匹配独立清洁室核验器 |
| 原生双版本三客户端会话 / 总轮次 | **28** 会话 / **108** 轮 | 7 场景 × 2 规划模式 × 2 Blender 版本；每轮三端对象指针 `object_ids` 恒定 |
| 轮次处置分布（跨 108 轮执行） | 提交 **68** / 中止 **40** | 中止分项：`NUMERIC_GUARD` **16**、`SEMANTIC_CONFLICT` **12**、`UNSUPPORTED_FCURVE` **8**、`BUDGET_UNKNOWN` **4** |
| 已解析「拒绝→重提→提交」链 | 每模式 **6** 条（全会话运行共 24 次） | 另原信封同轮重复投递去重 **116** 次，跨轮不安全 `CARRIED_RETRY` 持续拒收 |
| 原生逐步求值与实测最大绝对误差 | **516** 步；最大误差 $1 / 12,582,912 \approx 7.95 \times 10^{-8}$ | 全部无映射步骤实测误差 $\le E_k \le 10^{-5}$，分支 100% 一致（该最大误差仅为本语料已提交状态观测值，非普遍上界） |
| TCP 协议事件与异常调度通过计数 | 两版本共 **5,036** 条（每版发 1,399 / 收 1,112 / 握手 7） | 重复 `READY` **68**、分片消息 **300**（客户端吸收重复提交 **48**）、断线重连 **8**、过期 `READY` **4**、**过期映射证明拒收 4**、迟到延期 **4** |
| 独立进程只读重开 `.blend` | **324 / 324**（每版本 162 份） | 实测 `binary32` 值、误差界、分支、简单表达式标记、无映射状态与文件 SHA-256 全部一致；8 个 Blender 进程退出码全 **0**，监听端口全关 |

---

## 4. 适用边界与下一步工作

1. **严格边界声明**：
   - `FP2` 验证的是在已核实的 `identity` 无映射简单驱动表达式域、有限无溢出条件推导及 `EPS = 1e-5` 基线下，隔离多轮协议对数值/映射/预算边界与重提链的准确处置；不等同对任意 Blender FCurve 曲线、复杂 Python 脚本驱动、网格拓扑编辑或服务端持久化崩溃恢复的保证。
   - 确定性 `UNKNOWN` 注入仅验证预算边界控制流不伪造无解证书，不代表真实超时频率；日常插件 `CoDesign 0.1` 保持冻结；`P4b` 全文缺口与总体 `P5–P9` 仍保持未勾选开放。
2. **下一步优先工作**：
   - **增补论文全链路证据总账与贡献边界表（接续 `TS1` 面向 `P9` 收束）**：将 `TS1` 冻结后新增的 `TA1`（理论审查与预算边界）与 `FP2`（数值/映射/预算隔离宿主协议与重提关联链）纳入增补证据汇总阶段（不覆盖原已封存的 `TS1` 表），统一整理各阶段定稿口径并对齐开题/论文正文结构；
   - **独立开放项**：继续合规跟进 `P12 / P18` 全文（`P4b`）；`E4` 并发重设父级坐标系保持为可选独立支线，不强行混入主契约。

## 5. 复核入口

- [源码与目录说明](../experiments/float-protocol-v1/README.md)
- [交付核验回执](../results/float-protocol-v1/2026-12-05/delivery-verification.json)
