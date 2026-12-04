# Craft Anything 与三个 Blender 插件：源码对照学习

日期：2026-11-09。研究目标是理解三个开源插件的同步和冲突机制，为后续 Blender 协作插件的算法设计建立可核查基线。

## 1. 这次实际使用了什么

[Craft Anything](../../tools/craft-anything/README.md) 0.5.0 已安装在工作区。其 CLI 已成功运行；临时 MCP 服务也完成了初始化和一次 `app_source_import` 调用，原始结果在 [mcp-meerkat.json](../../results/craft-anything/2026-11-09/mcp-meerkat.json)。图形界面和外部 AI 构建流程尚未实测。

工具检查实际做了两轮。第一轮 17 次调用中，Multiuser 目录因默认单文件 4 MiB 限制跳过 3 个较大的文档 GIF，结果标记为 partial。第二轮把单文件上限提高到 32 MiB，重新完成 17 次调用，见 [复跑清单](../../results/craft-anything/verified-rerun/manifest.json)：

1. 3 个插件目录及 Multiuser 自带 replication 源码，共 4 次源码导入。
2. 对上一轮从可读 `.py` 源码生成的 12 个 `.pyc` 做元数据检查。
3. 检查原始 replication wheel，得到 19 个归档成员。

第二轮工具报告的目录扫描在其过滤规则和设定限额内完成：Mixer 205 个文件、Meerkat 68 个、Multiuser 192 个、replication 19 个。它默认跳过隐藏文件并遵守 `.gitignore`；所以数量少于仓库跟踪文件总数，不意味着源仓库缺失文件。与上轮 Git 跟踪文件清单交叉核对，三个插件中被本轮纳入的 **465 个文件哈希全部一致**。

对于同一组 12 个生成的 `.pyc`，Craft Anything 与上轮 REA 返回的代码对象数量和限定名称集合逐一一致。这是两个解析器对这些元数据的交叉核对，不证明函数语义或算法正确。

最重要的限制是：源码导入结果明确显示每个目录 **0 script(s) analysed**。Craft Anything 对这些 Python/Rust 文件读取并计算哈希、标识语言，但 0.5.0 的源码函数/依赖语义分析只覆盖它支持的 JavaScript/TypeScript 路径。Python 字节码工具列出代码对象、名称和常量，明确表示没有解码字节码指令。因此，以下算法解释来自对原源码的继续追踪与受控实验，不是由 Craft 自动理解得出的。

本轮又利用 Craft 检查了 Meerkat **仓库实际跟踪的 22 个 Python 3.11 `.pyc`**，并对能编译的当前源码生成比较副本，详见第 5 节。这些原始 `.pyc` 不属于前述 12 个上轮自生成副本。

## 2. 三条完整同步链

### Mixer：数据块代理和递归属性差分

```text
Blender depsgraph 通知
  → handlers_generic.send_scene_data_to_server
  → BpyBlendDiff：创建 / 删除 / 改名
  → BpyDataProxy + StructProxy：被允许同步的属性差分
  → Room：保存部分历史并向其他客户端转发
  → 远端代理更新 Blender 数据
```

阅读起点：[handlers_generic.py](../../references/plugins/mixer/mixer/handlers_generic.py)、[struct_proxy.py](../../references/plugins/mixer/mixer/blender_data/struct_proxy.py)、[server.py](../../references/plugins/mixer/mixer/broadcaster/apps/server.py)。固定源码提交 `5f6edaf971f6f5dc9fa976b1f4181bdf982aa482`。

代理是上一轮可序列化状态的镜像。`StructProxy._diff` 比较允许同步的属性，构造 Addition、Deletion、Update 或 Replace 等差分。报文中可以只含变化字段，但生成差分时仍需读取和比较相应字段；“包小”不自动代表“计算量只与改变字段数有关”。

