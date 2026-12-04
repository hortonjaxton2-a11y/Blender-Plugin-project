# Multiuser：复制数据块、依赖闭包与选择锁

固定提交：`74c20b5cbc7a89b80fc55fcc28dbc4b78745a169`；manifest 0.8.2。源码：[插件](../../references/plugins/multi-user)、[随附 replication 核心](../../references/dependencies/replication-0.10.3)。这是本课题最值得深入研究的基线，但“有依赖图”不等于实现了 P13 的语义依赖冲突检测。

## 1. 必须一起读的两层代码

Blender 插件实现类型适配、UI、捕获和主线程回放；复制库实现节点、图、补丁、传输、快照、所有权命令。只看插件的 `timers.py` 就断言完整锁算法，证据不足。

本轮从插件随附 `replication-0.10.3-py3-none-any.whl` 原样展开代码，没有安装到系统 Python，也没有另找某个“最新 replication”替代它。内置 `replication.__version__` 字符串仍为 0.10.2，因此用 **wheel 文件名、wheel 哈希、源提交**标识本轮实际版本。导入来源已运行验证。

还有一个容易误读的点：wheel 同时有 `net.py` 和 `net/`。实际 Python 导入的是 `net/__init__.py` 包，其中使用标准库 TCP 分帧及 command/data/TTL 角色连接。不能根据旧资料直接写“本版基于 ZeroMQ”。

```mermaid
flowchart LR
  A[Blender depsgraph 通知] --> B[类型适配 dump 与 resolve_deps]
  B --> C[Repository 节点与 DeepDiff]
  C --> D[TCP data 通道]
  D --> E[服务端保存并广播]
  E --> F[FETCHED 节点]
  F --> G[主线程 apply 到 Blender]
  S[选择集变化] --> L[依赖闭包与 Right 命令]
  L --> R[所有权广播及可选择性更新]
```

## 2. 源码导航：两条核心链

**复制链**：

1. [bl_types/__init__.py](../../references/plugins/multi-user/multi_user/bl_types/__init__.py)：建立 Blender 类型→复制实现的注册表。
2. [handlers.py](../../references/plugins/multi-user/multi_user/handlers.py) 第 68–116 行：读取 depsgraph 更新、过滤回送、对可提交节点 commit/push。
3. [bl_object.py](../../references/plugins/multi-user/multi_user/bl_types/bl_object.py) 第 537 行起：Object 的 construct/dump/load、差分和依赖。
4. [porcelain.py](../../references/dependencies/replication-0.10.3/replication/porcelain.py)：`add`、`evaluate_node_dependencies`、`commit` 第 152 行、`push` 第 245 行、`apply` 第 82 行。
5. [objects.py](../../references/dependencies/replication-0.10.3/replication/objects.py)：Node 与 Commit；[repository.py](../../references/dependencies/replication-0.10.3/replication/repository.py)：图存储、权限和提交；[server.py](../../references/dependencies/replication-0.10.3/replication/server.py) 第 571 行起：数据接收及广播。
6. [timers.py](../../references/plugins/multi-user/multi_user/timers.py) 第 113 行起：把 FETCHED 节点应用回 Blender。

**所有权链**：`DynamicRightSelectTimer.execute` → `porcelain.lock/unlock` → `Right` → 服务端执行/广播 → 客户端所有权与 `hide_select`。

## 3. 数据模型与生命周期

Node 保存 UUID、序列化数据、Blender 实例引用、dependencies、owner、状态和 last_commit。UUID 解决跨端寻址；dependencies 是该类型适配器明确列出的复制依赖。类型适配器负责“如何构造对象、保存哪些属性、怎样还原、依赖哪些数据块”。

本地对象加入后经过 ADDED/COMMITED/UP 等状态；接收更新得到 FETCHED，再由 Blender 定时器调用 apply。`push` 对没有 last_commit 或强制发送的节点发完整 Node，否则发 Commit 补丁。提交/推送会连同依赖处理。

加入会话时先对 `index_sorted` 返回的节点进行 resolve/construct，再从 root 节点 apply，形成“先创建、后加载”的阶段划分。因此，一个遍历顺序问题不应直接等同于“每次加入都会失败”。

## 4. 核心算法一：对象差分不是 OT

`BlObject.compute_delta` 先检查顶层键值和被删除的键，只对发生变化的分支运行 `DeepDiff`，随后构造 `Delta`。接收端 `Node.patch` 执行 `data + delta`，并替换依赖列表。

本轮调用该原函数和 wheel 中的 DeepDiff/Delta，得到：

```text
共同起点 {x:0,y:0}
补丁 dx: x=1；补丁 dy: y=2
先 dx 后 dy = 先 dy 后 dx = {x:1,y:2}

同样起点，补丁 dx: x=1；补丁 dx2: x=2
先 dx 后 dx2 = {x:2,y:0}
先 dx2 后 dx = {x:1,y:0}
```

这说明差分有助于保留独立字段修改，但**同一字段仍依赖顺序**。原实现没有把每个补丁转换到接收者历史上下文的 COT/LOT 步骤。Commit 里有 node_id、deps 和 delta；不能把它当成带完整因果历史的用户操作。

复杂度也应谨慎：顶层 `!=` 比较嵌套值时可能遍历整个分支，再对变化分支做 DeepDiff。该优化减少不必要的深差分开销，但没有把最坏情况变成 O(变化字段数)。

