# PO1：协议实际规划调用与 N2/C10 机会

本轮以旧协议和 HC2 无缓存检测作为观察权威，捕获后才离线比较 OC1、精简 N2 和 AE1。三端为内存逻辑参与者；不是新的 Blender、真实网络或用户行为实验。

- [冻结方案](PROTOCOL.md)
- [工作流定义](po_cases.py)、[调用观察器](po_runtime.py)
- [分阶段执行](po_run.py)、[源码与依赖固定](po_common.py)
- [报告](../../study/research-progress-2026-12-03-protocol-opportunities.md)
- [结果目录](../../results/protocol-opportunities-v1/2026-12-03/)
- [只读核验](po_audit.py)

本机核验当前交付：

```powershell
$poPython = 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe'
& $poPython -X utf8 experiments/protocol-opportunities-v1/po_audit.py
```

重新执行请使用项目独立副本，在 `po_common.py` 中把 OUT 改为新的空目录；原目录不会被覆盖。顺序为：

```powershell
& $poPython -X utf8 experiments/protocol-opportunities-v1/po_run.py observe --stage observed
& $poPython -X utf8 experiments/protocol-opportunities-v1/po_run.py validate --stage validated-final
& $poPython -X utf8 experiments/protocol-opportunities-v1/po_run.py measure --stage measured
```

本次 `validated` 是留存的归因断言失败：不同活跃赋值已经被旧 C9 处理，不能算作 C10 的贡献。任务、协议和算法均未修改；修正后的完整验证在 `validated-final`，失败比较不叠加样本数。历史观察脚本与修正脚本均有冻结版本；审查核对观察函数 AST 未变。完整源码集合包括嵌套动态模块。

计时为捕获到的相同规划输入的离线完整成本。`ns` 观察字段不用于性能比较；正式本轮成本只取 `measured`。三种消息变体的输入高度相关，结果不能推成真实用户频率或端到端加速。
