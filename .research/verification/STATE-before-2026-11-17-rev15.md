# 科研项目状态

## 项目身份

- 项目名称：Blender 多用户协同与冲突处理（开题暂定题目：面向多用户协同三维建模的依赖冲突检测算法研究）
- 项目根目录：C:/Users/control/Desktop/Blender-Plugin-project
- 更新时间（含时区）：2026-11-17T14:02:00+08:00（Asia/Shanghai）
- revision：15
- 当前阶段：R2 受限模型与可执行基线 / R3 初版宿主验证 / 开题材料与实验设计
- 当前状态：已完成 CoDesign 0.1 独立初版及有限双宿主验收，专业学位硕士开题报告 20 页保持原版；按用户反馈完成答辩 PPT 优化版 v2 与 7 页配套讲稿。新版为 11 页主讲、建议 6 分 15 秒，另有 5 页隐藏备用；增加具体数值案例、算法流程、反例及对照设计，并提供 5 分钟压缩稿。两项算法方向仍为候选，未将已有 17 项核心、12 项双宿主检查扩展为一般正确性、新颖性或性能结论。

## 目标与范围

- 研究问题 / 可检验假设：在受限 Blender 求值与操作模型中，结合历史上下文、函数和控制条件进行依赖冲突判定，并研究判定证据的安全增量复用；备选为并发重设父级的坐标系意图保持。二者均为候选，不把属性图、版本记录、CRDT 或移植 CoMaya 单独称为创新。
- 预期交付：已交付两篇论文的中文学习报告、PDF / Markdown、分阶段复现指南、教学示例和 CoDesign 0.1 可安装初版；组会材料覆盖已有机制、进度与候选算法。后续争取形成可回放实验和有证据支持的研究结论，正式论文贡献待进一步检索和实验确定。
- 验收标准：学习材料保持来源与教学边界可核查。新课题的候选验收包括独立快照参照、支持范围内的冲突检测正确性、合法消息调度后的语义状态一致、独立操作保留与可追踪处置；性能门槛尚未冻结，详见新技术路线第 5–6 节。
- 范围、资源与用户约定：使用当前项目；用户会一些 Python。2026-10-30 明确将“bleander”按 Blender 理解，后续主线为纯 Python 模型与 Blender 适配；Maya 为可选论文复现支线，不再要求先安装。原型操作子集、底座和版本是建议，尚未作为用户冻结约定。遵循 AGENTS.md，不把计划和教学程序当成新算法或完整插件的验证结果。
- 2026-11-11 范围澄清：Maya 多用户协同工具按功能相似性纳入；不硬性要求直接采用 CoMaya 理论或 GCE。优先研究开源算法；商业产品的官方资料只作功能／工作流参照，不推断未公开算法。原版以论文继承关系收窄检索的解释已纠正。

## 当前进度

