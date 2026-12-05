# AB1 实验协议：CoDesign 0.2 同架构四档策略端到端公平 A/B 定量评测

日期：2026-12-05（Asia/Shanghai）  
阶段代号：`AB1`（`revision 65 -> 66`）  
被测冻结产物：`dist/CoDesign-0.2.0.zip`（SHA-256：`180097fb327f92c6487abef77478f1604ae4ca82fb8ec0d80eea1eab6566965c`，契约 `CoDesign-0.2-HC2-M1-FP2-Undo-v1`，零字节改动）

## 1. 实验目的与公平对照原则

在完全相同的 `CoDesign 0.2` 数据结构、序列化编码、消息传输层与双版本 Blender 宿主适配器上，对比四档并发协调策略在贴近多用户三维参数化协同建模保留工作负载上的安全性、并发吞吐能力、过度拒绝率、数值/映射风险防护、受限协同撤销准确性与求解开销：

1. **`object_lock`**：对象与连通依赖分量互斥锁基线（模拟传统三维协同工具按对象/关联装配体加锁或互斥冲突判定，启用逐步 `FP2` 数值守卫）；
2. **`rw_v01`**：`CoDesign 0.1` 历史字段级读写集交集与零权重源读取筛选基线（无多步偏序规划器、无 `poly_summary/exact_summary` 代数抵消摘要、无 `FP2` 逐步浮点/阈值保护带）；
3. **`hc2_v02_stdlib`**：`CoDesign 0.2` 默认零外部依赖开箱配置（`policy='hc2_v02', allow_smt=False`：`IS1` 前缀检查点 + `poly_summary` 坍缩线性型传播 + `cegar_plan_guarded` 最少边协调 + `FP2` 逐步数值与 `identity` 映射守卫）；
4. **`hc2_v02_z3`**：`CoDesign 0.2` 可选 Z3 完备增强配置（`policy='hc2_v02', allow_smt=True`：在 `poly_summary` 返回 `UNKNOWN_GUARD` 时自动调用单状态序理想 SMT `exact_summary`）。

## 2. 预冻结工作负载矩阵（与前序语料严格分列）

固定随机种子 `SEED = 2026120501`，生成并冻结 **6 大建模任务家族 × 每家族 8 组保留多轮会话 = 48 组会话（每会话 5 轮协同批次 = 240 轮独立批次，外加每会话 2 次受限协同撤销探针 = 96 次撤销探针）**：

| 家族编号 | 多用户建模场景 | 会话数 / 轮数 | 考察重点与预期分化 |
| --- | --- | --- | --- |
| `F1_ModularAssembly` | 模块化装配体：含活跃 `location.x` 依赖链对象的并发 `y/z/rot/scale/mesh` 编辑 + 零权重解耦控制 | 8 / 40 | `object_lock` 因整分量锁过度拒绝；`rw_v01` 与 `hc2_v02` 正确合并 |
| `F2_SymmetryRig` | 对称双臂机构：`Left = +w*Spine, Right = -w*Spine, Hub = Left + Right + b` 并发源移动与同值接管 | 8 / 40 | `object_lock` 与 `rw_v01` 均因语法依赖路径交叉拒绝；`hc2_v02_stdlib/z3` 由 `poly_summary` 直接证安全 |
| `F3_ThresholdMechanism` | 条件门控限位器：`select(Ctrl < tau ? Low : High)` 非活跃分支并发编辑 + 阈值保护带/大振幅浮点边界 + 重提恢复 | 8 / 40 | 非活跃分支编辑仅 `hc2_v02` 放行；阈值保护带违例 `rw_v01` 漏放行而 `hc2_v02` 以 `NUMERIC_GUARD` 拦截并经关联链重提合入 |
| `F4_StagedChainCoordination` | 三设计师分批链式协同：含同客户端 `parent` 链与跨端有理绑定接管的多提案批次（`p = 2..4`） | 8 / 40 | 无偏序规划的 `object_lock / rw_v01` 拒绝；`hc2_v02` 自动合成 `1..2` 条最少协调边合入 |
| `F5_CoupledLinkageGuard` | 耦合配重连杆：单操作原子双写 `{a: +d, b: -d}` 抵消 vs `{a: +d, b: -d'}` 失配 | 8 / 40 | 暴露 `hc2_v02_stdlib` 保守返回 `BUDGET_UNKNOWN`（零误放行）与 `hc2_v02_z3` 完备求解的分界与耗时权衡 |
| `F6_TrueConflictAndUndo` | 真实语义冲突控制集（同轴异值、失配接管、动态成环、并发删改）+ 全 48 会话受限协同撤销正负探针 | 8 / 40 (+96 undo) | 验证四档对真实语义冲突均为 **0 误放行**，且受限撤销 100% 匹配独立暴力反事实后缀重放预言机 |

## 3. 独立真值预言机与双层评测口径

1. **独立真值预言机（`ab1_oracle.py`）**：不调用 `Room._run_hc2_v02_policy` 或 `cegar_plan_guarded`，直接对每轮批次枚举全部保持历史与本地 `parent` 因果的候选拓扑执行序（并在含历史并发切片时枚举全部允许序理想），独立检验 `HC2-M1` 逐步合法性与活跃效果保持及 `FP1/FP2` 逐步误差包络，给出每轮唯一真值分类：`GT_SAFE_0EDGE`、`GT_COORDINABLE_KEDGE`、`GT_NUMERIC_HAZARD`、`GT_TRUE_CONFLICT`。
2. **第一层（内存受控工作负载 + 配对计时，`ab1_eval.py`）**：
   - 在固定相同初始种子下对 `48` 组会话 × `4` 档策略逐轮执行（共 `960` 轮主判定 + 重提恢复轮 + `384` 次撤销判定），严禁跨模式共享可变状态；
   - 独立配对计时运行 `REPEATS = 5` 轮（`48 × 4 × 5 = 960` 次完整会话计时、`4,800` 次轮级调用计时），完整记录中位数、四分位距（IQR）、P95 与配对比值，不剔除慢例。
3. **第二层（真实异构双版本三客户端 Blender 宿主 TCP 回放 + 只读 `.blend` 重开，`ab1_blender_ab.py`）**：
   - 启动 `Alice@4.5.15 LTS` + `Bob@5.2.3 LTS` + `Charlie@5.2.3 LTS` 真实后台进程并安装 `dist/CoDesign-0.2.0.zip`，在 `object_lock`、`rw_v01`、`hc2_v02_stdlib`、`hc2_v02_z3` 四台真实 TCP 服务端上回放 **6 轮代表性端到端协同任务**（涵盖全部 `F1–F6` 核心现象与受限协同撤销），保存全部 `12` 份终态 `.blend` 并在 `4.5.15` 与 `5.2.3` 独立只读进程中完成 **`24/24` 次双向跨版本重开核验**。
