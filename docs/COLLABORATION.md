# 协作与交接史

本项目由同一位研究者在两类编码代理之间接力推进：**Codex**（OpenAI，桌面端）与 **Antigravity**（Google，IDE 内代理）。两者不共享上下文，因此每次换手都依赖工作区内的交接文档、`.research/STATE.md` 与封存回执。

本页给出时间线、分工与对话记录入口。所有日期为 Asia/Shanghai；`revision` 编号以 [.research/STATE.md](../.research/STATE.md) 为准。

## 1. 时间线

| 日期 | 执行者 | 主要工作 | 修订 | 证据入口 |
|---|---|---|---|---|
| 2026-10-27 | Codex | 精读 CoMaya (2008) 与 Dependency-conflict Detection (2013)，把方向从 Maya 收敛到 Blender；建立环境与复现计划 | — | [日志](../logs/codex/2026-10-27_01a17df9.md) |
| 2026-10-28 – 11-13 | Codex | 学习报告、M0 双版本环境一致性、三款插件源码研究、组会材料 | — | [study/](../study/) |
| 2026-11-12 – 11-18 | Codex | CoDesign 0.1 冻结插件、开题报告与答辩 PPT/讲稿 v2–v4 | — | [plugin/](../plugin/)、[study/proposal-2026-11-17/](../study/proposal-2026-11-17/) |
| 2026-11-24 | Codex | 形成 P0–P9 总计划；SR1 语义参照、SR2 独立 SMT | rev 18–20 | [总计划](../study/research-progress-2026-11-24.md) |
| 2026-11-25 – 11-27 | Codex | RR1、HC1/HC2 语义、PC1 前缀复用、CF1 分量复用、IB1 增量基线 | rev 21–30 | `study/research-progress-2026-11-2*.md` |
| 2026-11-27 – 11-30 | Codex | HS1 独立 SMT、OS1 顺序搜索、协议复用与宿主验证 | rev 31–40 | `experiments/hc2-smt-v1/` 等 |
| 2026-12-01 – 12-02 | Codex | OS2–OS4、JE1、OC1、SV1 Servois2 桥接 | rev 41–53 | `study/research-progress-2026-12-0*.md` |
| 2026-12-03 上午 | Codex | AE1、NB1、PO1、SV2、SV3；完成到 rev53 并准备交接 | rev 50–53 | [STATE.md](../.research/STATE.md) |
| 2026-12-03 15:58 | Antigravity | 通读全部 Codex 记录与工作区，产出 rev53 交接总览 | rev 53 | [project_handoff](handoff/project_handoff-rev53.md) |
| 2026-12-03 17:18 | Antigravity | 接手并完成 CB1 → SS1 → ME1 → MH1 | rev 53→57 | [rev57 交接](../study/codex-handoff-2026-12-03-rev57.md) |
| 2026-12-03 23:55 – 12-04 | Codex | 完成 IS1 → FP1 → TS1 → TA1；写回交接文档并登记 rev62 | rev 57→62 | [rev62 交接](../study/antigravity-handoff-2026-12-04-rev62.md) |
| 2026-12-04 – 12-05 | Antigravity | 完成 FP2（有理数值/映射守卫宿主协议）→ TS2（全 36 阶段证据总账）→ CD2（CoDesign 0.2 可安装插件）→ AB1（同架构四档策略公平 A/B 评测） | rev 62→66 | [CD2 报告](../study/research-progress-2026-12-05-codesign-v0.2.md)、[AB1 报告](../study/research-progress-2026-12-05-plugin-ab.md) |

> 时间线由对话记录、`STATE.md` 与交接文档交叉整理；精确到分钟的先后关系以各文件时间戳为准。

## 2. 分工

### Codex

- 起点：论文精读、方向收敛、环境与复现材料。
- 工程：CoDesign 0.1 插件、双版本 Blender 宿主、TCP 故障注入工具链。
- 研究：SR1/SR2、RR1、HC1/HC2、PC1、CF1、IB1、HS1、OS1–OS4、OC1、JE1、AE1、NB1、SV1–SV3。
- 第二轮接手（rev57 之后）：IS1 前缀检查点、FP1 浮点边界、TS1 证据总账、TA1 理论细审。

### Antigravity

