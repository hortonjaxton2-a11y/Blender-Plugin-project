# 面向多用户协同三维建模的依赖冲突检测算法研究

> 研究代码与实验记录仓库 · 状态截至 **revision 62**（2026-12-04，Asia/Shanghai）
>
> **未发表研究，原创性尚未最终确认。** 本仓库用于跨工具协作与审阅，不构成论文结论或可引用成果。

本项目研究多用户协同三维建模中的**依赖冲突检测与协调**：当多个用户在不同生成上下文（`base` / `parent`）下并发修改同一对象、参数驱动关系或条件控制时，如何判断操作效果是否冲突、给出可核验的解释，并以尽可能少的额外顺序约束完成协调。Blender 是实验宿主，论文贡献重心是算法。

当前核心契约：`HC2-M1-unbounded-same-value-binding-v1`。它在前序 `HC2-S1`（事件数 k≤5、提案数 p≤3）基础上解除基数硬上限，两者统计严格分列。

## 先读什么

| 顺序 | 文件 | 作用 |
|---|---|---|
| 1 | [交接总览（rev62）](study/antigravity-handoff-2026-12-04-rev62.md) | 当前断点、已修正的旧结论、下一步实验清单 |
| 2 | [项目状态总账](.research/STATE.md) | revision 62 的权威状态与逐阶段进度 |
| 3 | [总计划与 P0–P9 清单](study/research-progress-2026-11-24.md) | 哪些总体项已勾选、哪些仍开放 |
| 4 | [协作与对话记录](docs/COLLABORATION.md) | Codex / Antigravity 如何交接、各自做了什么 |
| 5 | [实验索引](docs/EXPERIMENTS.md) | 39 个隔离实验目录与结果摘要入口 |
| 6 | [仓库范围说明](docs/REPO_MAP.md) | 哪些原始数据没有入库、为什么 |

**给只能通过网页读取仓库的 AI**：先读 [一页速览](docs/CONTEXT_CARD.md)，再按上表读 1–4，最后按需打开 `experiments/<阶段>/` 与对应 `study/research-progress-*.md`。不要在没有读交接文档的情况下重跑历史实验、改写 `.research/STATE.md` 或把旧结论当作当前结论。

## 当前状态（revision 62）

- **已完成阶段**：`SR1` → `SR2` → `RR1` → `HC1` → `HC2` → `PC1` → `CF1` → `IB1` → `HS1` → `OS1–OS4` → `OC1` → `JE1` → `AE1` → `NB1` → `SV1–SV3` → `CB1` → `SS1` → `ME1` → `MH1` → `IS1` → `FP1` → `TS1` → `TA1`。
- **修订轨迹**：Codex 推进至 `revision 53`；Antigravity 完成 `CB1→SS1→ME1→MH1` 推进到 `57`；Codex 完成 `IS1→FP1→TS1→TA1` 推进到 `61`，本次交接登记为 `62`。
- **总清单**：`P0–P3`、`P4a` 已勾选；**`P4b` 与 `P5–P9` 仍全部开放**。阶段完成不等于总体完成。
- **下一断点**：把 `FP1` 数值守卫与 `TA1` 保守预算接入新的隔离宿主协议，验证「数值拒绝 → 重提 → 最终处置」链。建议目录 `experiments/float-protocol-v1/`，交接时尚未创建。
- **日常插件**：`plugin/` 与 `dist/CoDesign-0.1.0.zip` 是冻结基线，研究算法均未合入插件。

### 下一阶段的已知集成障碍

1. `MH1` 的 `Session.make_plan` 直接读取旧字段；`TA1` 的 `guarded.py` 在 UNKNOWN 时返回的字段不完整，不能只替换函数名。
2. 旧 `peer.py` 的 capture 要求整数，旧 `inspect` 要求宿主值与模型 float 精确相等；`MH1` 的「客户端零改动」只适用于当时整数域。
3. `FP1` 的模型是静态场景接口，不是多轮准入器；须先冻结每步中间状态、受保护输出集合与四类拒绝原因。
4. 显式冻结的「理想有理数意图值」与宿主 binary32 捕获值如何对应，必须在新契约中先固定，不能用 epsilon 近似偷换精确效果相等。

## 结论口径警告（后续论文/汇报必须遵守）

以下修正来自 [交接文档第 4 节](study/antigravity-handoff-2026-12-04-rev62.md)；旧封存文件保持原貌，但不能再按旧口径引用：

