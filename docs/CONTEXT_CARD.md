# 一页速览（给接手者 / 网页模型）

> 这是压缩版状态卡；权威细节以 [.research/STATE.md](../.research/STATE.md)、[TS2 证据总账](../study/thesis-evidence-2026-12-05/README.md)、[CD2 报告](../study/research-progress-2026-12-05-codesign-v0.2.md) 与 [AB1 报告](../study/research-progress-2026-12-05-plugin-ab.md) 为准。

## 课题

《面向多用户协同三维建模的依赖冲突检测算法研究》。核心贡献围绕含 `base/parent` 历史上下文的参数化依赖语义（`HC2-M1`）、双层摘要判定（`poly_summary` + `exact_summary`）与见证引导最少显式边偏序协调（`cegar_plan_guarded`）、Blender 原生 `binary32`/FCurve 映射保护带（`FP1/FP2`）以及反事实后缀重放等价的受限协同撤销。

## 现在在哪

- 状态：**revision 66**（2026-12-05，Asia/Shanghai），最新封存回执核验 `29,020` 项产物（继承披露 `8` 条早期历史引用缺口，`TS1` 之后零新增缺口）。
- 已完成闭环：
  1. **算法与理论验证链**：`SR1→...→CB1→SS1→ME1→MH1→IS1→FP1→TS1→TA1→FP2→TS2`（36 个研究阶段全链路证据总账与论文六章证据蓝图已收束）；
  2. **第二代可安装插件产出（`CD2`）**：`plugin-v0.2/` 与 `dist/CoDesign-0.2.0.zip`（零外部依赖开箱即用 + 可选 Z3 自动增强，通过 `4.5.15 LTS + 5.2.3 LTS` 同房间异构三客户端与双向只读 `.blend` 重开验证；初版 `CoDesign 0.1` 原封不动保留）；
  3. **同架构四档策略公平 A/B 定量评测（`AB1`）**：48 组场景（240 配对探针 + 96 撤销探针 + 4,800 次计时）+ 双版本异构三客户端四档 TCP 实机回放（合法并发接纳率 `object_lock 9.09% -> rw_v01 31.82% -> hc2_v02_stdlib 90.91% -> hc2_v02_z3 100.0%`，零语义误放行，并实测捕获 `rw_v01` 漏放 `1/3 - 10^-9` 导致双版本原生驱动 `5.0` 单位分支翻转）。
- 仍开放项：`P4b`（`P12/P18` 全文缺口）、`P5–P9` 总体勾选框（留待用户定稿确认）及正式论文正文撰写。

## 五条硬约束

1. `plugin/`（`v0.1`）、`plugin-v0.2/`（`v0.2`）与 `dist/` 下已发布 ZIP 保持冻结，不静默原位改写。
2. 已封存实验源码、协议、原始结果、`failure.json` 与 `delivery-verification.json` 不可原位修改。
3. 修改 `.research/STATE.md` 或 `study/research-progress-2026-11-24.md` 前，必须先保存逐字节原文件备份。
4. 新输入/继承输入、模式比较、计时重复、宿主轮次、重开次数严格分列；`HC2-M1` 与 `HC2-S1` 不混算。
5. 不提前勾选 `P4b`、`P5–P9`；遵守 [rev62 第 4 节]( ../study/antigravity-handoff-2026-12-04-rev62.md) 的全部口径修正（`355×` 为单样本、`1415→178` 分母为 90、`IS1` 仅前缀状态记忆化、`FP1/FP2` 区分 `identity` 与 `default` 且实测最大误差不外推为普遍上界、阻断子句为必要条件、`N2/C10` 不单列原创）。

## 先打开哪些文件

1. [STATE.md](../.research/STATE.md) — 末尾 `revision 63–66` 最新交接记录。
2. [TS2 证据总账](../study/thesis-evidence-2026-12-05/README.md) — 论文第 1–6 章证据映射表与贡献边界。
3. [CD2 插件报告](../study/research-progress-2026-12-05-codesign-v0.2.md) 与 [plugin-v0.2/README.md](../plugin-v0.2/README.md) — `CoDesign 0.2` 架构与复跑入口。
4. [AB1 评测报告](../study/research-progress-2026-12-05-plugin-ab.md) — 四档策略功能与耗时定量对照表。
