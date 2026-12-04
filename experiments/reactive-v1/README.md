# RR1：响应式协同判定原型

本轮按用户选择采用“正常联动，派生值重新求值”。[契约](CONTRACT.md) 与旧 SR2 分开：保护显式赋值／定义；解绑并保留值时，在操作生成上下文捕获并发送该值。旧插件安装包没有替换。

## 从哪里看源码

| 文件 | 职责 |
|---|---|
| [oracle.py](oracle.py) | 完整状态、全部执行排列的参照；复用冻结的 SR2 完整解释器，不调用候选决策 |
| [admission.py](admission.py) | `capture` 捕获冻结值；`assess` 无缓存子集探索；`coordinate` 最多三操作的先后约束搜索 |
| [inputs.py](inputs.py)、[run.py](run.py) | 16 个手算案例及原 7,528 组输入的重新解释；不沿用旧冲突标签 |
| [holdout.py](holdout.py) | 新生成器：4／6 节点、2／3 操作、0–2 项历史自由赋值、仿射／条件选择、精确分数；不按候选结果筛选 |
| [test_capture.py](test_capture.py) | 生成时捕获、显式冻结值优先、历史上下文与陈旧 base 边界 |
| [network_run.py](network_run.py) | 复用冻结的传输／原生驱动器适配器，注入 RR1 决策接口；不改 SR2 文件 |
| [PROOF_NOTES.md](PROOF_NOTES.md) | 子集状态唯一性和有界协调的推理前提与未证明边界 |

没有共享效果判定：参照使用重复拓扑遍历，候选使用 Kahn 求值。二者仍由同一项目实现，并非独立团队验证。

## 本轮结果

- [重新解释结果](../../results/reactive-v1/2026-11-25/initial/summary.json)：7,544 组，16 手算通过；2,895 SAFE、586 CONFLICT、4,059 INVALID、4 UNKNOWN；标签与 SAFE 完整状态差异为 0。旧 7,528 组中有 932 组从冲突变为 SAFE，原因是效果契约／载荷改变，不能当作相同标准下的误报降低。
- [新验证集结果](../../results/reactive-v1/2026-11-25/holdout-initial/summary.json)：固定种子 2026112501，2,000 组全部单独合法，1,363 SAFE、637 CONFLICT，差异为 0；491 组候选见证为显式写入矛盾，146 组为非法前缀。不能称为任意状态正确性证明。
- 小规模协调：6 个手算冲突里，2 个可加一条先后约束解决，4 个没有方案；均由完整参照验证方案与最少边数。新验证集预先固定的前 48 组中，29 SAFE、19 UNRESOLVED，未出现新增可协调正例。不能据此宣称高协调成功率。
- [宿主结果](../../results/reactive-v1/2026-11-25/host-isolated/summary.json)：Blender 4.5.15 LTS／5.2.3 LTS，各两个独立后台进程；7 场景×2 版本，28 次客户端核对通过。小整数原生 driver、TCP 分片、提交消息乱序／重复、重连快照均有日志和 `.blend`。

宿主运行采用已知两个提案的屏障批次。客户端加载的是实验脚本预先捕获的载荷，不能声称已经完成日常 UI 的意图捕获；先后约束方案也没有自动提交到网络调度器。测试中 `rr_requires_precedence` 仍拒绝并保留提案。

## 如何运行

在项目根目录使用 Python 3.12；纯算法部分无第三方依赖。`--run-id` 必须是新目录名，脚本拒绝覆盖旧结果。

```powershell
$py = 'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe'
& $py -X utf8 experiments/reactive-v1/test_capture.py
& $py -X utf8 experiments/reactive-v1/run.py --run-id local-check
& $py -X utf8 experiments/reactive-v1/holdout.py --run-id local-holdout
& $py -X utf8 experiments/reactive-v1/network_run.py --run-id local-host
```

最后一条依赖 `D:/Blender/` 下脚本列明的两个安装。每个客户端的 CONFIG／SCRIPTS／DATAFILES 都写入本次结果目录中的隔离 profile；只使用新建的 factory 场景，实验结束退出。结果日期目录是本轮实验标识，不是重跑实际日期。

当前没有 RR1 缓存、不同 base 准入或持续编辑协议。不得把 SR2 证书直接交给 RR1，或把陈旧消息的 base 改成最新版本来通过检查。
