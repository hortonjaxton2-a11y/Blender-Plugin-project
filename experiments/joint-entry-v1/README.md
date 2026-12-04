# JE1：联合来源入口排除

[报告](../../study/research-progress-2026-12-01-joint-entry.md) · [实验方案](PROTOCOL.md) · [条件推导](PROOF_NOTES.md) · [失败记录](RUN_NOTES.md)

代码只在隔离研究目录使用。`joint.py`加载OS4的私有模块实例，组合C6和C7，不改OS4源码。
新规则不会自动装入CoDesign0.1。`je_cases.py`避免旧阶段通用模块名冲突。

在项目根目录使用已有Python3.11.9虚拟环境；当前固定目录已存在时脚本会拒绝覆盖。
复跑前应选择新的结果目录常量，并保留这次结果；不要删除旧目录以获取新成绩。

```powershell
.\.venv\Scripts\python.exe -X utf8 experiments/joint-entry-v1/run.py validate
.\.venv\Scripts\python.exe -X utf8 experiments/joint-entry-v1/run.py observed
.\.venv\Scripts\python.exe -X utf8 experiments/joint-entry-v1/run.py measure
.\.venv\Scripts\python.exe -X utf8 experiments/joint-entry-v1/host.py
.\.venv\Scripts\python.exe -X utf8 experiments/joint-entry-v1/audit.py
```

最后一条只核对现有结果，可直接重复执行；前四条是本次运行入口，已有结果时不可直接覆盖。
主成绩目录为 `results/joint-entry-v1/2026-12-01/validated-final/`。
`validated/`和`validated-fixed/`是保留的未通过收尾检查尝试，不计入主成绩。

外部版本及语义映射见[BM1](../fallback-gap-v1/BASELINE_CONTRACT.md)；Servois2作者程序仍未运行。