- **355× 是单个样本**：`k=16` 宽并发组 20 个输入中的 1 个 SAFE 输入；该组配对比值中位约 `0.78175`，不能写成整组加速。
- **1415→178 的分母是全部 90 个规划输入**；其中 7 个多次检查输入子集是 `1332→95`。
- **`IS1` 只把单链前缀状态重放次数线性化**，不代表整个算法时间线性，也不构成新的缓存理论。
- **`FP1` 必须区分无映射与默认映射**；默认映射含 FCurve 行为，实测最大误差是有限样本最大值，不是普遍上界。
- **理想阻断子句是必要条件**，命中一条不保证全批 SAFE；最少边数还需可靠检测、完整搜索与有效下界。
- **`exact_summary` 仍有预算**（环检查 10s、接管 SMT 15s），可能返回 UNKNOWN；单状态编码精确不等于一定得到二值结论。
- **`TA1` 是手写论证 + 有限独立实验**，不是形式化证明工具、第三方评审或最终查新结论。
- **`N2` / `C10` 不单独主张原创**：已分别定位为经典前提保护、因果前沿与抽象值集的领域实例化。

## 目录结构

| 目录 | 内容 | 入库 |
|---|---|---|
| `experiments/` | 39 个隔离实验：算法源码、协议、契约、证明笔记 | 全部源码与文档 |
| `study/` | 阶段报告、交接文档、开题/组会材料、证据表 | Markdown + PDF |
| `plugin/` | CoDesign 0.1 冻结插件（有界历史 + 读写集 + 单输入仿射） | 源码与测试 |
| `dist/` | CoDesign-0.1.0 安装包与 manifest | ZIP（14 KB） |
| `code/` | M0 双版本 Blender 环境一致性复现 | 源码 |
| `results/` | 各阶段结果摘要、封存回执、失败记录 | 仅摘要/回执（原始数据未入库） |
| `.research/` | `STATE.md` 总账、核验脚本、修订前备份、验证回执 | 文本与 JSON |
| `logs/` | Codex / Antigravity 对话导出（本仓库新增） | Markdown |
| `docs/` | 协作史、实验索引、仓库范围、历史交接快照 | Markdown |
| `scripts/` | 维护脚本（对话日志导出等） | 源码 |
| `references/` | 第三方源码与论文来源清单 | 仅 README + 锁定文件 |
| `papers/`、`tools/`、`tmp/`、`.venv/` | 论文 PDF、本地运行时、临时文件、虚拟环境 | 不入库 |

## 关键阶段索引

| 阶段 | 修订 | 实验目录 | 阶段报告 | 结果摘要 |
|---|---|---|---|---|
| `CB1` | 53→54 | [c10-baseline-v1](experiments/c10-baseline-v1/README.md) | [报告](study/research-progress-2026-12-03-c10-baseline.md) | [validated](results/c10-baseline-v1/2026-12-03/validated/summary.json) |
| `SS1` | 54→55 | [servois2-synth-v1](experiments/servois2-synth-v1/README.md) | [报告](study/research-progress-2026-12-03-servois2-synth.md) | [synthesized-final](results/servois2-synth-v1/2026-12-03/synthesized-final/summary.json) |
| `ME1` | 55→56 | [multievent-scale-v1](experiments/multievent-scale-v1/README.md) | [报告](study/research-progress-2026-12-03-multievent-scale.md) | [validated](results/multievent-scale-v1/2026-12-03/validated/summary.json) |
| `MH1` | 56→57 | [multievent-host-v1](experiments/multievent-host-v1/README.md) | [报告](study/research-progress-2026-12-03-multievent-host.md) | [native](results/multievent-host-v1/2026-12-03/native/summary.json) |
| `IS1` | 57→58 | [prefix-checkpoint-v1](experiments/prefix-checkpoint-v1/PROTOCOL.md) | [报告](study/research-progress-2026-12-04-prefix-checkpoint.md) | [validated-final](results/prefix-checkpoint-v1/2026-12-04/validated-final/summary.json) |
| `FP1` | 58→59 | [float-boundary-v1](experiments/float-boundary-v1/PROTOCOL.md) | [报告](study/research-progress-2026-12-04-float-boundary.md) | [verified-final](results/float-boundary-v1/2026-12-04/verified-final/summary.json) |
| `TS1` | 59→60 | [thesis-evidence-v1](experiments/thesis-evidence-v1/PROTOCOL.md) | [证据表](study/thesis-evidence-2026-12-04/README.md) | [summary](results/thesis-evidence-v1/2026-12-04/summary.json) |
| `TA1` | 60→61 | [me1-theory-audit-v1](experiments/me1-theory-audit-v1/PROTOCOL.md) | [报告](study/research-progress-2026-12-04-me1-theory-audit.md) | [primary](results/me1-theory-audit-v1/2026-12-04/primary/summary.json) |