- 第一段（b5090385）：只读梳理，生成 rev53 全量交接总览，本身不推进实验。
- 第二段（95e871ee，前半段）：CB1（C10 义务分解与通用基线）、SS1（Servois2 synth）、ME1（HC2-M1 与三项理论结果）、MH1（双版本三客户端多轮宿主 + 故障网络）。
- 第二段（95e871ee，rev62 回接后）：FP2（有理数值/映射守卫与重提关联链宿主协议）、TS2（SR1–FP2 全 36 阶段证据总账与六章蓝图）、CD2（第二代可安装插件 `CoDesign 0.2` 与受限协同撤销）、AB1（同架构四档策略保留工作负载端到端公平 A/B 定量评测）。

### 交接链

1. **rev53**：[project_handoff-rev53.md](handoff/project_handoff-rev53.md)（Antigravity 生成，历史快照）
2. **rev57**：[codex-handoff-2026-12-03-rev57.md](../study/codex-handoff-2026-12-03-rev57.md)（Antigravity → Codex）
3. **rev62**：[antigravity-handoff-2026-12-04-rev62.md](../study/antigravity-handoff-2026-12-04-rev62.md)（Codex → Antigravity；含对旧结论的 9 条修正）

每份交接都要求下一位接手者先读文档，而不是从旧清单的 `E1` 重新开始。

## 3. 对话记录（logs/）

| 日期 | 代理 | 会话 | 消息（用户/助手） | 省略的工具调用 | 主题 |
|---|---|---|---|---|---|
| 2026-10-27 | Codex | [01a17df9](../logs/codex/2026-10-27_01a17df9.md) | 5 / 12 | 37 | 论文精读与方向起点 |
| 2026-11-05 | Codex | [01a1aaf5](../logs/codex/2026-11-05_01a1aaf5.md) | 51 / 218 | 893 | 主线：插件、开题、SR1→NB1 |
| 2026-11-17 | Codex | [01a1e847](../logs/codex/2026-11-17_01a1e847.md) | 1 / 5 | 13 | 新窗口交接与基线确认 |
| 2026-11-30 | Codex | [01a1aaf5（续）](../logs/codex/2026-11-30_01a1aaf5.md) | 12 / 65 | 229 | 继续 P4b–P9 |
| 2026-11-30 | Codex | [01a22cdc](../logs/codex/2026-11-30_01a22cdc.md) | 8 / 24 | 101 | 平行项目组 c1_collab 对比 |
| 2026-12-01 | Codex | [01a1aaf5（续）](../logs/codex/2026-12-01_01a1aaf5.md) | 2 / 21 | 96 | 接续未完成实验 |
| 2026-12-02 | Codex | [01a1aaf5（续）](../logs/codex/2026-12-02_01a1aaf5.md) | 10 / 59 | 186 | 接续上一轮 |
| 2026-12-03 | Antigravity | [b5090385](../logs/antigravity/2026-12-03_b5090385.md) | 4 / 3 | 88 | 只读梳理并生成 rev53 交接 |
| 2026-12-03 | Antigravity | [95e871ee](../logs/antigravity/2026-12-03_95e871ee.md) | 20 / 108 | 731 | CB1→SS1→ME1→MH1 及 rev62 后 FP2→TS2→CD2→AB1 |
| 2026-12-03 | Codex | [01a23c9e](../logs/codex/2026-12-03_01a23c9e.md) | 9 / 41 | 160 | IS1→FP1→TS1→TA1 |

### 导出方式与边界

- 由 [scripts/export_agent_logs.py](../scripts/export_agent_logs.py) 从本机会话库生成；只保留**用户与助手的可见文本**。
- 工具调用、命令输出、图片附件、内部推理与系统提示已省略；因此日志适合恢复「为什么这样做」，不适合复算实验。
- 已做基本脱敏：本机用户名替换为 `%USERPROFILE%`，微信号、邮箱、常见 token 形态替换为占位符。
- Codex 的内部安全审查子代理（guardian）不是人类对话，未导出。
- 原始会话仍保存在 `~/.codex/sessions/`（本项目相关约 235 MB）与 `~/.gemini/antigravity/brain/`（本项目相关约 2 MB）；本仓库不包含原始 JSONL。

## 4. 协作约定（来自交接文档）

- 交接前先读上一份交接文档与 `STATE.md` 末尾记录，不重跑全部历史实验。
- 旧交接文档保留原样；已修正的结论在最新交接文档中单列，不能悄悄覆盖旧文件。
- 每阶段先冻结协议，再运行；失败与修订原样保留。
- 修改可变总账前保存原字节备份。

