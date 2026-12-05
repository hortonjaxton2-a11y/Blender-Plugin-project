# CoDesign 0.2 · Blender 依赖语义协同建模实验室

第二版可安装研究原型插件（`v0.2.0`，契约 `CoDesign-0.2-HC2-M1-FP2-Undo-v1`，2026-12-05）。
本目录与打包产物 `dist/CoDesign-0.2.0.zip` 为独立新建实现，初版 `plugin/` 与 `dist/CoDesign-0.1.0.zip` 原封不动保留作为历史基线。

已在真实异构跨版本 **Blender 4.5.15 LTS + Blender 5.2.3 LTS 三客户端同一房间**下完成 ZIP 安装、原生简单脚本驱动求值、批次偏序协调、浮点与映射保护带拦截、重提关联链审计、受限协同撤销及只读 `.blend` 重开验证。

## 相较 CoDesign 0.1 的核心能力升级

1. **原生无映射参数化驱动（1–2 输入 `affine` + 条件阈值 `select`）**
   - 直接生成 Blender 原生 `location.x` 简单脚本驱动（`is_simple_expression == True`），支持精确分式权重/偏移/阈值（如 `1/3`、`2/7`）与线上 `$q` 无损有理数传输；
   - 自动清空新建驱动在 `4.5.15` 下的默认 `GENERATOR` 修改器与在 `5.2.3` 下的默认两点 `BEZIER` 关键帧曲线，并在提交/连接/落盘三处校验 `identity` 无映射前提（违例精确归类为 `UNSUPPORTED_FCURVE`）。
2. **双层历史上下文摘要与见证引导偏序协调（`HC2-M1` + `cegar_plan`）**
   - 内置不可变提交前缀状态检查点（`IS1` 记忆化，保留 128 版本窗口）与纯 Python 坍缩线性型传播 `poly_summary`，**零外部依赖开箱即用**；
   - 若运行环境配置了可选 `z3`（或通过 `--z3-path` / 面板“可选 Z3 路径”设置 `CODESIGN_Z3_PATH`），自动启用单状态序理想精确求解器 `exact_summary` 完备兜底；未启用 Z3 时遇耦合多写抵消守卫诚实返回 `BUDGET_UNKNOWN`，绝不伪造无解或误放行；
   - 开启“批次暂存模式”后，支持单客户端连续链式 `parent` 编辑与多客户端提案联合偏序协调（例如并发自由赋值与同值有理绑定接管自动推导唯一协调边 `u -> b`）。
3. **逐步 `binary32` 误差包络与 `select` 分支保护带（`FP1/FP2`）**
   - 对每一步（含批次中间状态）计算精确有理值与 `binary64 -> binary32` 传播误差上界，拦截阈值保护带违例（`|V_c - tau| <= E_c + |float(tau) - tau|`，含等值边界）及超 `1e-5` 误差状态（`NUMERIC_GUARD`），消除跨宿主分支翻转与静默精度漂移。
4. **反事实后缀重放等价的受限协同撤销（Restricted Collaborative Undo）**
   - 允许用户对本人历史已提交版本 $r$ 发起精确协同撤销：服务端从不可变快照 $S_{r-1}$ 反事实重放后续已提交后缀 $e_{r+1}, \dots, e_n$，验证无属性覆盖、无下游同值接管前提破坏、无显式冻结值失配且满足数值保护带后，原子生成补偿提交并广播；不安全撤销精准返回 `UNDO_CONFLICT` 及阻断版本见证。
5. **同架构三策略对照开关（`hc2_v02 / rw_v01 / object_lock`）与重提关联链审计**
   - 服务端原生内置 `hc2_v02`、`rw_v01`（`v0.1` 历史读写集基线）与 `object_lock`（对象/连通依赖分量锁基线），便于公平 A/B 实验；
   - 每次拒绝后重提自动分配新操作 ID 并记录完整关联链 `original_id -> category/certificate -> resubmitted_id -> final_committed_revision`。

## 快速体验与安装

### 1. 一键双窗口演示
双击本目录 **[启动双客户端演示-v0.2.cmd](启动双客户端演示-v0.2.cmd)**（默认调用 `D:\Blender\blender-5.2.3-windows-x64\blender.exe`），自动在隔离配置下安装 `dist/CoDesign-0.2.0.zip` 并构建五对象示例场景（双源 `SourceA / SourceB`、双输入仿射 `AffineMix`、条件选择 `SelectGate` 与独立网格 `FreeCube`）。也可在命令行指定异构双版本窗口：

```powershell
& 'D:/Blender/blender-5.2.3-windows-x64/5.2/python/bin/python.exe' -B -X utf8 plugin-v0.2/scripts/launch_demo.py `
  --blender 'D:/Blender/blender-4.5.15-windows-x64/blender.exe' `
  --blender-b 'D:/Blender/blender-5.2.3-windows-x64/blender.exe'
```

### 2. 手动安装到 Blender
1. Blender → 编辑 → 偏好设置 → 插件 → 右上角菜单 → 从磁盘安装，选择 `dist/CoDesign-0.2.0.zip`；启用 **CoDesign 0.2 · 依赖语义协同建模实验室**。
2. 在 3D 视图按 `N` 打开右侧 **CoDesign 0.2** 面板，设置用户名、端口、策略（默认 `HC2 v0.2`），点击“启动本机服务”后再点击“连接”。其他窗口填写相同端口与连接口令即可加入。

## 支持范围与诚实边界声明

- **支持对象结构**：独立、无父子层级（`obj.parent is None`）、无修改器/约束/形态键、无 Action/NLA 关键帧轨道、XYZ 欧拉旋转、无增量变换的单用户网格，以及由本插件管理的 `location.x` 原生简单脚本驱动（1–2 源仿射与 `select`）。
- **明确未纳入范围**：父子层级矩阵传播、骨骼蒙皮、Geometry Nodes、任意自定义 Python 驱动、顶点级拓扑合并、跨机公网 TLS/权限控制及任意全局无限制历史改写。
- **容量与预算边界**：单会话上限 **64 个共享对象、总计 5000 顶点、单帧消息 2 MiB、8 个在线客户端、128 版本历史窗口**。

## 复跑打包与双版本异构集成验证

在项目根目录执行：

```powershell
$py = 'C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe'
& $py -B -X utf8 plugin-v0.2/scripts/package.py
& $py -B -X utf8 plugin-v0.2/tests/test_core_v2.py
& $py -B -X utf8 plugin-v0.2/tests/integration_v2.py
```

核心算法契约与受限协同撤销定义详见 [ALGORITHM.md](ALGORITHM.md)。