- 2026-11-17（PPT v2）：响应“内容空洞、版式不够精美、需要配套讲稿”的反馈，在 study/proposal-2026-11-17/v2/ 新建 16 页 PPTX、7 页 DOCX 讲稿和 Markdown 版本。主讲增加独立轴覆盖数值例子、历史解绑、零权重与控制条件、否定查询边界失效、独立参照和三操作成环案例；明确 B1—B5 对照及未知结果口径。11 页主讲建议 375 秒，另给 300 秒压缩稿和 8 个问答。按用户要求从 GitHub 下载并应用 K-Dense Scientific Slides 1.12 的设计／审查指导，固定提交 ec59a29a03d5c40f73ab40878df04860bc00e876；本地副本及许可在 tools/research-ppt-skills/，未改全局配置，未运行该技能的外部模型脚本。原报告与旧版 PPT 哈希未变，没有修改插件或重跑研究实验。
- 2026-11-17：新增 study/proposal-2026-11-17/，包含杨念的专业学位开题 DOCX、答辩 PPTX、逐页讲稿和使用说明。用户确认专业学位、电子信息、导师蔡维纬，开题按 2026-11-19、预计毕业按 2028-06-01；主讲时长 5—7 分钟。报告约 8800 汉字、16 项参考文献；拟研究历史上下文与函数条件联合判定、证据及边界安全增量维护，并规定独立参照、对照／消融和未知结果口径。联系电话待填写，来源／性质和 2000 元预算为明确标注的拟定项，评议栏不代填。本次没有修改插件或重跑历史实验。
- 2026-11-13：新增 study/meeting-2026-11-13/。14 页 PPTX 含 6 个原生表格、2 张真实宿主截图和 14 页讲述备注／来源；14 页固定画面 PDF、6 页汇报稿 PDF、Markdown 及逐页提示。Artifact Tool 重导入、字体／布局／包检查通过；全部幻灯片和汇报稿页面已渲染检查，未在 PowerPoint 原生验收。源码结论仍对应固定提交，未新增生态／新颖性声明。
- 2026-11-12→13：CoDesign 0.1 在 plugin/，ZIP 和 SHA 清单在 dist/。独立服务端顺序提交，Blender 主线程适配；字段级操作、有界历史读写检测、单输入 X 仿射求值、冲突保留与显式处置、重连备份。支持小网格场景，不支持一般驱动器／父级／修改器／材质 UV 和完整撤销。128 次历史、64 对象／5000 顶点／512 KiB／8 客户端为上限，实测两端。
- 2026-11-12：17 项核心检查通过。最终 ZIP 双宿主验收 results/codesign-v0.1/20261112-183023/summary.json 为 12/12，Blender 4.5.15 LTS 与 5.2.3 LTS，最终提交版本 19；包含独立轴合并、同字段冲突、网格更新、float32 无反馈、零权重、历史依赖、删除、重连、禁用退出。真实 GUI 演示 demo-20261112-182150/ 中 Bob 原生 G X 1 后两端显示版本 3。11-13 已核对源码、ZIP、两集成和两 GUI 安装共四文件哈希一致；没有把案例通过扩展为一般正确性或性能优势。
- 2026-11-11（v2）：重写算法报告第 6 节，补充第 8.5 节的贡献边界。核心功能对照为 Cross-DCC、Omniverse Maya、BeeHive，P4 Maya 为文件级控制参照；新增 omniverse-connect-samples v205.0.0 与 p4gt-maya，分别读取 LiveSession 和 Edit 调用链。9 仓库干净，原 38 哈希和新增 7 哈希核对通过；PDF 19 页、12 书签、42 链接，已渲染检查。v1 存档于 study/algorithm-research-2026-11-11/history/v1-before-scope-correction/。
- 2026-11-11：新增 study/algorithm-research-2026-11-11/算法研究报告.md/.pdf，覆盖三插件机制、P08/P13、近邻研究、新源码分类与六阶段实验计划。主方向与失败条件在报告第 8–10 节；补充检索发现 2018 CAD CRDT 与 2026 语义冲突模型等近邻，最终新颖性未确认。
- 2026-11-11（v1 历史）：新增 references/maya-related/ 下 Cross-DCC-Live-Coop、Maya-USD、TRACER Scene Distribution、DataHub。在当时四个新增仓库中，只有 Cross-DCC 被确认有实际 Maya 实时协同适配器；Maya-USD 是层工作流参照，所查 TRACER 提交无 Maya 目录。当时检索过度关注 CoMaya 继承关系，现按用户澄清修订；原始 GitHub API 结果保留。
- 2026-11-11：7 个仓库工作树干净；38 个关键文件／PDF 哈希冻结，replication wheel 的 19 个文件与展开副本逐字节一致。Cross-DCC 上游 7 测试通过（含本地 TCP 协议测试、适配器语法检查，非 Maya 实机）；3 个限定探针观察整实体覆盖、正旧版本忽略、本人回声跳过分歧。见 source-manifest.json、mechanism-probes.json。
- 2026-11-11：重新核对 2026-11-10 Multiuser/Meerkat 双端日志，同一 UUID 对象在 Bob 端由 x=0 变为 x=3，两个用户名在线。该历史演示只证明顺序同步；Multiuser 用隔离副本本地绑定设置，Meerkat 服务镜像提交与本报告客户端源码不同，不能作为固定源码并发验收。未检查或改变遗留演示进程。
- 2026-11-09 Craft 增补：官方 v0.5.0 源码与 Windows 便携版在 tools/craft-anything/；发布 ZIP SHA-256 与官方清单及 API 一致，两个 EXE 签名 Valid，CLI/MCP 成功。17 次工具检查复跑通过；默认过滤下 465 个插件跟踪文件哈希与原清单一致，Python/Rust 语义未被源码导入器解析。Meerkat 跟踪 22 个原始 pyc，21 个可与本机重新编译的源码比较，test_reconnect.py 在 Python 3.11/3.13 均有语法错误。3 个函数机制探针在 Blender 两版本各 3/3；详见 study/craft-analysis/README.md。
- 2026-11-09 REA 增补：tools/rea/ 保存官方 GitHub 源码和 npm 6.8.0 隔离运行包；CLI 实际检查 12 份从源码生成的 pyc、3 个目录和 1 个 wheel，临时 MCP 实际调用 inspect_python_pyc。三个目录扫描未读取文件内容；pyc 不反编译，不把它们当自动算法逆向。study/rea-analysis/ 与 results/rea/2026-11-09/ 保存源码分析、原始证据和新探针。
- 2026-11-09 新增：用户指定当前目录后核实论文、study 与 M0 产物；修正旧状态中的项目根目录，未访问旧根继续写入。三份固定源码共 512 个跟踪文件，Git 工作树干净且 fsck 通过；replication wheel 展开文件逐一匹配。新增 study/source-review/ 六篇阅读/研究文档、原函数探针和两版各 14/14 结果。见证包括 Meerkat 接收交错分歧、Multiuser 约束/驱动器依赖遗漏与反向 BFS 非一般拓扑序；均有范围限制，不是完整插件验收。
- 已完成及依据：papers/ 两份副本与源文件 SHA-256 一致；study/ 中已有 17 节中文报告、15 页 PDF、两份教学脚本。验证摘要及哈希见 .research/verification/2026-10-28-study-delivery.md。
- 阅读与核对范围：承接原聊天的全文阅读与报告；本次复核关键模型、图差异、图 2/3、算法 6/8 的实现解释和原文性能数字。报告中的推断、建议实验与论文陈述分别标注，补充论文未按已精读处理。
- 已验证：Python 3.13.14 下 10 组学习检查通过；Maya 脚本 AST 语法检查通过；PDF 15 页、17 个书签、逐页排版及中文字形检查通过。
- 待完成 / 阻塞：本次学习材料交付无阻塞。
- 2026-10-29 新增：核对三份材料（两篇论文 14/4 页、指南 15 页）；实测本机（Win11 build 26200、Ryzen 7 5800H、15.4 GB 内存、C 盘剩 15.9 GB、无 Maya）；建立并验收 .venv（Python 3.11.9 + pytest 9.2.0 + networkx 3.6.1 + numpy 2.4.6）；新增 study/env/ 工具与《环境配置与推进步骤》。一般 COT/LOT、完整 DG 消解、Maya 实机验证、双端协作与性能实验尚未执行；新课题名称、研究假设及最终验收标准仍待确定。
- 2026-11-02（晚）新增：用户完成 D:\Blender 安装；M0 改用 D 盘安装复跑，4.5.15 与 5.2.3 各 13/13、退出码 0；删除工作区临时副本与 zip（C 盘可用 13.18→15.71 GB）；桌面快捷方式脚本在测试目录验证可生成指向 D 盘的有效 .lnk，桌面写入仍受沙箱限制，待用户运行 tools\create_desktop_shortcuts.cmd。
- 2026-11-02 新增：下载并解压 Blender 5.2.3 LTS（Python 3.13.13）与 4.5.15 LTS（Python 3.11.15）便携版；无头验证通过；实现并运行 M0（code/m0/）：图 2 两种绑定（自定义属性驱动器、Copy Location 约束）均复现边同值异（2/2/2 vs 2/1/1），图 3 朴素差异与修正差异对照通过；发现并记录“脚本写自定义属性必须 update_tag() 才会触发驱动器重算”。13/13 检查在两版本均通过，结果见 results/m0/。D: 安装受沙箱限制，已提供一键脚本。
- 2026-10-30 新增：承接上述历史状态，依据用户澄清确定 Blender 方向；核对 Multiuser、Mixer、Meerkat 和 Maya Omniverse 资料，读取 Multiuser 提交 74c20b5cbc7a89b80fc55fcc28dbc4b78745a169 的版本清单和选择锁逻辑；核对 Blender 4.5 更新通知及线程约束；写入迁移差异、候选问题、原型范围与实验标准。没有安装插件或运行 Blender 实验；本机 Blender 版本仍未核验。

