# 面向多用户协同三维建模的依赖冲突检测算法研究

> 研究代码、可安装插件与实验记录仓库 · 状态截至 **revision 66**（2026-12-05，Asia/Shanghai）
>
> **未发表研究，原创性尚未最终确认。** 本仓库用于跨工具协作与审阅，不构成已发表论文结论。

本项目研究多用户协同三维建模中的**依赖冲突检测与偏序协调**：当多个用户在不同生成上下文（`base` / `parent`）下并发修改同一对象、参数驱动关系或条件控制时，如何判断操作效果是否冲突、给出可核验的解释、以尽可能少的额外顺序约束完成协调，并在真实 Blender 原生 `binary32` 求值与映射语义下守住安全性边界。

当前核心算法契约：`HC2-M1-unbounded-same-value-binding-v1`（及含数值/映射守卫与受限协同撤销的插件契约 `CoDesign-0.2-HC2-M1-FP2-Undo-v1`），与前序 `HC2-S1`（`k≤5, p≤3`）统计严格分列。

## 先读什么

| 顺序 | 文件 | 作用 |
|---|---|---|
| 1 | [一页速览](docs/CONTEXT_CARD.md) | 当前 `revision 66` 状态、插件产出与口径约束速览 |
| 2 | [项目状态总账](.research/STATE.md) | `revision 66` 的权威状态与逐阶段完整进度 |
| 3 | [全链路证据总账（TS2）](study/thesis-evidence-2026-12-05/README.md) | `SR1–FP2` 36 阶段 / 39 回执 / 299,710 哈希引用核验与论文六章证据蓝图 |
| 4 | [CoDesign 0.2 插件说明](plugin-v0.2/README.md) / [CD2 报告](study/research-progress-2026-12-05-codesign-v0.2.md) | 第二代可安装插件 `dist/CoDesign-0.2.0.zip` 契约、原生驱动与受限协同撤销 |
| 5 | [四档策略公平 A/B 评测（AB1）](study/research-progress-2026-12-05-plugin-ab.md) | `object_lock` vs `rw_v01` vs `hc2_v02_stdlib` vs `hc2_v02_z3` 双层端到端对比 |
| 6 | [总计划与 P0–P9 清单](study/research-progress-2026-11-24.md) | 总体计划与未勾选验收边界 |
| 7 | [协作与对话记录](docs/COLLABORATION.md) / [实验索引](docs/EXPERIMENTS.md) / [仓库范围](docs/REPO_MAP.md) | 接力交接史、42 个实验目录索引与入库裁剪规则 |

**给只能通过网页读取仓库的 AI**：先读 [一页速览](docs/CONTEXT_CARD.md) 与 [.research/STATE.md](.research/STATE.md) 末尾交接记录，再读 [rev62 交接修正](study/antigravity-handoff-2026-12-04-rev62.md)、[TS2 证据总账](study/thesis-evidence-2026-12-05/README.md)、[CD2 报告](study/research-progress-2026-12-05-codesign-v0.2.md) 与 [AB1 报告](study/research-progress-2026-12-05-plugin-ab.md)。不要改写已封存实验与回执，也不要把修正前的旧口径当作当前结论。

## 当前状态（revision 66）

- **已完成阶段**：`SR1` → `SR2` → `RR1` → `HC1` → `HC2` → `PC1` → `CF1` → `IB1` → `HS1` → `OS1–OS4` → `OC1` → `JE1` → `AE1` → `NB1` → `SV1–SV3` → `CB1` → `SS1` → `ME1` → `MH1` → `IS1` → `FP1` → `TS1` → `TA1` → **`FP2` → `TS2` → `CD2` → `AB1`**。
- **修订轨迹**：Codex 推进至 `rev 53`；Antigravity 完成 `CB1→SS1→ME1→MH1` 推进到 `rev 57`；Codex 完成 `IS1→FP1→TS1→TA1` 并登记交接 `rev 62`；Antigravity 完成 `FP2`（`rev 63`）→ `TS2`（`rev 64`）→ `CD2 / CoDesign 0.2`（`rev 65`）→ `AB1`（`rev 66`）。
- **两代插件产物并存**：
  - `plugin/` 与 `dist/CoDesign-0.1.0.zip`：初版冻结基线（零字节未改）；
  - `plugin-v0.2/` 与 `dist/CoDesign-0.2.0.zip`：第二代可安装插件（集成 1–2 源有理 `affine` 与 `select` 原生无映射驱动、`IS1 + poly_summary` 零依赖开箱即用 + 可选 Z3 `exact_summary` 自动兜底、`cegar_plan_guarded` 批次协调、`FP1/FP2` 逐步数值/映射保护带、重提关联链、反事实后缀重放等价的受限协同撤销及三策略开关）。