身份方面 Mixer 使用数据块 UUID；延迟引用处理把尚未创建的目标先登记，之后再修复引用。冲突方面，它有明确的同名创建与并发改名处理。上轮真实 Blender 数据探针曾验证冲突改名使用 `_mixer_rename_conflict_{uuid}` 的分支；不能简单说 Mixer 没有冲突处理。

### Meerkat：对象快照和服务器转发

```text
定时读取对象 location / rotation / scale
  → 和本地缓存比较
  → Python WebSocket 发完整 TRS
  → Rust 服务端更新会话对象表并广播
  → Python 接收队列 / Blender 定时器应用远端状态
```

阅读起点：[event_handlers.py](../../references/plugins/meerkat/blender_plugin/event_handlers.py)、[websocket_client.py](../../references/plugins/meerkat/blender_plugin/websocket_client.py)、[Rust update_transform.rs](../../references/plugins/meerkat/backend/meerkat-server/src/handlers/update_transform.rs)。固定源码提交 `740d6087bacad3e2704bc4b61d53e7137a3ece67`。

它以对象 UUID 对应副本。变换定时器约每 0.033 秒比较缓存；发现变化后发送整个位置、旋转、缩放状态。服务端在对象表锁内覆盖 transform，然后广播；客户端收到自己发出的更新就忽略。时间戳字段的存在不代表它实现了因果版本向量或 P13 的上下文匹配。

这条链简单易读，适合先学“怎么把本地 Blender 对象变化传到另一端”。它的支持范围是有限的对象级场景同步；不应把不支持的依赖或网格拓扑操作记成某个算法的检测失败。

### Multiuser：数据块复制、差分与依赖锁

```text
Blender depsgraph 通知
  → handlers.on_scene_update
  → 类型适配 dump + DeepDiff / Delta
  → replication commit / push → 服务端转发
  → FETCHED 节点 → ApplyTimer → Blender 数据

选择集变化 → porcelain.lock / unlock → 声明的依赖闭包 → Right 权限消息
```

阅读起点：[handlers.py](../../references/plugins/multi-user/multi_user/handlers.py)、[bl_object.py](../../references/plugins/multi-user/multi_user/bl_types/bl_object.py)、[timers.py](../../references/plugins/multi-user/multi_user/timers.py)、[replication/porcelain.py](../../references/dependencies/replication-0.10.3/replication/porcelain.py)。固定源码提交 `74c20b5cbc7a89b80fc55fcc28dbc4b78745a169`。

它用 UUID 和 Node 保存数据块、序列化数据、依赖与 owner。对象适配器先比较顶层字段，再对变化分支做 DeepDiff。选择对象可触发依赖闭包加锁；这是一种已有的冲突预防，不是简单的“无冲突处理”。

要注意复制依赖和求值依赖的区别：上轮真实 Blender 数据探针中，父对象和共享 Mesh 被 `resolve_deps` 列出，但测试中的 Copy Location 目标和驱动器变量目标没有被列出，尽管它们影响实际求值。

## 3. 三个新对照实验

脚本 [compare_probes.py](compare_probes.py) 从固定上游源码提取真实函数体或直接导入原复制库，给它们受控输入。Blender 4.5.15 和 5.2.3 均得到 3/3 个预期观察，分别保存为 [4.5.15 结果](../../results/craft-anything/2026-11-09/comparison-4.5.15.json) 和 [5.2.3 结果](../../results/craft-anything/2026-11-09/comparison-5.2.3.json)。这不是 Craft 自己产生的结果，也不是完整双客户端网络测试。

### 实验 A：Mixer 的整批回声抑制

给原 `send_scene_data_to_server` 一个模拟 depsgraph 批次，其中包含一个本地编辑；当 `skip_next_depsgraph_update=True` 且没有待处理测试更新时，该次调用清除标记并直接返回，没有调用发送函数。对照组下一次不设置该标记，则进入差分并调用发送路径。

可学到：**防止远端操作回送**需要识别来源和批次边界。如果一个回调同时包含远端与本地变化，跳过整个回调可能影响本地变化的及时捕获。这里仅验证构造输入下的一次函数调用；真实 Blender 是否产生这种混合批次、后续是否重发，仍需实机调度实验。

