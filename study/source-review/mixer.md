# Mixer：属性代理、增量同步与局部冲突规则

固定提交：`5f6edaf971f6f5dc9fa976b1f4181bdf982aa482`。源码目录：[references/plugins/mixer](../../references/plugins/mixer)。本报告以代码为准；部分文档的“将来实现属性差分”等描述落后于当前代码。

## 1. 架构与入口

插件入口是 [mixer/__init__.py](../../references/plugins/mixer/mixer/__init__.py)。主要有两条协议路径：通用 Blender 数据块协议和历史 VRtist 兼容协议。阅读时不要把后者面向路径的命令优化，当作通用代理协议对所有属性采用的算法。

```mermaid
flowchart LR
  A[Blender 修改通知] --> B[更新 ID 与延迟更新集合]
  B --> C[代理缓存与 Blender 数据比较]
  C --> D[创建 删除 改名 属性差分]
  D --> E[TCP 房间转发与历史保存]
  E --> F[远端代理应用]
  F --> G[Blender 数据与引用修复]
```

建议按下面顺序打开文件：

1. [handlers_generic.py](../../references/plugins/mixer/mixer/handlers_generic.py)：`updates_to_check`，第 35 行；`send_scene_data`，第 85 行。
2. [bpy_data_proxy.py](../../references/plugins/mixer/mixer/blender_data/bpy_data_proxy.py)：`BpyDataProxy.update`，第 412 行；接收端创建/更新/删除/改名入口。
3. [struct_proxy.py](../../references/plugins/mixer/mixer/blender_data/struct_proxy.py)：`StructProxy.apply`，第 139 行；`_diff`，第 220 行。
4. [proxy.py](../../references/plugins/mixer/mixer/blender_data/proxy.py)：Delta 类，第 89–128 行；`UnresolvedRefs`，第 58 行；UUID 第 274 行。
5. [server.py](../../references/plugins/mixer/mixer/broadcaster/apps/server.py)：`Room`，第 247 行；`add_client` 第 298 行；`add_command` 第 351 行。

## 2. 身份与镜像状态

Blender 本地对象不能直接通过内存地址跨进程对应。Mixer 给数据块关联 `mixer_uuid`，代理字典使用 UUID 查找目标；对象名仍有 UI 和 Blender 唯一性约束，但不是唯一的远端寻址依据。

代理是本地一份可序列化镜像，按数据类型保存属性、引用和集合。它既用于产生本地差分，也在远端更新到达时同步更新。因此“Blender 当前数据”与“代理缓存”之间的关系，是理解回声抑制和下一次差分的关键。

`UnresolvedRefs` 把尚未出现的目标 UUID 与待执行的引用绑定回调放在一起；目标数据块创建后再解析这些引用。这解决的是创建顺序和对象存在性问题，**不是判断并发操作是否语义冲突**。

