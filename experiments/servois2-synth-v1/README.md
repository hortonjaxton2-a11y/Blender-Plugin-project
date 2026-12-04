# SS1：Servois2 参数化谓词合成（synth）与静态 O1–O4 义务分析对照

本目录包含 `SS1` 阶段冻结协议、参数化规格生成器、WSL Servois2 原作者 `synth` / `verify` 驱动、在线有理数实例求值与配对成本测量，以及只读复算审查脚本。

## 目录文件

- [PROTOCOL.md](PROTOCOL.md)：预注册实验问题、`T1–T6` 六类参数化规格、`G_atomic` / `G_domain` 两套词表、启发式矩阵与公平比较边界
- [RUN_NOTES.md](RUN_NOTES.md)：首次运行保留说明与上游 Servois2 ATVA 2023 `run.ml` 第 183–209 行 `verify --ncom` 死参数缺陷定位
- `ss_specs.py`：`T1–T6 × {G_atomic, G_domain}` 共 12 份 YAML 规格与无 `_1`/`_2` 词法冲突编码
- `ss_eval.py`：SMT-LIB S-表达式精确有理数求值器、240 个固定种子测试实例与 3 个多事件结构边界见证
- `ss_wsl_synth.py`：首次 WSL 合成脚本（触发上游 `verify --ncom` CLI 缺陷并保留于 `synthesized/failure.json`）
- `ss_wsl_synth_final.py`：不修改原作者二进制的完整 38 次合成与 `verify --complete` 正反双向核验脚本（输出至 `synthesized-final/`）
- `ss_online.py`：Windows 内存求值覆盖率、回退会计、多事件结构边界核验与 6,000 次配对计时脚本（输出至 `online-measured/`）
- `ss_audit.py`：只读重建统计、核对前序 `CB1` 全部非可变产物哈希并生成/校验交付回执

## 只读复核命令

在不重跑任何 WSL 合成或在线计时的前提下，校验全部原始记录、快照与 SHA-256 清单：

```powershell
& 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe' -X utf8 experiments/servois2-synth-v1/ss_audit.py
```

## 结果与报告入口

- 阶段报告：[research-progress-2026-12-03-servois2-synth.md](../../study/research-progress-2026-12-03-servois2-synth.md)
- 离线合成汇总：[summary.json](../../results/servois2-synth-v1/2026-12-03/synthesized-final/summary.json)
- 在线评估与配对成本汇总：[summary.json](../../results/servois2-synth-v1/2026-12-03/online-measured/summary.json)
- 交付核验回执：[delivery-verification.json](../../results/servois2-synth-v1/2026-12-03/delivery-verification.json)
