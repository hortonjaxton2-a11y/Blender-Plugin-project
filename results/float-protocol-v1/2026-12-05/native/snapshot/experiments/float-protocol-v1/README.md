# FP2：FP1 数值/映射守卫与 TA1 预算边界接入双版本 Blender 隔离宿主协议

本目录包含 `FP2` 阶段冻结子契约、实验协议、逐步误差包络核验模块、对接 `TA1` 保守预算包装器的三阶段协议状态机、拒绝→重提关联日志、双版本 Blender（`4.5.15 LTS` / `5.2.3 LTS`）三客户端隔离宿主与只读场景重开核验脚本。

## 目录结构

- [CONTRACT.md](CONTRACT.md)：`HC2-M1-FP2-rational-guarded-host-v1` 子契约（精确有理数信封、有理意图 vs. 二进量化冻结、三处映射检查点、逐步数值保护带、四类互斥处置原因与重提关联规则）
- [PROTOCOL.md](PROTOCOL.md)：7 项多轮正反对照场景矩阵、网络异常注入点与适用边界声明
- `fp2_guard.py`：逐步（含全部中间提交态）`FP1` 误差包络与 `select` 分支保护带计算器，及不导入候选模块的独立清洁室核验器
- `fp2_common.py`：对接 [guarded.py](../me1-theory-audit-v1/guarded.py) 的协议会话、三检查点 `GuardedRound`、`DispositionLog` 重提关联日志及纯 Python 预检入口（`prepared` 阶段）
- `fp2_peer.py`：隔离后台 Blender 客户端（支持精确 `Fraction` 编解码、`identity / default` 驱动映射创建与实时 FCurve/modifier 检查、绑定轮摘要的新鲜 `mapping_attestation`）
- `fp2_reopen.py`：全新 `--factory-startup` 进程只读重开 `.blend` 场景核验器（逐文件核对 `binary32` 值、精确误差上界 $\le 10^{-5}$、分支、无映射状态及文件 SHA-256）
- `fp2_host.py`：双版本三客户端 localhost TCP 故障注入编排与重开入口（`native` 阶段）
- `fp2_audit.py`：只读重建统计、核验全部 324 份 `.blend` 文件哈希及 `rev62` 交接回执继承链，并生成/复核交付回执

## 只读复核命令

```powershell
$ProjectPython = 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe'
& $ProjectPython -B -X utf8 experiments/float-protocol-v1/fp2_audit.py
```

## 结果与报告入口

- 阶段报告：[research-progress-2026-12-05-float-protocol.md](../../study/research-progress-2026-12-05-float-protocol.md)
- 预检汇总：[summary.json](../../results/float-protocol-v1/2026-12-05/prepared/summary.json)
- 原生宿主与重开汇总：[summary.json](../../results/float-protocol-v1/2026-12-05/native/summary.json)
- 交付核验回执：[delivery-verification.json](../../results/float-protocol-v1/2026-12-05/delivery-verification.json)
