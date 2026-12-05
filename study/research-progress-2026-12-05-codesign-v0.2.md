# CoDesign 0.2 可安装协同建模插件交付与跨版本异构宿主验证报告（CD2）

日期：2026-12-05（Asia/Shanghai）  
阶段代号：`CD2`（`revision 64 -> 65`）  
操作契约：[plugin-v0.2/ALGORITHM.md](../plugin-v0.2/ALGORITHM.md)（`CoDesign-0.2-HC2-M1-FP2-Undo-v1`）  
插件目录与说明：[plugin-v0.2/README.md](../plugin-v0.2/README.md)  
可安装归档与清单：`dist/CoDesign-0.2.0.zip`（SHA-256：`180097fb327f92c6487abef77478f1604ae4ca82fb8ec0d80eea1eab6566965c`）、[CoDesign-0.2.0.manifest.json](../dist/CoDesign-0.2.0.manifest.json)  
结果与封存回执：[summary.json](../results/codesign-v0.2/2026-12-05/summary.json)、[delivery-verification.json](../results/codesign-v0.2/2026-12-05/delivery-verification.json)

---

## 1. 阶段目标与基线隔离原则

在前序 `CB1 -> SS1 -> ME1 -> MH1 -> IS1 -> FP1 -> TS1 -> TA1 -> FP2 -> TS2` 完成算法演进与证据总账核验后，本阶段（`CD2`）将隔离实验验证成熟的核心算法闭环真正落地为**自包含、零外部依赖开箱即用、可直接安装到 Blender 4.5.15 LTS 与 5.2.3 LTS 的第二代协同建模插件 `CoDesign 0.2`**：

1. **历史基线零改动隔离**：初版 `plugin/`（`CoDesign 0.1`）与 `dist/CoDesign-0.1.0.zip` 保持逐字节不变；新实现全部位于独立目录 `plugin-v0.2/`（模块名 `co_design_v2`）并打包为 `dist/CoDesign-0.2.0.zip`，两者甚至可在不同或隔离配置中独立核验与公平对照。
2. **核心主线与受限协同撤销聚焦**：集成 1–2 输入有理仿射（`affine`）与条件阈值分支（`select`）原生简单脚本驱动、`IS1` 不可变提交前缀检查点 + `HC2-M1` 双层摘要判定 + 见证引导最少显式边协调规划（`cegar_plan_guarded`）、`FP1/FP2` 原生 `identity` 无映射前提与逐步误差包络/阈值保护带、Sidecar 重提关联链，以及基于反事实后缀重放等价的**受限协同撤销（Restricted Collaborative Undo）**；暂不混入未冻结的父子层级变换支线。
3. **双模式求解器打包契约**：`CoDesign-0.2.0.zip` 默认仅依赖 Python 标准库（内置 `poly_summary` 坍缩线性型传播，对耦合多写抵消或未决阈值守卫诚实返回 `BUDGET_UNKNOWN`，绝不误放行或伪造无解证书）；若服务端配置了 `z3` 或 `--z3-path`（环境变量 `CODESIGN_Z3_PATH`），自动无缝升级为 `exact_summary` 单状态序理想完备求解。

---

## 2. 架构设计与关键工程实现

