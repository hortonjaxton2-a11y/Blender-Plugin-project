# 本轮验证、复跑方式与证据边界

日期：2026-11-09。原始结果：[4.5.15](probes-blender-4.5.15.json)、[5.2.3](probes-blender-5.2.3.json)。脚本：[verify_source_claims.py](verify_source_claims.py)。

## 1. 证据等级

- A：指定提交的源码直接可见，报告给出文件/函数/行号。
- B：上游 README/manifest 的声明，不能自动等同于本机兼容性结论。
- C：本轮实际执行的有限探针，有固定输入、源文件哈希、环境与输出。
- D：从代码推导的风险或候选研究方向，未运行对应完整场景。

例如 Meerkat 接收函数交错见证为 C；服务端写锁外广播可能重排为 D；Multiuser 缺少两类目标的原 resolver 行为为 C；同时抢锁后具体网络表现仍为 D。

## 2. 本机实际运行

- `D:/Blender/blender-4.5.15-windows-x64/blender.exe`：4.5.15 LTS，构建 `5afeabba6097`；本轮 14/14 预期观察成立，退出码 0。
- `D:/Blender/blender-5.2.3-windows-x64/blender.exe`：5.2.3 LTS，构建 `e13b728c6880`；本轮同一组 14/14 成立，退出码 0。
- 都以 `--background --factory-startup` 启动；没有加载用户日常场景，没有注册插件、保存偏好、写入 .blend 或启动服务。
- 没有向系统环境安装依赖；脚本通过 sys.path 读取插件原带的 orderly_set、DeepDiff wheel，以及已经展开的 replication。
- 本轮没有依赖项目旧 `.venv`；它的启动器调用未成功，未顺带重建或修理该环境。

## 3. 14 个探针分别说明什么

1. `meerkat_concurrent_AB`：A、B 均先本地修改，按 A/B 事件顺序处理后 A=2、B=1；缓存无重发差异。
2. `meerkat_concurrent_BA`：相反顺序仍出现两副本不同。
3. `meerkat_serialized_control`：非并发对照得到 A=B=2。
4. `blender_duplicate_copies_meerkat_id`：Object.copy 复制该属性；不是完整创建检测实验。
5. `multiuser_missing_constraint_target`：原 resolver 未列约束目标，实际求值 2→7。
6. `multiuser_missing_driver_target`：原 resolver 未列驱动器目标，实际求值 3→11。
7. `multiuser_parent_control`：父对象被列入依赖。
8. `multiuser_shared_mesh_control`：共享 Mesh 被两个对象列入依赖。
9. `replication_reversed_bfs_not_topological`：三节点 DAG 返回非依赖先行序列。
10. `replication_right_assigns_without_compare`：原 Right.execute 直接用后一个命令覆盖 owner；不是网络抢锁实验。
11. `replication_transport_package_selected`：实际导入 `replication/net/__init__.py`，内部版本字串与 wheel 版本差异记录在结果中。
12. `multiuser_independent_deltas_control`：x/y 两个独立字段补丁在本例可交换。
13. `multiuser_same_property_deltas_order_sensitive`：同字段补丁在本例依赖应用顺序。
14. `mixer_relay_excludes_origin`：真实 Room 方法只把消息送给其他参与者；没有运行完整代理解码与联网链路。

14/14 是**研究探针达到其预先指定观察条件**；其中有确认风险的条件。不能写成“14 项插件功能测试全部通过”或“三个插件兼容性已验证”。

## 4. 为什么采用原函数探针

对依赖 Blender 插件环境的函数，脚本从固定源码的 AST 中取出指定函数，移除 staticmethod 装饰器后独立编译执行，函数体不改；为其提供实际 bpy 对象与最小调用环境。这样避免复制一个“看起来相似”的实现来验证自己的猜想。

对 replication 和 Mixer broadcaster，直接导入原模块并调用原类。对象存储、Right、DeepDiff 与 Room 都不是本轮重新实现。JSON 保存所执行函数的源路径、原行号、SHA-256。

局限是：函数提取没有执行插件模块初始化、UI、真实会话、网络和全部回调。因此本轮属于源码级+宿主数据级见证，需要后续双进程端到端实验确认外层是否引入额外约束、修复或新的故障。

## 5. 在当前工作区复跑

打开 PowerShell，进入项目目录；无需 pip 安装。以下命令只创建新的 JSON 结果，使用出厂场景的后台 Blender：

```powershell
Set-Location 'C:\Users\control\Desktop\Blender-Plugin-project'
$project = (Get-Location).Path
$probe = Join-Path $project 'study\source-review\verify_source_claims.py'
$output = Join-Path $project 'study\source-review\probes-local-rerun.json'
& 'D:\Blender\blender-4.5.15-windows-x64\blender.exe' --background --factory-startup --python-exit-code 1 --python $probe -- $project $output
```

切换 5.2.3 只需把可执行文件换成 `D:\Blender\blender-5.2.3-windows-x64\blender.exe`。终端应显示 `SOURCE_PROBES: 14/14` 并退出 0；同时检查 JSON 的真实版本和观察值。源文件改变后结果不能继续归因于本轮固定提交，应重新记录 provenance。

## 6. 下载与归档完整性

[sources.lock.json](../../references/sources.lock.json) 保存来源 URL、HEAD、tree、提交时间、浅克隆标记、工作树与 fsck 结果及 bundled wheel SHA-256。[source-files.csv](../../references/source-files.csv) 保存每个上游跟踪文件的实际 SHA-256 与分类。

三个上游工作树在交付核验时均干净，`git fsck --no-progress` 返回 0。共 512 个跟踪文件，不包含 `.git` 元数据；复制库展开结果单独记录，不与插件文件数重复计算。它的文件逐一与 wheel 内字节比较，结果记入锁文件。

没有下载全部 Git 历史、运行完整上游测试、测量性能、修复上游缺陷、提交 issue/PR 或宣称研究新颖性已经成立。下一轮可直接从 `algorithm-research.md` 步骤 A 的可重跑双端场景开始。
