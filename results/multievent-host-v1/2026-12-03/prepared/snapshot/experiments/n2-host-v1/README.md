# NH1 精简 N2 宿主实验

本阶段把 PO1 中有实际使用机会的精简 N2 接到隔离的封闭批次研究服务端；核心算法和日常插件保持不变。运行前固定方案见 [PROTOCOL.md](PROTOCOL.md)。

先用独立解释器和无剪枝边集枚举预检，再启动三个独立 Blender 客户端。复用原生适配器及只读重开脚本；客户端副本的有限修改见 [peer-origin.diff](peer-origin.diff)。修改支持零引导历史、显式返回初态对象身份、可选过期 READY、保留拒绝操作的结束回执。

在项目根目录使用能导入既有固定 Z3 依赖的 Python。命令中的阶段名必须未使用，禁止覆盖旧运行：

```powershell
python experiments/n2-host-v1/nh_common.py prepared
python experiments/n2-host-v1/nh_host.py native prepared
python experiments/n2-host-v1/nh_audit.py
```

Python 路径、算法源码、前阶段回执、输入、两个 Blender 可执行文件摘要均写入每个阶段的 plan.lock.json。复现应在独立副本中或使用新阶段名；审查默认只读，首次交付封存才使用 `nh_audit.py --seal`。

输出位于 `results/n2-host-v1/2026-12-03/`。报告为 [本轮研究记录](../../study/research-progress-2026-12-03-n2-host.md)。本轮不计时排名，不宣称长会话、持久化恢复、任意浮点/网格编辑或创新已成立。