### 实验 B：Meerkat 不同轴的并发编辑

两个副本初始位置都是 `(0,0,0)`。A 只改 X，得到 `(1,0,0)`；B 只改 Y，得到 `(0,2,0)`。两端都已先本地写入，再按 A、B 的顺序模拟接收原处理函数：

```text
A 最终位置 = (0,2,0)
B 最终位置 = (1,0,0)
两端缓存都与各自位置一致，比较函数不会因缓存差异主动重发
```

对于这个无父级、无约束的教学场景，若设计目标是保留两个独立的轴向赋值，期望可以是 `(1,2,0)`；但当前报文携带完整 TRS，接收者还会忽略自己的事件。实验仅模拟一组消息调度，没有运行 Rust 服务端。它说明**消息粒度和回声策略如何影响独立修改保留**，不构成对所有场景的最终收敛结论。

### 实验 C：Multiuser 遇到已被占有的共享依赖

测试图中 `object → mesh`。调用真实 `porcelain.lock` 与 `Repository.assert_modification_rights`，只拦截最终发送的 Right 命令：

```text
mesh 当前归 Bob：给 Alice 的请求列表只有 [object]
mesh 当前为 COMMON：请求列表为 [object, mesh]
```

原函数遇到无修改权限的依赖就跳过，再发送其余目标的权限消息。实验只看到**客户端准备发送的命令**，没有模拟服务端仲裁、用户选择或真实并发。它提醒我们不能把该代码直接理解为“所有依赖都原子拿到锁，才允许编辑”。

## 4. 按研究问题对照

- **身份**：Mixer 使用数据块 UUID 与代理；Meerkat 用对象 `meerkat_id` 映射；Multiuser 用 replication Node 的 UUID。这三者都是工程身份手段，不等于 CoMaya 的 LI–GI 维护算法。
- **捕获**：Mixer、Multiuser 主要依据 Blender 更新通知再检查/序列化；Meerkat 定时轮询对象状态。更新通知本身不能完整告诉我们用户意图与操作生成时的因果上下文。
- **传输内容**：Mixer 发送过滤后的属性代理差分；Meerkat 在变换更新中发送完整 TRS；Multiuser 可发送 Node 或 DeepDiff Delta。三者的消息都不能仅凭“有差分/时间戳”被称为 P13 的操作上下文。
- **预防与处置**：Mixer 有名称冲突处理；Meerkat 的选择主要用于用户状态展示；Multiuser 有对象所有权和依赖相关锁。它们保护的对象和边界不同，不适合仅用“有锁/无锁”打分。
- **依赖**：Multiuser 有显式复制依赖，但声明范围受类型适配器约束；Mixer 有数据块引用和延迟修复；Meerkat 的对象消息不是完整 Blender 求值依赖图。引用能够被同步，不等于该关系已被用于历史语义冲突判断。
- **工程状态**：Mixer 已归档；Meerkat 上游标注 alpha；Multiuser manifest 0.8.2。版本、功能覆盖和运行环境都不同，任何性能结论都需要在共同支持的负载下实测。

## 5. Meerkat：仓库中的 `.pyc` 与当前源码

Git 仓库跟踪了 22 个 `.cpython-311.pyc`：9 个插件模块、13 个测试模块。Craft 检查了这 22 个原始字节码，并在当前 Python 3.11.15 下为能编译的源码生成比较副本。结果为 **22 个原始文件、21 对可比较副本、1 个源码编译错误**；证据见 [comparison.json](../../results/craft-anything/2026-11-09/meerkat-pyc-comparison-final/comparison.json) 以及同目录的每个 Craft 输出。

几个可直接复查的例子：

