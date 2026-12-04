# OS2：分阶段搜索、结构环和绑定入口证据

在HC2五事件界限内补强OS1，保持原生成视图与最少新增边目标。

- [运行前方案](PROTOCOL.md)、[规则论证和反例](PROOF_NOTES.md)
- [证据提取](rules.py)、[分阶段搜索](staged.py)、[独立证据复核](os2_verify.py)
- [旧见证归约](reduce_cases.py)、[主输入生成](os2_cases.py)
- [研究报告](../../study/research-progress-2026-12-01-order-search.md)
- [归约记录](../../results/order-search-v2/2026-12-01/reduced/summary.json)、[主验证](../../results/order-search-v2/2026-12-01/validated-initial/summary.json)、[完整成本](../../results/order-search-v2/2026-12-01/measured/summary.json)
- [分析数据](../../results/order-search-v2/2026-12-01/analysis.json)、[逐输入配对成本](../../results/order-search-v2/2026-12-01/measured/paired.json)、[交付核验](../../results/order-search-v2/2026-12-01/delivery-verification.json)

23新手算条目、240新生成和277继承，共540条来源，去重535输入。四模式2140次规划比较一致；1671不同SMT输入、434次必要关系剪枝及698次反向顺序检查通过。10700次计时显示分阶段搜索缓解了可协调组的全序预检查成本，但没有普遍更快。

旧25个输入的归约单独记录，允许删执行边；1-minimal不是全局最小，也可能改变无解原因，详见论证文件。归约和其后规则诊断不作为独立保留成绩。原25输入中新规则直接给出23项证据，2项仍需搜索。

## 本机复现

在项目根目录运行。run-id已存在时拒绝覆盖；使用新名字保留原实验。

```powershell
$researchPython = 'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe'
& $researchPython -X utf8 experiments/order-search-v2/reduce_cases.py --run-id repro-reduced
& $researchPython -X utf8 experiments/order-search-v2/run.py validate --run-id repro-validation
& $researchPython -X utf8 experiments/order-search-v2/run.py measure --run-id repro-measured --validated repro-validation
```

计时单独运行，不并行启动宿主或其它性能实验。Z3沿用项目局部4.15.4.0，不改变全局包。分析程序固定读取正式目录；audit_delivery.py针对本次revision41和证据核验，未来共享状态更新后以原回执为历史依据。

本轮没有新增Blender/网络实验，没有修改日常插件、PCOMP比较支线或旧算法。模型外和求解未知不当作无解；最终论文创新仍待。
