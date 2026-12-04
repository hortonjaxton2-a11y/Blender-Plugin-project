# 使用 REA 对三款 Blender 协同插件的技术分析

日期：2026-11-09。项目目标：理解现有插件的对象身份、更新捕获、差分传输、依赖关系和冲突处理，为后续 Blender 协作插件与算法研究提供基线。

## 1. 这次做了什么

已将 [REA 官方 GitHub 仓库](https://github.com/morluto/rea) 克隆到 [tools/rea/source](../../tools/rea/source)，并在 [tools/rea/runtime](../../tools/rea/runtime) 隔离安装 `rea-agents@6.8.0` 和 Node 24.22.2。完整安装入口、版本与限制见 [REA 安装说明](../../tools/rea/README.md)。

实际调用：

- REA CLI 对三个插件代码目录做了 3 次 `inspect-desktop-application`；对 12 个关键 Python 文件生成的字节码做了 12 次 `inspect-python-pyc`；对 Multiuser 自带的 replication wheel 做了 1 次 `inspect-artifact`。原始输出与输入 SHA-256 保存在 [rea-manifest.json](../../results/rea/2026-11-09/rea-manifest.json) 及相邻 `rea/` 目录。
- 通过临时 stdio MCP 客户端与 REA 6.8.0 完成 `initialize`，实际调用 `inspect_python_pyc`，保存了 [MCP 原始结果](../../results/rea/2026-11-09/mcp-inspect-python-pyc.json)，然后退出服务。没有修改 Codex 的 MCP 注册。
- 在出厂场景启动的 Blender 4.5.15 与 5.2.3 中，分别运行 4 个固定源码函数探针。结果：[4.5.15](../../results/rea/2026-11-09/behavior-4.5.15.json)、[5.2.3](../../results/rea/2026-11-09/behavior-5.2.3.json)，两版均为 4/4 预期观察成立。
- 结合上轮完整的源码路径研究和 14 项探针，对本轮观察进行解释。上轮结果没有被改写，见 [原源码研究入口](../source-review/README.md)。

这些是三种不同证据：REA 的原始输出、对源代码的人工技术分析、独立的 Blender 函数探针。不能将后两者写成 REA 自动得出的算法结论。

## 2. REA 真正提供了什么

三个目录检查分别枚举 108、49、55 个目录项，但报告中 `files_probed=0`、`bytes_read=0`，没有识别出它支持的桌面运行时类型。这里的 `complete-within-scan` 只表示目录扫描在设定限额内完成，**不表示 REA 已经阅读 Python 代码**。原始结果：[Mixer](../../results/rea/2026-11-09/rea/mixer-directory.json)、[Meerkat](../../results/rea/2026-11-09/rea/meerkat-directory.json)、[Multiuser](../../results/rea/2026-11-09/rea/multiuser-directory.json)。

12 个 `.pyc` 是本轮用本机 Python 3.11.15 从已下载、可读的 `.py` 编译出来的检查副本，不是插件发布时自带的字节码。编译时没有 import 或执行插件。REA 对副本返回代码对象、名称表、首行、常量摘要及字节码长度/哈希；它明确说明**没有反编译、反汇编或恢复源代码**。名称表只能帮助定位相关符号，不能单凭它证明调用一定发生或构造完整调用图。

例如：

- [Meerkat event_handlers 检查](../../results/rea/2026-11-09/rea/meerkat-events.json)：52 个代码对象；能够定位 `handle_transform_updated`、`handle_full_state_sync` 等名称。
- [Mixer bpy_data_proxy 检查](../../results/rea/2026-11-09/rea/mixer-data-proxy.json)：55 个代码对象；定位 `BpyDataProxy.rename_datablocks`。
- [Multiuser Object 检查](../../results/rea/2026-11-09/rea/multiuser-object.json)：33 个代码对象；定位 `BlObject.compute_delta` 与 `resolve_deps`。
- [replication 消息类检查](../../results/rea/2026-11-09/rea/replication-messages.json)：36 个代码对象；包含 `Right.execute`。

这些结果的 `coverage=complete` 指 REA 对相应 `.pyc` 的受支持 marshal 格式完成了解析，不代表已理解源码语义。具体分支和后果需要回到 `.py` 核对、测试。

对 [replication wheel](../../results/rea/2026-11-09/rea/replication-wheel.json)，REA 识别为 ZIP，记录原始文件 SHA-256 `4a4097920c199d7a81b97839e92bf77f1407f83cf45871bbb58ed66f5b01dd81`，清单图包含根节点及 19 条成员边。这个结果可用于锁定分析对象；它不证明其中算法正确。本轮未使用 REA 对 Meerkat Rust 源码生成语义调用图，也未编译其 Rust 服务端。

因此，对于本项目已有的开放 Python/Rust 源码，REA 最有用的作用是辅助定位和固定包/字节码证据；算法逆向仍以源码追踪与受控实验为主。若将来只有发布二进制、打包资源或需要支持的行为记录，再根据目标选择 REA 和相应分析引擎。

## 3. Mixer：增量属性同步与名称冲突

源码提交 `5f6edaf971f6f5dc9fa976b1f4181bdf982aa482`。[详细源码讲解](../source-review/mixer.md)。

**正常更新路径。** Blender 的更新处理函数 [send_scene_data_to_server](../../references/plugins/mixer/mixer/handlers_generic.py) 收集更新 ID，比较数据块的创建、删除和名称，并调用 `BpyDataProxy.update`。内部代理以 UUID 查找数据块，用 [StructProxy._diff](../../references/plugins/mixer/mixer/blender_data/struct_proxy.py) 遍历允许同步的属性，把有变化的成员放进 Delta。房间服务保存或压缩部分历史，再将消息发给其他客户端。

**这是什么算法。** 代理保存上一轮状态；下一轮逐属性比较并构造稀疏状态差分。它能减少某些消息中的重复数据，但不自动提供用户操作的历史上下文，也不说明所有 Blender 属性都受支持。网格数组另有批量读取路径。按被扫描字段和数组规模付出的读取/比较代价，不能简单写成与变化字段数成正比。

**本轮新探针：并发改名。** 原 [rename_datablocks](../../references/plugins/mixer/mixer/blender_data/bpy_data_proxy.py) 判断接收消息的旧名字与本地当前名字是否相容。实验中，本地为 `local_name`，收到从 `base_name` 改成 `remote_name` 的远端记录，原函数先改成临时名，再改成 `_mixer_rename_conflict_probe-conflict`，并生成需要传播的改名记录。顺序改名对照则直接得到 `remote_control`，没有产生冲突记录。

实验调用的是原方法函数体，使用 Blender 的真实 Object；代理状态与实际改名适配器由探针提供。它验证这个分支的行为，不等于完整网络会话及所有并发改名都已验证。它也表明，Mixer 不是“完全不处理冲突”：它有针对名称的确定性处理规则。

**对我们有用的部分。** 可借鉴属性适配层、UUID 身份与延迟引用修复。研究上仍要回答：同一对象的两个属性是否独立、相关对象之间的求值依赖是否受影响，以及历史上下文不同时该如何判断。

## 4. Meerkat：对象快照、回声抑制和加入会话

源码提交 `740d6087bacad3e2704bc4b61d53e7137a3ece67`。[详细源码讲解](../source-review/meerkat.md)。

**正常更新路径。** Python 侧定时采样已登记对象，将本地位置、欧拉旋转和缩放与缓存比较。超过阈值时发送完整 TRS 状态。Rust 服务端对会话中的对象表加写锁，用消息里的 transform 覆盖原值，再广播更新事件。Python 客户端通过队列接收，按定时器在 Blender 中应用。

**先前已验证的并发问题。** 两端分别本地写 1 和 2、之后接收两条事件时，各端忽略自己的回送并应用对方事件；原函数级探针得到 A=2、B=1。该实验没有运行真实 Rust 服务或两个插件实例，参见 [先前验证](../source-review/verification.md)。

**本轮新探针：空会话快照。** 原 [handle_full_state_sync](../../references/plugins/meerkat/blender_plugin/event_handlers.py) 的注释说删除受 Meerkat 管理的对象，但实际先遍历 `bpy.data.objects` 并删除。将空快照送给原函数体，在隔离 Blender 的测试中，对象数从 7 变为 0，其中包含一个明确未登记到 Meerkat 的对象；两版 Blender 结果相同。

这是源函数与真实 Blender 数据层面的观察；探针用模拟状态和空快照调用，并未完成真实加入会话。它足以说明：后续连接该版本做实验时，应使用专门的空白测试文件和隔离实例，以免把日常场景作为测试对象。

**对我们有用的部分。** Meerkat 的 WebSocket、接收队列和主线程应用路径便于学习基本协作链路。它同步的是有限对象状态，不能用作任意约束、驱动器或网格拓扑的算法基线；对于不支持的场景，应标为 N/A，而不是计为漏检。

## 5. Multiuser：复制图、所有权与更新批次

源码提交 `74c20b5cbc7a89b80fc55fcc28dbc4b78745a169`；实际读取的复制核心来自项目随附的 `replication-0.10.3` wheel。[详细源码讲解](../source-review/multi-user.md)。

**正常更新路径。** [on_scene_update](../../references/plugins/multi-user/multi_user/handlers.py) 从 Blender depsgraph 获取变化数据块；满足所有权与状态条件后执行 `commit`/`push`。类型适配器把对象序列化为字典，[compute_delta](../../references/plugins/multi-user/multi_user/bl_types/bl_object.py) 先筛顶层变化分支，再交给 DeepDiff。远端收到数据后，由 ApplyTimer 调用 replication 的 apply 写回 Blender。

**冲突预防路径。** 选择变化触发 `lock` 或 `unlock`，普通对象可沿复制依赖图扩展相关数据块，再发送 Right 命令。对象同享 Mesh 时，这种机制可以把共享 Mesh 纳入保护；但图边来自各数据类型手工声明，覆盖范围不等于 Blender 所有求值依赖。

先前探针已经在真实 Blender 对象上验证：测试中的 Copy Location 与 SINGLE_PROP 驱动器目标确实影响求值，但原 `resolve_deps` 没有列出这两个目标；父对象和共享 Mesh 的正对照可以列出。参见 [先前验证](../source-review/verification.md)。

**本轮新探针：混合更新批次。** 原 `on_scene_update` 一旦发现当前批次中含有在 `applied_updates` 中登记的远端 UUID，就清除标记并 `return`。用模拟批次输入 `[远端更新, 本地更新]` 时，本次调用没有对本地更新调用 commit/push；只输入同一本地更新的对照则调用了两者。

这验证了原函数**对该输入的一次处理**，不是证明 Blender 必然会把两类更新合并，也不是证明稍后不会再有通知。接下来的双客户端实验应观察真实 depsgraph 调度、后续通知和最终状态，才能判断完整系统是否丢失本地编辑。

**对我们有用的部分。** Multiuser 兼具 Blender 类型适配、依赖数据结构和会话管理，是最值得优先研究的工程基线；但需要把复制依赖、语义依赖和操作生成时的历史图分开建模。不能把一个数据块闭包锁直接等同于 2013 年论文中的上下文匹配冲突检测。

## 6. 对自己的插件和算法意味着什么

1. **先保证可观察性。** 每个操作记录稳定身份、来源、输入参数、生成上下文与应用结果；把用户编辑、远端回放和依赖求值产生的变化分开。
2. **把两类图分开。** 复制图回答“哪些数据块要重建/传输”；语义图回答“这个属性的值受哪些输入影响”。在限定范围内，约束目标与驱动器输入要进入语义模型。
3. **用历史上下文判断。** 关系被绑定、解绑或改指向后，只查当前图可能与用户操作发生时看到的图不同。这一问题与“当前依赖边有没有漏列”必须分别比较。
4. **冲突规则按操作和属性定义。** 同一对象的名称修改与位置修改可能独立；不同对象也可能通过约束或共享数据产生影响。不能用“是否是同一个对象”或“是否存在任意路径”一刀切。
5. **做公平基线。** 在相同操作集上对比状态覆盖、正确仲裁的对象/依赖锁、当前图检测、历史快照参照和候选增量算法；分别统计漏检、误报、独立编辑保留率、等待时间和存储/计算开销。

上述是研究假设和实验设计方向，不是已完成的算法，也不是已确认的论文创新。进一步的操作定义、历史参照与消融方案见 [算法研究与推进步骤](../source-review/algorithm-research.md)。

## 7. 复跑本轮检查

在 PowerShell 进入项目根目录。REA 的原始输出默认不会覆盖，重跑请指定一个新的结果目录：

```powershell
Set-Location 'C:\Users\control\Desktop\Blender-Plugin-project'
.\tools\rea\rea.ps1 --version
& 'D:\Blender\blender-4.5.15-windows-x64\4.5\python\bin\python.exe' `
  'study\rea-analysis\run_rea.py' 'results\rea\my-rerun'
```

复跑单个真实 MCP 调用（依赖本轮已生成的 `replication-messages.pyc`）：

```powershell
& 'D:\Blender\blender-4.5.15-windows-x64\4.5\python\bin\python.exe' `
  'study\rea-analysis\mcp_smoke.py' 'results\rea\my-mcp-rerun.json'
```

复跑 Blender 行为探针，必须使用新的输出路径。它在新建的后台进程中使用 `--factory-startup`，不会连接日常 Blender 实例：

```powershell
& 'D:\Blender\blender-4.5.15-windows-x64\blender.exe' `
  --background --factory-startup --python-exit-code 1 `
  --python 'study\rea-analysis\behavior_probes.py' -- 'results\rea\my-behavior-rerun.json'
```

脚本、版本与输入哈希只证明这些具体实验；完整的真实双端网络、并发锁仲裁、延迟和丢包实验尚未运行。
