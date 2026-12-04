# HS1：独立 SMT 与执行顺序对照

当前 HC2 契约的有限通用基线。五事件界限、精确有理数、固定对象、仿射/条件选择及显式冻结保持原定义。代码在实验目录运行，不是可安装插件的新版本。

- [运行前方案](PROTOCOL.md)
- [独立编码](encoding.py)：不导入候选/参照/缓存；生成上下文、结构检查、数值等式和效果反例分别实现。
- [手算与新语料](hs_cases.py)：29 手算、固定种子 120 新案例，继承 1603 条来源并保留去重映射。
- [比较与计时入口](run.py)、[顺序策略入口](ordering.py)
- [对应关系与局限](PROOF_NOTES.md)
- [详细报告](../../study/research-progress-2026-11-30-smt-ordering.md)
- [原始验证](../../results/hc2-smt-v1/2026-11-30/validated-initial/summary.json)、[成本](../../results/hc2-smt-v1/2026-11-30/measured/summary.json)、[顺序结果](../../results/hc2-smt-v1/2026-11-30/ordering/summary.json)
- [交付核验](../../results/hc2-smt-v1/2026-11-30/delivery-verification.json)

## 本机复现

在项目根目录的 PowerShell 中使用已存在的 bundled Python 与项目局部 Z3。脚本拒绝覆盖已有 run-id；再次复现时换新名字。首次正式验证的 run-id 是 `validated-initial`，其结果为完整通过，不是中断数据。

```powershell
$researchPython = 'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe'
& $researchPython -X utf8 experiments/hc2-smt-v1/run.py validate --run-id repro-validation
& $researchPython -X utf8 experiments/hc2-smt-v1/run.py measure --run-id repro-measured --validated repro-validation
& $researchPython -X utf8 experiments/hc2-smt-v1/ordering.py --run-id repro-ordering --validated repro-validation
```

计时应单独运行。Z3 固定为 4.15.4.0，位于 `tools/research-smt/python`，不改变系统包。SMT 文本及其读回结果位于验证目录 `formulas/` 和 `formula-readback.json`。每次运行保存源码快照、依赖/输入哈希和逐条记录。

`analyze.py` 和 `audit_delivery.py` 只审查本次正式目录，不会把新复现的时长混入原结果。前者从原始记录生成报告数据；后者核对当前 revision 37 的交付，未来项目状态更新后，应检查当时保存的回执而非将这个状态检查误当成算法回归。

## 已验证与未验证

三方在 1335 个不同输入上标签和 SAFE 状态一致；73 份具体公式读回、4 项类型边界检查通过。计时 200 条输入来源、170 个不同输入、3 模式 × 3 重复，共 1800 次。顺序对照 77 输入 × 4 策略，1395 次尝试均经独立重放，308 个选定/保留结果再经 SMT 对照。

这是有限模型核验。新增执行边不修改操作生成视图；无解不强行覆盖用户意图。顺序搜索按边数求有限最小方案，不能称为等待时间最优。当前 SMT 实现没有完全符号化执行次序，不是外部系统原版复现；这轮没有新增 Blender/网络实验，也没有确认论文创新。
