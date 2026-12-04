# SR2 算法与宿主实验入口

这是 CoDesign 的隔离研究实现。结果解读先看 [本轮研究报告](../../study/research-progress-2026-11-24-v2.md)，再看 [契约](CONTRACT.md)、[协议](PROTOCOL.md) 和 [证明草稿](PROOF_NOTES.md)。不更改已安装的 CoDesign 0.1。

| 文件 | 职责 |
|---|---|
| reference.py | 独立全状态重放与全排列参照；不导入候选算法 |
| detector.py | 全图／联合依赖切片／R2＋R3 回退三种无缓存模式 |
| evidence_cache.py | 单条证据的跨上下文复核；保留新上下文外围值 |
| corpus.py | 手算标签和固定种子生成器 |
| run.py | 固定输入、逐案例比较、保存见证和来源哈希 |
| validate_sr1_holdout.py | 用新输入检验原 SR1／R1 与原版插件基线 |
| validate_cache.py | 复用、边界与新增出边等变形检查 |
| benchmark.py | 16／64／256 节点固定成本负载；包含校验和证书复核 |
| network_run.py、network_cases.py | 本机双客户端故障注入、独立参照和原始轨迹 |
| blender_client.py | 真实对象／driver 的隔离宿主适配；保存场景与原生求值 |
| test_contract.py | 有理数、控制组合、成环与复用边界的专项检查 |

只需 Python 标准库运行模型实验。下面是在当前项目根目录使用已验证解释器的 PowerShell 命令；若换机器，可把 `$researchPython` 换成正常的 Python 3.11+。

```powershell
$researchPython = 'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe'
& $researchPython -X utf8 experiments/semantic-v2/run.py --run-id rerun-01
& $researchPython -X utf8 -m unittest discover -s experiments/semantic-v2 -p test_contract.py -v
& $researchPython -X utf8 experiments/semantic-v2/benchmark.py --run-id benchmark-rerun-01
& $researchPython -X utf8 experiments/semantic-v2/network_run.py --run-id host-rerun-01
```

每次使用新的 `--run-id`，脚本拒绝覆盖已有运行目录。`validate_sr1_holdout.py` 和 `validate_cache.py` 的首次交付结果已保留；前者核对同一冻结输入，后者默认拒绝覆盖。不要为重跑直接删除原结果。

原始文件在 [results/semantic-v2/2026-11-24/](../../results/semantic-v2/2026-11-24/)。成本测量使用 `benchmark-isolated/`；`benchmark/` 是与其他验证并发的试跑，明确排除。一次性方案哈希在 `validation-plan.lock.json`，问题修订在 `RUN_NOTES.md`。

Blender 路径固定在 network_run.py 中，只指向已核对的本机两版安装。服务仅绑定 127.0.0.1 临时端口，创建后台出厂配置进程，退出时清理本次进程和 socket。其用途与限制见 [NETWORK_PROTOCOL.md](NETWORK_PROTOCOL.md)。在受限代理沙箱中，第一次直接启动 Blender 返回访问拒绝；通过已授权的沙箱外隔离执行后验证成功。普通用户 PowerShell 可直接使用上面的命令。

宿主实现按官方 [driver_add](https://docs.blender.org/api/4.5/bpy.types.bpy_struct.html)、[DriverVariable](https://docs.blender.org/api/4.5/bpy.types.DriverVariable.html) 与 [evaluated_get](https://docs.blender.org/api/4.5/bpy.types.ID.html) 的语义读取更新后的依赖图，且本轮已实际运行验证。操作语义由研究脚本提供，不声称自动理解任意 Blender 编辑行为。
