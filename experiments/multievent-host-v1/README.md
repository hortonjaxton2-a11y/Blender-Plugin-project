# MH1：超五事件多轮持续编辑双版本 Blender 三客户端宿主与故障网络验证

本目录包含 `MH1` 阶段冻结协议、隔离服务端协议适配器、双版本 Blender（`4.5.15 LTS` / `5.2.3 LTS`）三客户端多轮 TCP 故障注入驱动与只读审计回执脚本。

## 目录结构

- [PROTOCOL.md](PROTOCOL.md)：6 项连续 3–5 轮任务（最高 `k=15` 提交事件、单轮最高 `p=5` 提案）、网络故障注入矩阵与边界声明
- `mh_common.py`：隔离协议会话适配器（将 `exact_summary` 与 `staged_enum` / `cegar_plan` 接入未改动的 `protocol.Round`）及纯 Python 预检核验入口（`prepared` 阶段）
- `mh_host.py`：双版本 Blender 三客户端后台进程启动、localhost TCP 分片/乱序/重复/断线重连/过期确认/迟到延期注入与 `.blend` 场景只读重开核验入口（`native` 阶段）
- `mh_audit.py`：只读重建统计、核对全部 288 份 `.blend` 文件哈希及前序 `ME1` 全部非可变产物哈希，并生成/复核交付回执

客户端与重开脚本直接复用前序冻结的 [peer.py](../n2-host-v1/peer.py) 与 [reopen_peer.py](../host-prefix-v1/reopen_peer.py)（零字节改动）。

## 只读复核命令

```powershell
& 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe' -X utf8 experiments/multievent-host-v1/mh_audit.py
```

## 结果与报告入口

- 阶段报告：[research-progress-2026-12-03-multievent-host.md](../../study/research-progress-2026-12-03-multievent-host.md)
- 预检汇总：[summary.json](../../results/multievent-host-v1/2026-12-03/prepared/summary.json)
- 原生宿主与重开汇总：[summary.json](../../results/multievent-host-v1/2026-12-03/native/summary.json)
- 交付核验回执：[delivery-verification.json](../../results/multievent-host-v1/2026-12-03/delivery-verification.json)
