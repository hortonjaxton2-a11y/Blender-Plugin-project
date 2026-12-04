# HC2：绑定接管语义、实际调用回放与隔离宿主验证

本轮依据用户2026-11-30的明确决定修订语义：同值合并后，已绑定对象正常联动；显式冻结继续保护。首先读 [CONTRACT.md](CONTRACT.md)、[运行前方案](PROTOCOL.md)及[论证范围](PROOF_NOTES.md)。这不是确认算法新颖性的交付。

| 文件 | 用途 |
|---|---|
| model.py / oracle.py | 分别以子集遍历、完整排列重放实现HC2效果规则；不共享新增判定逻辑 |
| runtime.py | 隔离加载现有五种计算方法；契约隔离及区域键类型修复 |
| bs_cases.py / bs_guards.py | 首次运行前固定的手算、新案例、继承查询与接口边界 |
| run.py | 冻结输入/源码、逐查询比较及离线配对计时 |
| analyze_opportunities.py | 从原始调用定位重建输入，区分事件分量和无事件静态分量的复用 |
| native.py / HOST_PROTOCOL.md | 无缓存决定提交、PC1只做影子核对的双版三客户端实验 |
| audit_delivery.py | 冻结快照、结果计数、配对成本、宿主文件、旧交付保持与文档链接审查 |

完整报告：[本轮研究进展](../../study/research-progress-2026-11-30.md)。结果入口：[results/binding-semantics-v2/2026-11-30](../../results/binding-semantics-v2/2026-11-30/summary.json)。原日常插件和旧研究文件保留。

有效结果是 `validated-fixed`、`measured`、`native-prepared`、`native`、`reopened`。`guards-initial` 是确实发现的类型边界反例，`validated-initial` 在发现该反例后主动停止；两者均保留，不计入完成成绩。原 HC1 也单独复现了同一类型问题，见 `original-hc1-counterexample.json`。原始正常输入上的旧实验结果仍是有限语料结果，不具有这个类型边界的一般保证。

## 复现

Python 3.12及标准库；宿主需要本机已有两个Blender版本。先确认研究文件未被改动，再用新run-id，不覆盖原证据：

```powershell
$researchPython = 'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe'
& $researchPython -X utf8 experiments/binding-semantics-v2/run.py validate --run-id repeat-validation-01
& $researchPython -X utf8 experiments/binding-semantics-v2/run.py measure --run-id repeat-measurement-01 --validation repeat-validation-01
```

`native.py` 的本次固定交付顺序为 `prepare --run-id native-prepared`、`run --run-id native`、`reopen --run-id reopened`；后两步有固定来源目录，不能把任意run-id误当可自动切换的来源。再次宿主复跑应另立明确输入目录并保存方案。审查脚本核对本次固定交付，不自动把复跑累加为新案例。