- 原 `event_handlers.cpython-311.pyc` 有 33 个代码对象；当前 `event_handlers.py` 生成的副本有 52 个。当前副本包含 `detect_and_send_creations` 等原字节码结果中没有的名称。
- 原与当前生成的 `operators` 都是 28 个代码对象，但名称集合不同：例如原结果包含多个 `MEERKAT_OT_add_*`，当前结果包含 `MEERKAT_OT_create_session` 等。相同数量不代表同一实现。
- 原 `websocket_client` 有 8 个代码对象，当前源码生成的副本有 12 个。
- 当前 [test_reconnect.py](../../references/plugins/meerkat/blender_plugin/tests/test_reconnect.py) 在 Python 3.11.15 和 3.13.13 下都在第 117 行报告 `unterminated string literal`。该文件开头说明重连测试被禁用，但语法编译发生在是否执行测试之前。本轮没有运行完整的上游测试套件，也没有修改上游文件。

原 `.pyc` 使用时间戳头而不是源码哈希；头中的源码长度不能单独证明文件内容一致，LF/CRLF 换行也会改变长度。比较脚本同时记录 Git 字节、LF 和 CRLF 的长度。对 `event_handlers`，原头记录 21,253 字节，当前 Git 源码为 34,684 字节，即使转为 CRLF 为 35,680 字节也不同；代码对象名称和数量也存在差异。

这说明**仓库跟踪的字节码与当前源码存在版本差异证据**。它并不说明 Blender 实际加载了旧 `.pyc`：运行时会按 Python 版本和缓存校验规则选择或重新编译，发布包还可能排除这些文件，均需另行观察。也不能用旧 `.pyc` 的存在断言当前源码的所有测试或插件功能都失败。

## 6. 对我们自己插件的启发

下一步算法设计可以从三个问题入手：

1. **记录操作上下文**：给操作稳定 ID、对象身份、属性路径、基准版本与来源标记；区别用户编辑、远端重放和 Blender 依赖求值。
2. **定义语义依赖**：在限定操作范围中，区分复制时需要的资源引用和求值时真正依赖的属性。用约束与驱动器目标构造明确正反例。
3. **比较历史图与当前图**：关系改变前后，同一操作看到的依赖可能不同。与仅检查当前图、整对象依赖锁和历史快照参照分别比较漏检、误报与独立编辑保留率。

这是可检验的研究方向，**不是已实现的新算法或已证实的论文创新**。不应只修补某个现有插件的 bug，就宣称完成算法论文。更完整的基线与消融步骤见 [算法研究与推进步骤](../source-review/algorithm-research.md)。

Craft Anything 支持由编码助手执行 Study → Build → Check → Refine；本轮用户要求的是再次分析和对比学习，因此没有让它自动构建三个插件副本，也没有启动外部 AI 构建或付费请求。以后确定自有插件的操作范围、评估标准和构建环境后，可以把它的重建流程用于受控原型，再用本项目的独立实验验收。

## 7. 本机复跑

在项目根目录的 PowerShell 中，选择一个不存在的新结果目录：

```powershell
Set-Location 'C:\Users\control\Desktop\Blender-Plugin-project'
.\tools\craft-anything\craft.ps1 --version
& 'D:\Blender\blender-4.5.15-windows-x64\4.5\python\bin\python.exe' `
  'study\craft-analysis\run_craft.py' 'results\craft-anything\my-rerun'
& 'D:\Blender\blender-4.5.15-windows-x64\4.5\python\bin\python.exe' `
  'study\craft-analysis\inspect_meerkat_pyc.py' 'results\craft-anything\my-pyc-rerun'
```

复跑三项函数对照（在新后台 Blender、出厂场景中执行）：

```powershell
& 'D:\Blender\blender-4.5.15-windows-x64\blender.exe' `
  --background --factory-startup --python-exit-code 1 `
  --python 'study\craft-analysis\compare_probes.py' -- 'results\craft-anything\my-probes.json'
```

源码导入、生成 `.pyc`、原始字节码与行为探针各自的 SHA-256、工具版本和局限均写入对应 JSON。三个上游插件仓库和 Craft Anything 源码仓库没有被本轮修改。
