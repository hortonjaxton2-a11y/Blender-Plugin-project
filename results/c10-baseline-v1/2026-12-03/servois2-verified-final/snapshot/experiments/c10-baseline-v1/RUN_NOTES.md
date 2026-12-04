# CB1 运行记录与保留说明

1. **Windows 四阶段主快照（`validated`、`opportunities`、`servois2-prepared`、`measured`）**：
   - 运行源码无中途修改，四阶段 `plan.lock.json` 中记录的全部源码文件与对应 `snapshot/` 及工作区当前原文件字节哈希一致。
2. **首次 WSL 包装脚本记录保留（`servois2-verified/failure.json`）**：
   - `cb_servois2.py` 首次在 WSL 启动时，于第 0 号输入首个空前缀处触发 `AssertionError`（已完成作者调用数为 `0`）。
   - 原因：`cb_run.py` 使用 `ae_support.save` 保存 `servois2-prepared/records.json` 时，将分母为 1 的精确有理数 `Fraction(n, 1)` 序列化为 JSON 整数 `n`；而 `cb_servois2.py` 使用 `sh_support.key` 比对内存中的 `Fraction(n, 1)` 时将其编码为 `{"$q":[n,1]}`，导致字符串键不同（数值语义完全相等）。
   - 处置：严格保留原 `cb_servois2.py` 与 `results/c10-baseline-v1/2026-12-03/servois2-verified/`（含 `failure.json` 与快照），不覆盖、不删除；新增独立入口 `cb_servois2_final.py`，对整数与分母为 1 的有理数做统一归一化后输出至 `servois2-verified-final/`。
