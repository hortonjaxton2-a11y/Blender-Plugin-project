# SS1：Servois2 参数化谓词合成（synth）与静态 O1–O4 分析对照协议

冻结时间以 `results/servois2-synth-v1/2026-12-03/synthesized/plan.lock.json` 为准；先冻结全部源码、输入种子、谓词语法与超时门槛再执行。

## 1. 研究问题与公平比较原则

前序 `SV1–SV3` 与 `CB1` 仅调用了 Servois2 的实例级 `verify` 接口，尚未检验其核心**参数化条件合成（`synth`）**在 HC2 操作模型上的实际表现。本实验按 `STATE.md` revision 54 清单回答三个定量问题：

1. **表达力与谓词语法依赖**：对参数化的 HC2 操作族（含自由写、零权重解绑 `R1`、无序写绑不可交换 `O1`、单输入接管 `O4`、可变源值域 `O4+C5`、双输入原子双源更新 `O4+C7`），仅提供状态与参数原子项（`G_atomic`）能否合成完备条件？补充领域仿射求值项（`G_domain`）后能否合成精确完备条件？
2. **离线合成开销随参数/非线性项的增长**：在固定超时门槛（`8.0s`）下，不同启发式（`simple`、`poke`、`poke2` 及 `poke2+lattice`）生成的候选谓词数、过滤后谓词数、Z3 求解次数、离线合成耗时与完备率如何变化？
3. **在线实例求值覆盖率、回退率与多事件结构边界**：将离线合成出的 `(phi, phi_tilde)` 直接作为在线判定器求值于 240 个精确有理数实例（每族 40 例），与 `generic_c10`（`O1–O4` 静态分析 + 子集检测）及独立全排列参照对比准确性、未覆盖回退率（`UNKNOWN_INCOMPLETE`）和在线求值耗时；并保留三类两两合成在结构上无法覆盖的多事件反例（三绑定成环、因果观察替代链、`select` 控制切换）。

## 2. 固定的六类参数化规格（`T1–T6`）与两套词表

所有规格采用精确 `Real` 与 `Int`/`Bool` 状态类型，`preamble` 固定声明 `(define-fun rzero () Real 0.0)`，避免任何 `_1`/`_2` 变量后缀与词法器冲突；通过状态锁存变量（`latch*`）精确编码已执行事件的保留效果。

| 编号 | 操作对 / 检验语义 | 理论完备条件 | 对应机制 |
|---|---|---|---|
| `T1_raw_vs_raw` | `rawp(vp)` vs `rawq(vq)`（无序 `bowtie`） | `vp = vq` | `O3` 同目标并发普通写一致 |
| `T2_bind_vs_bind` | `bindp(wp, bp)` vs `bindq(wq, bq)`（初态自由 `a`，无序 `bowtie`） | `wp = wq /\ bp = bq` | `HC2` 同目标并发绑定定义身份一致 |
| `T3_raw_vs_bind_unordered` | `rawp(vp)` vs `bindq(wq, bq)`（无序 `bowtie`） | `false`（反条件 `true`） | `O1` 无序写绑必违规 |
| `T4_takeover_1input` | `bindq(wq, bq)` vs `probe()`（接续未替代 `latchp`） | `latchp = wq * xb + bq` | `O4` 单输入绑定接管守卫 |
| `T5_takeover_var_source` | `checkvar(wq, bq)` vs `probe()`（并发源域 `{xb0, xb1}`） | `latchp = wq*xb0+bq \/ latchp = wq*xb1+bq` | `O4 + C5` 可变单源有限值域 |
| `T6_takeover_2input_atomic` | `checkjoint(wq, uq, bq)` vs `probe()`（双输入仿射 + 原子双源 `{(xb0,xc0),(xb1,xc1)}`） | `latchp = wq*xb0+uq*xc0+bq \/ latchp = wq*xb1+uq*xc1+bq` | `O4 + C7` 联合原子多源入口域 |

两套预先固定的词表：
- **`G_atomic`**：仅含 `rzero`、相关状态变量与方法参数 `$1, $2, ...`，不含复合仿射乘加项；
- **`G_domain`**：加入该操作族语义中的仿射求值项（`T6` 同时包含乘积子项与双输入仿射和项，用于观察非线性谓词空间膨胀）。

## 3. 固定启发式、验证与在线评估口径

- **离线合成矩阵**：`6 任务 × 2 词表 × 3 启发式（simple, poke, poke2）= 36` 次主合成，另对 `T5/T6` 的 `G_domain` 增加 `poke2_lattice`（`--poke2 --lattice --lattice-timeout 8.0`），共 **38** 次调用；单次 `--timeout 8.0`，进程硬超时 `25s`。
- **合成结果双重形式化核验**：每次合成输出的 `phi` 调用作者 `verify --complete` 检查可靠性（`Valid: true`）与完备性（`Complete`），输出的 `phi_tilde` 调用 `verify --ncom` 检查冲突条件可靠性（`Valid: true`），并做前提+转移非空 `SAT` 检查。
- **在线实例评估与配对成本**：固定种子 `2026120321` 生成 240 个精确有理数测试实例（含整数、分数、零权重、负权重及边界正反例）。在 Windows Python 同一环境中测量在线求值合成公式 `(phi, phi_tilde)`（若落入未覆盖区域则按规程统计回退至 `generic_c10` 的完整混合耗时）与直接运行 `generic_c10` / `nb1_prereq` 的配对耗时（5 次重复，随机顺序）；不将 WSL 外部进程启动时间与内存求值直接相除。

## 4. 保存与边界

全部结果写入 `results/servois2-synth-v1/2026-12-03/`；不改动 `plugin/`（`CoDesign 0.1`）及任何前序实验目录。本轮比较限于上述参数化两方法/入口守卫编码，不声称已替代任意规模程序的通用合成工具。
