# NB1：一般前提保护与 N2 对照

这是隔离的研究基线，不修改插件。结果和结论见：

- [实验报告](../../study/research-progress-2026-12-03-necessity-baseline.md)
- [文献和贡献边界](../../study/n2-overlap-2026-12-03/CLAIM_AUDIT.md)
- [运行前固定协议](PROTOCOL.md)
- [通用必要边与HC2映射](nb_rules.py)、[三模式运行及独立检查](nb_run.py)
- [固定结果](../../results/necessity-baseline-v1/2026-12-03/validated/summary.json)

`nb_rules.necessary_orders` 仅操作 pre/add/delete 命题集合，不导入N2规则。
`nb_search` 在原OC1框架里替换N2部分，已有数值条件保留；新必要边不被当作数值意图。
这是基于经典因果链接保护的独立实现片段，不是SNLP完整作者程序，也没有运行新Servois2作者调用。

复核既有结果（不重跑主实验）：

```powershell
& 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe' -X utf8 experiments/necessity-baseline-v1/nb_audit.py
```

`nb_run.py` 是首次运行入口；结果目录已经存在时会拒绝覆盖。重做实验应复制至新的实验目录并重新冻结，不删除本轮结果。
Python 3.12.14，继承固定的项目局部Z3 4.15.4.0；本轮NB1不新增SMT求解，加载它是原OC1依赖路径的要求。
五事件、冲突规划最多三提案等边界不变。README与交付审查在实验后添加，属于交付材料，不属于事先冻结的运行源码。