更早的阶段（`SR1`、`SR2`、`RR1`、`HC1`、`HC2`、`PC1`、`CF1`、`IB1`、`HS1`、`OS1–OS4`、`OC1`、`JE1`、`AE1`、`NB1`、`SV1–SV3`）见 [完整实验索引](docs/EXPERIMENTS.md)。

## 协作与对话记录

本项目由同一用户在 Codex 与 Antigravity 之间接力推进，交接不是口头约定，而是三份可核对的文档：

1. `project_handoff.md`（Antigravity，2026-12-03，rev53 快照，历史文件见 [docs/handoff/](docs/handoff/README.md)）
2. [codex-handoff-2026-12-03-rev57.md](study/codex-handoff-2026-12-03-rev57.md)（Antigravity → Codex，rev53→57）
3. [antigravity-handoff-2026-12-04-rev62.md](study/antigravity-handoff-2026-12-04-rev62.md)（Codex → Antigravity，rev57→61）

对话本身保存在 `logs/`：8 个 Codex 会话 + 2 个 Antigravity 会话，按时间排序；只保留用户/助手可见文本，工具调用与执行输出已省略。索引与统计见 [logs/INDEX.md](logs/INDEX.md)，协作时间线见 [docs/COLLABORATION.md](docs/COLLABORATION.md)。

> 原始会话库仍在各自工具的本地目录中（`~/.codex/sessions/`、`~/.gemini/antigravity/brain/`），本项目相关约 235 MB，未入库。需要在本地重新导出时运行 `python scripts/export_agent_logs.py`。

## 复现环境

- Python：项目 `.venv`（3.11/3.13 均有历史运行）；Z3（`z3-solver`）。
- Blender：4.5.15 LTS（Python 3.11）与 5.2.3 LTS（Python 3.13），本机位于 `D:\Blender`；正式运行前重新核验环境。
- Servois2 外部对照：WSL/Ubuntu 中按作者归档构建，固定脚本与哈希见 `experiments/servois2-*/`。
- 环境一致性复现：`code/m0/run_m0.ps1`（两版本各 13/13 通过的历史记录见 [results/m0](results/m0/SUMMARY.md)）。
- 插件测试：`plugin/tests/test_core.py`、`plugin/tests/integration.py`。

原始 `.blend`、`records.jsonl`、`inputs.json`、结果快照与本地运行时**不在仓库中**；只保留 `summary.json`、`delivery-verification.json`、失败记录与说明。因此回执中的哈希引用不能仅靠本仓库全部重放，详见 [docs/REPO_MAP.md](docs/REPO_MAP.md)。

## 仓库约定（修改前必读）

1. **`plugin/` 与 `dist/CoDesign-0.1.0.zip` 冻结**，研究改动不直接写入日常插件。
2. **已封存实验的源码、协议、原始结果、`failure.json` 与回执不可原位修改**；新阶段另建目录，修订运行另用子目录并保留旧失败。
3. **两份可变总账**是 `.research/STATE.md` 与 `study/research-progress-2026-11-24.md`；修改前保存原字节备份，不能用换行规范化后的内容冒充字节备份。
4. **统计口径分列**：新输入/继承输入、模式比较、计时重复、宿主场景执行、网络轮次、重开次数分别统计；`HC2-M1` 与 `HC2-S1` 不混算。
5. **不提前勾选** `P4b`、`P5–P9`；阶段完成不自动替代总体验收。
6. **独立 oracle 不调用候选规则/缓存/冲突判定函数**；不能用摘要推断对方文献缺少某机制。

## 第三方材料与许可

- `references/` 中的第三方源码（Mixer、Meerkat、Multiuser、Servois2、REA、Craft Anything 等）与 `papers/` 中的论文 PDF **因体积与版权原因未入库**；仓库只保留来源清单与锁定哈希。
- 本仓库内容为未发表研究，**未授予开源许可**；在论文投稿/答辩前请勿公开分发。

## 维护脚本

| 脚本 | 用途 |
|---|---|
| `scripts/export_agent_logs.py` | 从本机 Codex / Antigravity 会话库导出脱敏 Markdown 到 `logs/` |

---

最后更新：2026-12-04（revision 62 交接登记）。权威状态以 [.research/STATE.md](.research/STATE.md) 为准。