| 模块文件 | 核心职责与关键机制 |
| --- | --- |
| [codec.py](../plugin-v0.2/co_design_v2/codec.py) | `$q: [num, den]` 精确有理数 `Fraction` JSON 编解码（消除十进制与 `binary64` 线上截断）、`binary32` 规范化与 SHA-256 摘要 |
| [hc2_engine.py](../plugin-v0.2/co_design_v2/hc2_engine.py) | 自包含 `HC2-M1` 偏序集构造、`IS1` 不可变前缀检查点加速、`O_expr / O_step_free / O_free_x` 位掩码检验、Tarjan 环检测、`poly_summary` 线性型传播、可选 Z3 `exact_summary` 自动探测与含 `TA1` 预算守卫的 `cegar_plan_guarded` |
| [guard.py](../plugin-v0.2/co_design_v2/guard.py) | 自包含 `FP1/FP2` 前向 `binary64 -> binary32` 误差上界 $E_k$ 与 `select` 间隙保护带核验，覆盖初始态与批次全部中间/最终步（`evaluate_step_sequence_guard`）及宿主实测读数对齐（`verify_host_x_values`） |
| [lineage.py](../plugin-v0.2/co_design_v2/lineage.py) | Sidecar 处置与关联链追踪器 `DispositionLog`，完整记录 `original_id -> category/certificate -> resubmitted_id (supersedes) -> committed_revision` 及 `undo_records` |
| [core.py](../plugin-v0.2/co_design_v2/core.py) | `Room` 协同状态机：跨版本无向网格边规范化、向下闭包历史切片投影、`hc2_v02 / rw_v01 / object_lock` 三策略切换、单步与批次联合协调（`submit / submit_batch`）及反事实后缀重放受限协同撤销（`submit_undo`） |
| [transport.py](../plugin-v0.2/co_design_v2/transport.py) | 独立多线程 TCP 服务端与 Blender 主线程非阻塞 `select` 客户端，支持 `op`、`hold_in_batch` + `flush_batch`、`undo` 与 `get_lineage` |
| [session.py](../plugin-v0.2/co_design_v2/session.py) | Blender 场景适配器：生成 `location.x` 原生 `SCRIPTED` 驱动并强制清空默认 FCurve 关键帧点与修改器（`identity` 模式），防止 `float32` 回声死循环，支持本地 `parent` 链、冲突恢复导出与重连自动 `.blend` 备份 |
| [\_\_init\_\_.py](../plugin-v0.2/co_design_v2/__init__.py) | Blender 4.5+ 插件注册、中文侧栏面板 `CoDesign 0.2`（支持策略选择、分式权重/阈值输入、批次暂存开关、关联链重提与受限协同撤销）及本机服务启停管理 |

### 受限协同撤销的反事实后缀重放判据
当客户端请求撤销本人已提交版本 $r$（当前最新提交版本 $n \ge r$）时，`Room.submit_undo` 执行四重精确检验：
1. **归属与幂等边界**：校验 $r$ 位于保留窗口（$S_{r-1}$ 存在）、确系请求客户端提交且尚未被撤销；
2. **直接覆盖与引用拦截**：若后缀 $e_{r+1}, \dots, e_n$ 中已有操作覆盖/删除/直接绑定接管了 $e_r$ 修改的对象字段，或将 $e_r$ 创建的对象作为驱动源引用，立即返回 `UNDO_CONFLICT` 与阻断版本见证；
3. **反事实后缀重放与前提保持**：从不可变历史快照 $S_{r-1}$ 逐步重放 $e_{r+1}, \dots, e_n$，验证每一步合法无环、所有显式捕获冻结（`expr = None, location.x = v`）的前值不变、所有下游同值绑定接管的值相等前提不被破坏，且反事实轨迹每一步均满足 `FP1/FP2` 数值与分支保护带；
4. **唯一补偿提交**：构造显式补偿编辑 $\delta_{\text{undo}}$ 应用于当前状态 $S_n$，核验 $\mathrm{apply}(S_n, \delta_{\text{undo}}) = S^*_n$ 后作为新版本 $n+1$ 原子广播，绝不篡改历史版本号或静默破坏他人并发成果。

---

## 3. 多环境核心预言机与真实异构跨版本三客户端验证结果

### 3.1 三套 Python 运行时核心回归与独立反事实预言机（[core-tests.json](../results/codesign-v0.2/2026-12-05/core-tests.json)）
同一套单元测试与随机化反事实后缀预言机（[test_core_v2.py](../plugin-v0.2/tests/test_core_v2.py)，8 大测试方法，含 80 条随机多客户端协同历史逐条对照暴力反事实重放预言机）在三套独立解释器上全部 `8/8` 通过：
- `Blender 4.5.15 LTS` 捆绑 Python 3.11（纯标准库，`optional_z3_detected = false`）：`8/8 OK`；
- `Blender 5.2.3 LTS` 捆绑 Python 3.13（纯标准库，`optional_z3_detected = false`）：`8/8 OK`；
- 项目 Python 3.12 + `CODESIGN_Z3_PATH`（启用 Z3 4.15.4.0，`optional_z3_detected = true`）：`8/8 OK`（同步验证耦合多写抵消案例在无 Z3 下返回 `BUDGET_UNKNOWN`，在启用 Z3 下精确区分 `0` 边安全合并、`1` 边顺序修复与互斥无解 `SEMANTIC_CONFLICT`）。

### 3.2 真实异构双版本三客户端 ZIP 安装集成与跨版本只读重开（[integration/summary.json](../results/codesign-v0.2/2026-12-05/integration/summary.json)）
使用打包产物 `dist/CoDesign-0.2.0.zip` 在隔离配置中真实执行 `addon_install + addon_enable`，在**同一房间内同时连接异构跨版本三客户端**（`Alice`：`Blender 4.5.15 LTS`；`Bob`：`Blender 5.2.3 LTS`；`Charlie`：`Blender 5.2.3 LTS`）：