- **总清单状态**：`P0–P3`、`P4a` 已勾选；**`P4b` 与 `P5–P9` 仍保持未勾选待用户最终定稿确认**。算法证据链与插件评估产出已完整闭环（全链路最新封存回执核验 `29,020` 项产物）。

## 结论口径警告（后续论文/汇报必须遵守）

以下修正来自 [rev62 交接第 4 节](study/antigravity-handoff-2026-12-04-rev62.md) 及后续阶段边界说明：

- **355× 是单个样本**：`ME1` 的 `k=16` 宽并发组 20 个输入中的 1 个 SAFE 输入；该组配对比值中位约 `0.78175`，不能写成整组加速。
- **1415→178 的分母是全部 90 个规划输入**；其中 7 个多次检查输入子集是 `1332→95`。
- **`IS1` 只把单链前缀状态重放次数线性化**（配对耗时比值中位 `0.06718`），不代表整个算法时间线性，也不构成新的跨上下文缓存理论（`PC1/CF1/IB1` 跨上下文缓存实测中位比值 `1.024` 为诚实负面/边界结论）。
- **`FP1 / FP2` 必须区分无映射（`identity`）与默认映射（`default`）**；实测最大误差（如 `FP2` `1/12582912`、`CD2` `1/11010048`）均为有限语料观测值，不是任意场景普遍上界。
- **理想阻断子句是必要条件**，单条命中不保证全批 SAFE；最少边数由可靠检测、完整搜索与有效下界共同保证。
- **`exact_summary` 仍有求解预算**（环检查 10s、接管 SMT 15s），遇到预算未知保守返回 `BUDGET_UNKNOWN`，绝不伪造无解证书。
- **`N2` / `C10` 不单独主张原创**：已分别定位为经典前提保护、因果前沿与抽象值集的领域实例化。

## 目录结构

| 目录 | 内容 | 入库 |
|---|---|---|
| `experiments/` | 42 个隔离实验：算法源码、协议、契约、证明审查与 A/B 评测 | 全部源码与文档 |
| `study/` | 阶段报告、交接文档、开题/组会材料、TS1/TS2 证据总账 | Markdown + PDF |
| `plugin/` | CoDesign 0.1 初版冻结基线插件 | 源码与测试 |
| `plugin-v0.2/` | CoDesign 0.2 第二代可安装插件（`co_design_v2`、演示脚本、双版本三端测试） | 源码与测试 |
| `dist/` | `CoDesign-0.1.0.zip` 与 `CoDesign-0.2.0.zip` 安装包及 SHA-256 清单 | ZIP + JSON |
| `code/` | M0 双版本 Blender 环境一致性复现 | 源码 |
| `results/` | 各阶段结果摘要、封存回执、失败记录 | 仅摘要/回执（原始数据未入库） |
| `.research/` | `STATE.md` 总账、核验脚本、修订前原字节备份、验证回执 | 文本与 JSON |
| `logs/` | Codex / Antigravity 可见对话脱敏导出 | Markdown |
| `docs/` | 协作史、实验索引、仓库范围、一页速览、历史交接快照 | Markdown |
| `scripts/` | 维护脚本（对话日志导出等） | 源码 |
| `references/` | 第三方源码与论文来源清单 | 仅 README + 锁定文件 |
| `papers/`、`tools/`、`tmp/`、`.venv/` | 论文 PDF、本地运行时、临时文件、虚拟环境 | 不入库 |

## 近期关键阶段索引（rev 53 → 66）

