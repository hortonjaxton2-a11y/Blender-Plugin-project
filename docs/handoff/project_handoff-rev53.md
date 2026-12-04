> **历史快照（revision 53，2026-12-03）**：本文件由 Antigravity 在接手项目时生成，用于向新会话交接。
> 其中的路径是当时本机的绝对路径（C:\Users\...），在仓库中不可点击；部分结论已被
> [rev62 交接](../../study/antigravity-handoff-2026-12-04-rev62.md) 第 4 节修正。
> 保留原文仅用于追溯，不作为当前状态依据。

---

# Blender-Plugin-project 交接文档

> 本交接文档由 [前序对话](conversation://b5090385-342b-4f1c-8af0-1be9e2e8ddea) 整理，汇总了截至 **2026-12-03（`.research/STATE.md` revision 53）** 的全部 Codex 对话脉络与工作区产出，供新会话在 `Blender-Plugin-project` 项目下直接接续推进。

---

## 1. 课题定位与核心约束

- **暂定论文题目**：《面向多用户协同三维建模的依赖冲突检测算法研究》
- **贡献重心**：以**算法研究**为核心（依赖冲突检测规则、历史上下文保持、减少不必要协调），Blender 插件作为实现与验证载体。
- **严谨性约定（历次核查均严格遵守）**：
  - 现有成果均为**受控小规模实验与原型验证**，**尚不能宣称论文算法创新已成立**，也不能将受限测试结果外推为一般正确性证明或普遍加速。
  - 当前 `experiments/` 与 `results/` 中的研究算法（`HC2`、`N2`、`C10` 等）均独立运行，**未合入日常插件 `plugin/`（`CoDesign 0.1` 保持冻结基线）**。
  - 当前总清单（`P0–P9`）：`P0–P3`、`P4a` 已完成；**`P4b` 与 `P5–P9` 仍处于开放状态**。

---

## 2. 已检索的 Codex 对话记录索引

已提取的纯文本对话记录保存在前序会话暂存目录 `C:\Users\control\.gemini\antigravity\brain\b5090385-342b-4f1c-8af0-1be9e2e8ddea\scratch\convs\`：

| 会话 ID | 时间范围 | 主题与内容 | 提取文本 |
|---|---|---|---|
| `01a17df9` | 2026-10-27 – 10-30 | 两篇基础论文研读、方向从 Maya 转为 Blender | `026-10-27T23-27-31-01_b69fba59.txt` |
| `01a1aaf5`（含 3 个延续分支） | 2026-11-05 – 12-03 | 主研究线：三插件逆向、CoDesign 0.1、开题、SR1→NB1 全实验 | `026-11-05T17-06-08-01_7533be57.txt`、`026-11-30T17-10-43-01_e6c78f75.txt`、`026-12-01T22-20-45-01_b7bee6cf.txt`、`026-12-02T15-21-25-01_cafa87c3.txt` |
| `01a1e847` | 2026-11-17 | 开题后向算法研究主线的跨窗口交接 | `026-11-17T14-52-27-01_118fc655.txt` |
| `01a22cdc` | 2026-11-30 – 12-01 | 平行项目组 `c1_collab`（`C1C2RDBTOE`）对比研究 | `026-11-30T22-29-13-01_24a00e9d.txt` |

---

## 3. 工作区已有关键产出

### A. 文献学习、环境与 M0 复现
- 论文 PDF：`papers/2008-CoMaya...pdf`、`papers/2013 Dependency-conflict Detection...pdf` 及后续相关文献 `papers/related-work-2026-*`。
- 学习材料：[study/学习报告与复现指南.md](file:///C:/Users/control/Desktop/Blender-Plugin-project/study/学习报告与复现指南.md)（15 页 PDF，Python 教学示例 `study/examples/study_demo.py` 10/10 通过）。
- Blender 双版本环境：`D:\Blender` 下 **4.5.15 LTS**（Python 3.11）与 **5.2.3 LTS**（Python 3.13）；M0 复现 [results/m0/SUMMARY.md](file:///C:/Users/control/Desktop/Blender-Plugin-project/results/m0/SUMMARY.md)（两版本各 13/13 通过）。

### B. 现有插件逆向与同类工具调研
- 固定参考源码：[references/README.md](file:///C:/Users/control/Desktop/Blender-Plugin-project/references/README.md)（Ubisoft Mixer `5f6edaf9`、Meerkat `740d6087`、Multiuser `74c20b5c` + `replication-0.10.3`）。
- 源码研究与探针：[study/source-review/README.md](file:///C:/Users/control/Desktop/Blender-Plugin-project/study/source-review/README.md)（两版 Blender 各 14 项探针）。
- 辅助分析工具：[REA 6.8.0](file:///C:/Users/control/Desktop/Blender-Plugin-project/study/rea-analysis/README.md)、[Craft Anything 0.5.0](file:///C:/Users/control/Desktop/Blender-Plugin-project/study/craft-analysis/README.md)。
- Maya 同类工具对照：[算法研究报告.md](file:///C:/Users/control/Desktop/Blender-Plugin-project/study/algorithm-research-2026-11-11/算法研究报告.md)（19 页 PDF）。

### C. CoDesign 0.1 冻结原型插件
- 源码与契约：[plugin/README.md](file:///C:/Users/control/Desktop/Blender-Plugin-project/plugin/README.md)、[plugin/ALGORITHM.md](file:///C:/Users/control/Desktop/Blender-Plugin-project/plugin/ALGORITHM.md)、[core.py](file:///C:/Users/control/Desktop/Blender-Plugin-project/plugin/co_design/core.py)、[transport.py](file:///C:/Users/control/Desktop/Blender-Plugin-project/plugin/co_design/transport.py)、[session.py](file:///C:/Users/control/Desktop/Blender-Plugin-project/plugin/co_design/session.py)。
- 安装包：[dist/CoDesign-0.1.0.zip](file:///C:/Users/control/Desktop/Blender-Plugin-project/dist/CoDesign-0.1.0.zip)。
- 机制与能力：有界历史（128 版本）+ 字段级读写集合（R/W）校验 + 单输入 X 仿射依赖（`target.x = w * source.x + b`）+ 零权重剪枝 + 环路拒绝 + 冲突提案保留；核心 17/17、双宿主 TCP 集成 12/12 及 GUI 演示通过。

### D. 组会与开题材料
- 组会汇报：[study/meeting-2026-11-13/README.md](file:///C:/Users/control/Desktop/Blender-Plugin-project/study/meeting-2026-11-13/README.md)。
- 开题报告与答辩 PPT（含 Multi-user 架构与完整同步工作流）：[v3 目录](file:///C:/Users/control/Desktop/Blender-Plugin-project/study/proposal-2026-11-17/v3/README.md)、连贯口述讲稿 [v4 目录](file:///C:/Users/control/Desktop/Blender-Plugin-project/study/proposal-2026-11-17/v4/README.md)。

### E. 平行项目组插件对比（`PCOMP1`）
- 报告：[study/peer-comparison-2026-11-30/README.md](file:///C:/Users/control/Desktop/Blender-Plugin-project/study/peer-comparison-2026-11-30/README.md) 与 [runtime-comparison.md](file:///C:/Users/control/Desktop/Blender-Plugin-project/study/peer-comparison-2026-11-30/runtime-comparison.md)。
- 核心结论：对方 `c1_collab` 的细粒度顶点操作、挤出回放与协同撤销值得借鉴；但 `kept` 数量不等价于用户终值意图满足，且我方三绑定“两两兼容但整体成环”的高阶结构约束无法由对方的两两冲突图替代。

### F. 算法主线实验演化（截至 revision 53）
- **当前生效研究契约**：`HC2-S1-same-value-binding-v1`（[experiments/binding-semantics-v2/CONTRACT.md](file:///C:/Users/control/Desktop/Blender-Plugin-project/experiments/binding-semantics-v2/CONTRACT.md)）：
  - 基于用户 11-25 与 11-30 确认的语义：**派生值正常联动重新求值**，**同值赋值与绑定接管后正常联动**，**显式冻结（`expr=None` + 捕获值）单独保护**，总事件上限 5，精确整数/有理数，1–2 输入仿射与 `select`。
- **增量复用评估（`PC1` / `CF1` / `IB1`）**：实测持续编辑阶段分量缓存并不普遍优于分区重算（且重复请求收益可用普通整请求缓存覆盖），与构造轨迹（Build Systems）等工作明显重叠，暂不默认启用缓存。
- **顺序协调、剪枝规则与协议/宿主验证（`HS1`、`OS1–OS4`、`JE1`、`OC1`、`AE1`、`PO1`、`NH1`）**：
  - 实现了分阶段顺序搜索、结构环 `C3`、必要顺序 `N1/N2`、以及活跃赋值/入口值域规则 `C4–C10`（[PROOF_NOTES.md](file:///C:/Users/control/Desktop/Blender-Plugin-project/experiments/active-entry-v1/PROOF_NOTES.md)）。
  - 在 `PO1`（三端脚本轨迹）与 `NH1`（双版本 Blender 隔离双轮宿主）中观察到 `N2` 可在“本地连续修改后并发绑定”任务中把首轮检测从 3 次降至 2 次；`C10` 在主工作流中无排除机会（仅定向控制命中）。
- **外部程序对照与最新归属核查（`SV1–SV3`、`NB1`）**：
  - 在 WSL 中编译并运行 **Servois2**（ATVA 2023）原程序完成受限多事件及含 `base/parent` 历史上下文的核对（[SV3 报告](file:///C:/Users/control/Desktop/Blender-Plugin-project/study/research-progress-2026-12-03-servois2-history.md)）。
  - **最新阶段 `NB1`（2026-12-03）**：将 `N2` 映射到 1991 年 *Systematic Nonlinear Planning*（`PP91`）因果链接保护，1,781 个输入上全部 839 条 `N2` 直接必要边均被经典前提保护覆盖（[CLAIM_AUDIT.md](file:///C:/Users/control/Desktop/Blender-Plugin-project/study/n2-overlap-2026-12-03/CLAIM_AUDIT.md)、[NB1 报告](file:///C:/Users/control/Desktop/Blender-Plugin-project/study/research-progress-2026-12-03-necessity-baseline.md)）。**`N2` 定位为已有方法在当前语义下的领域特化，不宜单独主张原创算法创新。**

---

## 4. 下一步优先行动（源自 `STATE.md` revision 53 与 `CLAIM_AUDIT.md` §4）

1. **优先开展 `C10` 的文献归属与证明义务核验**：
   - 将 `C10` 的“仍有效赋值 / 因果观察替代 / 绑定入口义务”列成明确的状态与证明义务，对照经典前提保护与 Servois2 语义基线，判断其究竟已被已有通用方法覆盖，还是构成了可论证的新条件与计算收益。
2. **持续补齐 `P4b` 缺口与剩余边界**：
   - `P12`（2012）、`P18`（2018）全文获取缺口；AE1 扩大语料中剩余 11 个回退案例（3 个来源定义变化、8 个历史交错）；五事件外/长会话/浮点/广域网络扩展。
3. **工程支线候选（按需推进）**：
   - 参考 `PCOMP1` 第 6 节，在 `CoDesign 0.1` 中补充“原操作—重提—最终处置”日志关联、受限协同撤销或坐标不变拓扑网格编辑。