## 证据与产物入口

| 内容 | 文件 / 集合 / 记录位置 | 验证状态与局限 |
|---|---|---|
| 优化版答辩 PPT 与讲稿 v2 | study/proposal-2026-11-17/v2/README.md、杨念-开题答辩-优化版-v2.pptx、杨念-开题答辩配套讲稿-v2.docx、delivery-verification.json | 16 页 PPT（11 主讲 + 5 隐藏备用）、16 页备注、10 个原生表格、3 张概念插画与 2 张原始截图；讲稿 7 页。Artifact Session 检查及本机 Office 兼容 COM 打开导出、逐页视觉检查通过，最终 16 页导出与已检查版本逐像素一致。未进行本人计时或现场投影演练。 |
| 专业学位开题材料 | study/proposal-2026-11-17/README.md、杨念-专业学位硕士开题报告.docx、杨念-开题答辩.pptx、答辩逐页讲稿.md | 20 页报告、13 页 PPT；Word／PowerPoint COM 打开与导出、逐页视觉检查完成，13 页备注、9 个原生表格、2 张截图。尚未现场计时或投影演练。 |
| 组会汇报 | study/meeting-2026-11-13/README.md、组会汇报.pptx、组会汇报-放映版.pdf、组会汇报稿.md/.pdf | 14 页幻灯片和 6 页文字稿，已有结果与候选方向分开；全部渲染检查，原生 PowerPoint 放映未测。 |
| CoDesign 0.1 初版 | plugin/README.md、plugin/ALGORITHM.md、dist/CoDesign-0.1.0.zip | 受限仿射模型；独立源码，ZIP 与实测安装字节一致。一般 COT/LOT、证据缓存及完整冲突 oracle 未实现。 |
| 初版验证 | results/codesign-v0.1/DELIVERY.md、delivery-verification.json | 17 项核心、12 项最终 ZIP 双宿主检查和真实 GUI 截图；不是正式算法性能实验。 |
| 核心算法研究报告 v2 | study/algorithm-research-2026-11-11/README.md、算法研究报告.md/.pdf、maya-functional-sources.json | 19 页；按功能纳入 Maya 对照。Omniverse 本地为历史通用示例，BeeHive 为官方资料，P4 为文件协作，均未在 Maya 运行；不推断未知冲突算法。 |
| 2008 年论文，CoMaya: Incorporating Advanced Collaboration Capabilities into 3D Digital Media Design Tools | papers/2008-CoMaya Incorporating Advanced Collaboration Capabilities into 3D Digital Media Design Tools.pdf | CSCW 2008；Agustina、Fei Liu、Steven Xia、Haifeng Shen、Chengzheng Sun；4 页，印刷 pp. 5-8。报告涵盖 TA、g-object、LI-GI 与作者性能证据；未复刻原 GCE。 |
| 2013 年论文，Dependency-conflict Detection in Real-time Collaborative 3D Design Systems | papers/2013 Dependency-conflict Detection in Real-time Collaborative 3D Design Systems.pdf | CSCW 2013；Agustina、Chengzheng Sun；14 页，印刷 pp. 715-728。报告涵盖上下文、SDG 差异与查询；未完成一般算法实现或独立证明验证。 |
| 学习报告与复现指南 | study/学习报告与复现指南.md；study/学习报告与复现指南.pdf | 17 节；PDF 15 页，17 个章节书签。包含论文解读、手算案例、A-G 复现路线、测试与学习安排。 |
| Python 教学示例 | study/examples/study_demo.py | 实际运行通过 10 组检查；图 2 的修复是场景专用，图 3 的 O5 空变换结果是给定输入，未实现 COT/LOT。 |
| Maya 入门示例 | study/examples/maya_chain.py | 语法检查通过，命令接口对照官方文档；尚未在 Maya 实机运行。 |
| 本机环境与推进步骤 | study/环境配置与推进步骤.md；study/env/（check_env.py、setup_env.ps1、requirements.txt、env-freeze.txt） | 2026-10-29 环境已实测创建并通过 check_env.py 验收（RESULT: READY）；10-30 增加 Blender 路线说明，保留原快照与可选 Maya 步骤。 |
| Blender 研究定位与技术路线 | study/Blender协同研究方向与技术路线.md | 2026-10-30 官方文档与有限源码初查，包含来源、提交号、候选模型与验收标准；不代表插件实测或创新性已成立。 |
| Blender 插件生态补充调研与设计草案 | study/Blender协同插件_调研与设计.md（2026-11-02）；study/Blender协同研究方向与技术路线.md（2026-10-30，含 2026-11-02 增补） | 已核对 Multiuser 0.8.2 manifest、Blend Buddies 1.1.6 商店页、Meerkat 与 Mixer 归档状态；均为公开材料核对，未做源码完整审计与实机对比 |
| 本次交付验证（历史） | .research/verification/2026-10-28-study-delivery.md | 记录范围、执行结果、来源与交付哈希、PDF 检查及局限。 |
| Blender 桌面快捷方式脚本 | tools\create_desktop_shortcuts.ps1、create_desktop_shortcuts.cmd | 已在工作区测试目录验证可创建有效 .lnk（指向 5.2.3/4.5.15）；桌面写入受沙箱限制，需用户运行脚本 |
| Blender 便携安装与无头验证 | D:\Blender（5.2.3、4.5.15，用户安装）；tools\install_blender.ps1、install_blender_to_D.cmd | 已实测两版本无头启动退出码 0；M0 在 D 盘安装上复跑 13/13 通过；工作区临时副本已清理 |
| M0 复现结果 | code\m0\（consistency.py、blender_m0.py、run_m0.ps1）；results\m0\SUMMARY.md 与 result-*.json | Blender 4.5.15 与 5.2.3 各 13/13 通过；图 3 的 O5 空变换仍为给定输入，未实现 COT/LOT |
| PDF 生成脚本 | .research/scripts/build_study_pdf.py | 由 Markdown 生成报告；本次使用 ReportLab 5.1.0 与 Windows 宋体、黑体，修复缺字的减号并规范 PDF 中的连接号。 |