1. **默认纯标准库服务端全流程（`stdlib_three_client`，15/15 项检查全通，最终提交 `revision = 34`）**：
   - 7 个共享网格创建同步且保留各宿主原有未共享 `Cube`，跨版本无向网格边序号与整块顶点修改一致收敛；
   - 双输入有理仿射驱动 `AffineMix = 1 + (1/3)*SourceA + (2/7)*SourceB`（精确有理值 `53/21`）与条件选择驱动 `SelectGate = select(SourceA < 1/3 ? SourceB : AffineMix)` 在 `4.5.15` 与 `5.2.3` 原生求值一致（`is_valid == True`、`is_simple_expression == True`、映射点与修改器为空），且无 `float32` 回声重广播；
   - 菱形共享源抵消（`MidPos = +SourceA, MidNeg = -SourceA`）在并发同值绑定接管下由纯标准库 `poly_summary` 直接证明安全并合入；
   - 开启批次暂存模式后，`Alice` 链式 `parent` 双操作与 `Bob` 并发同值有理绑定联合提交，自动推导协调边并原子合入；
   - 完整触发并验证全部非提交处置类别：`NUMERIC_GUARD`（`SourceA = 1/3 + 10^-9` 落入 `select` 保护带，调整参数重提合入并建立关联链）、`UNSUPPORTED_FCURVE`（分别实测拦截 `4.5.15` 默认 `GENERATOR` 修改器与 `5.2.3` 默认两点 `BEZIER` 关键帧曲线，重提自动清理为 `identity` 并关联原 ID）、`BUDGET_UNKNOWN`（耦合多写抵消诚实保留提案）及 `UNDO_CONFLICT`（当撤销 `Alice` 的上游赋值将破坏 `Bob` 下游同值绑定接管前提时精准拦截）；
   - 受限协同撤销正例：`Alice` 撤销上游源修改 `SourceA = 3 -> 2` 时，所有原生依赖链自动重求值回到 `53/21`，同时完整保留 `Charlie` 交错提交的 `FreeCube.y = -2.25`；断线重连自动生成 `before-rejoin-*.blend` 备份；
   - **6/6 跨版本独立进程只读 `.blend` 重开**：在不启用插件的全新只读进程中，将 `Alice`（`4.5.15` 保存）、`Bob` 与 `Charlie`（`5.2.3` 保存）的三份 `result.blend` 分别用 `4.5.15 LTS` 与 `5.2.3 LTS` 双向交叉重开（共 6 次），所有对象原生驱动有效、无残留关键帧映射、分支一致，本轮重开实测最大绝对误差为 `1/11010048`（约 $9.08 \times 10^{-8} \le 10^{-5}$，仅为本测试场景有限观测值，不外推为任意场景普适上界）。
2. **可选 Z3 增强服务端对照验证（`z3_three_client`）**：
   - 同一批异构三客户端连接配置了 `--z3-path` 的服务端（`solver_backend = exact_summary_z3`），重放纯标准库模式下返回 `BUDGET_UNKNOWN` 的同一耦合多写抵消批次，自动由单状态序理想 SMT 兜底证明安全并成功提交至 `revision = 4`。

---

## 4. 诚实边界与下一步计划

1. **范围与口径说明**：
   - `CoDesign 0.2` 验证了本机回环 TCP 与 3 个真实跨版本 Blender 宿主进程；8 客户端、64 对象、5000 顶点、128 历史窗口为协议容量边界，尚未开展广域网延迟基准或百对象级交互帧率评测。
   - 受限协同撤销严格限定于保留历史窗口内的反事实后缀等价可逆子集，不等同于任意无冲突全局历史改写或顶点级建模局部撤销。
   - 继承并继续如实披露 `TS1/TS2` 已单列的 8 条早期历史版本引用缺口（`CD2` 新增产物零缺口）；`P4b` 与 `P5–P9` 总体复选框继续保持未勾选。
2. **下一步计划（`AB1`）**：
   - 基于 `CoDesign 0.2` 内置的同架构三策略开关（`object_lock` vs. `rw_v01` vs. `hc2_v02`），冻结一套贴近真实多用户参数化协同建模的保留工作负载，开展同环境端到端公平 A/B 定量对照实验，系统量化安全吞吐率、过度拒绝率、最少协调边数、保护带拦截与受限撤销表现，补齐插件系统评估闭环。
