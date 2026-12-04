# OS3：可变来源的绑定入口排除

继承 HC2 与 OS2；独立目录，不修改旧实验和 CoDesign 0.1。

- [研究报告](../../study/research-progress-2026-12-01-variable-input.md)
- [预先固定的方案](PROTOCOL.md)、[充分条件与边界](PROOF_NOTES.md)、[日志回放方案](OBSERVED_PROTOCOL.md)
- [验证结果](../../results/order-search-v3/2026-12-01/validated-initial/summary.json)
- [完整成本](../../results/order-search-v3/2026-12-01/measured/summary.json)与[逐输入配对结果](../../results/order-search-v3/2026-12-01/measured/paired.json)
- [保护历史的归约](../../results/order-search-v3/2026-12-01/reduced-protected/summary.json)
- [实际日志机会](../../results/order-search-v3/2026-12-01/observed/summary.json)、[全部分析及剩余反例](../../results/order-search-v3/2026-12-01/analysis.json)
- [交付核验](../../results/order-search-v3/2026-12-01/delivery-verification.json)

在项目根目录，用本机 Python 3.12 和项目局部 `tools/research-smt/python` 的 Z3 4.15.4.0。
实验脚本自动加载局部 Z3。原始目录禁止覆盖；复跑时为 validate/measure 使用新的 run-id。

```powershell
python -X utf8 experiments/order-search-v3/os3_run.py validate --run-id validated-repeat
python -X utf8 experiments/order-search-v3/os3_run.py measure --run-id measured-repeat --validated validated-repeat
python -X utf8 experiments/order-search-v3/os3_audit.py
```

归约和 observed 脚本的首次产物已存在，直接再跑会因防覆盖保护而停止。
源码快照和输入锁在各 run 目录；`os3_support.py` 串接的旧实验也全部纳入快照。
本轮执行器绝对路径、版本与依赖哈希由交付回执记录，复跑时间不保证相同。

代码入口：`os3_domains.py` 做区间/值集传播，`os3_search.py` 固定放置策略，
`os3_verify.py` 用独立解释器检查覆盖，`os3_run.py` 执行冻结验证与成本。
`os3_reduce.py` 保持提交前缀，`os3_observed.py` 只离线探查已存调用。
`os3_analyze.py` 是事后描述性分析，不改变策略或主样本。
