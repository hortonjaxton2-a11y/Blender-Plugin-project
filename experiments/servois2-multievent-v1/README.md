# SV2 外部多事件对照

本目录把固定的 Servois2 作者验证器接到 HC2 的一个有限多事件子域。独立符号编译器描述具体事件，作者程序完成交换性验证；逐前缀合法性由无副作用 probe 方法的返回值比较检查。不是新增插件版本，也不是已经确认的论文贡献。

- [预先冻结的范围、数据与验收](PROTOCOL.md)
- [独立编译器](bridge.py)
- [固定输入生成](cases.py)
- [作者工具调用及独立参照](run.py)
- [只读证据核查](audit.py)
- [研究报告](../../study/research-progress-2026-12-03-servois2-multievent.md)
- [原始结果目录](../../results/servois2-multievent-v1/2026-12-03/)

已有结果不要覆盖。复跑前先执行下方只读 `audit.py`，确认完整源码集合与交付时一致；首次运行清单遗漏的 6 个动态间接模块已在 `reference-closure/source-closure.json` 补核，并纳入该检查。在 Windows PowerShell 中，经可访问本机 Ubuntu 的进程启动：

```powershell
wsl.exe -d Ubuntu -- python3 /mnt/c/Users/control/Desktop/Blender-Plugin-project/experiments/servois2-multievent-v1/run.py --stage reproduction-1
```

每次使用一个新 stage 名；目录已存在会直接拒绝。固定作者运行时和 186 份归档源码会先验哈希，不通过不启动主实验。运行结束以 `summary.json` 的 status 与整个进程退出码为准。

只读检查当前已交付主结果（Windows Python 或 WSL Python 均可）：

```powershell
python experiments/servois2-multievent-v1/audit.py
```

`--seal` 仅供本轮首次交付时写新回执，不用于日常复核。pilot-1 是实数类型错误留下的失败尝试；pilot-2 是两例校验，不算额外不同输入。validated 是完整固定验证集。每个输入目录保留规格、作者输出、非空前提检查、前缀状态对照和进程信息。固定顺序、一次、带 verbose 的成本仅作工作量分解。
