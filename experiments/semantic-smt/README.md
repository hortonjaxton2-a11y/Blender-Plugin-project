# SR2 独立 SMT 对照

固定 Z3 4.15.4.0，将 SR2 完整状态转移重新编码为 Real／有理常量和 If 约束。[model.py](model.py) 不导入原候选、参照或缓存；外层 [run.py](run.py) 才调用原参照比较结果。

**该模块验证的是旧 SR2 快照效果契约。用户选择正常联动后，后续主线为 [RR1](../reactive-v1/README.md)。不能将这里的旧效果条件直接施加给 RR1。**

## 已执行结果

- [具体实例](../../results/semantic-smt/2026-11-25/initial/summary.json)：保留原 7,528 组输入，28 手算通过，标签／SAFE 完整状态差异为 0，求解器 unknown=0。
- 其中 3,263 组进入反例公式查询：1,957 UNSAT，且各自状态约束另有 SAT 模型；1,306 SAT 冲突。另 4,265 组由独立范围／结构检查返回，包括 4,056 INVALID、3 UNKNOWN、206 组合结构冲突。不能说 7,528 组都经过了 SMT 数值求解。
- [符号条件](../../results/semantic-smt/2026-11-25/symbolic/results.json)：10 个固定拓扑参数查询，5 UNSAT、5 SAT；5 个模型反例都经完整参照回放为 CONFLICT。保存了全部 SMT-LIB 与预期结果。
- [效果敏感性](../../results/semantic-smt/2026-11-25/effect-sensitivity/results.json)：8 个探索案例单列，帮助明确效果契约；其中响应式分支复用原完整解释器，不能冒充第四套独立实现。

UNSAT 不是对任意图的证明；具体实例对照也不是兼容条件合成。本模块没有运行 Servois／Servois2，不把自己的 SMT 编码称为它们的复现，更没有进行公平性能比较。详细边界见 [协议](PROTOCOL.md)。

## 运行

```powershell
$py = 'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe'
& $py -X utf8 experiments/semantic-smt/run.py --run-id local-check
```

输出目录必须不存在。`symbolic_rules.py` 和 `effect_sensitivity.py` 是保留首次运行的脚本，默认目录已有结果，重跑会拒绝覆盖；不要删除原证据来重跑，可在另一个实验版本另设输出位置。

项目内依赖位置及 wheel 哈希见 [tools/research-smt](../../tools/research-smt/README.md)。Z3 API 依据 [官方 Python API](https://z3prover.github.io/api/html/namespacez3py.html) 与 [官方仓库](https://github.com/Z3Prover/z3)，使用精确有理量，不先转为 Python 浮点。