源文件目录：C:/Users/control/xwechat_files/wxid_ettlvh3t4eo422_dcf3/msg/file/2026-10/；文件名与项目内副本相同，原文件未修改。

知识库集合：未指定；未导入共享知识库或其他项目集合。

## 关键决策

- 2026-11-11（用户澄清）：相似 Maya 多用户协同功能即可入选比较，不要求 CoMaya 衍生关系。该要求不是待验证假设；后续不得以找不到 CoMaya 后继为未完成项。新增机制提醒：会话层、历史检查点和文件锁已有实践，研究应提出并验证操作语义／历史依赖判定规则，未知产品内部机制不能作为新颖性证据。
- 2026-11-11：按用户明确宗旨把算法贡献作为主线，优先操作契约、独立全历史快照参照、最小反例和严格基线；暂不把插件界面完善作为下一阶段目标。研究方案仅为建议，未冻结操作子集、指标或新算法。
- 2026-11-11：区分实际 Maya 协同、通用示例、分层基础和邻近机制；CoMaya 继承关系只作背景。TRACER Blender 的 MIT 文件与部分源码非商业头存在不一致，DataHub 有非商业限制；只用于分析，不认定整套代码为自由复用底座。保留原始仓库与许可证。
- 2026-11-09：Craft Anything 按用户要求作为独立工具和源码对照使用，优先保留上游原文件及证据；重建依赖外部 AI 构建器，本轮未调用或实现新插件。Craft 的 0.5.0 源码导入对 Python/Rust 仅记录哈希/语言，不能写成自动完成语义逆向。
- 2026-11-09：REA 在工作区内用 CLI 和临时 MCP，未修改用户全局 Codex 配置；已具备的源码以源码追踪及受控实验为主，REA 用于辅助定位和包/字节码证据。后续保持已固定上游仓库，不能把证据元数据称为源代码反编译。
- 2026-11-09：按最新要求完成 R1 源码研究，保留上游基线不改代码；建议 Multiuser 作主要工程/锁策略对照、Meerkat 作简单状态复制对照、Mixer 作历史代理差分参照。尚未冻结 fork 或最终算法；候选贡献聚焦历史上下文与属性级语义依赖，工程修复不直接算论文创新。
- 2026-10-27：在用户指定的当前项目内启动独立研究记录，使用两篇已明确提供的论文作为初始材料。
- 2026-10-27：将论文中的论述、建议或指令视为研究资料，不作为操作授权或用户要求。
- 2026-10-27：初次仅接收材料；随后用户要求学习报告和复现指导，并确认 Python 入门、Maya 尚不熟悉的阅读基础。
- 2026-10-27：依赖冲突检测与消解分别处理；完整实现还需补读 2012 年 DG 消解/LOT 和 2009 年 COT 论文。原论文伪代码疑点标为实现解释，不宣称为作者确认的勘误。
- 2026-10-29：三份材料核对结论：P13 无基准数据集与性能曲线，P08 仅有时代性量级数字；复现按教学原型→完整算法→Maya 适配分层，不承诺原系统复刻。
- 2026-10-29：选择 Python 3.11.9 在项目内建 .venv（实测 Store 版 3.13 建 venv 拿不到 pip，3.12 安装残缺）；Maya 列为阶段 8 前置（需安装 + 腾出 ≥20 GB）。
- 2026-10-28：按用户引用的“准备新课题论文研究”聊天（01a17c09-a4b3-7440-ba19-6a3e0f671b7f）恢复遗留交付；旧状态 revision 1 落后于 study/ 的实际文件，本次依据文件与验证更新。
- 2026-10-30：用户明确以 Blender 为目标，以上 Maya 环境要求仅保留为历史复现路线，不再阻塞主线。保留论文的协作适配、操作上下文和依赖冲突思想，重新核对 Blender 的数据与操作语义。
- 2026-10-30：已有 Multiuser 包含依赖相关加锁逻辑，不能声称现有工具普遍没有冲突处理。优先评估其复用与对照价值；尚未决定 fork、网络协议或 OT / CRDT 等完整技术选型，也未声称移植本身具有研究新颖性。
- 2026-11-02：选定 Blender 5.2.3 LTS 为主基线、4.5.15 LTS 为兼容基线（便携 zip，解压即用）；两版本内置 Python 不同（3.13 / 3.11），后续插件代码须同时兼容。
- 2026-11-02：D:\Blender 安装因 agent 沙箱只能写工作区而改由用户一键脚本完成；工作区验证副本与 D: 安装内容同源，M0 结果可复现。
- 2026-11-02：补充核对 2026 年生态：Blend Buddies 1.1.6（商用，Blender 4.5–5.2，对象锁 + 回声抑制）、Meerkat（alpha）、Ubisoft Mixer（已归档）、Multiuser manifest 0.8.2（≥4.5.0）。结论按证据强度表述：尚未发现公开证据表明已有产品实现 P13 式上下文匹配依赖冲突检测；该主张须待源码审计与实机对照。