固定源码：[身份与引用](https://github.com/ubisoft/mixer/blob/5f6edaf971f6f5dc9fa976b1f4181bdf982aa482/mixer/blender_data/proxy.py#L58)。

## 3. 核心算法一：递归属性差分

`StructProxy._diff` 遍历允许同步的 RNA 属性，调用 `diff_attribute` 把当前值与缓存值比较，只把非空差分放进一个稀疏代理；有变化时返回 `DeltaUpdate`。差分层还区分 Addition、Deletion、Replace。

可以概括为：

```text
delta = 空集合
对每个允许同步的属性 p：
    d = 按 p 的类型比较 Blender[p] 与 proxy[p]
    如果 d 非空，将 d 写入 delta[p]
返回非空 delta；没有变化则不发送
```

接收端 `apply` 根据差分类别逐成员更新代理，并视需要写入 Blender。这是**状态差分**：它说明某属性现在应是什么，并不保留“用户使用了何种建模命令、在什么历史依赖上下文中操作”的全部语义。

对本次被检查对象的同步属性量 P，基本工作量与遍历/比较的属性及数组规模有关；不能把“报文只含变化字段”推导成计算复杂度 O(变化字段数)。属性白名单/黑名单在 [filter.py](../../references/plugins/mixer/mixer/blender_data/filter.py)，因此支持范围也由过滤规则和专用代理共同决定。

固定源码：[差分](https://github.com/ubisoft/mixer/blob/5f6edaf971f6f5dc9fa976b1f4181bdf982aa482/mixer/blender_data/struct_proxy.py#L220)。

## 4. 核心算法二：批量数组与安全更新时机

[aos_soa_proxy.py](../../references/plugins/mixer/mixer/blender_data/aos_soa_proxy.py) 为数组类结构提供 `foreach_get/foreach_set` 路径，例如批量读取顶点坐标。SoA 是把每个元素相同字段放成紧凑数组，降低 Python 层逐元素访问开销。这里仍有数组级读取、比较和传输，不等于针对网格编辑命令的 OT。

`updates_to_check` 对编辑/绘制模式等数据延迟发送，并合并额外检查项。这样做的工程目的，是等 Blender 数据处于适合读取的阶段；代价是部分编辑不是逐动作即时远端可见。

这两点值得移植的是“适配层怎样可靠读写 Blender”，不能包装成依赖冲突检测的新算法。

## 5. 核心算法三：房间转发、历史与晚加入

`Room.add_command` 在互斥锁内更新房间命令记录，然后把命令发给除发送者外的连接。客户端本地修改已先发生，服务端没有让发送者统一重新按全局序列应用自己的命令。

对一条消息的广播，发送工作通常随房间参与者数 U 增长；存储量随保留命令与负载总量增长。历史协议中部分相邻、同类型、同路径的命令会被后一个取代；不能概括为“所有命令都完整永久保存”。

晚加入的 `add_client` 先分批发送历史，再在锁内补齐新增尾部并加入在线广播集合，避免简单“先快照、后订阅”之间的遗漏窗口。值得学习它处理加入边界的思路，但服务器历史并不是论文中某一操作的因果上下文。

原函数探针中，Room 接收 A、B 两条更新后，历史为 `[A,B]`，A 收到 `[B]`，B 收到 `[A]`。这是对源站排除策略的实际验证；没有据此宣称完整 Mixer 一定在某个具体属性上分叉。

固定源码：[Room.add_command](https://github.com/ubisoft/mixer/blob/5f6edaf971f6f5dc9fa976b1f4181bdf982aa482/mixer/broadcaster/apps/server.py#L351)。

## 6. 已有冲突处理：必须纳入先前工作

**同时创建同名数据块**：`DatablockProxy.create_standalone_datablock` 遇到名字相同、UUID 不同的已有数据块，会使用带 UUID 的名字改名，并发出改名消息，避免直接把两个创建混成同一身份。入口：[datablock_proxy.py 第 351 行](../../references/plugins/mixer/mixer/blender_data/datablock_proxy.py)。

**并发改名**：`rename_datablocks` 检查当前名称是否既不同于消息的旧名称，也不同于新名称；这种情况下选择 `_mixer_rename_conflict_{uuid}` 并再次通知。先统一改成临时名，再写目标名，降低 Blender 自动追加后缀对交换名称等操作的干扰。

这是一套明确的、面向名称域的冲突规则。它不保证用户原命名意图被保留，但为“确定性退让命名”提供了可研究实例。不能把它扩大为对所有位置、约束、拓扑操作的冲突解决证明。

固定源码：[改名冲突](https://github.com/ubisoft/mixer/blob/5f6edaf971f6f5dc9fa976b1f4181bdf982aa482/mixer/blender_data/bpy_data_proxy.py#L563)。

## 7. 与 P08/P13 的关系和局限

- 与 P08 的协作适配思想相近：把商业/宿主应用的数据和通知转换为同步表示。这里的 UUID 不是 CoMaya 论文的 LI–GI 索引机制。
- 代理当前状态、引用解析和房间命令历史，各自承担工程任务；没有在本轮核心路径中看到 P13 所需的“操作上下文对齐后，在对应历史 SDG 上做语义依赖判定”。
- 需要后续验证：同属性并发写、删改竞争、同名创建/改名的完整双端行为、Undo/Redo 与收到远端操作交错、编辑模式下的大网格负载。
- 上游测试中 `tests/broadcaster/test_server.py` 的类有 `unittest.skip`；文件存在不能当作当前网络路径已经被测试覆盖。本轮没有运行原完整测试套件。
- 官方归档且 README 支持年代为 Blender 2.93/3.0；本轮只在新版本中调用可独立运行的转发代码，不能由此声称旧插件完整兼容 4.5/5.2。

本课题最适合借鉴：代理差分、类型适配分层、数据身份、延迟引用、命名冲突。最不应直接推断：有代理差分就有 OT，有命令历史就有因果上下文，或者所有状态最终一定收敛。
