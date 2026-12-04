# CB1：C10 证明义务分解与通用/作者基线对照

本目录为隔离研究基线，不修改日常插件 `plugin/`（`CoDesign 0.1`）或前序实验源码。结果与归属结论见：

- [实验报告](../../study/research-progress-2026-12-03-c10-baseline.md)
- [文献与证明义务归属](../../study/c10-overlap-2026-12-03/CLAIM_AUDIT.md)
- [运行前固定协议](PROTOCOL.md)、[证明义务推导与消融见证](PROOF_OBLIGATIONS.md)、[运行说明](RUN_NOTES.md)
- [通用义务基线](cb_rules.py)、[手算边界样本](cb_cases.py)、[主验证与调用重放](cb_run.py)、[配对计时](cb_measure.py)、[WSL作者核验](cb_servois2_final.py)
- [主验证汇总](../../results/c10-baseline-v1/2026-12-03/validated/summary.json)、[调用机会汇总](../../results/c10-baseline-v1/2026-12-03/opportunities/summary.json)、[配对计时汇总](../../results/c10-baseline-v1/2026-12-03/measured/summary.json)、[Servois2核验汇总](../../results/c10-baseline-v1/2026-12-03/servois2-verified-final/summary.json)

`cb_rules.py` 不导入 `os2/rules.py`（`N1/C4`）、`oc_rules.py`（`C9`）、`ae_n2_lean.py`（`N2`）或 `ae_rules.py`（`C10`），仅组合 `C3` 定义环、`O1`（`PP91` 前提保护必要边）、`O2/O3`（静态因果丢弃前沿一致性）与 `O4`（自由→绑定转移入口守卫及 `CC77` 有限值集过近似）。

只读复核既有交付结果（不重跑主实验、计时或 WSL 作者程序）：

```powershell
& 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe' -X utf8 experiments/c10-baseline-v1/cb_audit.py
```

结果目录存在时运行脚本拒绝覆盖。`README.md` 与 `cb_audit.py` 在实验完成后补齐，收录于最终交付回执，不伪装为运行前快照。
