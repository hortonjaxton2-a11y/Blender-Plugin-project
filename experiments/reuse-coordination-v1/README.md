# 新语义下的缓存复用与自动协调实验

承接 HC1 的历史生成视图和用户选定的“派生值正常重新求值”，实现安全证书复用、独立执行约束、封闭批次协议，并在两个 Blender 版本的三个隔离客户端中执行。这里是研究实验代码；日常插件 CoDesign 0.1 及旧实验未改。

阅读顺序：[本轮研究报告](../../study/research-progress-2026-11-25-reuse-coordination.md) → [首次运行前冻结的协议](PROTOCOL.md) → [复用推理与协调边界](PROOF_NOTES.md) → 对应代码。

| 文件 | 职责 |
|---|---|
| [engine.py](engine.py) | 在 HC1 子集检测上分开处理执行关系与真实因果；不篡改生成上下文 |
| [reference.py](reference.py) | 独立完整排列／前缀重放；不导入候选检测器、缓存或规划器 |
| [evidence_cache.py](evidence_cache.py) | 联合闭合分量 SAFE 证书；另含完整查询键的普通缓存基线 |
| [planner.py](planner.py) | 在最多三个新提案间寻找最少附加执行边；无解时保留冲突 |
| [protocol.py](protocol.py) | SEAL、PREPARE、READY、COMMIT／ABORT、日志重放与应用确认 |
| [corpus.py](corpus.py)、[validate.py](validate.py) | 固定结构历史输入、独立对照、缓存变形与协调边数验证 |
| [targeted_cache.py](targeted_cache.py) | 断边、分支、定义、前驱竞态和执行约束的 12 个定向失效回归 |
| [test_protocol.py](test_protocol.py)、[protocol_run.py](protocol_run.py) | 内存状态机 9 个测试方法及 5 条示例轨迹 |
| [benchmark.py](benchmark.py) | 两类合成负载、四种实现、独立计时与原始样本 |
| [host_cases.py](host_cases.py)、[host_run.py](host_run.py)、[host_client.py](host_client.py) | 本机 TCP 与原生 Blender driver，逐提交步骤验证 |
| [records.py](records.py)、[audit_delivery.py](audit_delivery.py) | 输入冻结、源码快照、记录和旧交付完整性核验 |

核心范围：总事件最多 5；新协调批次 1–3 个提案；固定节点、精确有理数；宿主只用可精确表示的小整数。缓存单条 SAFE 证书，命中仍检查全局上下文和外部历史。独立参照复用旧的独立纯解释器，候选复用旧的候选核；二者的计算路径分开，序列化工具共用。

## 已保存结果

全部结果位于 [本轮结果目录](../../results/reuse-coordination-v1/2026-11-25/)。每个子运行保存输入哈希、运行前源码快照和逐例记录。

| 子目录 | 结果与口径 |
|---|---|
| [initial](../../results/reuse-coordination-v1/2026-11-25/initial/summary.json) | 1,236 旧组重验；256 新结构历史组；547 次相关变形中 192 次证书命中；48 次错误契约拒绝；5 个协调案例中 2 个可排序、3 个无解 |
| [targeted-invalidation](../../results/reuse-coordination-v1/2026-11-25/targeted-invalidation/summary.json) | 另列 12 个定向回归，全部按要求失效重算 |
| [protocol-initial](../../results/reuse-coordination-v1/2026-11-25/protocol-initial/summary.json) | 9 个测试方法通过；5 条轨迹中 2 提交、3 保留未提交 |
| [benchmark-isolated](../../results/reuse-coordination-v1/2026-11-25/benchmark-isolated/summary.json) | 216 个计时样本；完全重复请求中普通缓存更快；外部历史变化时证书能保留命中 |
| [host-isolated](../../results/reuse-coordination-v1/2026-11-25/host-isolated/summary.json) | 两版各三客户端，共 48 次客户端核对、78 次原生提交步骤核对、48 个 blend；4 个场景／版本对按预期不提交 |
| [delivery-verification.json](../../results/reuse-coordination-v1/2026-11-25/delivery-verification.json) | 源码／输入／记录／文档链接／旧交付哈希核验；不是再次执行主实验 |

192 次命中包括完全重复 48、外部初值变形 48、追加外部历史 96；不能当作真实用户命中率。256 新组中 117 SAFE、73 CONFLICT、66 INVALID，支持范围内的有效兼容性比较为 190 组。

## 复现命令

在项目根目录使用 Python 3.12（本次 bundled Python 为 3.12.14），纯 Python 实验只用标准库和项目已有模块。PowerShell 示例：

```powershell
$researchPython = 'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe'
& $researchPython -X utf8 experiments/reuse-coordination-v1/validate.py --run-id repeat-primary-01
& $researchPython -X utf8 experiments/reuse-coordination-v1/targeted_cache.py --run-id repeat-invalidation-01
& $researchPython -X utf8 experiments/reuse-coordination-v1/protocol_run.py --run-id repeat-protocol-01
& $researchPython -X utf8 experiments/reuse-coordination-v1/benchmark.py --run-id repeat-benchmark-01
& $researchPython -X utf8 experiments/reuse-coordination-v1/host_run.py --run-id repeat-host-01
& $researchPython -X utf8 experiments/reuse-coordination-v1/audit_delivery.py
```

每个 run-id 必须全新；已有目录会拒绝覆盖。计时单独运行，避免与宿主或其他本项目实验并行。最后一条审查本次固定交付目录，不自动把新重跑纳入原成绩。

宿主脚本固定读取 `D:/Blender/blender-4.5.15-windows-x64/blender.exe` 与 `D:/Blender/blender-5.2.3-windows-x64/blender.exe`。它创建后台进程、独立配置、临时本机 TCP 端口和新场景，结束后关闭自身服务与进程；不连接用户当前 GUI 场景。原生 driver 辅助函数来自冻结的 SR2 适配器，决策逻辑使用本轮接口。应用消息的乱序由测试服务端注入，不表示 TCP 自身乱序。

## 后续验收

先补连通场景、频繁失效和多轮本地未确认链负载，仍以独立参照核对命中；再在同一语义下补通用增量／锁／排序强基线。扩大 5 事件上限前要设计历史保存与复杂度政策。正式插件接入还需一般操作捕获、持续会话、持久化与崩溃恢复；本轮结果不能冒称这些均已完成。