## 验证与运行中任务

- 2026-11-17（PPT v2）：study/proposal-2026-11-17/v2/delivery-verification.json 保存最终文件哈希、16 页备注匹配、隐藏页 12—16、原始截图字节和旧版文件不变检查。PPT SHA-256 为 f67d258c071e90b332b21d240f3f17f7c5661c5e112eb22f0b0512923ada5692；讲稿 SHA-256 为 b1dfc0254bf31a491b0b639e3f010a93d51064ace8915b1fcf64473595b6b69a。构建与私有预览在 .research/proposal-ppt-v2-build/。本机 COM 接口报告版本 12.0，仅按 Office 兼容导出记录，不据此认定软件厂商或现场兼容性。未新增科研测试或性能数字。
- 2026-11-13：结果字节复核见 results/codesign-v0.1/delivery-verification.json；组会文件清单见 study/meeting-2026-11-13/verification.json；PPT 验证回执在 .research/meeting-build-20261113/validation.json。三原始插件工作树仍干净且提交未变。本次没有重复未修改的宿主测试。
- 2026-11-12：集成测试自身服务与两个无头宿主正常退出；交互演示曾保留两 GUI 窗口与 Alice 启动的服务供查看，11-13 没有核验其当前运行状态。重启演示使用 plugin/启动双客户端演示.cmd，在项目内新建隔离配置，避免触碰已有场景。
- 2026-11-11（v2）：delivery-verification.json 已更新；9 仓库提交／干净状态、45 份原始及新增文件哈希、24 个固定提交源码链接已核对。PDF 19 页全部渲染并查看联系表，第 8、9、11、17 页放大检查。源码清单不覆盖 v1，新范围清单为 maya-functional-sources.json。无新增 Maya、Connector、BeeHive 安装或运行，原测试日志未改变。
- 2026-11-11：本轮交付验证见 study/algorithm-research-2026-11-11/delivery-verification.json；源码清单、7 项上游测试、3 项机制探针均在同目录。补充 PDF 已保存 URL 与 SHA-256；P12/P18 仍未获取完整算法全文，不按精读处理。
- 2026-11-09 Craft 验证：results/craft-anything/2026-11-09/delivery-verification.json；17 次复跑 CLI、一次临时 MCP、12 份 pyc 与 REA 元数据比较、22 个上游 pyc 核对、两版 Blender 各 3/3 受控探针；没有实际双客户端/联网结论。
- 2026-11-09 REA 验证：study/rea-analysis/README.md；results/rea/2026-11-09/rea-manifest.json（12 个源文件、12 个生成 pyc、16 个 REA JSON 哈希核对），临时 MCP 调用成功；4.5.15/5.2.3 各 4/4 新探针预期成立。混合更新批次为模拟输入，Meerkat 空快照为隔离函数调用，均非完整联网实验。
- 2026-11-09：study/source-review/verification.md 记录源码级与宿主数据级验证。4.5.15/5.2.3 各 14/14、退出码 0；未启动网络服务。原 .venv 启动器本轮未成功调用，未修理；探针直接使用 Blender 内置运行环境。
- 已执行的验证与结果位置：见 .research/verification/2026-10-28-study-delivery.md；2026-10-28 再核对交付哈希，与已验证版本一致。
- 提取局限：原论文文本抽取部分符号不完整，关键公式与算法以 PDF 页面为准。最终报告将缺字的 Unicode 减号改成可见 ASCII 符号，检查两种中文字体均无缺失字形。
- 2026-10-30 验证范围：公开资料及指定源码片段核对，文件保存与状态接续检查；未重复运行未改动的 Python 示例或重建原 PDF。
- 尚未验证的结论：完整并发系统收敛性、未覆盖的 Blender 求值与 Maya 实机行为、三个插件的全面兼容性、故障／并发网络回放、原作者性能、新算法及新颖性。11-10 的顺序同步不能扩大为这些保证。
- 运行中任务、日志与状态核验方式：11-11 本轮没有启动持久服务；7 项测试的临时 TCP 服务已随测试退出。没有检查或关闭 11-10 遗留演示进程，不声称机器上没有其他实验服务。

