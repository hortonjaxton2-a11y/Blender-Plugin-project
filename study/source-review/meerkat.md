# Meerkat：最短的对象同步链路与并发见证

固定提交：`740d6087bacad3e2704bc4b61d53e7137a3ece67`。源码：[references/plugins/meerkat](../../references/plugins/meerkat)。README 定位为 alpha、对象层协作，不应把它当成已支持任意网格编辑与任意依赖关系的系统。

## 1. 模块结构与开发逻辑

`blender_plugin` 是 Python 插件；`backend/meerkat-server` 是 Rust 服务。前者负责采集/应用 Blender 状态，后者管理会话、对象和消息分发。服务端用 Axum WebSocket、Tokio、DashMap 和会话内的读写锁。

```mermaid
flowchart LR
  A[Blender 定时采样] --> B[UUID 与变换缓存]
  B --> C[后台 asyncio WebSocket]
  C --> D[Rust 会话对象表]
  D --> E[广播状态事件]
  E --> F[Python 接收队列]
  F --> G[Blender 主线程定时应用]
```

从最短闭环开始阅读：

1. [state.py](../../references/plugins/meerkat/blender_plugin/state.py)：单例 `PluginState`；管理连接、UUID→Object 映射、缓存和远端应用标记。
2. [utils.py 第 64 行](../../references/plugins/meerkat/blender_plugin/utils.py)：`build_transform`。
3. [event_handlers.py 第 190 行](../../references/plugins/meerkat/blender_plugin/event_handlers.py)：`timer_function_transforms`；第 728 行 `handle_transform_updated`；第 888 行接收事件定时器。
4. [websocket_client.py](../../references/plugins/meerkat/blender_plugin/websocket_client.py)：线程、asyncio、收发队列。
5. [messages.rs](../../references/plugins/meerkat/backend/meerkat-server/src/messages.rs)、[update_transform.rs](../../references/plugins/meerkat/backend/meerkat-server/src/handlers/update_transform.rs)：消息结构与服务端赋值。
6. [helpers.rs](../../references/plugins/meerkat/backend/meerkat-server/src/handlers/helpers.rs)：广播及背压处理。

## 2. 捕获算法：轮询与缓存比较

变换定时器目标间隔约 0.033 秒，遍历已映射对象，把 `location`、`rotation_euler`、`scale` 与缓存逐分量比较；绝对差超过 `1e-5` 就发消息并刷新缓存。相机/灯光属性及名字也有缓存路径。

注意三点：

- `location/rotation_euler/scale` 是对象上的本地属性，不是依赖求值后的世界矩阵；父变换、约束和驱动器不能简单视为这九个数。
- 变换一旦改变，报文携带完整 position/rotation/scale，不是“只修改 X”的语义操作。不同分量的独立编辑也可能被完整旧状态覆盖。
- 阈值防止浮点往返引起重复发送，但小于阈值的真实编辑可能不发送。阈值不构成收敛或意图保持证明。

若已管理对象数为 N，仅变换比较每轮为 O(N)；网络发送量取决于改变的对象数。事件定时器还扫描创建、删除和选择。0.033 秒是期望调度间隔，不是已测得的帧率或延迟保证。

