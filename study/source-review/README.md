# Blender 协同插件源码研究：阅读入口

核查日期：2026-11-09。研究对象是下列固定提交，不代表未来版本。目标是理解实现、建立算法对照和研究假设；本轮没有安装三个插件到日常 Blender，也没有实现新插件。

## 1. 下载结果与组织

项目根目录为 `C:/Users/control/Desktop/Blender-Plugin-project`。

```text
references/
  README.md                        源码目录与入口
  sources.lock.json                来源、固定提交、树对象、wheel 哈希
  source-files.csv                 512 个跟踪文件的分类、大小、SHA-256
  plugins/
    mixer/                        Ubisoft Mixer：216 个跟踪文件
    meerkat/                      Python 客户端 + Rust 服务端：94 个跟踪文件
    multi-user/                   Multiuser：202 个跟踪文件
  dependencies/
    replication-0.10.3/            从 Multiuser 随附 wheel 原样展开的核心库
study/source-review/
  README.md                        本文
  mixer.md                         属性代理、差分、转发、命名冲突
  meerkat.md                       对象状态同步、并发写入与回声抑制
  multi-user.md                    数据块复制、依赖图、选择锁、复制核心
  algorithm-research.md            与两篇论文的对应、候选问题、后续实验
  verification.md                 证据等级、运行方法和验证边界
  verify_source_claims.py          可复查的原源码函数探针
  probes-blender-4.5.15.json        本轮结果，14/14
  probes-blender-5.2.3.json         本轮结果，14/14
```

三个目录均保留 `.git`、原目录结构、README 和许可证；已检出到固定提交，工作树干净。下载的是**当前提交完整文件树和浅历史**，不是全部历史提交。`git fsck` 均通过。没有重命名上游源码文件，也没有把研究笔记混入上游仓库。

- Mixer：`5f6edaf971f6f5dc9fa976b1f4181bdf982aa482`，提交时间 2022-08-01；[固定版本](https://github.com/ubisoft/mixer/tree/5f6edaf971f6f5dc9fa976b1f4181bdf982aa482)。官方已归档，适合作为历史工程参照。
- Meerkat：`740d6087bacad3e2704bc4b61d53e7137a3ece67`，提交时间 2026-04-29；[固定版本](https://github.com/arryllopez/meerkat/tree/740d6087bacad3e2704bc4b61d53e7137a3ece67)。README 标为 alpha。
- Multiuser：`74c20b5cbc7a89b80fc55fcc28dbc4b78745a169`，提交时间 2026-09-01；[固定版本](https://gitlab.com/slumber/multi-user/-/tree/74c20b5cbc7a89b80fc55fcc28dbc4b78745a169)。manifest 为 0.8.2，最低 Blender 4.5.0。

## 2. 先记住的研究结论

**三者最值得借鉴的地方不同。** Mixer 的优势在于广泛的 Blender 数据适配和递归属性差分；Meerkat 的链路短，适合研究并发状态更新的最小问题；Multiuser 的复制数据结构、依赖声明和选择锁最接近本项目需要的工程对照。

**“没有冲突处理”是不准确的。** Mixer 有同名创建和重命名冲突处理；Multiuser 有基于数据块所有权及依赖闭包的锁机制。正确的问题是：这些机制覆盖哪些关系、使用什么上下文、满足什么一致性条件，以及以多大的并发损失换取冲突预防。

**当前源码没有给出 P13 式上下文匹配依赖冲突检测的完整实现证据。** 这一判断依据核心消息结构、发送/接收路径、依赖枚举和所有权逻辑，不能扩展成“整个 Blender 生态都没有”或“我们的算法已具备新颖性”。

## 3. 本轮真正验证了什么

在两个独立启动、使用出厂场景的 Blender 进程中，各运行同一组 14 个源码探针。这里“通过”表示预期观察得到验证，其中包含缺陷见证，不是插件质量评分。

1. **Meerkat 同对象并发写入见证**：原 `handle_transform_updated` 函数处理两个客户端已分别本地写入 1 和 2 的状态后，得到 A=2、B=1；双方缓存与各自当前状态一致，变换比较函数不会主动补发。顺序编辑对照得到 A=B=2。模拟了服务端事件顺序，没有运行 Rust 服务或两个插件实例。
2. **Multiuser 依赖覆盖见证**：原 `BlObject.resolve_deps` 对测试对象没有返回 Copy Location 的目标和驱动器变量的目标。与此同时，Blender 实际求值分别从 2→7、3→11，证明依赖存在。父子关系和共享 Mesh 的正对照被枚举到了。
3. **复制库遍历见证**：`rbfs_from` 的反向 BFS 对一个三节点 DAG 返回 `C,B,root`，其中 C 依赖 B，因此它不是一般的拓扑排序。是否导致完整插件中的加载错误，要结合预创建阶段另行验证。
4. **已实现机制的正反对照**：Multiuser 不同属性的 DeepDiff 补丁在测试中可交换，同属性补丁依赖应用顺序；Mixer 的真实 Room 转发函数保存 `[A,B]` 历史、向 A 发 B、向 B 发 A。后者只验证转发策略，没有验证完整 Blender 代理链的最终状态。

详细输入、来源函数行号、源文件 SHA-256、版本与实际结果见 [verification.md](verification.md) 和两个 JSON。未做网络延迟、带宽、吞吐或长期稳定性测量。

## 4. 推荐阅读顺序

1. [Meerkat 详解](meerkat.md)：先读一条“本地变换→服务端→远端变换”的闭环，建立直觉。
2. [Multiuser 详解](multi-user.md)：重点读 `resolve_deps → lock → Right.execute` 和 `dump → delta → push → apply` 两条链。这是本课题最重要的对照。
3. [Mixer 详解](mixer.md)：学习属性代理、类型过滤、引用延迟修复和命名冲突，不必先啃完所有 Blender 类型。
4. [算法研究与推进步骤](algorithm-research.md)：把“同步错误”“依赖覆盖”“上下文错误”拆开，选择可以写成算法问题的部分。

每份详解都有本地源码入口、固定提交链接、函数级解释、复杂度讨论和未验证项。源码树保存完整；本轮精读范围是同步、依赖、权限、身份和接收应用的核心路径，未逐行审计所有渲染、UI 和资产类型代码。

## 5. 对后续底座的建议

优先将 **Multiuser 作为工程研究和锁策略基线**，先补齐实验与观察点，再决定是否 fork。Meerkat 作为最小状态同步对照；Mixer 作为历史属性适配与差分参照。这个排序是研究建议，尚未冻结为最终架构选择。

新算法应与 Blender 适配分开：先定义支持的操作和语义依赖，再实现可独立回放的检测核心，最后接到插件。直接给三个现有插件分别添加许多功能，会消耗时间，却不一定形成论文贡献。