固定源码：[compute_delta](https://gitlab.com/slumber/multi-user/-/blob/74c20b5cbc7a89b80fc55fcc28dbc4b78745a169/multi_user/bl_types/bl_object.py#L818)。

## 5. 核心算法二：选择集触发依赖闭包锁

默认约 0.1 秒检查选择集，计算新增选择与取消选择。普通对象的 lock/unlock 使用 `affect_dependencies=True`；集合实例有不扩展依赖的特殊路径。

`porcelain.lock` 从目标节点沿图依赖遍历，添加当前允许修改的依赖，然后发 `Right{uuid列表, owner}`；遇到已归他人所有的依赖会跳过。解锁使用相似闭包，把 owner 改回 COMMON。UI 再据本地所有权控制对象可选择性。

这是一种实际存在的**依赖相关冲突预防策略**。优点是对常见共享数据有直接保护，例如两个 Object 共用 Mesh 时能把共享 Mesh 放进复制依赖闭包。代价可能是把实际上独立的属性编辑也串行化，且能力受依赖覆盖和权利传播时序限制。

不能由这些代码推出严格分布式互斥：

- `Right.execute` 对列表中的节点直接赋予新 owner，没有带期望旧 owner 的条件更新。
- 服务端收到 Right 的分支直接执行再广播；客户端发出请求时的权限判断可能已经过时。
- 数据通道 `ServerData.run` 第 586–587 行接收数据后直接 `do_commit`；这条路径没有再次依据当前 owner 仲裁该数据写入。
- 锁闭包不是遇到任一冲突就整体拒绝的事务；共享依赖可能被跳过。它也不是原子“拿到所有依赖锁后才开始本地编辑”的协议。

本轮已运行 `Right.execute` 的两个顺序赋权调用，最后 owner 为最后一次命令给定值；这证明函数语义。**未运行两个真实客户端同时抢锁的时序实验**，不能虚报发生频率或实际端到端破坏程度。

固定源码：[选择锁](https://gitlab.com/slumber/multi-user/-/blob/74c20b5cbc7a89b80fc55fcc28dbc4b78745a169/multi_user/timers.py#L188)。复制库对应本地行号：`porcelain.py:283`、`objects.py:167`、`server.py:457` 与 `server.py:571`。

## 6. 核心算法三：复制依赖图的覆盖边界

`BlObject.resolve_deps` 包括 Object.data、粒子设置、父对象、集合实例、部分修改器相关材质/节点依赖、形态键 Action 和对象 Action。它不是直接读取 Blender 内部全部求值边的通用算法。

本轮看到并验证了两个具体缺口：

1. `B` 的 Copy Location 目标为 `A`。没有 parent、data、modifier、action 时，原 resolve_deps(B) 返回空；改变 A 的位置后，B 的求值位置仍从 2 变为 7。
2. `D.location.x` 通过驱动器读取 `A["value"]`。原 resolve_deps(D) 返回空；改变该值后，D 的求值位置从 3 变为 11。`resolve_animation_dependencies` 只返回 Action，没有枚举驱动器变量的 target ID。

正对照：加上 parent 后目标被枚举；两个 Object 共用 Mesh 时都枚举到了该 Mesh。测试调用原 resolver，数据是实际 Blender 对象，而非自行重写的图模型。

源码中存在约束和驱动器的 dump/load，不意味着它们的所有目标也被纳入锁图。Geometry Nodes 的依赖辅助函数还明确跳过部分 OBJECT/COLLECTION 输入以避免环。这些区别意味着：**能够序列化某个关系，不等于能够针对该关系进行依赖冲突检测或闭包加锁。**

固定源码：[Object 依赖](https://gitlab.com/slumber/multi-user/-/blob/74c20b5cbc7a89b80fc55fcc28dbc4b78745a169/multi_user/bl_types/bl_object.py#L852)、[动画依赖](https://gitlab.com/slumber/multi-user/-/blob/74c20b5cbc7a89b80fc55fcc28dbc4b78745a169/multi_user/bl_types/bl_action.py#L258)。

## 7. 遍历顺序不等于拓扑排序

复制库 `GraphObjectStore.rbfs_from` 先 BFS 收集 visited，再返回 reversed(visited)。这可以保证访问终止，且对不少树形结构满足依赖先行，但不是任意 DAG 的拓扑排序。

实际测试图：root 依赖 B 与 C；C 又依赖 B。遍历返回 `C,B,root`，所以 C 出现在自己的依赖 B 前。这个反例与具体 Blender 类型无关，已运行原 GraphObjectStore。

复杂度不能照抄教科书 BFS 的 O(V+E)：实现使用列表 `pop(0)` 和列表 membership，且每次复制整个 store 字典作为快照。有大图时额外线性开销会累积；本轮没有给出实测耗时曲线。是否值得改成邻接索引、deque、集合或 SCC/拓扑机制，应由后续支持的图结构决定。

如果宿主依赖允许环，正确策略也不是简单换成 topo-sort 就完事：需要定义合法/非法环、SCC 内如何创建/求值，以及循环依赖是否属于支持范围。

## 8. 回声、撤销和后续验证

`on_scene_update` 发现一个批次中存在记录在 applied_updates 的远端 UUID 时，移除标记并提前返回整个处理函数。混合本地/远端通知是否因此漏掉本地变化，是需要 Blender 调度实验的假设；本轮没有将它列为已验证缺陷。

Undo/Redo 处理器会重建/清理对象引用，这解决失效指针等宿主状态问题；它不是用户级“撤销自己的操作同时保留别人后续编辑”的协同撤销算法。

后续端到端重点：同时选择共享依赖、依赖被他人持有时的部分锁、锁释放和在途补丁交错、重绑定期间的旧/新目标保护、晚加入和实时更新交错、接收批次与本地修改混合。优先观测真实行为，再考虑修改底座。

适合复用的是类型翻译层、复制数据结构、主线程 apply 和会话框架；应独立研究的是语义依赖完整性、历史上下文、操作粒度和仲裁条件。补齐两条漏枚举关系或把 BFS 换成拓扑排序属于工程修复，单独不足以支撑算法创新论文。
