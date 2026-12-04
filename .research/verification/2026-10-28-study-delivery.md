# 学习材料交付验证

记录时间：2026-10-28 03:33:33 +08:00（Asia/Shanghai）。项目根目录：C:/Users/control/Desktop/new project。

本记录承接 2026-10-27 的文件、运行和 PDF 检查；2026-10-28 交接时再次读取文件哈希，确认交付文件未变。原聊天“准备新课题论文研究”（01a17c09-a4b3-7440-ba19-6a3e0f671b7f）已通过 read_thread 读取；用户要求是学习报告与复现流程指导，已确认“会一些 Python，尚未熟悉 Maya 开发”。

## 交付与核验

| 项目 | 结果 |
|---|---|
| 中文报告 | study/学习报告与复现指南.md，共 17 节；包含两篇论文机制、图 2/3、算法实现解释、A-G 复现路线、验收用例、学习安排和来源页码。 |
| PDF | study/学习报告与复现指南.pdf；15 页、17 个章节书签，每页有文本，最后一节完整。最终 15 页渲染图均已目视检查。 |
| 字体与公式 | 宋体、黑体已嵌入；修复 CD = DS - C(O) 中缺字的 Unicode 减号；PDF 中连接号规范为 ASCII。两种中文字体对规范后的正文字符均无缺失字形。 |
| 教学代码 | python study/examples/study_demo.py；Python 3.13.14；退出码 0，10 组检查通过。代码仅使用标准库。 |
| Maya 代码 | ast.parse 对 study/examples/maya_chain.py 检查通过；未启动 Maya，未把语法检查记为实机验证。 |
| 来源完整性 | 两份 papers/ PDF 的 SHA-256 与用户原始文件逐一相同；分别为 4 页和 14 页。 |

本次实际执行的教学输出摘要：

```text
Figure 2 site 1: {'A': 2, 'B': 2, 'C': 2}
Figure 2 site 2: {'A': 2, 'B': 1, 'C': 1}
PASS 01: Figure 2: equal edges, divergent attribute values
PASS 02: Current graph misses the historical A -> C relation
PASS 03: Difference restores historical reachability
PASS 04: Figure 2 target effect is reachable by explicit mini-operations
PASS 05: Create/delete and connect/disconnect cancellation; UP ignored
PASS 06: Figure 3: original versus supplied transformed history differs
PASS 07: Virtual query restores the old parent after rewiring
PASS 08: Historical node existence handles deletion and creation
PASS 09: Dependency is directional and includes self-dependency
PASS 10: LI/GI lesson: insertion shifts positional identifiers
PASS: 10 learning checks
Scope: no complete COT/LOT, network, original GCE, or Maya integration.
```

## 来源核查

2008 年论文 p. 8 的映射耗时、内存数字，2013 年 pp. 724-727 的变换接口与历史输入查询说明，已对照原 PDF 页面核验。算法 6 的 DC/CN 标记和算法 8 的历史上游查找问题在报告中作为实现解释说明，未声称获得作者勘误确认。

Maya 命令参照 Autodesk 2025 官方文档：[createNode](https://help.autodesk.com/cloudhelp/2025/ENU/Maya-Tech-Docs/CommandsPython/createNode.html)、[addAttr](https://help.autodesk.com/cloudhelp/2025/ENU/Maya-Tech-Docs/CommandsPython/addAttr.html)、[connectAttr](https://help.autodesk.com/cloudhelp/2025/ENU/Maya-Tech-Docs/CommandsPython/connectAttr.html)、[getAttr](https://help.autodesk.com/cloudhelp/2025/ENU/Maya-Tech-Docs/CommandsPython/getAttr.html)、[setAttr](https://help.autodesk.com/cloudhelp/2025/ENU/Maya-Tech-Docs/CommandsPython/setAttr.html)、[disconnectAttr](https://help.autodesk.com/cloudhelp/2025/ENU/Maya-Tech-Docs/CommandsPython/disconnectAttr.html)。addAttr 页面在网页工具中获取失败后，经 Python urllib 直接读取成功（HTTP 200），核对了 disconnectBehaviour=2 的接口含义。文档核对不代替 Maya 求值行为实测。

## 文件 SHA-256

以下路径相对项目根目录；源文件未修改。

| 文件 | SHA-256 |
|---|---|
| papers/2008-CoMaya Incorporating Advanced Collaboration Capabilities into 3D Digital Media Design Tools.pdf | 71b8cf9c28087ef0ee45d8629329d586ef102afb979b08af4acd02085af31aad |
| papers/2013 Dependency-conflict Detection in Real-time Collaborative 3D Design Systems.pdf | 0580b9d1d4e67af900baed9dcb52adaf5f1c8e045d385b24f72a6bd313e2ee9b |
| study/学习报告与复现指南.pdf | cfd05b44c75a6b1177079e58ac6fe1a47e62ffccaad1616951bf7f51f51608c2 |
| study/学习报告与复现指南.md | 44980a682f8fc46c62444206aa318fef69fb7069ad9d996f4c488e1d88ce77ae |
| study/examples/study_demo.py | e7502a3efba1c6722ce7b0055fe0efe43410dedcb23e9d422c4641f90715b4c8 |
| study/examples/maya_chain.py | 82a7671d6d420a8d72b9eb1ab501977bcc02b270980d04c6b6f6dc86b847b8eb |
| .research/scripts/build_study_pdf.py | c6ffe95e377eb907ee448b69d6120ff4738bed92a12e07914ed5dd9e1b288d40 |

原始论文目录：C:/Users/control/xwechat_files/wxid_ettlvh3t4eo422_dcf3/msg/file/2026-10/，文件名与 papers/ 副本相同。

## 环境和复查入口

- 教学运行：Python 3.13.14，未使用 -O，确保 assert 生效。
- PDF 生成：Python 3.13.14、ReportLab 5.1.0，依赖安装在项目 tmp/pdf-build-deps/，未修改全局 Python 包；生成脚本为 .research/scripts/build_study_pdf.py。
- PDF 结构检查：本机 Python 3.11 的 pypdf；页面渲染使用 MiKTeX 提供的 pdftoppm。渲染器报告了一批未使用的替代字体配置警告，最终 15 张页面均生成；已核查实际字体和页面，没有缺字、遮挡或内容截断。
- 最终页面截图：tmp/study-release-qa/page-01.png 至 page-15.png；渲染日志：tmp/study-release-qa/render.log。较早的 tmp/study-qa 与 tmp/study-final-qa 不是最终版本。

## 未执行范围

完整 COT/LOT、一般 DG 冲突消解、原始 GCE/CoMaya 系统、Maya 实机运行与回调适配、双端网络、协作 LI-GI 维护和性能实验均未完成。图 2 的修复是场景专用，图 3 的 O5 空变换结果是给定输入。2012 年消解论文和 2009 年 COT 论文列为补读材料，未声称已经精读其完整正文。这些是后续研究工作，不影响本次学习报告与指导材料的交付完成。