| 阶段 | 修订 | 实验/插件目录 | 阶段报告 | 结果摘要 |
|---|---|---|---|---|
| `CB1` | 53→54 | [c10-baseline-v1](experiments/c10-baseline-v1/README.md) | [报告](study/research-progress-2026-12-03-c10-baseline.md) | [validated](results/c10-baseline-v1/2026-12-03/validated/summary.json) |
| `SS1` | 54→55 | [servois2-synth-v1](experiments/servois2-synth-v1/README.md) | [报告](study/research-progress-2026-12-03-servois2-synth.md) | [synthesized-final](results/servois2-synth-v1/2026-12-03/synthesized-final/summary.json) |
| `ME1` | 55→56 | [multievent-scale-v1](experiments/multievent-scale-v1/README.md) | [报告](study/research-progress-2026-12-03-multievent-scale.md) | [validated](results/multievent-scale-v1/2026-12-03/validated/summary.json) |
| `MH1` | 56→57 | [multievent-host-v1](experiments/multievent-host-v1/README.md) | [报告](study/research-progress-2026-12-03-multievent-host.md) | [native](results/multievent-host-v1/2026-12-03/native/summary.json) |
| `IS1` | 57→58 | [prefix-checkpoint-v1](experiments/prefix-checkpoint-v1/PROTOCOL.md) | [报告](study/research-progress-2026-12-04-prefix-checkpoint.md) | [validated-final](results/prefix-checkpoint-v1/2026-12-04/validated-final/summary.json) |
| `FP1` | 58→59 | [float-boundary-v1](experiments/float-boundary-v1/PROTOCOL.md) | [报告](study/research-progress-2026-12-04-float-boundary.md) | [verified-final](results/float-boundary-v1/2026-12-04/verified-final/summary.json) |
| `TS1` | 59→60 | [thesis-evidence-v1](experiments/thesis-evidence-v1/PROTOCOL.md) | [证据表](study/thesis-evidence-2026-12-04/README.md) | [summary](results/thesis-evidence-v1/2026-12-04/summary.json) |
| `TA1` | 60→61 | [me1-theory-audit-v1](experiments/me1-theory-audit-v1/PROTOCOL.md) | [报告](study/research-progress-2026-12-04-me1-theory-audit.md) | [primary](results/me1-theory-audit-v1/2026-12-04/primary/summary.json) |
| `FP2` | 62→63 | [float-protocol-v1](experiments/float-protocol-v1/README.md) | [报告](study/research-progress-2026-12-05-float-protocol.md) | [native](results/float-protocol-v1/2026-12-05/native/summary.json) |
| `TS2` | 63→64 | [thesis-evidence-v2](experiments/thesis-evidence-v2/README.md) | [增补总账](study/thesis-evidence-2026-12-05/README.md) | [summary](results/thesis-evidence-v2/2026-12-05/summary.json) |
| `CD2` | 64→65 | [plugin-v0.2](plugin-v0.2/README.md) | [报告](study/research-progress-2026-12-05-codesign-v0.2.md) | [summary](results/codesign-v0.2/2026-12-05/summary.json) |
| `AB1` | 65→66 | [plugin-ab-v1](experiments/plugin-ab-v1/README.md) | [报告](study/research-progress-2026-12-05-plugin-ab.md) | [layer_a](results/plugin-ab-v1/2026-12-05/layer_a_summary.json) / [blender-ab](results/plugin-ab-v1/2026-12-05/blender-ab/summary.json) |

更早阶段见 [完整实验索引](docs/EXPERIMENTS.md)。

## 仓库约定（修改前必读）

1. **`plugin/`（`CoDesign 0.1`）与 `plugin-v0.2/`（`CoDesign 0.2`）及 `dist/` 下已封存 ZIP 均不可静默原位篡改**；后续新改动应升级新版本或另建实验目录。
2. **已封存实验的源码、协议、原始结果、`failure.json` 与回执不可原位修改**。
3. **两份可变总账**为 `.research/STATE.md` 与 `study/research-progress-2026-11-24.md`；修改前必须保存逐字节原文件备份。
4. **统计口径分列**，不提前勾选 `P4b`、`P5–P9`。
5. **独立 oracle 不调用候选规则/缓存/冲突判定函数**。

---

最后更新：2026-12-05（`revision 66`，`AB1` 完成）。权威状态以 [.research/STATE.md](.research/STATE.md) 为准。
