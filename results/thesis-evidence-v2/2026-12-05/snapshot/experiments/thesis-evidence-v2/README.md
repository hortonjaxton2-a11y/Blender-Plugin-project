# TS2：增补全链路论文证据总账、贡献定界与章节证据映射（`revision 64`）

本目录在不修改已封存 `TS1`（`2026-12-04`）任何文件的前提下，将后续完成的 `TA1`（`ME1` 理论细审与求解预算边界）、`rev62` 跨会话交接回执及 `FP2`（有理数值/映射/预算隔离宿主协议与重提关联链）纳入统一只读核验，覆盖 `SR1` 至 `FP2` 全部 **36 个研究阶段**与 **39 份封存回执**。

## 目录结构

- [PROTOCOL.md](PROTOCOL.md)：`TS2` 只读核验范围、引用解析分类与统计分母纪律
- `ts2_catalog.py`：`SR1..FP2` 共 36 个研究阶段与补充交接回执的契约族、参照方法及回执字段声明
- `ts2_synthesize.py`：`rev63` 原字节备份、最新不可变链校验、39 份回执全量 SHA-256 引用扫描及 `ME1 / TA1 / FP2` 原始记录重算
- `ts2_reconcile.py`：历史备份副本定位、WSL Ubuntu 运行时只读哈希复核与已披露历史版本缺口分类
- `ts2_audit.py`：只读深度复核与交付回执封存脚本

## 只读复核命令

```powershell
$ProjectPython = 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe'
& $ProjectPython -B -X utf8 experiments/thesis-evidence-v2/ts2_audit.py
```

## 交付文档与结果入口

- 证据总账导航与四份主表：[study/thesis-evidence-2026-12-05/README.md](../../study/thesis-evidence-2026-12-05/README.md)
- 汇总结果：[summary.json](../../results/thesis-evidence-v2/2026-12-05/summary.json)
- 补核明细：[reconciliation.json](../../results/thesis-evidence-v2/2026-12-05/reconciliation.json)
- 交付核验回执：[delivery-verification.json](../../results/thesis-evidence-v2/2026-12-05/delivery-verification.json)
