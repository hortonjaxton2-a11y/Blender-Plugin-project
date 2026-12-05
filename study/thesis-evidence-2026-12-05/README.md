# TS2：增补全链路论文证据总账、贡献定界与章节蓝图（`revision 64`）

日期：2026-12-05（Asia/Shanghai）。接续已封存的 [TS1 证据总账（2026-12-04）](../thesis-evidence-2026-12-04/README.md)、[TA1 理论审查与预算边界](../research-progress-2026-12-04-me1-theory-audit.md) 与 [FP2 数值/映射/预算隔离宿主协议](../research-progress-2026-12-05-float-protocol.md)。

本阶段在不改动 `TS1` 任何已封存文件、`plugin/` 及历史实验产物的条件下，将 `TS1` 之后完成的理论细审（`TA1`）、跨会话交接锚定（`rev62`）与非整数有理数隔离宿主协议（`FP2`）纳入统一只读核验，形成面向正式论文撰写的全链路定稿证据索引（`P4b` 与总体 `P5–P9` 仍保持 `- [ ]` 未提前勾选）。

## 1. 核心交付主表入口

1. [实验规模、独立参照与统计口径总表（SR1–FP2 共 36 阶段）](experiment-ledger.md)
2. [消融、反例、边界缺陷与负结果证据索引（含 TA1 与 FP2 新增项）](counterexamples.md)
3. [原创候选、既有文献边界、P5–P9 验收更新与论文六章证据蓝图](contribution-boundaries.md)

## 2. 相对 `TS1` 新增闭合的两项核心证据与全链路审计统计

- **`TA1`（闭合 `TS1` 提出的理论细审待办）**：补齐跨调度偏序的成功前缀终态唯一性引理，收窄相位非凸集、有理数位复杂度与必要阻断子句表述；完成 `2,056` 个检测输入重放、`12` 个四提案规划输入全 `49,152` 个显式边子集穷举、`40` 个 `SUBSET-SUM` 归约核对与 `59` 处规划检测 `UNKNOWN` 注入，定位并由 [guarded.py](../../experiments/me1-theory-audit-v1/guarded.py) 隔离修复旧 `staged_enum` 将 `UNKNOWN` 误判为无解的边界缺陷。
- **`FP2`（闭合 `TS1` 提出的数值/映射守卫接入网络协议待办）**：在 `HC2-M1-FP2-rational-guarded-host-v1` 子契约下实现三处无映射强制检查点（防过期 `mapping_attestation` 重放）、含全部中间提交态的 `FP1` 误差包络与 `select` 保护带核验、`SEMANTIC_CONFLICT / NUMERIC_GUARD / UNSUPPORTED_FCURVE / BUDGET_UNKNOWN` 四类互斥原因分流及 Sidecar「原操作 ID → 重提新 ID → 最终提交版本」关联链；双版本 Blender 三客户端 `28` 会话、`108` 轮（`68` 提交 / `40` 中止）与 **`324 / 324`** 份 `.blend` 独立进程只读重开全部通过。
- **`TS2` 全链路只读哈希扫描**：
  - 扫描 **36 个研究阶段**、**39 份封存回执**，共解析 **`299,710`** 条 SHA-256 引用；最新 `FP2` 链继承的 **`26,943`** 项不可变产物及 `CoDesign 0.1` 冻结包哈希逐字节匹配。
  - 其中 **`299,702`** 条引用匹配当前文件（`299,642`）、已封存同字节历史备份（`50`）或 WSL Ubuntu 运行时只读复核（`10`）；仅存的 **`8` 条**仍为 `TS1` 已公开披露的早期历史版本引用缺口（**`TS1 -> TA1 -> rev62 -> FP2` 零新增缺口**）：

| 原回执 | 字段指针 | 分类 |
|---|---|---|
| [active-entry-v1](../../results/active-entry-v1/2026-12-03/delivery-verification.json) | `/known_prior_drift/0/recorded_sha256` | 同一旧辅助脚本版本差异（`closeout.py`） |
| [hc2-smt-v1](../../results/hc2-smt-v1/2026-11-30/delivery-verification.json) | `/artifacts/study/research-progress-2026-11-24.md` | 早期可变总账版本未定位 |
| [order-constraints-v1](../../results/order-constraints-v1/2026-12-02/delivery-verification.json) | `/known_prior_delivery_drift/0/recorded_sha256` | 同一旧辅助脚本版本差异（`closeout.py`） |
| [order-search-v1](../../results/order-search-v1/2026-11-30/delivery-verification.json) | `/artifacts/study/research-progress-2026-11-24.md` | 早期可变总账版本未定位 |
| [order-search-v2](../../results/order-search-v2/2026-12-01/delivery-verification.json) | `/artifacts/study/research-progress-2026-11-24.md` | 早期可变总账版本未定位 |
| [order-search-v3](../../results/order-search-v3/2026-12-01/delivery-verification.json) | `/artifacts/study/research-progress-2026-11-24.md` | 早期可变总账版本未定位 |
| [servois2-bridge-v1](../../results/servois2-bridge-v1/2026-12-02/delivery-verification.json) | `/artifacts/experiments/servois2-bridge-v1/closeout.py` | 同一旧辅助脚本版本差异（`closeout.py`） |
| [servois2-bridge-v1](../../results/servois2-bridge-v1/2026-12-02/delivery-verification.json) | `/artifacts/.research/STATE.md` | 早期可变总账版本未定位 |

## 3. 只读复核与下一步

只读深度复核入口（不启动 Blender 或 Servois2 实验，仅只读核对全量文件、回执、WSL 运行时哈希与文档链接）：

```powershell
$ProjectPython = 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87-0_x64__3k8sg7r9htsxt\dependencies\python\python.exe'
```

> 注：精确本机命令见 [experiments/thesis-evidence-v2/README.md](../../experiments/thesis-evidence-v2/README.md)，交付回执见 [delivery-verification.json](../../results/thesis-evidence-v2/2026-12-05/delivery-verification.json)。

后续工作聚焦于由用户审阅确认论文六章结构与最终贡献措辞、按需撰写正式论文各章初稿或同步汇报材料，以及独立跟进 `P4b`（`P12/P18` 全文）或可选 `E4` 支线。
