# 确认推进复用：实际协议调用与成本对照

2026-11-26。对应研究清单 P7／P8。执行既有内存协议的实际方法，观察判定调用，再隔离适配 PC1；没有改动原协议文件、原算法、日常插件或 Blender 场景。

先读 [研究报告](../../study/research-progress-2026-11-26-protocol-reuse.md)，再读 [冻结方案 v2](PROTOCOL.md) 和 [运行记录](RUN_NOTES.md)。

## 文件与职责

| 文件 | 用途 |
|---|---|
| [cases.py](cases.py) | 固定的 36 条主轨迹和 8 个控制场景，不按结果筛选 |
| [runtime.py](runtime.py) | 在独立模块中观察／替换两个已有检测入口，执行两轮真实提交 |
| [common.py](common.py) | 加载冻结基线、输入与源码快照；不提供新判定逻辑 |
| [run.py](run.py) | 原协议观察、独立参照、适配验证及固定计时实现 |
| [measure.py](measure.py) | 正式计时入口，仅修正计时后记录比较中的 reference 元数据筛选 |
| [analyze.py](analyze.py) | 每轨迹内配对比值中位数和预定分组 |
| [audit_delivery.py](audit_delivery.py) | 调用／输出／计时／源码／历史产物核验 |

PC1 原实现来自 [prefix-reuse-v1/cache.py](../prefix-reuse-v1/cache.py)。无新算法修改。隔离适配只把原先直接全量验证历史的 Round 初始化，交给与规划共用的会话检测器；执行约束、READY 屏障、原子提交和生成上下文保持原样。修改的是独立加载模块中的 engine 代理，不替换共享 engine 模块，也不在 ACK／重连中增加判定。

## 当前交付

有效运行都在 [结果目录](../../results/protocol-reuse-v1/2026-11-26/)。

| 子运行 | 已完成结果 |
|---|---|
| [observed-active](../../results/protocol-reuse-v1/2026-11-26/observed-active/summary.json) | 44 轨迹；184 次实际调用与独立参照一致，120 个发布步骤经独立重放 |
| [validated-active](../../results/protocol-reuse-v1/2026-11-26/validated-active/summary.json) | 264 个轨迹／模式对，1,104 次比较一致；PC1 主轨迹确认命中 36；仅规划接入消融为 0 |
| [measured-fixed](../../results/protocol-reuse-v1/2026-11-26/measured-fixed/summary.json) | 36 主轨迹 × 6 模式 × 5 次重复；1,080 次轨迹执行、4,680 次检测调用，一个计时会话 |
| [analysis.json](../../results/protocol-reuse-v1/2026-11-26/measured-fixed/analysis.json) | PC1／原实现协议总耗时配对比值中位数 0.829；PC1／逐次分区为 0.865，但有 9/36 条轨迹慢于分区 |
| [delivery-verification.json](../../results/protocol-reuse-v1/2026-11-26/delivery-verification.json) | 文件、记录、口径、旧交付及插件保持核验 |

36 次确认命中都来自两轮实际编辑之间的一次历史验证，新增提案规划没有 PC1 命中。早期三轮方案的 72 次命中含空闲第三轮，已退出主口径；不能把该数字与本次计时组合。所有旧记录及两个记录比对失败目录保留，详见运行记录。结果属于有限构造轨迹，不是自然用户命中率、网络延迟、Blender 性能或新颖性证明。

## 复现

在项目根目录使用 Python 3.12。所有 run-id 必须新建；不会覆盖原证据。以下名字只为一次新复跑示例，重复时自行换后缀。

```powershell
$researchPython = 'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe'
& $researchPython -X utf8 experiments/protocol-reuse-v1/run.py observe --run-id repeat-observed-01
& $researchPython -X utf8 experiments/protocol-reuse-v1/run.py validate --run-id repeat-validated-01 --observed repeat-observed-01
& $researchPython -X utf8 experiments/protocol-reuse-v1/measure.py --run-id repeat-measured-01 --observed repeat-observed-01 --validated repeat-validated-01
& $researchPython -X utf8 experiments/protocol-reuse-v1/analyze.py --run-id repeat-measured-01
& $researchPython -X utf8 experiments/protocol-reuse-v1/audit_delivery.py
```

正式计时请使用 `measure.py`；被冻结的 `run.py measure` 存在已记录的参照元数据比较问题。最后一条审查本次固定交付，不把新复跑自动并入原成绩。计时单独执行，不同时运行其它实验。

代码只依赖标准库和工作区内冻结实现；不安装包、不启动服务、不访问在线用户场景。这里没有自动会话管理器；两轮由脚本按既有协议测试的方式创建，总事件仍最多 5。
