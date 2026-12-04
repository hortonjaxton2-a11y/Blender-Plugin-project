# SR1：从操作语义到可回放反例

2026-11-24。对应项目计划中的 P1–P3。先阅读 [实验契约](CONTRACT.md)，再查看 [本轮结果与规则说明](../../study/research-progress-2026-11-24.md)。

## 代码入口

| 文件 | 用途 |
|---|---|
| `reference.py` | 独立全快照解释器、完整前缀重放、效果谓词、2/3 操作的全排列判定；不导入插件 |
| `cases.py` | 26 个手算案例与固定有限枚举；包含 INVALID、UNKNOWN，不把它们混作 SAFE |
| `run.py` | 冻结原版 core.py 哈希；翻译小整数操作；保存逐案例、逐提交顺序结果 |
| `rules.py` | 观察首轮差异后提出的 R1：零权重解绑与源绝对赋值的兼容充分条件 |
| `rule_probe.py` | 从原版解释器恢复候选侧上下文，验证 R1，再与已有独立参照结果比较 |
| `test_reference.py`、`test_rules.py` | 手算、精确有理数、快照不变性、140 步历史保留、规则边界与四节点分支检查 |

`rules.py` 不调用 `reference.py`。规则输出 `None` 意味着尚不能由此规则判断，应交回其余检测流程，绝不等于兼容。实验规则尚未接入服务端或插件包。

## 运行方法

全部使用 Python 标准库，无须联网、安装依赖、启动 Blender 或重配全局 Python。在项目根目录的 PowerShell 中运行。下面的解释器路径是本轮实际核验使用的路径，也可换成自己的 Python 3.11+：

```powershell
$researchPython = 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe'
& $researchPython -X utf8 -m unittest discover -s experiments/semantic-reference -p 'test_*.py' -v
& $researchPython -X utf8 -m unittest discover -s plugin/tests -p test_core.py -v
& $researchPython -X utf8 experiments/semantic-reference/run.py --output results/semantic-reference/my-rerun
& $researchPython -X utf8 experiments/semantic-reference/rule_probe.py --results results/semantic-reference/my-rerun
```

指定自己的输出目录，保留本轮原始结果。本轮重新启动进程复跑得到相同的 `cases.jsonl` SHA-256：

`e4f8dac117d4a4de529f4a0bef323b18a7aba29f4b67c608bed3a34b565cd2e7`

比较时只看确定性记录哈希；运行时间等环境元数据允许不同。

## 结果入口

- [summary.json](../../results/semantic-reference/2026-11-24/summary.json)：计数、范围、环境与源码哈希。
- [cases.jsonl](../../results/semantic-reference/2026-11-24/cases.jsonl)：每行一个案例，含初态、完整前缀、操作、参照结论、原版逐顺序表现。
- [witnesses.json](../../results/semantic-reference/2026-11-24/witnesses.json)：有限集合中的紧凑代表见证，不声称全局最小。
- [rule-r1.json](../../results/semantic-reference/2026-11-24/rule-r1.json)：R1 的 12 组命中、24 个顺序及相应比较。
- [verification.json](../../results/semantic-reference/2026-11-24/verification.json)：本轮回归、复跑一致性和交付核对。

## 必须保留的解释边界

SR1 的 SAFE 是“满足已写明的快照效果保持契约”。它不是任意三维建模意图的答案。对照算法可以有意采用更保守的策略；本轮差异叫作“该契约下的过度协调”，不自动叫作实现错误。

R1 是看到本轮差异后提出，并在同一语料上探索性验证；不冒充独立保留集结果。新样本、一般性证明、多输入／控制条件、不同上下文、数值精度与实际网络测试仍在后续计划中。
