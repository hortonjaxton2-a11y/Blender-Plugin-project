# OS4：历史末状态与绑定原子更新

沿用HC2与OS3，保留原源码/数据和日常CoDesign0.1。

- [本轮报告](../../study/research-progress-2026-12-01-entry-context.md)
- [实验前方案](PROTOCOL.md)、[条件推导](PROOF_NOTES.md)、[日志探针范围](OBSERVED_PROTOCOL.md)
- [验证](../../results/order-search-v4/2026-12-01/validated-initial/summary.json)、[完整成本](../../results/order-search-v4/2026-12-01/measured/summary.json)
- [逐输入成本](../../results/order-search-v4/2026-12-01/measured/paired.json)、[旧37例诊断](../../results/order-search-v4/2026-12-01/development37.json)
- [实际调用机会](../../results/order-search-v4/2026-12-01/observed/summary.json)、[剩余案例及分析](../../results/order-search-v4/2026-12-01/analysis.json)
- [交付回执](../../results/order-search-v4/2026-12-01/delivery-verification.json)

在项目根目录使用Python3.12，脚本自动加载项目局部Z3 4.15.4.0。
每次输入/源码先冻结，禁止覆盖已有run-id：

```powershell
python -X utf8 experiments/order-search-v4/os4_run.py validate --run-id validated-repeat
python -X utf8 experiments/order-search-v4/os4_run.py measure --run-id measured-repeat --validated validated-repeat
python -X utf8 experiments/order-search-v4/os4_audit.py
```

`os4_domains.py`实现两种收紧，`os4_search.py`维持相同搜索阶段的四种消融，
`os4_verify.py`独立检查绑定时值覆盖，`os4_run.py`运行验证/成本。
`os4_observed.py`只离线回放旧调用，固定目录已存在时不会覆盖；`os4_analyze.py`只做事后分析。
复现器绝对路径/版本、原始数据与依赖哈希见各plan.lock及交付回执。
