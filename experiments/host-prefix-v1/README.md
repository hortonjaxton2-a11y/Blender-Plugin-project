# PC1 的跨轮 Blender 验证

2026-11-26，对应 P8 的限定宿主交付。两版 Blender、三个隔离客户端、同一场景连续两轮编辑；对照原入口组合与 PC1。另有三个纯 Python 新增事件见证，独立计数。

先读 [本轮报告](../../study/research-progress-2026-11-26-native-prefix.md)，再读 [宿主冻结方案](PROTOCOL.md) 和 [新增事件探针方案](EXTENSION_PROBE.md)。

## 文件

| 文件 | 职责 |
|---|---|
| [scenarios.py](scenarios.py) | 七个固定整数域案例及预期阶段／命中 |
| [prepare.py](prepare.py) | 原协议／PC1 的纯 Python 预检、独立重放、宿主预期输入 |
| [peer.py](peer.py) | 原生预览／捕获、跨轮保留 pending、逐提交应用、重连与 .blend 保存 |
| [host_run.py](host_run.py) | 临时 TCP、六个隔离后台进程、两轮原协议驱动、独立参照及资源回收 |
| [extension_probe.py](extension_probe.py) | 相同场景／不同生成历史，以及 SAFE 但派生值变化的三个见证 |
| [evidence.py](evidence.py)、[audit_delivery.py](audit_delivery.py) | 输入冻结、源码快照和交付核验 |

复用上一阶段 [Session 适配](../protocol-reuse-v1/runtime.py) 与冻结的 [原生 driver 辅助函数](../reuse-coordination-v1/host_client.py)。原算法、原协议、旧宿主脚本和日常插件不改。客户端只在每个案例开始创建场景，两轮之间保持对象指针；PREPARE 可恢复同一批对象的已确认状态，未确认消息继续保留。

## 已交付结果

入口：[结果目录](../../results/host-prefix-v1/2026-11-26/)、[最终核验](../../results/host-prefix-v1/2026-11-26/delivery-verification.json)。

| 运行 | 结果 |
|---|---|
| [prepared](../../results/host-prefix-v1/2026-11-26/prepared/summary.json) | 7 案例、14 模式对、58 次判定对照通过；只是预检 |
| [native](../../results/host-prefix-v1/2026-11-26/native/summary.json) | 28 案例／模式／版本对、56 轮、168 客户端轮次检查 |
| 原生步骤 | 两条初始结构历史共 168 次原生重放；另 240 次新增提交，分开计数 |
| 真实调用 | 116 次实际判定与独立参照一致；PC1 初始化命中 10 次 |
| 故障与连续性 | 8 次真实 TCP 重连；52 轮提交、4 轮按计划中止；超时载荷重发、缓存丢失回退 |
| 本地文件 | 168 个 .blend 场景快照及完整客户端／服务端 JSON 日志 |
| [extension-witness](../../results/host-prefix-v1/2026-11-26/extension-witness/summary.json) | 三个纯 Python 见证、六次旧／新查询；不计入宿主结果 |

运行时版本确认为 4.5.15 LTS、5.2.3 LTS；六进程退出 0，无强制终止。cleanup 的 connect_ex 返回 10035 只表示连接探测未成功，不能单凭它证明没有监听；已补 [Windows 监听表核验](../../results/host-prefix-v1/2026-11-26/native/resource-check.json)，两个本轮端口均无 LISTEN。此为当时的资源检查，不表示其它程序状态。

每轮核对了实际求值、driver 来源／表达式、revision、pending 全载荷与对象身份。2026-11-27 收尾时发现原文件头断言不适用于两版输出：4.5.15 的 84 份以 BLENDER 开头，5.2.3 的 84 份以 28b52ffd 开头。保留原审查与诊断后，用各自版本只读重开全部 168 份，位置、driver 来源／表达式和文件哈希均匹配；见 [重开检查](../../results/host-prefix-v1/2026-11-26/reopened-host/summary.json)。pending 的连续性由进程内与日志证明，不宣称可从 .blend 恢复未确认操作或支持崩溃持久化。首次重开在沙箱内退出 0xC0000022，记录保留于 reopened；经获准在隔离后台运行后两进程正常退出，未重跑主实验。

## 复现

工作目录为项目根目录。纯 Python 只用标准库；原生辅助逻辑由各 Blender 自带 Python 执行。以下新 run-id 不会覆盖现有结果；再次运行须更换后缀。

```powershell
$researchPython = 'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1123-915-0_26.1123.915.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe'
& $researchPython -X utf8 experiments/host-prefix-v1/prepare.py --run-id repeat-prepared-01
& $researchPython -X utf8 experiments/host-prefix-v1/host_run.py --run-id repeat-native-01 --preflight repeat-prepared-01
& $researchPython -X utf8 experiments/host-prefix-v1/extension_probe.py --run-id repeat-extension-01 --preflight repeat-prepared-01
& $researchPython -X utf8 experiments/host-prefix-v1/reopen.py --run-id repeat-readback-01
& $researchPython -X utf8 experiments/host-prefix-v1/audit_delivery.py
```

最后一条审查本次固定交付，不把新复跑并入原数据。预检与宿主运行之间不得修改已冻结源码；变更后另建预检。host_run 固定读取 `D:/Blender/blender-4.5.15-windows-x64/blender.exe` 与 `D:/Blender/blender-5.2.3-windows-x64/blender.exe`，每次读取真实版本／哈希，使用隔离 profile、`--background --factory-startup` 与临时本机端口。结束回收自身进程和连接，不连接用户 GUI 场景。

宿主检查一次完整通过，没有删除／拼接失败样本。这里没有比较网络延迟或宿主性能，也没有扩大五事件上限。新增事件探针遵循当前较强 HC1-S1 显式效果契约，其绑定接管边界仍需与用户期望的正常联动核对；不能把契约特有的 CONFLICT 直接叫作产品必须拒绝的冲突。
