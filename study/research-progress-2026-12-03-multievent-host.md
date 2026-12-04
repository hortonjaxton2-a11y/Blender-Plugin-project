# MH1：超五事件多轮持续编辑双版本 Blender 三客户端宿主与故障网络验证

日期：2026-12-03（Asia/Shanghai）。接续 [ME1：超五事件可扩展冲突判定与见证引导顺序规划](research-progress-2026-12-03-multievent-scale.md)。

前序宿主验证 `NH1` 受限于 `HC2-S1` 的五事件（$k \le 5$）与三提案（$p \le 3$）上限，每个任务最多执行 2 轮（共 5 条提交），第 3 轮第 6 条事件即因超限触发 `UNKNOWN / REJECTED`。本轮按预注册 [实验协议](../experiments/multievent-host-v1/PROTOCOL.md)，在不改动日常插件 `CoDesign 0.1`、且**零字节修改**既有原生客户端脚本 [peer.py](../experiments/n2-host-v1/peer.py) 与只读重开脚本 [reopen_peer.py](../experiments/host-prefix-v1/reopen_peer.py) 的前提下，将 `ME1` 验证通过的 `exact_summary + cegar_plan`（对照 `staged_enum`）接入隔离服务端，在 **Blender 4.5.15 LTS** 与 **5.2.3 LTS** 各自独立的三个后台客户端（`alice, bob, charlie`）上经真实 localhost TCP 完成连续 3–5 轮（累计提交至 **$k = 15$**、单轮最高 **$p = 5$**）及多项网络异常调度的端到端宿主与 `.blend` 重开验证（推进 `P8`）。

---

## 1. 六项连续多轮任务与两模式协议表现

每项任务在每个 Blender 版本上分别以 `staged_enum` 与 `cegar_plan` 完整执行，两模式的轮末状态、提交历史与最少附加边数逐轮完全一致：

| 任务名称 | 轮数 | 最终提交版本 / 最大尝试 $k$ | 单轮最大 $p$ | 附加协调边（按轮次） | 规划检测次数（`staged` / `cegar`） | 最终关键对象数值核对 |
|---|---:|---:|---:|---|---|---|
| `five_round_sustained_modeling` | 5 | `rev = 15` / 15 | 5 | `r4`: `[['r4-a1', 'r4-bind-a']]` | 6 / 6 | `a=4, b=5, c=4, d=3, t=9, u=13, w=10, z=6` |
| `four_round_cross_component_shortcut` | 4 | `rev = 12` / 12 | 4 | `r2`: `[['c2-p2', 'c2-q1']]`（单边跨分量捷径） | 5 / 5 | `a=9, b=11, c=6, d=2, t=20, u=26, w=24` |
| `frozen_late` | 4 | `rev = 11` / 11 | 3 | 全轮 `DIRECT`（0 附加边） | 4 / 4 | `a=12, b=14, ctrl=8, mux=14, p0=6, t=18, u=32, z=14` |
| `three_round_five_proposal_coordination` | 3 | `rev = 13` / 13 | 5 | `r2`: `[['m2-a', 'm2-bind-a'], ['m2-b', 'm2-a']]` | 5 / **4** | `a=10, b=12, c=5, d=4, t=22, u=27, w=23, z=11` |
| `four_round_abort_retain_and_recover`（控制 1） | 4 | `rev = 7` / 10 | 4 | `r3, r4`: `UNRESOLVED` → `ABORTED` | 4 / 4 | 保持 `rev=7`：`a=1, b=3, c=4, d=2, t=4, u=8, w=6` |
| `four_round_five_proposal_cycle_guard`（控制 2） | 4 | `rev = 9` / 14 | 5 | `r4`: 四绑定成环 `UNRESOLVED` → `ABORTED` | 4 / 4 | 保持 `rev=9`：`a=2, b=2, c=2, d=5, t=4, u=6, w=1` |

几个代表性端到端机制验证点：
- **解除 `NH1` 六事件屏障并持续演进**：`five_round_sustained_modeling` 前三轮完全复现 `PO1/NH1` 的 `six_event_bound` 操作序列，第 3 轮（$k=6$）不再因上限拒绝而直接提交，并继续经过第 4 轮本地连续修订同值接管（$k=10$）与第 5 轮显式捕获解绑冻结（$k=15$）。
- **跨分量客户端链捷径与双绑定接管（`four_round_cross_component_shortcut`）**：第 2 轮单条跨客户端边 `c2-p2 → c2-q1` 同时保证了 `a` 与 `b` 两个独立对象的先写后绑，第 3 轮改源 `sa=9, sb=11` 后原生驱动自动联动 `a=9, b=11, t=20`，第 4 轮显式冻结 `a=9` 移除驱动并保持数值。
- **原生 `select` 阈值驱动切换与迟到提案跨轮携旧 `base` 合入（`frozen_late`）**：第 1 轮 `ctrl=2 < 5` 时原生脚本驱动 `v1 if v0 < 5.0 else v2` 选通 `a=3`；`PREPARE` 阶段 `charlie` 迟到捕获的 `next`（`base=0, p0=6`）被服务端标记为 `DEFER_NEXT_ROUND` 保留，在第 2 轮**不改写原 `base=0`** 与新提案 `ctrl=8 >= 5`（切换选通 `b=10`）一起跨过六事件边界提交；第 3、4 轮依次验证零权重绑定与重绑定至 `mux=14`。

