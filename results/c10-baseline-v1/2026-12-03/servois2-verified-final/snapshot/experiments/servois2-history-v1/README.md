# SV3 历史上下文的外部验证

范围与预先固定的设计见 [PROTOCOL](PROTOCOL.md)。独立符号适配器为 [sh_bridge.py](sh_bridge.py)，原作者验证器仍是既有固定 Servois2 归档构建。生成上下文由 base/parent 决定，执行边不能替代观察关系。

运行顺序（在项目根目录；阶段名必须未使用）：

```powershell
$sv3Python = 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe'
& $sv3Python -X utf8 experiments/servois2-history-v1/sh_prepare.py prepared
wsl.exe -d Ubuntu -- python3 /mnt/c/Users/control/Desktop/Blender-Plugin-project/experiments/servois2-history-v1/sh_run.py validated prepared
& $sv3Python -X utf8 experiments/servois2-history-v1/sh_audit.py
```

WSL 需要使用能访问既有 Ubuntu 的用户进程；不能把受限账户的 DISTRO_NOT_FOUND 误记为原发行版丢失。固定作者二进制包含已配置求解器的本机路径，跨机器复现应先按 SV1 运行时说明准备独立环境。

输出目录 `results/servois2-history-v1/2026-12-03/`；已有运行不可覆盖。预检、作者输出、全部非空检查、前缀对照、外部最少加边重建和故意错误的适配消融分别保存。完整固定顺序诊断成本不作性能排名。报告：[本轮记录](../../study/research-progress-2026-12-03-servois2-history.md)。

`sh_audit.py --seal` 仅用于首次封存，默认检查只读。审查代码若于运行后添加，在交付记录中单列，不追记为运行前冻结。日常插件和既有实验保持不变。
