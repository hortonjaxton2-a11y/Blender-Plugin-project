# 三个开源协作插件：源码入口

下载与核验日期：2026-11-09。保留原仓库结构，完整当前文件树、浅 Git 历史，固定提交，未修改上游源文件。

先读 [中文源码研究入口](../study/source-review/README.md)，其中有逐插件讲解、实际观察与算法研究推进步骤。

## 按插件浏览

- [Mixer](plugins/mixer)：216 个跟踪文件，提交 `5f6edaf971f6f5dc9fa976b1f4181bdf982aa482`。重点是 [属性代理/差分](plugins/mixer/mixer/blender_data)、[捕获入口](plugins/mixer/mixer/handlers_generic.py)、[转发服务](plugins/mixer/mixer/broadcaster/apps/server.py)。[讲解](../study/source-review/mixer.md)。
- [Meerkat](plugins/meerkat)：94 个跟踪文件，提交 `740d6087bacad3e2704bc4b61d53e7137a3ece67`。分成 [Python 客户端](plugins/meerkat/blender_plugin) 和 [Rust 服务端](plugins/meerkat/backend/meerkat-server)。[讲解](../study/source-review/meerkat.md)。
- [Multiuser](plugins/multi-user)：202 个跟踪文件，提交 `74c20b5cbc7a89b80fc55fcc28dbc4b78745a169`。重点是 [类型适配](plugins/multi-user/multi_user/bl_types)、[变更捕获](plugins/multi-user/multi_user/handlers.py)、[回放/选择锁](plugins/multi-user/multi_user/timers.py)。[讲解](../study/source-review/multi-user.md)。
- [Multiuser 随附 replication 0.10.3](dependencies/replication-0.10.3/replication)：从插件原 wheel 展开，便于阅读 [提交/锁](dependencies/replication-0.10.3/replication/porcelain.py)、[图](dependencies/replication-0.10.3/replication/repository.py)、[消息](dependencies/replication-0.10.3/replication/objects.py)、[服务端](dependencies/replication-0.10.3/replication/server.py)。没有替换为其他版本。

## 按职责检索

[source-files.csv](source-files.csv) 可按 repository/category/path 筛选全部 512 个跟踪文件。分类用于定位，不改变原源码布局：capture-apply-session、data-model-diff-adapter、transport-server、tests、documentation、license、bundled-dependency、other-code-ui、build-docs-assets。一个模块可能跨多个职责，以详解中的调用链为准。

[sources.lock.json](sources.lock.json) 记录提交、树对象、时间、Git 校验、文件数和 wheel 哈希。所有提取文件与 wheel 内字节一致。源提交固定后，远端新更新不会自动改动本次基线。

## 许可证与历史

原 LICENSE 和文件头均保留。Mixer 根 README 声明插件 GPLv3、broadcaster 子包 MIT；Multiuser manifest 声明 GPL-3.0-or-later；Meerkat README 声明 GPLv3，但根 LICENSE 是不完整节录，复用/分发前需要再核对。此处记录上游声明，不替代具体文件的许可条件。

需要完整历史时可在相应仓库执行 `git fetch --unshallow`；本轮没有下载全部提交历史。需要开发时另建工作目录/分支，保留这里作为未经修改的比较基线。