---

## 2. 预检、真实 TCP 故障注入与 `.blend` 重开统计

预检结果见 [预检汇总](../results/multievent-host-v1/2026-12-03/prepared/summary.json)，原生双版本宿主结果见 [宿主汇总](../results/multievent-host-v1/2026-12-03/native/summary.json)、[4.5.15 详情](../results/multievent-host-v1/2026-12-03/native/blender-4.5.15-windows-x64/summary.json) 与 [5.2.3 详情](../results/multievent-host-v1/2026-12-03/native/blender-5.2.3-windows-x64/summary.json)（同一批任务跨模式与跨版本重跑用于检验系统一致性，不累计为新增算法样本）：

| 核验维度 | 统计数值 | 验证口径 |
|---|---:|---|
| 纯 Python 预检规划 / 底层检测调用 | 48 / 103 | 去重后 **23** 个根规划查询、**46** 个检测查询；100% 匹配独立 `trace_smt_oracle`、`ideal_bfs` 与零信任最优性核验 |
| 原生三客户端会话总数 | **24** | 6 任务 × 2 规划模式 × 2 Blender 版本（`4.5.15 LTS` 与 `5.2.3 LTS`） |
| 原生服务端总轮次（提交 / 预期回滚） | **96**（84 / 12） | 每轮对象指针 `object_ids` 恒定不变，未发生场景重建掩盖错误 |
| 客户端逐步原生应用与依赖图核对 | **804** | 每步核对 `evaluated_depsgraph_get()` 实测 `location.x`、驱动源与驱动公式 |
| TCP 消息收发记录（每版本） | 2,792（发 1,509 / 收 1,276 / 握手 7） | 两版本合计 5,584 条协议跟踪事件 |
| 故障与异常注入通过计数 | 去重提案 **112**、重复 `READY` **84**、分片乱序轮 **20**（客户端吸收重复提交 **60**）、断线重连 **8**、过期 `READY` **4**、迟到延期 **4** | 全部按状态机预期处理，无重复修改场景、无丢失待处理信封 |
| 轮末保存与独立进程只读重开 `.blend` | **288 / 288** | `4.5.15` 与 `5.2.3` 各重开 144 份 `.blend`，实测值、驱动源、表达式与文件 SHA-256 全部一致 |
| 进程退出码与端口清理 | 全部 **0** | 6 个客户端进程 + 2 个只读重开进程均正常退出 0，强制终止为 0，监听端口全部关闭 |

---

## 3. 局限边界与下一步工作

1. **当前验证边界**：本轮将 `P8` 的隔离宿主与故障网络验证从双轮五事件推进至五轮十五事件、单轮五提案及含原生 `select` 驱动切换；但实验仍采用受控后台脚本捕获、精确整数宿主域与本机 TCP 调度，未覆盖任意浮点舍入误差、GUI 交互事件捕获、网格拓扑编辑或服务端进程崩溃持久化；日常插件 `CoDesign 0.1` 仍保持冻结基线。
2. **下一步优先工作（面向 `P4b`、`P5` 备选及 `P9` 论文证据收束）**：
   - **论文证据整合与统计收束（`P9`）**：汇总从 `SR1/RR1/HC1/HC2`、增量缓存阴性对照（`PC1/CF1/IB1`）、经典证明义务归属（`NB1/CB1`）、外部合成工具对照（`SV1–SV3/SS1`）到多事件可扩展判定/规划与多轮双宿主验证（`ME1/MH1`）的完整证据链，梳理清晰的论文贡献定界表（区分应用实现与可扩展判定/规划核心贡献）并按需更新汇报材料；
   - **可选扩展方向**：若需进一步拓宽模型覆盖面，可评估并发重设父级（reparenting）坐标系意图保持候选，或在 `CoDesign` 实验分支验证“原操作—重提—最终处置”关联日志与受限协同撤销；同时继续合规跟进 `P12/P18` 全文（`P4b`）。

## 4. 复核入口

- [源码与复核说明](../experiments/multievent-host-v1/README.md)
- [交付审查回执](../results/multievent-host-v1/2026-12-03/delivery-verification.json)
