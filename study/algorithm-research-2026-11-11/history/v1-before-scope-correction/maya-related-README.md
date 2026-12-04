# Maya 相关协同机制源码（2026-11-11）

这些资料用于算法比较。**没有一个被本轮证据确认为 CoMaya 论文／GCE 的开源后继。** “支持 Maya”“分层资产工作流”“可同步参数”分别标注，不混为一类。

| 目录 | 分类与先读路径 | 分析限制 |
| --- | --- | --- |
| [cross-dcc-live-coop](cross-dcc-live-coop/) | 有实际 Maya 适配器；先读 `crosscoop/model.py`、`server.py`，再读 `adapters/maya/crosscoop_maya.py` | GPL-3.0；协议测试 7/7 通过，未运行 Maya。完整 entity 覆盖、revision、锁、回声处理是核心比较点。 |
| [maya-usd](maya-usd/) | 实际 Maya 插件；先读 `doc/EditRouting.md`、`LayerLocking.md`、`lib/usdLayerEditor/lib/layerLocking.cpp` | 所读代码／文档 Apache-2.0；是层写入与许可参照，不是已验证的多人实时插件。稀疏检出路径见清单。 |
| [tracer-scene-distribution](tracer-scene-distribution/) | 相邻参数协同机制；先读 `Blender/serverAdapter.py`、`singleSelect.py`、`SceneObjects/SceneObject.py` | 本提交无 Maya 目录。Blender LICENSE 与部分文件头限制不一致，未认定整套代码可自由复用。稀疏检出 Blender、.doc。 |
| [tracer-datahub](tracer-datahub/) | TRACER 服务端；读 `plugins/SyncServer/src/messageReceiver.cpp` 的 LOCK 分支 | `License.txt` 限制商业使用。用于比较锁通知／锁历史与排他授予，不是 Maya 插件。 |

固定提交、来源 URL、干净状态、关键文件 SHA-256、稀疏检出范围见 [源码清单](../../study/algorithm-research-2026-11-11/source-manifest.json)。没有修改这些上游仓库。

主报告：[算法研究报告](../../study/algorithm-research-2026-11-11/算法研究报告.md)。检索原始结果和受控探针在同一报告目录；不要用这些机制探针替代完整双宿主并发实验。
