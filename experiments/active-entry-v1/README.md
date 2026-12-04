# AE1：多个有效赋值与绑定入口

[研究报告](../../study/research-progress-2026-12-03-active-entry.md)说明本轮结果、收益归因和剩余工作。
这里的N2/C10是受限的必要顺序/入口条件，原HC2、OC1和日常CoDesign插件均未改动。

- `ae_rules.py`：原OC1、共同准备的N2消融、有效赋值入口三模式。
- `ae_n2_lean.py`：审查后增加的精简N2强基线，不计算无用L和值表。
- `ae_cases.py`：预先固定的24手算、240生成和1389继承输入。
- `ae_verify.py`：独立重建有效赋值，核对反向完整顺序和绑定入口覆盖。
- `ae_run.py`：初次独立验证、旧340调用重放、共同准备消融计时。
- `ae_strengthen.py`：精简基线补充验证和最终独立会话计时。
- `ae_host.py`：两版三客户端原生验证；`ae_diagnose.py`：剩余案例诊断。
- `ae_external.py`：WSL下固定作者程序的恢复检查；无新增多事件桥接。
- `ae_audit.py`：只读重算记录，封存时才写交付回执。

协议见[PROTOCOL](PROTOCOL.md)、[条件论证](PROOF_NOTES.md)、[宿主范围](HOST_PROTOCOL.md)、
[基线补强说明](BASELINE_ADDENDUM.md)及[执行说明](RUN_NOTES.md)。
结果位于`results/active-entry-v1/2026-12-03/`，`measured-strong`是最终成本会话，
`measured`只保留原共同准备消融。各次重复、继承语料与补充比较不计成新增独立输入。

本机使用Python3.12.14及OC1原Z3 4.15.4独立目录，可只读核验：

```powershell
$aePython = 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe'
& $aePython -X utf8 experiments/active-entry-v1/ae_audit.py
```

完整重跑请在独立副本中将`ae_support.py`的`OUT`改到不存在的新输出目录；不删除或覆盖现有结果。
依次运行`ae_run.py validate`、`ae_run.py observed`、`ae_run.py measure`、
`ae_host.py`、`ae_diagnose.py`、`ae_strengthen.py validate`、`ae_strengthen.py measure`。
外部健康检查脚本有自己的OUT，同样改用新的空目录，在WSL Python3下执行。
作者可执行文件内含原工作区Z3的绝对路径；迁移目录的限制见[SV1说明](../servois2-bridge-v1/README.md)。
程序固定基线文件与源代码摘要；若环境或旧依赖确实变化，应明确建立新版本记录。
