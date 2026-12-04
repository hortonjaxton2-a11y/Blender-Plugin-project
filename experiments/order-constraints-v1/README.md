# OC1：必要顺序与绑定前赋值冲突

本轮完成记录见 [研究报告](../../study/research-progress-2026-12-02-order-constraints.md)。
协议与条件先于实验冻结，只有诊断分类、说明文档和交付审查在成绩产生后补充。

- `oc_rules.py`：C8/C9及四模式私有适配，未修改旧算法文件。
- `oc_cases.py`：18手算、160固定种子生成及1212继承输入的来源映射。
- `oc_verify.py`：独立观察集合、集合闭包和完整事件顺序证据检查。
- `oc_run.py`：独立验证、旧340调用重放、单进程随机交错计时。
- `oc_host.py`：两个版本各三个后台Blender客户端，使用既有TCP/原生执行框架。
- `oc_diagnose.py`：解释旧42及当前25个回退；诊断不改变搜索决策。
- `oc_audit.py`：核对来源、计数、原始成本、宿主记录与交付哈希，不重跑主实验。
- [PROTOCOL.md](PROTOCOL.md)、[PROOF_NOTES.md](PROOF_NOTES.md)、[HOST_PROTOCOL.md](HOST_PROTOCOL.md)：条件、论证与边界。

所有结果在 `results/order-constraints-v1/2026-12-02/`。验证、观测、计时、宿主、诊断各有
`plan.lock.json`、`inputs.json`、`source-snapshot/`及摘要。目录已存在时运行器会拒绝覆盖。
复跑请在独立工作区副本中，将`oc_support.py`的`OUT`指向一个不存在的新输出目录，
再运行下列主命令。保留当前结果作为原始记录，不为了新的计时删除它们。

本机本轮解释器为捆绑Python3.12.14，旧项目venv的基解释器当前不可读。
Z3来自同一个SHA256已固定的4.15.4原始wheel，解包到工作区
`tools/research-smt/oc1-python-20261202/`；39项原始文件包含package metadata，
安装清单与每个实验快照均固定其哈希。未修改旧安装目录或权限。

PowerShell中在工作区执行；`$ocPython`使用本轮实际可运行的路径：

```powershell
$ocPython = 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe'
& $ocPython -X utf8 experiments/order-constraints-v1/oc_audit.py
```

该命令只重新核验现有交付。新副本内的主执行顺序是：

```powershell
& $ocPython -X utf8 experiments/order-constraints-v1/oc_run.py validate
& $ocPython -X utf8 experiments/order-constraints-v1/oc_run.py observed
& $ocPython -X utf8 experiments/order-constraints-v1/oc_run.py measure
& $ocPython -X utf8 experiments/order-constraints-v1/oc_host.py
& $ocPython -X utf8 experiments/order-constraints-v1/oc_diagnose.py
```

四模式是C7、C7+C8、C7+C9、C7+C8+C9。规则仅提前判定部分无解，不增加接纳能力，
不是锁算法，也没有改变HC2的正常联动/显式冻结约定。旧实际调用零触发和整体没有明确收益
均保留在报告中；插件默认配置没有改变，论文新颖性未确认。