固定源码：[轮询与缓存](https://github.com/arryllopez/meerkat/blob/740d6087bacad3e2704bc4b61d53e7137a3ece67/blender_plugin/event_handlers.py#L190)。

## 3. 服务端算法：用到达的对象状态覆盖

`UpdateTransform` 处理器查会话和用户，在 `session.objects.write()` 作用域内把对象的整个 transform 替换为消息负载，并记录修改者与服务端时间，随后释放锁并广播 `TransformUpdated`。

这可以称为按实际处理顺序覆盖状态，**不能精确称为带时间戳全序的 LWW CRDT**：没有比较客户端时间戳来决定胜者，没有版本向量，也没有给客户端一个强制重放的提交序号。

虽然客户端消息外壳带 `timestamp` 和 `source_user_id`，`parse_client_message` 第 207 行重建事件时只传 `event_type` 和 `payload`；处理器从连接元数据识别当前用户。外壳里存在时间字段，不意味着执行了时间顺序/因果冲突算法。

读写锁保护服务端对象表的内存操作；其作用域不包含后续广播。因此也不能仅从“用了 Rust 的锁”推导所有客户端一定观察到与对象提交相同的全局事件顺序。本轮没有运行 Rust 调度见证，这一点仍是静态风险分析。

固定源码：[服务端处理](https://github.com/arryllopez/meerkat/blob/740d6087bacad3e2704bc4b61d53e7137a3ece67/backend/meerkat-server/src/handlers/update_transform.rs#L11)、[消息解析](https://github.com/arryllopez/meerkat/blob/740d6087bacad3e2704bc4b61d53e7137a3ece67/backend/meerkat-server/src/messages.rs#L207)。

## 4. 回声抑制为什么可能留下分歧

原接收函数一开始判断 `updated_by == local_user_id`，是本人消息就直接返回。对别人的更新，写入 Blender 后，立即把本地缓存改成实际存储值。

这样能避免“收到自己的事件又当作本地变化发送”的循环，但与乐观本地编辑交错时需要额外机制。以下是本轮已执行的函数级见证：

```text
起点：两个副本都是 x=0
A 本地写 x=1；B 尚未收到它，已本地写 x=2
模拟服务端事件按 A1、B2 广播给双方
A：忽略 A1，应用 B2 → x=2，缓存=2
B：应用 A1 → x=1、缓存=1；忽略 B2 → 仍为1
静止后：A=2，B=1；两端均检测不到自身缓存差异
```

将广播顺序改成 B2、A1，依然得到 A=2、B=1，只是按照该提交顺序计算的服务端值变成 1。顺序编辑对照——先让 A1 到达双方，再让 B 写 2——得到 A=B=2。

验证方式是在出厂场景启动的 Blender 中创建两个真实 Object，分别作为两个副本。直接从上游 AST 提取并执行 `build_transform`、`_apply_transform`、`handle_transform_updated`、`_transforms_changed` 的原函数体。输入队列和 PluginState 由探针提供；没有运行真实 WebSocket 与 Rust 服务。因此结论是**接收逻辑在该合法交错模型下存在稳定分歧见证**，完整插件联网复现仍待执行。

固定源码：[接收函数](https://github.com/arryllopez/meerkat/blob/740d6087bacad3e2704bc4b61d53e7137a3ece67/blender_plugin/event_handlers.py#L728)。

## 5. 其他需要研究的边界

**身份复制**：创建扫描在对象已有 `meerkat_id` 时跳过。Blender 的 Object.copy 实测会保留这个自定义属性，所以“新副本继承旧 ID、却没有进入新映射”是需要完整插件验证的场景。当前只运行了 Blender 复制行为，未运行完整创建检测器。

**背压**：每个连接的服务端发送队列容量为 64；`broadcast` 使用 `try_send`。满队列会丢弃本次事件，达到阈值再驱逐连接，成功发送还会衰减计数。一个事件被丢后未必立即重连和重新同步；原路径没有每个对象版本缺口检查。这是明确的丢事件分支，持续状态分歧是否发生取决于之后是否有新状态覆盖，尚未压测。

**加入会话**：`handle_full_state_sync` 第 264 行遍历 `list(bpy.data.objects)` 并删除对象，再按快照重建；范围比“只删除受管理对象”的注释更广。因此后续实机测试应使用专用空白实例。本轮没有在用户日常 Blender 中启用插件。

**选择**：用户选中对象会被同步并用来显示协作者状态；它不是 Multiuser 那种数据块所有权锁。服务端 `SceneObject` 也没有表达任意 Blender 约束/驱动器依赖图的字段。

## 6. 对论文与实现的价值

Meerkat 适合作为“状态快照 + 本地优先 + 回声抑制”的简单对照。可借鉴消息分层、主线程应用队列和可读的对象协议；要补充的首先是版本、确认、重连修复和身份生命周期等工程正确性。

修复上述接收逻辑本身通常只是工程修复，不能自动升级为论文算法创新。真正的研究问题是：在已保证基本复制正确性的前提下，怎样识别操作对历史依赖关系的影响，以及怎样比粗粒度锁保留更多独立编辑。

后续对照要限定功能共同子集。Meerkat 未支持的依赖类型应记为“不支持”，不能把未实现功能计入算法漏检率，也不能用其轻量场景布局性能去直接对比 Multiuser 的完整网格负载。

本轮未安装 Rust 工具链，未编译服务端或运行 Cargo 测试；仓库保留 Cargo.lock，后续应使用 `cargo test --locked`。README 声明 GPLv3，但根 LICENSE 只有约 401 字节的占位式节录；本轮原样保留，若将来再分发/复用要核对完整许可材料。