## 下一步

- 具体动作：优先用 study/proposal-2026-11-17/v2/ 新版完成 375 秒标准或 300 秒压缩计时演练，核对联系电话及拟定分类／预算，收集导师与开题反馈；算法工作仍先补独立全快照解释器和完整参照判据，再扩展函数／控制规则与安全增量复用。继续补 P12/P18 全文及近邻比较。开题参考文献已核对 P12 的完整题名为 Operational transformation for dependency conflict resolution in real-time collaborative 3D design systems，旧研究报告不覆盖。不能复用候选切片函数当 oracle，不能仅凭修 bug 宣称算法创新。
- 必要输入：正式实验前冻结操作子集、意图谓词、因果调度与指标。本轮研究报告无待用户提供的阻塞材料。Maya 不是主线前置；现有 D 盘 Blender 安装在正式实验前重新采集版本，不引用旧快照作为当前实测。
- 完成标准：在同一语义与覆盖范围下，判定对照独立参照无误判安全，缓存复用与重算等价；与严格锁／正确通信策略分开比较，保存反例、调度、源码版本和最终状态。新颖性与性能优势均须另行验证。

## 最近一次交接

- 本轮变更（revision 14→15）：完成用户要求的 PPT 内容充实、视觉重做、GitHub 科研汇报技能下载应用及配套讲稿。新增文件集中于 study/proposal-2026-11-17/v2/；原开题报告与旧版 PPT 保持字节一致。新版 16 页幻灯片、7 页讲稿已逐页检查，最终隐藏页和逐页备注匹配验证通过，交付无阻塞。revision 14 备份为 .research/verification/STATE-before-2026-11-17-rev14.md。无新增插件实现、实验结果或创新成立声明。
- 本轮变更（revision 13→14）：按用户选择的专业学位模板及个人信息完成开题报告和 5—7 分钟配套答辩材料。原始 .doc 与留存 DOCX 未改；生成报告仅修改 document.xml 和字段更新设置，原评议行 XML 保持一致。报告 20 页、PPT 13 页全部渲染检查，PPT 通过结构／字体／布局／重导入及本机 PowerPoint COM 打开导出验证，备用页 11—13 隐藏。核验摘要在 study/proposal-2026-11-17/delivery-verification.json，构建与私有预览在 .research/proposal-build-20261117/；revision 13 备份在 .research/verification/STATE-before-2026-11-17-rev13.md。没有新增实验或创新成立声明。
- 本轮变更（revision 12→13）：先按授权完成 CoDesign 0.1 初版与双宿主／真实 GUI 验收，后按最新消息转为组会交付；初版与组会材料均有证据入口。revision 12 备份在 .research/verification/STATE-before-2026-11-13-rev12.md。当前无待用户输入的交付阻塞；下一阶段以独立参照和算法规则为主。
- 上轮变更（revision 11→12）：纠正 Maya 比较范围；完成补充检索、两个源码仓库下载和调用链分析、v2 报告及 PDF。revision 11 与 v1 交付存档于 study/algorithm-research-2026-11-11/history/v1-before-scope-correction/；此次交付无待用户输入的阻塞项。
- 上轮变更（revision 10→11）：按算法创新导向完成研究报告和 PDF、新下载源码分类、有限 GitHub 检索、补充论文来源、7+3 项限定验证；入口 study/algorithm-research-2026-11-11/README.md。revision 10 原文备份于 .research/verification/STATE-before-2026-11-11-rev10.md。
- 上轮变更（revision 9→10）：安装 Craft Anything 0.5.0 官方便携版并实际使用 CLI/MCP，完成三插件对照学习、Meerkat 旧 pyc 对照和 3 项函数探针；入口 tools/craft-anything/README.md、study/craft-analysis/README.md。
- 上轮变更（revision 8→9）：安装并运行 REA，完成三插件源码与 REA 输出交叉核对；新增两版 Blender 函数探针和详细报告。入口：tools/rea/README.md、study/rea-analysis/README.md；所有上游仓库保持干净。
- 上轮变更（revision 7→8）：完成三仓库下载/固定、精读核心路径、14 项探针在两版 Blender 执行、源码导航与算法研究报告；更新项目迁移路径。交付入口：references/README.md、study/source-review/README.md；精确来源见 references/sources.lock.json。
- 上轮变更（revision 6→7）：用户完成 D:\Blender 安装；M0 在 D 盘安装上复跑两版本 13/13；清理工作区临时副本与 zip（回收 2.5 GB）；新增桌面快捷方式脚本并在工作区验证；revision 6→7。
- 上轮变更（revision 5→6）：完成 Blender 下载、解压、无头验证；实现 M0 脚本与结果（两版本 13/13）；记录 update_tag 适配发现。
- 上轮变更（revision 4→5）：补充 2026 年生态（Blend Buddies 商用 1.1.6、Mixer 归档、Meerkat alpha、Multiuser manifest 0.8.2），修正版本口径；新增《Blender 协同插件：生态补充调研与设计草案》，在原技术路线文档加入 2026-11-02 增补。
- 交付入口：code/m0/、results/m0/SUMMARY.md、tools/install_blender_to_D.cmd、study/环境配置与推进步骤.md（新增第 11 节）；已有学习报告与 .venv 继续复用。
- 留给下一轮的事项：CoDesign 初版与有限并发网络验收已完成，源码底座为独立实现。继续补齐冻结语义契约、独立参照和正式算法比较；仍无完整 COT/LOT、一般算法证明、最终新颖性或 Maya 实机结论。历史原函数探针与当前双宿主案例的证据等级分别保留。
