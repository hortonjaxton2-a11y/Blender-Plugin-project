# OS1：顺序搜索基线

承接HC2/HS1，在保持同一语义的前提下比较朴素边集枚举、无环关系去重、全序不可行检查及最终效果矛盾检查。没有改日常插件或扩大模型范围。

- [运行前实验方案](PROTOCOL.md)
- [搜索实现](search.py)、[独立枚举与证据复核](verification.py)、[输入生成](cases.py)
- [论证与边界](PROOF_NOTES.md)
- [详细报告](../../study/research-progress-2026-11-30-order-search.md)
- [验证结果](../../results/order-search-v1/2026-11-30/validated-initial/summary.json)、[成本结果](../../results/order-search-v1/2026-11-30/measured/summary.json)
- [逐输入配对耗时](../../results/order-search-v1/2026-11-30/measured/paired.json)、[分析数据](../../results/order-search-v1/2026-11-30/analysis.json)
- [交付核验](../../results/order-search-v1/2026-11-30/delivery-verification.json)

277输入：20新手算、180新生成、77继承，无完全相同输入。四模式1108比较，规划可行性及最少边数一致；144接纳、116无解、17无效/未知/等待等。4,332次参照边集判定和7,389次候选调用复核不是新的独立输入。708个不同SMT核对输入带1279用途映射，91项最终效果矛盾由独立生成效果验证；另256个图关系专项。

成本为277输入×4模式×5重复=5540调用，预热不计。总成本和无解组、可协调组分开；没有在看到结果后调节生成器或策略阈值。全序检查在无解组有利，却使28个可协调输入全部变慢，不默认接入插件。

## 复现

在项目根目录用PowerShell运行；已有目录不可覆盖，复跑请使用新的run-id。

```powershell
$researchPython = 'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe'
& $researchPython -X utf8 experiments/order-search-v1/run.py validate --run-id repro-validation
& $researchPython -X utf8 experiments/order-search-v1/run.py measure --run-id repro-measured --validated repro-validation
```

计时单独进行，不同时跑宿主或其它性能实验。使用现有局部Z3 4.15.4.0，环境不作全局修改。验证保存候选/参照每次尝试、SMT输入及用途、证据和来源映射；计时不调用参照或SMT，不保留详细搜索尝试。

`analyze.py`从本次正式目录的原始记录生成归类，`audit_delivery.py`验证本次交付及revision38。未来STATE继续更新后，旧回执仍代表当时的核验，不能把共享状态变化误判成算法变更。
