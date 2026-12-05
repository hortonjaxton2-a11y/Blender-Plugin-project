# AB1：CoDesign 0.2 四档策略保留建模工作负载端到端公平 A/B 评测

本目录在不修改 `plugin/`（`v0.1`）与 `plugin-v0.2/`（`v0.2`）一行代码的前提下，对已封存的 `dist/CoDesign-0.2.0.zip` 执行 `object_lock`、`rw_v01`、`hc2_v02_stdlib`、`hc2_v02_z3` 四档同架构公平对照实验。

## 文件导航

- [PROTOCOL.md](PROTOCOL.md)：预冻结评测契约、6 大建模家族（48 会话 / 240 轮 / 96 撤销探针）与双层统计口径
- `ab1_oracle.py`：不依赖候选规划器的独立全拓扑序 / 序理想真值预言机与暴力反事实撤销预言机
- `ab1_workloads.py`：固定种子 `2026120501` 的 48 组多用户三维参数化协同建模会话与 6 轮真实宿主回放脚本生成器
- `ab1_eval.py`：第一层四档策略精确判定对照、重提恢复闭环与 5 次重复配对耗时评测
- `ab1_blender_ab.py`：第二层 `Blender 4.5.15 LTS + 5.2.3 LTS` 三客户端异构 TCP 四档服务端实机回放与 `24/24` 双向只读 `.blend` 重开核验
- `ab1_audit.py`：`revision 66` 全链路封存回执生成（`--seal`）与只读独立复算审计

## 复跑命令

```powershell
$py = 'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe'
& $py -B -X utf8 experiments/plugin-ab-v1/ab1_eval.py
& $py -B -X utf8 experiments/plugin-ab-v1/ab1_blender_ab.py
& $py -B -X utf8 experiments/plugin-ab-v1/ab1_audit.py
```
