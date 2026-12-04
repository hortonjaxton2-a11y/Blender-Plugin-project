# MH1：超五事件多轮持续编辑双版本 Blender 三客户端宿主与故障网络验证协议

日期：2026-12-03（Asia/Shanghai）。冻结时间以 `results/multievent-host-v1/2026-12-03/prepared/plan.lock.json` 为准。范围：隔离研究分支服务端与后台双版本 Blender 宿主验证（推进 `P8`），**不改动日常插件 `plugin/`（`CoDesign 0.1`）**，亦不修改前序冻结的客户端脚本 `experiments/n2-host-v1/peer.py` 与场景只读重开脚本 `experiments/host-prefix-v1/reopen_peer.py`。

## 1. 实验目标与设计原则

前序 `NH1` 受 `HC2-S1` 的 `k <= 5` 与 `p <= 3` 硬上限约束，每个主任务最多只能运行 2 轮（共 5 条提交），第 3 轮第 6 条事件即触发 `UNKNOWN / REJECTED`。本轮在隔离服务端接入 `ME1` 已验证的 **`exact_summary + cegar_plan`**（同时对照无引导分阶段规划基线 **`staged_enum`**），在真实 localhost TCP 与两个独立 Blender LTS 版本（`4.5.15` 与 `5.2.3`）的三客户端（`alice, bob, charlie`）后台进程中端到端检验：

1. **连续 3–5 轮持续协同与超三提案批次（$k = 9..15$，$p = 2..5$）**：验证解除五事件与三提案上限后，多轮历史累积、跨对象分量客户端 `parent` 链单边捷径（`min_edges = 1`）、`affine` 与原生 `select` 脚本驱动切换、零权重兼容及显式捕获解绑在双版本 Blender 依赖图求值下与独立语义参照逐轮、逐步完全一致。
2. **可控故障网络与异常调度注入**：覆盖 TCP 字节分片（7 字节切分）、逆序与重复 `commit` 投递、重复提案去重、提交后重复 `READY` 幂等拒绝、过期计划摘要 `stale READY` 拒绝、`PREPARE` 阶段迟到提案延期（`DEFER_NEXT_ROUND` 并携原 `base=0` 跨过五事件边界在下一轮合入）、半途应用断线重连与增量补发（`REPLAY`），以及无解冲突轮回滚后断线重连的原信封保留。
3. **双层独立核验与 `.blend` 只读重开**：启动 Blender 前先完成纯 Python 预检，逐次将全部初始化/搜索检测调用与独立非阶乘 `trace_smt_oracle` 及 `ideal_bfs` 对齐，全部规划调用与零信任最优性核验器对齐；原生执行每轮每客户端保存 `.blend`，随后启动全新的对应版本 Blender 进程只读重开全部 **288** 个 `.blend` 文件（`24 会话 × 4 平均轮次 × 3 客户端`），核对对象数值、驱动变量源、驱动表达式及文件字节 SHA-256 不变。

## 2. 预注册六项多轮任务（4 项持续工作流 + 2 项故障/拒绝控制）

| 任务名称 | 类别 | 轮数 | 累计/尝试事件数 $k$ | 单轮最大提案 $p$ | 核心检验机制与网络调度注入 |
|---|---|---:|---:|---:|---|
| `five_round_sustained_modeling` | 主工作流 | 5 | 15（全提交） | 5 | 直接接续 `NH1` 的 `six_event_bound` 跨过第 3 轮（$k=6$），第 4 轮含本地链同值绑定（$p=4, k=10$），第 5 轮含显式解绑与多端更新（$p=5, k=15$）；全程开启 **TCP 分片 + 逆序/重复 `commit`** |
| `four_round_cross_component_shortcut` | 主工作流 | 4 | 12（全提交） | 4 | 第 2 轮复现定理 3 跨分量客户端链单边捷径（`min_edges=1`），并在 `alice` 仅应用首条提交后**强制断线重连补发剩余 3 条**；第 4 轮注入 **`bob` 过期 `READY`** |
| `frozen_late` | 主工作流 | 4 | 11（全提交） | 3 | 含原生 `select` 阈值驱动切换（`<5` → `>=5`）；首轮 `PREPARE` 后注入 **`charlie` 迟到捕获提案 `DEFER_NEXT_ROUND`**，携原 `base=0` 在第 2 轮（$k=6$）合入；第 3 轮检验零权重兼容 |
| `three_round_five_proposal_coordination` | 主工作流 | 3 | 13（全提交） | 5 | 第 1、2 轮连续 `p=5` 并发提案批次，第 2 轮（$k=10$）需 2 条协调边使双绑定接管同值成立，第 3 轮多源联动更新至 $k=13$ |
| `four_round_abort_retain_and_recover` | 控制 1 | 4 | 7 提交（尝试 10） | 4 | 前两轮提交 7 条事件；第 3 轮（$k=10$）同值错误入口 `UNRESOLVED` 触发 `ABORTED` 并**断开 `bob` 重连核对 `base=7` 原待处理信封保留**；第 4 轮原封重试仍安全拒绝 |
| `four_round_five_proposal_cycle_guard` | 控制 2 | 4 | 9 提交（尝试 14） | 5 | 前三轮提交 9 条事件；第 4 轮（$p=5, k=14$）提交四绑定成环（任取 2–3 子集均 `SAFE`）+ 独立修改，由 `forced_definition_cycle` 单次检出 `ABORTED`，已提交 9 条状态毫发无损 |

此外，所有轮次中 `alice` 的提案均按固定客户端逻辑重复发送一次（检验服务端 `DUPLICATE` 去重），每个成功提交轮额外发送一次 `repeat_ready`（检验 `ALREADY_COMMITTED` 零副作用）。

## 3. 边界声明

本轮实验为受控后台脚本捕获与本机回环 TCP 故障注入，不等同 GUI 交互捕获、广域互联网抖动或多人用户调研；待处理信封保存在协议内存与日志中，不宣称仅凭 `.blend` 文件即可恢复未提交队列或具备服务端进程崩溃持久化。本轮记录 `staged_enum` 与 `cegar_plan` 在真实协议中的检测调用次数差异，不做跨进程墙钟耗时排名。
