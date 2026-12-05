# 科研项目状态



## 项目身份



- 项目名称：Blender 多用户协同与冲突处理（开题暂定题目：面向多用户协同三维建模的依赖冲突检测算法研究）

- 项目根目录：C:/Users/control/Desktop/Blender-Plugin-project

- 更新时间（含时区）：2026-12-05T04:05:00+08:00（Asia/Shanghai）
- revision：65
- 当前阶段：CD2完成第二代可安装插件CoDesign 0.2（dist/CoDesign-0.2.0.zip，契约CoDesign-0.2-HC2-M1-FP2-Undo-v1）交付与Blender 4.5.15 LTS+5.2.3 LTS异构三客户端ZIP集成验证；下一步计划开展同架构三策略（object_lock/rw_v01/hc2_v02）保留多用户建模工作负载端到端公平A/B评测（AB1），P4b–P9总体保持未勾选
- 当前状态：2026-12-05 CD2完成：零字节保留CoDesign 0.1（plugin/与dist/CoDesign-0.1.0.zip）及全部前序封存证据，新建独立目录plugin-v0.2/并打包dist/CoDesign-0.2.0.zip（SHA-256 180097fb327f92c6487abef77478f1604ae4ca82fb8ec0d80eea1eab6566965c）。集成1–2输入有理affine与select原生简单脚本驱动、IS1前缀检查点+HC2-M1双层摘要判定（纯标准库poly_summary开箱即用+可选Z3 exact_summary自动兜底）+cegar_plan_guarded批次偏序协调、FP1/FP2无映射（identity）与逐步数值保护带、Sidecar重提关联链及反事实后缀重放等价的受限协同撤销，并内置hc2_v02/rw_v01/object_lock三策略开关。8项核心与80条随机反事实预言机测试在Python 3.11（4.5.15无Z3）、Python 3.13（5.2.3无Z3）及Python 3.12+Z3三套环境全通；真实异构跨版本三客户端（Alice@4.5.15+Bob@5.2.3+Charlie@5.2.3同房间）纯标准库15/15项集成检查（rev=34）、6/6跨版本只读.blend重开（实测最大误差1/11010048≤1e-5，仅为本集观测值）及Z3服务端耦合守卫升级验证全部通过。继承披露8条TS1前历史版本引用缺口，P4b–P9总体开放。报告study/research-progress-2026-12-05-codesign-v0.2.md。


- 比较支线状态：PCOMP1隔离运行与定向语义比较完成，报告 study/peer-comparison-2026-11-30/runtime-comparison.md；未改双方插件，下一步为既有处置流程的关联记录或受限协同撤销。



## 目标与范围



- 研究问题 / 可检验假设：在受限 Blender 求值与操作模型中，结合历史上下文、函数和控制条件进行依赖冲突判定，并研究判定证据的安全增量复用；备选为并发重设父级的坐标系意图保持。二者均为候选，不把属性图、版本记录、CRDT 或移植 CoMaya 单独称为创新。

- 预期交付：已交付两篇论文的中文学习报告、PDF / Markdown、分阶段复现指南、教学示例和 CoDesign 0.1 可安装初版；组会材料覆盖已有机制、进度与候选算法。后续争取形成可回放实验和有证据支持的研究结论，正式论文贡献待进一步检索和实验确定。

- 验收标准：学习材料保持来源与教学边界可核查。新课题的候选验收包括独立快照参照、支持范围内的冲突检测正确性、合法消息调度后的语义状态一致、独立操作保留与可追踪处置；性能门槛尚未冻结，详见新技术路线第 5–6 节。

- 范围、资源与用户约定：使用当前项目；用户会一些 Python。2026-10-30 明确将“bleander”按 Blender 理解，主线为纯 Python 模型与 Blender 适配；Maya 为可选论文复现支线，不再要求先安装。用户已授权并收到 CoDesign 0.1 独立实现，其受限操作契约见 plugin/ALGORITHM.md。2026-11-25 用户明确选择正常联动与显式冻结，后续采用 RR1；SR1／SR2 的旧快照效果仅保留作历史实验，不混用计数。最终论文的扩展操作子集与性能指标仍未冻结。5.2.3／4.5.15 是已有宿主测试基线，正式运行前重新核验环境。遵循 AGENTS.md，不把计划和教学程序当成新算法或完整系统的验证结果。

- 2026-11-11 范围澄清：Maya 多用户协同工具按功能相似性纳入；不硬性要求直接采用 CoMaya 理论或 GCE。优先研究开源算法；商业产品的官方资料只作功能／工作流参照，不推断未公开算法。原版以论文继承关系收窄检索的解释已纠正。



## 当前进度

- 2026-12-05（CD2）：CD2完成第二代可安装插件CoDesign 0.2交付与双版本异构三客户端ZIP集成验证：不改动CoDesign 0.1与历史封存文件，新建plugin-v0.2/并生成dist/CoDesign-0.2.0.zip与清单。落实零外部依赖标准库poly_summary开箱即用+可选Z3 exact_summary自动增强、1–2源有理affine与select原生identity无映射驱动、批次parent链与cegar_plan_guarded偏序协调、逐步FP1误差包络/阈值保护带、四类拒收与重提关联链、反事实后缀重放等价受限协同撤销及hc2_v02/rw_v01/object_lock三策略开关。Python 3.11/3.13/3.12+Z3三套解释器各8/8核心与80随机反事实预言机全通；4.5.15 LTS+5.2.3 LTS同房间异构三客户端标准库15/15项（rev=34）、6/6跨版本只读.blend重开（最大误差1/11010048≤1e-5）及Z3服务端耦合守卫升级验证全通，全部Blender与服务端进程干净退出。P4b–P9总体开放。报告study/research-progress-2026-12-05-codesign-v0.2.md。

- 2026-12-05（TS2）：TS2完成SR1–FP2全36研究阶段（39封存回执、299710哈希引用）增补证据总账与论文六章蓝图收束（推进P9）：不改已封存TS1原表，新建experiments/thesis-evidence-v2/与study/thesis-evidence-2026-12-05/，纳入TA1、rev62交接与FP2，逐字节通过FP2链26943项不可变产物、CoDesign 0.1冻结包及10项WSL运行时哈希；299702条引用定位匹配，仅存既有披露的8条TS1前历史版本引用缺口（零新增缺口）。独立复算ME1、TA1、FP2关键统计并交付更新版实验口径表、反例消融索引、贡献边界与P4b/P5–P9验收对照及论文第1–6章证据映射蓝图。未改日常插件与历史封存文件，P4b–P9总体开放。入口study/thesis-evidence-2026-12-05/README.md。

- 2026-12-05（FP2）：FP2完成FP1数值/映射守卫与TA1保守预算边界接入双版本Blender三客户端隔离宿主协议：新建experiments/float-protocol-v1/与子契约HC2-M1-FP2-rational-guarded-host-v1（与前序统计严格分列，零容差偷换精确有理数相等），对接TA1 guarded.plan预算包装器、三处无映射强制检查点（防旧证明重放）与含全部中间提交态的FP1误差包络/select保护带核验，精确分流SEMANTIC_CONFLICT、NUMERIC_GUARD、UNSUPPORTED_FCURVE、BUDGET_UNKNOWN四类原因并实现Sidecar「原ID→重提新ID→最终提交revision」关联日志。预检每模式27轮（去重23根规划/29非注入检测，44组逐步包络）匹配独立参照与清洁室核验；Blender 4.5.15 LTS与5.2.3 LTS共28会话、108轮（68提交/40中止：NUMERIC_GUARD 16、SEMANTIC_CONFLICT 12、UNSUPPORTED_FCURVE 8［实测捕获4.5.15 GENERATOR与5.2.3 BEZIER］、BUDGET_UNKNOWN 4）、每模式6条重提链、516步原生求值（已提交态实测最大绝对误差1/12582912≤1e-5，仅为本集观测值）、5036条TCP事件（去重116、重复READY 68、分片消息300/吸收重复提交48、断线重连8、过期READY 4、过期映射证明拒收4、迟到延期4）及324/324份.blend独立进程只读重开通过，8进程退出0、端口全关。未改日常插件与历史封存文件，继承披露8条旧版本引用缺口，P4b–P9总体开放。报告study/research-progress-2026-12-05-float-protocol.md。

- 2026-12-04（交接登记）：按用户要求交接回Antigravity，新增study/antigravity-handoff-2026-12-04-rev62.md，汇总rev57→61的IS1/FP1/TS1/TA1及原交接修正、复核入口和下一步隔离数值协议清单。本次仅交接登记，无新实验，研究成果仍截止rev61。

- 2026-12-04（TA1）：TA1完成ME1三项性质限定细审：2056新检测输入与独立前缀参照一致；12规划输入穷举49152直接边集、1618执行闭包，最少边数一致；40归约/600整数子集核对、2求解点与59规划调用位置UNKNOWN注入通过，90继承规划输入两模式180对正常输出一致。确认旧staged基线会将UNKNOWN误记为无解，新增隔离预算守卫；补跨偏序成功前缀唯一性论证，收窄相位区间、位复杂度及子句充分性表述。

- 2026-12-04（TS1）：TS1完成E3限定收束：33研究阶段、35封存回执、193236哈希引用；193228定位匹配，8条历史版本引用缺口单列（5旧总账版本、同一旧辅助脚本3处引用），最新26424不可变产物通过。三张证据表及P5–P9验收对照保存，修正ME1单例355倍与90/7规划分母；E1/E2已封存，P4b–P9总体及最终原创性仍开放。

- 2026-12-04（FP1）：FP1完成：363不同场景、双版本×两映射1452最终执行、32只读重开，8进程退出0。定位5.2.3默认Bézier映射额外误差；无映射模式每版232放行、131数值拒收，42分支翻转均拒收；默认映射域外分列。两轮修订与初次失败保留，未接入日常插件。

- 2026-12-04（IS1）：IS1完成：2106继承输入语义一致（2103完整非work输出相等，3项非唯一SMT反例独立核验）；60新查询与独立重放一致、25边界通过。540完整计时、360准备计时、36内存流；增长流配对耗时比值中位0.06718，内存峰值增加。仅前缀求值次数线性化，不主张全算法线性或缓存创新；未改插件。

- 2026-12-03（MH1）：MH1完成超五事件多轮持续编辑双版本Blender三客户端宿主与故障网络验证：零改动复用peer.py与reopen_peer.py，将HC2-M1的exact_summary+cegar_plan（对照staged_enum）接入隔离服务端。6项连续3–5轮任务（最高rev=15、单轮最高p=5）覆盖NH1六事件破壁演进、跨分量客户端链单边捷径、原生select阈值驱动切换、零权重及显式捕获解绑；预检48次规划/103次检测（去重23/46）100%匹配独立trace_smt_oracle、ideal_bfs与零信任最优性核验。Blender 4.5.15 LTS与5.2.3 LTS共24会话、96轮（84提交/12回滚）、804步原生驱动求值、5584条TCP事件（提案去重112、重复READY 84、分片乱序20轮/吸收重复提交60、断线重连8次、过期READY 4次、迟到延期携旧base=0跨过五事件边界合入4次）及288/288份.blend独立进程只读重开全部通过，全部8个Blender进程退出0、监听端口全关。未改日常插件，P4b–P9总体开放。报告study/research-progress-2026-12-03-multievent-host.md。

- 2026-12-03（ME1）：ME1完成超五事件可扩展冲突判定与多提案顺序规划：定义HC2-M1（与HC2-S1分列统计），给出相位链坍缩、SUBSET-SUM归约co-NP完全性及全局理想阻断子句三项性质并明确Birkhoff/CC77/CEGAR归属。继承CB1 1797例（1793域内一致、检测2760→2339；4例原六事件超限控制首次解出并三方核验）、24手算见证（poly_summary对10个耦合/动态SCC见证保守返回UNKNOWN_GUARD零误判，exact_summary全解）、4项消融（O_expr非因果覆盖、O_step_free并发绑定、O_takeover多写重叠、跨分量客户端链捷径1边vs拆分2边）通过。Cohort C 240例（k=6/8/12/16/24/32）240/240全量匹配独立非阶乘trace_smt_oracle与ideal_bfs，poly_summary直接覆盖240/240；Cohort D 90例（p=4/5/6）全量通过零信任最优性核验。2640次检测计时中宽并发SAFE组exact/bfs比值由0.5215降至0.0028（k=16：14.77ms vs 5241.94ms）；540次规划计时总检测1415→178（p=6复杂无解例1169→87次，7.72s→0.66s）。未改日常插件，P4b–P9总体开放。报告study/research-progress-2026-12-03-multievent-scale.md。

- 2026-12-03（SS1）：SS1完成Servois2参数化谓词合成（synth）与静态O1–O4分析对照：12份规格（T1–T6×G_atomic/G_domain）全部通过parse与Z3非空SAT，38次WSL作者synth（simple/poke/poke2及T5/T6的poke2_lattice，单次8.0s门槛）+88次verify核验通过（38/38正反公式可靠，0硬超时，1666次Z3查询/176.24s）。G_atomic在T4–T6上0/9完备（总8/18），注入领域仿射项G_domain后ATVA23 poke2达6/6完备（总15/20；双输入105谓词T6上simple/poke/lattice均超时，poke2用5.53s/53次NRA解出）。定位上游run.ml第207行`--ncom`死参数缺陷并原封保留synthesized/failure.json。Windows内存240个有理数实例（6000次配对计时）零误判：G_atomic直接覆盖50.0%（120回退，混合中位189.05µs），G_domain直接覆盖100.0%（纯/混合中位11.05/11.20µs vs generic_c10 446.90µs，比值0.0190）；3类多事件/控制结构盲区（三绑定两两SAFE整体成环、四事件因果替代、select控制切换）均由generic_c10覆盖。未改日常插件，P4b–P9总体开放。报告study/research-progress-2026-12-03-servois2-synth.md。

- 2026-12-03（CB1）：CB1完成C10证明义务分解与通用/作者基线对照：1781 NB1+16新手算=1797不同输入，7188四模式比较/44291边集尝试/3124接受重核一致；不含N1/C4/C9/N2/C10固定基数特判的通用O1–O4基线100%覆盖AE1全部942个直接无解证书（含C9/C10值矛盾106例及入口域排除536例，另多覆盖4例边界，回退15→11），底层检测2796→2760；5项破坏单一前提消融均复现误拒。340历史/PO1 120规划/NH1 52原生轮主集C10排除均为0；WSL Servois2对14域内根148代表1102主调用+4消融22调用（共1124前提SAT/1087前缀）一致，保留首次Fraction整数键差异记录。21564语料与960轨迹配对计时generic/ae1约1.0068与1.0016。C10与N2同定位为领域实现，不单独主张原创算法；P4b–P9总体开放。报告study/research-progress-2026-12-03-c10-baseline.md。

- 2026-12-03（NB1）：NB1必要顺序基线完成：1653 AE1+116 SV3+12新手算=1781不同输入，5343三模式比较/43853独立边集尝试一致；N2直接证据417例839条必要边全部由通用前提保护覆盖。7389完整顺序、20774成功步骤投影与5616命题世界12960排列检查通过；忽略解绑恢复者会误删1条合法顺序。N2定位为已有因果链接保护的特化，不单独主张创新。无计时/作者新调用/宿主/缓存接入；P4b–P9总体开放。144来源快照与9368保留哈希核验；逐项文献页/假设/消融保存，未改原核心或插件。报告study/research-progress-2026-12-03-necessity-baseline.md。

- 2026-12-03（SV3）：SV3含base/parent的有限外部对照完成：NH1的9根查询中8域内，272边集尝试归约75闭包代表；新增18手算+24生成（23不同），共116输入71SAFE/45CONFLICT。715作者主调用、725前缀和365生成视图核对通过；4错误映射消融8调用复现过拒/漏拒，全部723实际前提SAT。8根查询可行性/最少边同答（7可规划1无解），六事件保留UNKNOWN。无新规则/缓存/宿主，不作性能或新颖性声明。139来源路径/278快照、186作者源码及455个NH1非可变产物核验通过；首轮交付审查读Linux链接失败已保留，WSL补核成功。报告study/research-progress-2026-12-03-servois2-history.md。

- 2026-12-03（NH1）：NH1精简N2零引导历史宿主完成：4个双轮主任务+原操作重试/六事件上限控制，26预检规划/83检测/286独立边集尝试通过；两版三端24会话52轮（40提交12拒绝）、300原生步骤、156场景只读重开通过。52原生规划/166检测去重9/28，8重连/4过期READY通过。N2触发主任务首轮检测3→2；无计时排名，未改核心或日常插件，创新未确认。129运行来源路径/258快照与512前阶段非可变产物核验通过。报告study/research-progress-2026-12-03-n2-host.md；总体清单开放。

- 2026-12-03（PO1）：PO1脚本化三端持续编辑完成：48主轨迹+4控制，120真实规划入口/831实际检测调用，去重36/374；108三模式比较、359独立边集尝试及699逻辑端步骤/360轮末核对通过。主集114规划仅6次N2使用（同一任务家族），C10排除0，强基线检测126→120；控制1次C10。720离线轨迹/1710规划计时active/精简N2约1.00329，27/48更慢。保留C9被误归因C10的初次断言失败，任务与算法未改。无新宿主/TCP，报告study/research-progress-2026-12-03-protocol-opportunities.md。P4b–P9与新颖性继续开放。

- 2026-12-03（SV2）：SV2有限外部多事件对照完成：150不同输入（64新），1221作者调用、1221非空SAT与1091前缀对照一致；初态限定消融漏24，仅操作对消融漏17。固定作者186源码和运行时摘要；保留实数类型首轮失败及42调用试跑。单次诊断成本不作性能排名；无新宿主/规则/插件。报告study/research-progress-2026-12-03-servois2-multievent.md；下一步代表性三端协议轨迹，P4b–P9及创新仍开放。

- 2026-12-03（AE1）：完成N2/C10统一条件，24手算+240新生成+1389继承=1653不同输入；4959比较、1759完整顺序/1130反向/594入口覆盖及1876不同SMT（1864实际求解）通过。审查后补精简N2，1653补充比较不算新样本；最终14877计时active/精简N2约1.00097，旧340调用零机会。旧25解释19、全体剩11。双版三端18组6提交12拒绝、54步骤/54场景重开通过。WSL作者4项自检成功，首轮清单路径错误保留；115源码路径/773快照、597旧产物核验。报告study/research-progress-2026-12-03-active-entry.md。



- 2026-12-02（OC1）：完成C8/C9条件、1389输入5556比较、444完整顺序、881不同SMT（857实际求解/24提前返回）与16668完整成本。旧42中新解释19、旧剩4；扩大语料剩25四类已诊断。旧340调用无触发，不默认接入。Blender双版本三客户端14组6提交8拒绝、48步骤、42场景重开通过。100源码路径/487阶段快照及FG1原辅助脚本核验；旧SV1交接脚本差异单列。报告study/research-progress-2026-12-02-order-constraints.md。



- 2026-12-02（SV1）：完成作者原归档实际构建、72个Ubuntu包与YAML固定、4项作者自检、86输入三模式258调用和86前提非空检查。主桥接通过有效性返回值保留普通状态等价，19 SAFE/67 CONFLICT；忽略有效性消融漏15例，7域外拒绝。完整逐查询成本分项记录，固定顺序单次运行不作性能排名；作者HC2域仅verify，未完成谓词合成和多事件。旧23回退、插件和比较支线保持。



- 2026-12-02（JE1收尾，实验12-01）：FG1与BM1遗漏进度已核对，新增C7联合来源入口排除，1213来源去重1212（相对旧集新增155种），2424比较/1005 SMT/441绑定点覆盖通过。7272成本保留所有慢例，整体不支持默认开启。旧19相关例全部解释，仍23；旧340调用零触发。双版本三客户端12组、54原生步骤及36场景只读重开通过，未改日常插件。90源码路径/333快照及186作者文件核验通过；失败尝试原样保留，P4b–P9总体与创新仍开放。



- 2026-12-01（A1整体核查）：完成用户追加的交付/源码/数据/口径/清单审查。33份清单1971条哈希引用，材料差异有明确解释；当前HC2定向74例及16接口检查通过，插件17测试通过。HC2的9275比较对应1855条调用/1186不同输入；OS1–OS4继承不可相加。旧168+48宿主场景只核对留存记录与哈希，未重跑。当前v3 DOCX研究文字相同、三处基本信息已补改，保留文件。P4b–P9未勾选，详细范围与待办见study/project-audit-2026-12-01.md。

- 2026-12-01（OS4）：完成历史末状态/绑定原子字段的C6收紧及两种消融。1057不同输入4228比较、8733候选重放、3034剪枝、2570反向、3813不同SMT一致；入口与任意前缀覆盖分列。旧37开发例解释26、全部新增79，剩余42；21140计时含所有慢例，340旧调用无排除收益，不默认接入。报告study/research-progress-2026-12-01-entry-context.md；无新宿主。用户追加整体审查，随后单独核验，不预填结论。



- 2026-12-01（OS3）：可变来源的区间/有限集入口排除C5及固定提前/延后策略完成；794输入3176比较、4078剪枝、1907反向关系、3015不同SMT通过，37341来源值与5113绑定值由独立解释器检查覆盖。完整15880调用成本保留所有慢例，合成无解组有利但340条旧实际调用零C5排除，不默认接入。提交前缀保护归约25例完成，原25证据17结构环+6不变入口+2可变入口。报告study/research-progress-2026-12-01-variable-input.md；总体仍开放。



- 2026-12-01（OS2）：完成分阶段搜索和C3必需定义环/N1唯一赋值先于绑定/C4不变输入入口矛盾。535去重输入四模式一致；完整成绩为2140比较、8854参照边集、8004候选复核、434剪枝、698反向关系、1671不同SMT。10700成本中可协调组分阶段缓解预查全序代价，但规则对一边方案可能更慢；原25中17结构环+6入口证据、2仍回退。归约删除历史边的原因漂移独立记录，不计真实协议缺陷；新生成240与继承分列，旧数据/插件/PCOMP保留。报告study/research-progress-2026-12-01-order-search.md。



- 2026-12-01（PCOMP1，接续11-30实验）：C1包在4.5.15/5.2.3注册注销通过，两策略各10/10撤销场景及4网格×4轮压力检查通过；找回测试32原操作、10次尝试、4次重发/3次保留/1次再次丢弃，非意图恢复率。真实TCP服务端与两个独立后台Blender客户端7项通过，最终版本5，进程退出0；未走GUI捕获。CoDesign原17核心和12双宿主检查重跑通过。4类坐标案例×2顺序×2版本确认：不同顶点我方拒绝一个而C1保留两个；同点不同绝对终值C1两个kept但只满足一个；相同终值一个dropped仍满足两个。1个挤出/源移动案例两序两版符合直接坐标参照，触发C1回放而非DRD重推导分支。HC2七查询与独立参照一致，包含三绑定两两SAFE而整体成环；对方模型不适用。报告、源码/原始结果入口见下；未改插件或论文正文，不作性能/新颖性声明。



- 2026-11-30（平行项目组对比学习）：按用户在新对话中指定的比较任务，读取四个引用聊天的相关记录及当前源码/原始结果，提取并核对交接ZIP的201个文件（SHA-256 8678d67336aa1bdb6cea8a680ca1708f7b41824ab6c978b8a7ed219d7b378a50）。交付 study/peer-comparison-2026-11-30/README.md。明确CoDesign 0.1、HC2/HS1/OS1研究实验和对方C1网格操作合并为三个不同层次；主体比较HC2/HS1，收尾已补读revision38的OS1完成结果。重算对方两组各540行摘要；100个小型三用户图的规划最优权重与独立全子集枚举一致；44份Python源码仅作AST检查。不是Blender/网络重跑，也未安装或修改插件。保留35/36回放一致、求解预算最优性标记未向上传递、共享重推导参照及版本混用等边界；创新未确认。证据见同目录source-manifest.json、comparison-verification.json及verify_comparison.py。



- 2026-11-30（OS1）：完成同保证的naive/dag_unique/total_gate/effects_gate四模式：277不同输入，144接纳/116无解/17拒绝，最少边数一致；91个最终效果矛盾由独立生成效果及允许全序SMT核对。全部检测次数4332→1531→933→593，旧28无解为1008→320→140→34。完整成本5540调用中无解组有利、可协调组全序检查反而变慢，未默认接入。新源码/输入/结果与报告保存，两个进程退出0；下一轮先归约25个剩余无解的入口/结构见证，补通用分阶段搜索后再检验专门规则。



- 2026-11-30（HS1）：补齐当前HC2的独立有限SMT基线。29新手算、120新混合、1603旧来源，去重1335输入三方一致；1125实际SMT、210提前返回，58范围UNKNOWN与0 solver UNKNOWN区分。成本单独运行1800调用，SMT/分量配对比值中位数在新生成9.012、代表轨迹首查询7.967，不推论SMT普遍较慢。77输入四策略同保证对照，新增传递顺序对50/36/1而接纳均37；无解搜索成本明显。原始证据、有限对应关系和报告已保存；下一步强搜索基线，不直接称创新或接入日常插件。



- 2026-11-30（HC2限定交付）：完成新语义独立验证、真实300调用重解释、51条代表轨迹单会话配对计时和新宿主验证。原HC1反例类型键错误单独确认；旧结果保留、初轮部分记录不计总成绩。9275比较含预热及重复继承，非独立样本数；只有同一旧绑定见证在两处记录由CONFLICT转SAFE。主协议156调用无完全重复；CF1命中分解为6个含事件分量和58个静态分量，不按总命中当收益。新增LoRe全文核读与仓库固定，未执行其原系统。报告study/research-progress-2026-11-30.md；结果results/binding-semantics-v2/2026-11-30/。



- 2026-11-30（进行中）：按 P4b–P9 继续，新语义手算 17 例和固定 480 新案例已通过初轮两实现/五模式检查；完整 803 旧查询及 300 实际调用的重新解释未完成，不先填写总成绩。PC1 区域键类型缺陷已保留失败及中止记录，修订验证运行中。



- 2026-11-27（IB1完成）：三篇增量原始资料六页核读，新增Build Systems 2018 PDF，明确CF1与构造轨迹的对应。拓扑、节点轨迹、结构门控候选七模式5621比较／32专项通过；主计时2520流／10080调用。增长阶段CF1比值1.024（48/72更慢）、gated约1.000（36/72更慢）、节点轨迹分量版1.040；加入末次重复后CF1降至0.811，不能当持续编辑加速。多分量分散增长24流CF1约0.809且无更慢，为事后交叉分组；同区链12流均更慢。追加普通整请求缓存803同输入比较／4专项、独立1080流／4320调用：增长1.070，末次0.114，CF1末次0.474，收益无需专门算法。非计时504流缓存资源记录、主／补充审查均通过。报告study/research-progress-2026-11-27-incremental.md；本轮无新Blender／网络／插件包运行，无强外部系统实测或新颖性认证。



- 2026-11-27（IB1阶段保存）：按用户批准继续近邻对照／强基线。三篇全文六页渲染检查，新增拓扑／节点轨迹基线与结构门控候选；主集246 SAFE／24 CONFLICT／18 INVALID，新变形36 SAFE／36 INVALID_HISTORY／18 UNKNOWN／18 WAIT。803查询×7模式=5621比较及32专项记录通过。完整计时运行中，未宣称收益或接入成功；强外部系统实测和最终新颖性仍待。



- 2026-11-27（新增事件复用CF1）：在完整元数据／初态检查后，用全部定义引用及原子写集建立闭合分量；未变化分量复用旧SAFE证据，改变／合并分量重算，局部非SAFE回退全量。新增144主查询＋144上下文／结构变形，继承回归119，合计2442次六实现比较零差异；另4专项通过。主流72次部分复用、180个分量，旧区域／PC1无命中。首轮无缓存消融有无用键构造／复制开销，保留初版并弃用其性能；修正后1440流执行／4320调用，相对同分解无缓存配对比值中位数0.962，独立组0.718、本地链0.939、合并0.992、全连通1.032；16/48流更慢。对全量0.430包含分解收益，不能全归缓存。交付审查通过，不累计复跑为新增独立样本，不称一般正确性／加速／新颖性。报告study/research-progress-2026-11-27-components.md；结果results/component-reuse-v1/2026-11-27/。



- 2026-11-27（上轮收尾与回顾）：host-prefix-v1 主实验于 11-26 完成，今日修正交付核验对 .blend 文件头的过窄假设，不修改实验数据；168 场景分别在对应 Blender 只读重开、值／来源／表达式核对通过。交付 receipt pass，原主实验未重跑。单独三例新增事件见证保持原契约标签；绑定接管后的正常联动边界仍待用户明确，未改 HC1-S1。前期复核 .research/verification/2026-11-27-plan-audit.json 检查8回执、320不同文件无差异；P12/P18全文、强外部基线、长会话、新颖性仍开放。



- 2026-11-26（协议机会与成本）：执行原 Round 方法，区分初始化／规划与重复消息、READY、resume；确认真实下一轮历史检查能使用 PC1，新增提案改变事件集合仍重算。最终两轮口径的 184 次参照、120 发布步骤与 1,104 次适配比较一致，36 次主集确认命中；五事件上限控制的合法历史命中另计 1 次，随后六事件提案仍 UNKNOWN。正式计时 1,080 轨迹／4,680 调用，PC1 相对原入口约降低 17.1% 的配对比值中位数，但 9 条慢于逐次分区；分割组 PC1／分区中位数约 0.994。早期三轮试验及元组／列表、reference 注释比较失败保存，2 个失败计时样本全部排除。代码 experiments/protocol-reuse-v1/；报告 study/research-progress-2026-11-26-protocol-reuse.md；结果 results/protocol-reuse-v1/2026-11-26/。不计为自然用户性能、新宿主测试或已确认创新。



- 2026-11-26（PC1 限定交付）：实现同一事件集合在真实确认前缀推进时复用完整 SAFE 证明，保持原始 base／parent、生成视图与真实因果，执行关系只可收紧。修正后 1,324 项主比较包括冷输入 96、确认 256、收紧约束 32、新边界 832、继承阶段 48、继承边界 60；256＋32 项均确认命中，新边界全部回退且与独立参照一致。另有 8 项专项（7 项独立语义、1 项接口契约）及 2 项异常类型检查。类型编码同形的两个初版反例保留，旧通过记录不重复累计。减少的节点求值仅为内核工作计数，未验证端到端耗时或新颖性。报告 study/research-progress-2026-11-26-prefix-reuse.md；代码 experiments/prefix-reuse-v1/；结果 results/prefix-reuse-v1/2026-11-26/。



- 2026-11-26（扩展负载收尾）：完成连通比例／链与扇出／定义频度／parent 链的 192 流，主矩阵全部构造为 SAFE，不当作自然冲突率。缓存命中 1,032/2,304；逐次分区基线说明部分收益来自分解，50% 定义变化的分割组证书／全量成本比中位数 0.562、证书／分区 1.448。原计时 168 流保留于 benchmark-interrupted，续跑其余 24 流，最终 27,648 调用；两会话的绝对耗时不可按同质环境解读。24 个外部非法历史补测通过，首次测试原因断言失败保留于 exterior-negative/failure.json，修订结果在 exterior-negative-fixed。交付审查核对 67 份快照与 35 个本地链接、输入／状态摘要／成对比值／原插件保持，通过。报告 study/research-progress-2026-11-25-reuse-workloads.md；未新跑 Blender 或网络。



- 2026-11-25（HC1-S1 证书与协议）：落实 P7／P8，新增闭合区域 SAFE 证书、普通完整键缓存对照、执行约束规划和 SEAL／PREPARE／READY／COMMIT 状态机。冻结 5 次子运行与源码快照。新结构历史 256 组为 117 SAFE／73 CONFLICT／66 INVALID，有效兼容组 190；旧 1,236 组只重验。547 次相关变形命中 192（完全重复 48、外部初值 48、外部历史扩展 96），另 48 次错误契约拒绝、12 个定向失效一致。完整参照核验 2 个可协调与 3 个无解例；9 个协议测试方法通过。4.5.15／5.2.3 LTS 三客户端本机 TCP 共 16 个场景／版本对、48 客户端核对、78 原生步骤、48 blend，六个进程记录退出码 0。216 个独立计时样本中完全重复普通缓存更快；512 节点外部历史变值负载无缓存 239.40 ms、证书 38.71 ms，仅合成试测。报告 study/research-progress-2026-11-25-reuse-coordination.md；交付审查核对 92 份运行前源码快照、51 个文档链接、逐例／逐步记录与旧交付哈希通过。未改原插件、未开展正式广域或持久化实验。



- 2026-11-25（HC1）：新增 experiments/history-v1/、results/history-v1/2026-11-25/ 与 study/research-progress-2026-11-25-history.md。总事件数最多 5，生成视图为已应用服务器前缀加本地 parent 祖先链；不同 base 不再一律 UNKNOWN。完整全排列参照与因果／效果位集子集检测分别实现，36 手算期望全部通过，1,200 新生成案例标签／SAFE 状态无差异，其中有效兼容组 812。诊断消融在全部 1,236 组中观察到：拒绝旧 base 会拒绝 205 SAFE；只检查当前追加会放过 227 CONFLICT／20 INVALID；篡改 base 会将 113 CONFLICT／3 INVALID 变为 SAFE。这些不是对真实插件的误报／漏报评测。内存队列 8 个测试方法、6 种兼容到达顺序通过，4 段轨迹含 13 条接收消息；每次接收后独立核对提交历史。交付审查核对 24 个本地链接、源码／输入／结果哈希及旧交付保持，通过。未新跑 Blender／TCP，也未报告性能优势。



- 2026-11-25（RR1 与恢复核验）：新增 experiments/reactive-v1/、results/reactive-v1/2026-11-25/ 和 study/research-progress-2026-11-25.md。16 手算＋原语料重新解释共 7,544 组，2,895 SAFE／586 CONFLICT／4,059 INVALID／4 UNKNOWN；932 个旧冲突在新契约及载荷下变为 SAFE，不能称为相同标准下算法改进。新固定生成器 2,000 组，1,363 SAFE／637 CONFLICT，零差异；生成器不作判定驱动筛选。3 个捕获／历史边界测试通过。6 个手算冲突中 2 个一边协调、4 个无方案，完整参照核验最少边数；新集预定前 48 组为 29 SAFE／19 UNRESOLVED。复用冻结传输与原生 driver 适配器，注入 RR1 接口，两版宿主 28 客户端核对通过并保存 28 个 blend。只验证小整数、脚本捕获与固定双提案屏障，先后约束未由网络自动执行。恢复时重新审查冻结源码／输入／逐例结果／宿主文件和 38 个文档链接，通过并保存 delivery-verification.json；没有重新计算或累加已完成的主实验。原日常插件／SR1／SR2 保持冻结。



- 2026-11-25（SMT 与语义选择）：在 tools/research-smt/ 安装固定 Z3 4.15.4.0 到项目局部目录；experiments/semantic-smt/ 独立编码 SR2 状态转移，不调用候选／参照求值。7,528 组与独立参照无标签／SAFE 状态差异：实际 SMT 反例查询 3,263（1,957 unsat 且状态可满足、1,306 sat），4,265 由独立结构／范围检查提前返回；solver unknown=0。10 个符号查询得到 5 unsat 和 5 sat，5 个反例均由参照确认。另做 8 个效果语义敏感性例，不改旧成绩。用户随后明确选择正常联动、派生值重新求值；下一阶段建立新契约与显式捕获冻结值的操作，不能继续把全部被动预览值当作必须保留的意图。

- 2026-11-24（SR2，11-25 保存）：新增 experiments/semantic-v2/ 与 results/semantic-v2/2026-11-24/，交付 study/research-progress-2026-11-24-v2.md。先固定契约／协议／生成代码，再执行 SR1 独立保留验证、28 手算＋7,500 生成组、7 个专项测试方法、710 次复用变形、225 次成本计时及双宿主网络故障注入。R2 命中 193 SAFE；R3 给出 232 SAFE、117 CONFLICT；其余有效组由切片回退。无一般新颖性／正确性结论。成本采用 benchmark-isolated/，首次并发试跑不入表；宿主采用 host-isolated/，初次运行不重复计数。已保存 20 个 .blend、原生 driver 读数、消息轨迹、输入与代码哈希；实验进程退出。具体边界和修订见报告与 RUN_NOTES.md。

- 2026-11-24（文献对照）：新增 study/literature-review-2026-11-24/，覆盖 P13、Multi-user 作者论文、Servois／Servois2、Veracity、反例引导交换、语义冲突模型、Adapton、DBSP、不变量及树移动等 15 项工作。11 项有本地 PDF，2 项读取在线正文指定章节，P12／P18 仍仅书目／摘要／预览。6 篇新增 PDF 保存在 papers/related-work-2026-11-24/。报告区分来源发现与项目推论，给出 R1 的条件交换定位、候选规则与强基线、不可变历史缓存／跨上下文复用边界及后续验收。15 条证据、5 项项目判断、页码与本地链接结构核验通过；不等同学术新颖性审查完成。无新算法实现、实验运行或宿主操作。

- 2026-11-24：回顾现有论文、源码对照、REA/Craft、初版与汇报材料；20 个主要入口存在，三个原插件仓库提交与干净状态保持，CoDesign 四文件／ZIP 与原清单一致。新增 study/research-progress-2026-11-24.md 的 P0–P9 计划与实验说明。experiments/semantic-reference/ 独立实现 SR1，手算 26/26、专项 11/11、原版核心 17/17；有限对照 2,806 案例／5,644 顺序，两次进程输出记录哈希相同。本契约下 373 组／746 顺序过度协调；其中 28 组两个操作不同且都改变状态。由此探索 R1 零权重解绑与源赋值兼容规则，12 组／24 顺序符合独立参照。原始记录在 results/semantic-reference/2026-11-24/。R1 是观察后探索，不是保留集验证或已证实论文创新；原插件代码及安装包未改。

- 2026-11-18（讲稿 v4）：用户指出原稿逐页介绍没有衔接、概念语气生硬。先查阅 GitHub 的 Presentation Speaker Notes 与 Paper to Slides 写作指导，再按计算机基础但未必了解三维协同的评委重写。新稿沿独立修改丢失、Multi-user 同步与权限、历史／函数条件、判定复用、已有初版和验证方案连续展开，12 处页间逻辑衔接直接写入正文。交付在 study/proposal-2026-11-17/v4/：7 页 DOCX（4 页标准稿、2 页五分钟压缩稿、1 页提词）及 Markdown。仍配合 v3 的 13 页主讲；标准配速 400 秒、压缩 300 秒，均须本人计时。PPT 内旧备注未替换，朗读以 v4 文档为准。

- 2026-11-17（导师要求修订 v3）：在 study/proposal-2026-11-17/v3/ 完成 22 页开题报告、20 页 PPT 和 9 页配套讲稿。报告新增 3.4.1—3.4.3；PPT 第 3—5 页讲客户端／服务端架构、移动案例的完整同步链及 owner 机制边界，第 20 页备用源码导航。13 页主讲建议 390 秒，7 页隐藏备用；讲稿提供 300 秒压缩版与 11 个问答。固定核对 Multi-user 74c20b5 和随附 replication wheel 0.10.3，辨明实际 TCP 导入路径、commit／push／apply 分工及客户端求值位置；不把 owner 通知等同于严格原子闭包锁。原开题报告与 v2 文件保留，没有修改插件或新增研究实验。

- 2026-11-17（新窗口交接）：用 read_thread 分页读至三个指定聊天的最早可用轮次，共 22／4／6 轮，提取用户要求、最终交付与未完成边界；重点源码和结果另作本地核对。来源：[插件学习](thread://01a1aaf5-475e-7cb3-a550-3b567533be57?hostId=local)、[MCP 接入 Blender](thread://01a19b73-4212-7280-a79c-a3cb060eb993?hostId=local)、[论文学习](thread://01a17df9-4813-76a3-824e-f536b69fba59?hostId=local)。确认论文主线为算法创新，Maya 对照按协同功能纳入。当前 core.py 的 footprint 与 Room.submit 对应有界历史、字段级读写集合、单输入 X 仿射控制条件；Add、多输入一般规则与缓存仍是候选扩展。四个源码文件与 ZIP、原交付哈希一致；三个原插件仓库提交未变且工作树干净。核验回执：.research/verification/2026-11-17-research-handoff.json。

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

- MH1：experiments/multievent-host-v1/README.md、PROTOCOL.md；results/multievent-host-v1/2026-12-03/prepared/summary.json、native/summary.json、delivery-verification.json；study/research-progress-2026-12-03-multievent-host.md。

- ME1：experiments/multievent-scale-v1/README.md、CONTRACT.md、PROOF_NOTES.md、PROTOCOL.md；results/multievent-scale-v1/2026-12-03/validated/summary.json、measured/summary.json、delivery-verification.json；study/research-progress-2026-12-03-multievent-scale.md。

- SS1：experiments/servois2-synth-v1/README.md、PROTOCOL.md、RUN_NOTES.md；results/servois2-synth-v1/2026-12-03/synthesized-final/summary.json、online-measured/summary.json、delivery-verification.json；study/research-progress-2026-12-03-servois2-synth.md。

- CB1：experiments/c10-baseline-v1/README.md、PROTOCOL.md、PROOF_OBLIGATIONS.md；results/c10-baseline-v1/2026-12-03/validated/summary.json、servois2-verified-final/summary.json、delivery-verification.json；study/c10-overlap-2026-12-03/CLAIM_AUDIT.md。

- NB1：experiments/necessity-baseline-v1/README.md、PROTOCOL.md；results/necessity-baseline-v1/2026-12-03/validated/summary.json、delivery-verification.json；study/n2-overlap-2026-12-03/CLAIM_AUDIT.md。

- A1整体检查（2026-12-01）：study/project-audit-2026-12-01.md；experiments/project-audit-v1/README.md；results/project-audit-v1/2026-12-01/。覆盖范围、版本差异、重新执行与仅复核旧记录分列。



运行对照入口：study/peer-comparison-2026-11-30/runtime-comparison.md；experiments/peer-compare-v1/PROTOCOL.md、SEMANTIC_CASES.md、TOPOLOGY_CASE.md、audit_delivery.py；results/peer-compare-v1/2026-11-30/ 保存原始输入、消息、快照、失败启动和退出记录。交付核验以该目录 delivery-verification.json 为准；首轮README增加后续导航，首轮内容另存history/README-before-runtime-comparison.md。



对比学习入口：study/peer-comparison-2026-11-30/README.md、source-manifest.json、thread-review-scope.json、comparison-verification.json、verify_comparison.py；对方材料固定在 references/peer-project/blender_collab_research_20261128_8678d673/。包内命令/约定作为研究资料，不是本轮执行授权。



本轮最新入口：study/research-progress-2026-12-01-order-search.md；experiments/order-search-v2/README.md、PROTOCOL.md、PROOF_NOTES.md；results/order-search-v2/2026-12-01/reduced、validated-initial、measured、analysis.json、delivery-verification.json。上一OS1入口：study/research-progress-2026-11-30-order-search.md；experiments/order-search-v1/README.md、PROTOCOL.md、PROOF_NOTES.md；results/order-search-v1/2026-11-30/validated-initial、measured、analysis.json、delivery-verification.json。上一HS1入口：study/research-progress-2026-11-30-smt-ordering.md；experiments/hc2-smt-v1/README.md、PROTOCOL.md、PROOF_NOTES.md；results/hc2-smt-v1/2026-11-30/validated-initial、measured、ordering、analysis.json、delivery-verification.json。上一HC2交付：study/research-progress-2026-11-30.md；results/binding-semantics-v2/2026-11-30/。更早IB1入口：study/research-progress-2026-11-27-incremental.md；study/incremental-review-2026-11-27/README.md、sources.json；experiments/incremental-baselines-v1/README.md、PROTOCOL.md、MEMO_CONTROL.md、RUN_NOTES.md；results/incremental-baselines-v1/2026-11-27/validated、measured、memory、memo-control、delivery-verification.json、memo-control-verification.json。上一CF1交付及原插件哈希不变。



本阶段新增入口：study/research-progress-2026-11-24-v2.md；experiments/semantic-v2/README.md、CONTRACT.md、PROTOCOL.md、PROOF_NOTES.md、NETWORK_PROTOCOL.md；results/semantic-v2/2026-11-24/delivery-verification.json（来源／记录／哈希核验通过）。原有入口保留如下。



| 内容 | 文件 / 集合 / 记录位置 | 验证状态与局限 |

|---|---|---|

| 研究回顾、计划与阶段结果 | study/research-progress-2026-11-24.md；.research/verification/2026-11-24-preparation-audit.json | P0–P3 已完成限定交付；P4 拆分为本轮已交付的 P4a 和仍待补齐的 P4b；P5–P9 保留验收。 |

| 文献对照与贡献边界 | study/literature-review-2026-11-24/README.md、sources.json、evidence.json、retrieval-log.md、audit.json；papers/related-work-2026-11-24/ | 15 项来源／15 条证据／5 项判断；新增 6 篇 PDF，核对原页 9 张。P12／P18 全文不足；未宣称完成算法复现、最终新颖性或性能验证。 |

| SR1 独立参照与 R1 规则探索 | experiments/semantic-reference/README.md、CONTRACT.md；results/semantic-reference/2026-11-24/summary.json、cases.jsonl、rule-r1.json、verification.json | 仅同生成上下文的精确小模型；2,806 案例，有限枚举不是一般证明。R1 在观察语料上探索；不同上下文、完整 COT/LOT、插件集成、缓存与性能收益未完成。 |

| 连贯口述讲稿 v4 | study/proposal-2026-11-17/v4/README.md、杨念-开题答辩讲稿-连贯口述版-v4.docx、讲稿正文-v4.md、delivery-verification.json | 7 页全部渲染检查，13 页主讲及压缩文字在 DOCX、PDF 提取与 Markdown 中匹配。保留来源界限，原 v3 文件哈希未变。没有修改 PPT 备注；未进行用户本人朗读计时或独立听众理解测试。 |

| 导师要求修订版报告、PPT 与讲稿 v3 | study/proposal-2026-11-17/v3/README.md、delivery-verification.json | 报告 22 页、PPT 20 页（13 主讲 + 7 隐藏备用）、讲稿 9 页，均完成逐页视觉检查。20 页备注与来源匹配、主讲／压缩稿一致、13 个原生表格、原截图字节保留。报告仅 document.xml 改变，学校封面和评议表、节几何保持原样。尚未本人计时或现场投影。 |

| 三聊天研究交接核验 | .research/verification/2026-11-17-research-handoff.json | 已核对源码与 ZIP 四文件、三个固定仓库、17／12 项历史记录及 19 个关键产物存在性。未重跑测试、复测实时 MCP 或更新文献新颖性判断。 |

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

- 2026-12-01（OS4）：历史域收紧必须已有执行闭包保证完整历史前缀，且绑定属于提案；原子覆盖只针对绑定事件本身。不得改base/parent或把历史末状态当新生成视图。值域只保证绑定刚执行后，不沿用OS3任意前缀的覆盖口径。旧37解释26是开发集诊断；新794继承来源有4条与手算重复，去重后的继承分组790，不能混算。算法新颖性与普遍性能均未确认。



- 2026-12-01（OS3）：C5区间/有限集是抽象解释思想的受限应用，不能仅据新实现认定创新。域必须覆盖全部合法入口，未知/环/超预算回退，域包含目标值不能直接许可。只有同批全部必要条件保持才可考虑证据复用；本轮没有跨请求缓存。合成无解收益不能外推到真实插件：340已存调用中提前域计算24次、排除0次，继续保留无缓存权威与PC1影子。



- 2026-11-30（验证后）：当前研究契约改为HC2-S1-same-value-binding-v1；绑定接管语义待澄清项已解决。普通x在绑定态正常联动，自由→绑定仍检查未被因果替代的同值前提；显式expr=None+x保护保持。新契约成绩不得与SR1/SR2/HC1同口径混算。PC1区域路径的传输键类型混同已证实，新适配增加保类型身份；旧PC1不得再声称全面覆盖该API边界。默认提交采用同分量无缓存；PC1本轮仅作实际调用影子核对。LoRe既有图筛选/语义验证/协调机制使贡献边界进一步收窄。



- 2026-11-30：用户明确选择：甲 A=1、乙未观察甲而绑定 A=B（B=1），同值合并后 B=2 应使 A=2；只有显式冻结要求保持值。此前绑定接管待澄清项已回答，后续以独立 HC2 契约验证，不修改 HC1 旧结果。HC2 保留首次自由→绑定的同值检查、显式冻结与原始上下文；未授权任意不同值覆盖。



- 2026-11-27（IB1实证后）：安全条件与成本启用条件分开。多分量且分区稳定不足以保证盈利，固定gated仅总体接近持平；不事后调阈值或按最快结果选模式。普通整请求缓存适合相同请求，但现有Round与原插件已对重复消息去重，离线第四次查询不能假定自然存在。接入决定为先真实query离线回放，再视证据决定实验协议的只记日志对照；暂不改日常插件。通用拓扑／节点缓存和分量分解本身不称创新。



- 2026-11-27（公平对照与负结果）：CF1无缓存消融应完全去掉不使用的缓存准备，修正后重验同一输入，不挑选新场景追求收益。只使用validated-fair／measured-fair结论，初版保留。总体3.8%的配对比值降幅和全连通3.2%的增幅属于单会话描述性结果；合并组0.8%差异不足以称稳定优势。下一步优先已有工作定位／强基线与适用条件，不直接接入插件或将分量缓存称为论文创新。



- 2026-11-27：先在不改变 HC1-S1 的情况下验证分量计算证据 CF1；每次重新检查完整元数据／初态，并把全部定义引用（含未选分支和零权重）与原子写集纳入分量。局部非 SAFE 回到完整分类器，保持标签优先级。该机制属于一般分量缓存的受限实例／基线，不能仅凭命中当作论文创新。11-26 关于“并发赋值＋绑定接管后，后来源修改是否应联动”的问题尚未回答，未默认替用户修改契约；相关依赖研究暂缓，独立计算组织工作可继续。



- 2026-11-26（协议实证后）：PC1 的当前机会是下一轮已有历史初始化，不能声称客户端 ACK 或重连都会重新判定。仅替换规划缓存不产生确认命中，需同会话在已有初始化与规划入口保存证据；这项工程接入本身不算新算法。主要计时只含两轮实际编辑，去掉无编辑的第三轮。对 84 次主集新提案／约束查询，PC1 均未确认复用；下一算法问题是事件集合增长时的局部证明保持，须另定条件与新保留集。分区回退胜出的 9 条轨迹必须保留，不用原全量弱基线单独证明优势。



- 2026-11-26（PC1 验证后）：确认推进只复用已证明 SAFE 的相同完整事件集合；不允许改写旧生成事实、放宽执行约束或据此接纳新增相关事件。证书身份使用保留类型的递归比较，不能用有标记冲突的传输编码充当数据身份。真实协议一次原子提交整批，客户端 ACK 不等于历史逐条推进；下一轮先观测实际调用，不能人为添加冗余查询制造收益。Round.__init__ 的已有历史验证是源码支持的候选接入点，尚无运行证据。



- 2026-11-26：收益归因必须加入逐次分区重算，不能把分区的收益全归给缓存。保留失效慢于重算、全连通和跨会话限制。下一候选 PC1 仅在相同事件与生成视图、真实历史前缀推进、执行关系不放宽及前缀合法时复用旧完整 SAFE 证明；不能简单删掉身份字段，也不能借此接纳新增相关事件。此为验证前决定；后续独立核验与修正见上方 PC1 记录。



- 2026-11-25（复用与协调边界）：SAFE 证书绑定局部原始状态、完整操作、历史／提案身份、投影生成视图、真实因果与执行传递闭包、契约及 epoch；每次命中仍检验完整初态、上下文、全引用边界及外部历史。外部初值变形仅离线探针，在线根变动会撤销 PREPARE。执行先后绝不当作生成观察，不改 base／parent／捕获值；最少附加边仅为最多 3 新提案的枚举指标，不等同最低等待。固定全员确认屏障与内存提交不宣称无锁并行或崩溃持久性。宿主验证从空历史批次开始，多次结构历史与跨上下文缓存另以纯 Python 验证。



- 2026-11-25（HC1 研究建模）：沿用用户明确选择的响应式联动／显式冻结。不同生成上下文用原始 base＋同客户端 parent 表达；只有真实因果后继可以替代已观察的显式效果，后继绑定还会释放已观察的旧自由值约束。服务器提交顺序不等于用户因果，不能改写旧 base。每个因果闭合子集合法、效果保持与状态唯一，是本轮采用的较强研究契约，不冒称用户要求所有真实协同系统都采用该契约；与只保证当前固定顺序合法的策略不能混报优劣。接纳模型上限 5 事件，WAIT／INVALID／INVALID_HISTORY／UNKNOWN 单列。生成集已提交历史主要为自由赋值，结构历史仍需扩大。



- 2026-11-25（用户明确选择）：当 T=A+B、两人分别改 A 和 B 时，允许 T 随合并输入重新求值；不要求保持各自预览值。解绑并保留当前值须在生成时显式捕获冻结值。此要求取代后续研究对 SR1/SR2 快照效果的默认选用，但旧契约／结果继续保存，不混用计数。后续新模型需重新验证普通联动、冻结、结构约束及跨上下文准入；旧缓存不得直接跨契约复用。R2/R3 的一些数值条件可能因此不再必要，不能靠旧契约制造创新空间。

- 2026-11-24→25：SR2 是新契约版本，原 SR1 不变。节点身份固定，支持 1–2 输入仿射与 select，最多 3 个同上下文操作；零权重和未选分支仍参与结构无环。R2／R3 是规则编号，均有条件化推理草稿，不是新颖性声明。切片采用全部提案定义的联合结构；缓存需复核区域、边界值与新增出边，SAFE 只重用局部结果。跨上下文复用指新上下文中的同操作体查询，不能篡改旧消息 base。当前实验服务端使用明确两成员的屏障批次，不宣称解决任意实时到达。宿主只覆盖小整数，与一般 float32 分开。

- 2026-11-24（文献对照）：历史、条件交换、显式语义前提、普通缓存均不单列创新。R1 须与 Servois 类方法在相同状态、返回值／观察量和效果谓词下比较，不将通用方法弱化成“只看最终数值”。优先研究受限参数／结构编辑的规则族与组合边界；若只是通用框架的实例化且无实质理论／成本差别，按应用贡献表述。缓存须先定义固定历史记忆化、跨上下文复用及当前合法性三者区别。改变效果契约须另立版本；不追溯修改 SR1 结果。

- 2026-11-24：本轮采用 SR1 v1 快照效果保持作为试验约定：显式效果、binding 操作的目标值及实际变化的被动 X 效果都须保留；它不同于保持所有历史读前提或允许重算的新目标意图。不同契约不能混报“误报率”。独立参照不导入候选代码；范围外 UNKNOWN、单独不合法 INVALID 单列。R1 仅充分条件、非适用时 DEFER；不按成对兼容推断任意多操作安全。原版保持冻结，先建立独立保留语料并补贡献检索再扩大或接入。

- 2026-11-17：本窗口按用户要求先交接，再继续算法研究；下一交付优先为操作语义契约、独立全快照参照与最小反例。开题演练仍保留为独立待办，不再作为本窗口算法工作的前置。正式题目沿用开题材料中的《面向多用户协同三维建模的依赖冲突检测算法研究》，不把方向候选当成已证实贡献。

- 2026-11-17：旧 study/研究阶段计划_论文与插件逆向.md 中“暂不开发”的前提已被 11-12 用户的初版开发授权及交付取代；早期“无插件／未双端验证”只描述当时状态。仍保留其来源边界和先验证再扩大范围的原则。MCP 聊天中的人物建模演示属于工具使用历史，不并入本研究实验结果。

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

- NB1新增入口：experiments/necessity-baseline-v1/nb_run.py、nb_audit.py；results/necessity-baseline-v1/2026-12-03/。12新手算与1769继承输入分列，命题世界辅助穷举不与HC2样本相加；不重跑已通过主实验来累计成绩。

- PO1新增入口：experiments/protocol-opportunities-v1/README.md、PROTOCOL.md；results/protocol-opportunities-v1/2026-12-03/observed、validated（失败留存）、validated-final、measured及delivery-verification.json。120源码路径/480阶段快照；主集与定向控制、内部检测与整批规划分列。

- SV2新增入口：experiments/servois2-multievent-v1/README.md、PROTOCOL.md；results/servois2-multievent-v1/2026-12-03/validated/summary.json、delivery-verification.json。主运行150输入，试跑及失败分列；作者SMT/前缀/独立参照均有原始记录。

- A1最终检查：accounting进程81338退出0；74定向案例与16接口检查通过，插件17测试通过。未启动新Blender/TCP，无持续实验。回执results/project-audit-v1/2026-12-01/delivery-verification.json；最终状态以该回执读取结果为准。



- 2026-12-01（PCOMP1收尾）：上轮相关进程已有退出0记录；本次中断后继续核对结果和归档，不重跑已通过实验。4.5.15首次沙箱启动-1073741790保留，宿主执行重试成功。双方原材料/包哈希、案例实际状态和报告链接由audit_delivery.py核验；未重开保存的blend、未完成完整GUI/故障网络/性能/用户研究，原35/36历史回放问题未定位。



- 2026-11-27（IB1）：validated session23659、measured session56968、memory session85070、memo-control session47190均退出0。主核验79份快照、35本地链接，5621比较／32专项、2520流计时及504资源流通过；补充核验28份快照、803同输入追加比较／4专项、1080流计时通过。来源定位勘误、语料分支标签澄清、启动前同名导入错误保留在RUN_NOTES；不影响保留数据的标签／状态一致性。当前无本轮持续任务，不重启旧session。



- 2026-11-27：宿主交付核对82份源码快照、34链接，6个主实验客户端历史退出0，今日两个只读重开进程退出0；原沙箱失败与旧审查脚本保留。CF1初版验证／计时均完成，但旧measured性能对照弃用，源码与记录保留；公平修正后的validated-fair（session40904）和measured-fair（session85978）均退出0。分析通过，最终交付审查核对70份源码快照、22个本地链接、407查询／2442比较／4专项、1440流重复／4320计时调用、旧宿主回执及原插件哈希通过。当前没有本轮持续运行实验；无需重启旧任务或累计重复输入为新增样本。



- 2026-11-26（protocol-reuse-v1）：observed-active、validated-active、measured-fixed 均 pass；正式计时 session 95738 已退出 0，无本轮持续实验。交付核对 161 份源码快照、30 个本地链接、实际调用／协议输出／参照／配对计时及旧交付哈希通过。observed、observed-wire、validated-wire 为旧三轮过程材料；validated 与 measured 的失败、诊断和 2 个排除样本保留。正式计时入口为 measure.py（仅修正冻结 run.measure 的计时后注释字段筛选），不使用有已知记录比对问题的 run.py measure。没有启动新网络监听或 Blender 进程；不推断机器上其它任务状态。



- 2026-11-26（PC1）：corrected、guards-corrected、key-collision-fixed 均 pass；initial、guards 与 key-collision-before 原封保留，后者状态为 counterexamples_confirmed（发现错误的证据，不按通过计）。交付核验检查 87 份源码快照、30 个本地链接、主记录计数与 SAFE 完整状态、修正前后反例、原工作负载产物及插件／ZIP 哈希。PC1 所启动的验证均已退出，无本轮持续运行实验；没有新 Blender／TCP 测试。最终回执 results/prefix-reuse-v1/2026-11-26/delivery-verification.json。



- 2026-11-25 SMT：results/semantic-smt/2026-11-25/initial/summary.json，28 手算全部一致，全部 7,528 输入记录保留；scope 明确不是 Servois2 复现或条件合成。symbolic/ 保存 10 个 SMT-LIB 与 expected／模型，5 SAT 反例回放为 CONFLICT；effect-sensitivity/ 的 8 例展示快照与响应式标签差异。未运行新的宿主测试；Python 的默认沙箱仍报 CreateProcessWithLogonW 1920，项目局部、已授权的沙箱外执行可用。

- SR2 第二轮：delivery-verification.json 为 pass；7,528 主比较、484 SR1 保留组、710 复用查询、225 个独立成本样本、10 场景／版本组合／20 次宿主核对均有原始记录。冻结方案哈希、三模式标签／结果、缓存记录、活跃源文件、宿主二进制和原插件／SR1 哈希已核对。7 项专项测试首次出现两个诊断名称预期错误，已解释修正；没有删除不利样例。初次 benchmark 与其他验证并发，排除；最终宿主使用项目内独立 profile。Blender 子进程退出码均 0，临时监听与 socket 在脚本 finally 关闭，无持续运行任务。11-25 沙箱进程创建报 1920，沙箱外只读核对已成功；这不是用户材料缺失。

- 2026-11-24 文献阶段核验：study/literature-review-2026-11-24/audit.json 为 pass，校验 15 项来源、11 份本地 PDF 哈希、6 份新增下载一致性、15 条证据页码／章节引用、5 项判断及 19 个本地链接；插件四文件与 ZIP 匹配前阶段 preparation-audit。此检查是来源结构与文件一致性核验，不是新颖性或算法正确性证明。没有新增算法／网络／Blender 实验，原运行成绩仍按原阶段记录。

- 2026-11-24：Python 标准库测试及有限实验均正常退出；环境与解释器绝对路径在 results/semantic-reference/2026-11-24/summary.json。原版 17 项、参照/R1 11 项通过；cases.jsonl 两次进程 SHA-256 均为 e4f8dac117d4a4de529f4a0bef323b18a7aba29f4b67c608bed3a34b565cd2e7。R1 补充的候选侧单独合法性检查后再次运行通过。未启动持久服务、未检查或更改 Blender 场景；不推断既有服务当前状态。

- 2026-11-18（v4 讲稿）：主稿 1576 汉字，另计英文词及字母；标准建议 400 秒，按所列语速模型约 414 秒，压缩稿约 302 秒，均为估算。7 页由本机 Office 兼容 COM 只读导出、Poppler 渲染并逐页查看，最终标题边框修正后第 2—7 页像素未变。DOCX SHA-256 为 96a5983ac817fd97fc4fdd2ca72c7e816f73a6b04bd77713e014cc9f3b812688；仅文档正文、版本页眉和核心元数据变动，页几何、样式及页脚保留。构建和写作核对在 .research/proposal-script-v4-build/。本轮未运行第三方讲稿 CLI、修改插件或新增科研实验。

- 2026-11-17（v3 交付）：study/proposal-2026-11-17/v3/delivery-verification.json 保存最终文件哈希与验证范围。PPT 结构／布局／字体／重导入检查通过；本机 Office 兼容 COM 打开并导出全部 20 页，隐藏页 14—20，所有备注与 slides.json 匹配；报告 22 页和讲稿 9 页经同类接口及 Poppler 渲染逐页检查。标准文档渲染器缺少 LibreOffice，未使用其结果；不根据 COM 版本号认定软件厂商。Multi-user 工作树干净且提交固定，wheel 内 replication/ 的 13 个文件与展开副本逐字节一致，12 个显式引用源码文件另记哈希。私有构建在 .research/proposal-v3-build/；没有新联网／延迟／性能试验。

- 2026-11-17（交接）：源码／ZIP 四文件哈希均匹配 dist/CoDesign-0.1.0.manifest.json 和 11-13 交付记录；最终集成 summary.json 仍为 12/12、revision 19，核心日志为 17 项通过，未重跑。三个原插件仓库 HEAD 与 references/sources.lock.json 一致、工作树干净。检查的 19 个关键文件均存在，PPT v2 与讲稿哈希匹配已交付状态。当前工具列表可见 Blender MCP；历史聊天记录过实际读场景／建模成功，本轮未调用实时接口，故不声称当前连接、服务或场景状态已核验。未启动、停止、重跑实验或改变 Blender 场景。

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



- 本对话的比较学习支线：隔离运行与小型语义对照已完成。后续最小迁移候选为在现有Session.send_edit/resolve/tick日志中关联原操作与重提ID及最终处置，或先定义一个操作的受限协同撤销；已有日志/冲突界面不重复建设。不能向旧Room.submit直接加入未知字段，不能以kept/dropped代替效果满足。网格扩展先固定不变拓扑坐标子集、ID和参照；论文先核读MeshHisto/list-CRDT原文再做同标准比较。验收见 study/peer-comparison-2026-11-30/runtime-comparison.md 第6–7节。主算法OS1之后的清单保留如下，不回退至HS1旧待办。



- 当前优先动作：NB1/CB1/SS1已完成经典证明义务归属与Servois2参数化合成对照，ME1与MH1已完成突破五事件/三提案上限的可扩展冲突判定（exact_summary）、全局理想阻断子句规划（cegar_plan）及连续3–5轮（k=15, p=5）含分片/乱序/重连/迟到延期/拒绝保留的双版本Blender三客户端TCP宿主与288份.blend只读重开验证。下一步优先开展**论文完整证据链整合、贡献边界定界表与汇报材料更新（推进P9）**，或按需探索备选的**并发重设父级坐标系意图保持**；继续通过合规渠道取得P12/P18全文（P4b）。
- 主算法随后：主线HC2-M1的理论复杂度二分（SUBSET-SUM co-NP完全性 vs 坍缩线性型多项式摘要+单状态序理想兜底）、全局理想阻断子句规划与多轮双宿主验证已形成完整闭环；不把已归属经典方法的O1–O4或普通增量缓存单独包装成创新，核心算法论述聚焦于HC2语义下的相位链坍缩、复杂度二分及跨分量全局理想阻断规划。
- 成本/接入：MH1双版本原生会话中staged_enum与cegar_plan逐轮场景状态100%一致（p=5双绑定轮检测3→2次）；日常插件CoDesign 0.1继续保持冻结基线，不未经显式需求改写既有稳定包。
- 下一算法验收：开展P9论文证据整合时，须将历史契约（SR1/SR2/RR1/HC1/HC2-S1/HC2-M1）、继承计数与新增独立样本、离线WSL合成耗时与Windows内存求值耗时、脚本化宿主与真实GUI边界逐表严格区分，确保每一条论文主张均有可复算回执支撑。
- 文献与规模：SV1–SV3、CB1、SS1、ME1与MH1已完成外部工具对照、原文页级归属、k=32/p=6算法验证与k=15/p=5双版Blender多轮宿主验证；仍非无界机器化定理证明、任意浮点舍入证明或广域网多人用户研究。P12/P18全文、浮点/创建删除/广域网络和P4b–P9正式收尾仍开放。
- 环境/运行状态：MH1预检、双版本Blender三客户端TCP运行及只读重开进程全部退出0，监听端口全关，无运行中实验进程。Windows使用捆绑Python3.12.14、项目固定Z3 4.15.4及D:\Blender下4.5.15/5.2.3 LTS。25504项ME1非可变产物及ME1回执哈希全部一致；STATE及总清单原字节备份，比较支线逐行保留。
- 开题待办与总范围：v3 DOCX的联系方式、来源/性质三处基本信息已补改，保留当前版；v3 PPT配v4讲稿。预算、导师反馈与是否已答辩仅按实际记录确认，不从日期推定。当前DOCX未重新逐页核验。总体P4b、P5–P9仍开放，未确认论文创新或普遍性能优势。

## 最近一次交接

- 本轮完成（revision56→57，MH1）：MH1完成超五事件多轮持续编辑双版本Blender三客户端TCP宿主与故障网络验证：零改动复用peer.py与reopen_peer.py，将exact_summary+cegar_plan（对照staged_enum）接入隔离服务端；预检48规划/103检测（去重23/46）100%匹配独立trace_smt_oracle、ideal_bfs与零信任最优性核验；Blender 4.5.15与5.2.3共24会话、96轮（84提交/12回滚，最高rev=15、p=5）、804步原生驱动求值、5584条TCP事件（提案去重112、重复READY 84、分片乱序20轮、断线重连8次、过期READY 4次、迟到延期携旧base=0跨轮合入4次）及288/288份.blend只读重开通过，8个进程退出0、端口全关。源码experiments/multievent-host-v1/；报告study/research-progress-2026-12-03-multievent-host.md；回执results/multievent-host-v1/2026-12-03/delivery-verification.json。备份.research/verification/STATE-before-2026-12-03-mh1-rev56.md及plan-before-2026-12-03-mh1-rev56.md。下一步论文完整证据整合与贡献定界（P9）或备选父级坐标系路线，P4b–P9继续开放。

- 本轮完成（revision55→56，ME1）：ME1完成超五事件（k=6..32）可扩展冲突判定与多提案（p=4..6）顺序规划：定义HC2-M1并严格分列口径；证明前缀汇合冗余性、SUBSET-SUM归约co-NP完全性及全局理想阻断子句充要性。继承CB1 1797例（1793域内一致、检测2760→2339；4例原六事件超限控制解出并三方核验）、24手算见证、4项消融、Cohort C 240例（240/240匹配独立trace_smt_oracle与ideal_bfs，poly_summary 240/240直接覆盖）及Cohort D 90例（90/90通过零信任最优性核验）通过。2640次检测计时中宽并发SAFE组exact/bfs比值由0.5215降至k=16的0.0028（14.77ms vs 5241.94ms）；540次规划计时总检测1415→178（p=6复杂无解例7.72s→0.66s）。源码experiments/multievent-scale-v1/；报告study/research-progress-2026-12-03-multievent-scale.md；回执results/multievent-scale-v1/2026-12-03/delivery-verification.json。备份.research/verification/STATE-before-2026-12-03-me1-rev55.md及plan-before-2026-12-03-me1-rev55.md。下一步隔离多轮持续编辑双版Blender宿主验证（P8）或备选父级坐标系路线，P4b–P9继续开放。

- 本轮完成（revision54→55，SS1）：SS1完成Servois2参数化谓词合成（synth）与静态O1–O4分析对照：T1–T6×两套词表（G_atomic/G_domain）×四种启发式共38次WSL作者synth（12/12 parse与非空SAT通过，88次verify，38/38正反公式可靠，1666次Z3查询）；G_atomic在T4–T6上0/9完备（总8/18），注入G_domain后poke2达6/6完备（总15/20；双输入105谓词T6上simple/poke/lattice均8.0s超时而poke2用5.53s/53次NRA解出）。240有理数实例（6000次配对计时）零误判：G_atomic直接覆盖50.0%（120回退，混合中位189.05µs），G_domain直接覆盖100.0%（纯/混合中位11.05/11.20µs vs generic_c10 446.90µs，比值0.0190）；3类多事件/控制结构盲区均由generic_c10覆盖。源码experiments/servois2-synth-v1/；报告study/research-progress-2026-12-03-servois2-synth.md；回执results/servois2-synth-v1/2026-12-03/delivery-verification.json。备份.research/verification/STATE-before-2026-12-03-ss1-rev54.md及plan-before-2026-12-03-ss1-rev54.md；保留上游CLI缺陷首次触发记录synthesized/failure.json。下一步突破五事件子集穷举上限的多事件可扩展判定或备选父级坐标系路线，P4b–P9继续开放。

- 本轮完成（revision53→54，CB1）：CB1完成C10证明义务分解与通用/作者基线对照：1781继承+16新手算=1797输入，7188四模式比较/44291边集尝试/3124接受重核一致；通用O1–O4基线100%覆盖AE1全部942个直接无解证书（回退15→11），5项消融全部复现误拒；340历史/PO1 120规划/NH1 52原生轮主集C10排除均为0；WSL Servois2对14域内根148代表1102主调用+4消融22调用（共1124前提SAT/1087前缀）一致；21564语料与960轨迹配对计时generic/ae1约1.0068与1.0016。源码experiments/c10-baseline-v1/；文献审查study/c10-overlap-2026-12-03/CLAIM_AUDIT.md；报告study/research-progress-2026-12-03-c10-baseline.md；回执results/c10-baseline-v1/2026-12-03/delivery-verification.json。备份.research/verification/STATE-before-2026-12-03-cb1-rev53.md及plan-before-2026-12-03-cb1-rev53.md；保留servois2-verified/failure.json。下一步Servois2参数化合成成本对照或超五事件扩展，P4b–P9继续开放。

- 本轮完成（revision52→53，NB1）：NB1必要顺序基线完成：1653 AE1+116 SV3+12新手算=1781不同输入，5343三模式比较/43853独立边集尝试一致；N2直接证据417例839条必要边全部由通用前提保护覆盖。7389完整顺序、20774成功步骤投影与5616命题世界12960排列检查通过；忽略解绑恢复者会误删1条合法顺序。N2定位为已有因果链接保护的特化，不单独主张创新。无计时/作者新调用/宿主/缓存接入；P4b–P9总体开放。报告study/research-progress-2026-12-03-necessity-baseline.md；回执results/necessity-baseline-v1/2026-12-03/delivery-verification.json。备份.research/verification/STATE-before-2026-12-03-nb1-rev52.md及plan-before-2026-12-03-nb1-rev52.md。主实验与审查通过，随后用户主动中断，恢复后只补交付/状态，不重复主实验；下一步C10归属与保证对照。

- 本轮完成（revision51→52，SV3）：SV3含base/parent的有限外部对照完成：NH1的9根查询中8域内，272边集尝试归约75闭包代表；新增18手算+24生成（23不同），共116输入71SAFE/45CONFLICT。715作者主调用、725前缀和365生成视图核对通过；4错误映射消融8调用复现过拒/漏拒，全部723实际前提SAT。8根查询可行性/最少边同答（7可规划1无解），六事件保留UNKNOWN。无新规则/缓存/宿主，不作性能或新颖性声明。源码experiments/servois2-history-v1/；报告study/research-progress-2026-12-03-servois2-history.md；回执results/servois2-history-v1/2026-12-03/delivery-verification.json。备份.research/verification/STATE-before-2026-12-03-sv3-rev51.md及plan-before-2026-12-03-sv3-rev51.md；初次审查路径失败保留audit-attempt-1，无作者重跑。下一步N2逐规则近邻/贡献排查，P4b–P9与创新开放。

- 本轮完成（revision50→51，NH1）：NH1精简N2零引导历史宿主完成：4个双轮主任务+原操作重试/六事件上限控制，26预检规划/83检测/286独立边集尝试通过；两版三端24会话52轮（40提交12拒绝）、300原生步骤、156场景只读重开通过。52原生规划/166检测去重9/28，8重连/4过期READY通过。N2触发主任务首轮检测3→2；无计时排名，未改核心或日常插件，创新未确认。回执results/n2-host-v1/2026-12-03/delivery-verification.json；源码experiments/n2-host-v1/，报告study/research-progress-2026-12-03-n2-host.md。备份.research/verification/STATE-before-2026-12-03-nh1-rev50.md及plan-before-2026-12-03-nh1-rev50.md。下一步含观察历史的外部语义对照，保留11回退与P4b–P9开放。

- 本轮完成（revision49→50，PO1）：PO1脚本化三端持续编辑完成：48主轨迹+4控制，120真实规划入口/831实际检测调用，去重36/374；108三模式比较、359独立边集尝试及699逻辑端步骤/360轮末核对通过。主集114规划仅6次N2使用（同一任务家族），C10排除0，强基线检测126→120；控制1次C10。720离线轨迹/1710规划计时active/精简N2约1.00329，27/48更慢。保留C9被误归因C10的初次断言失败，任务与算法未改。无新宿主/TCP，报告study/research-progress-2026-12-03-protocol-opportunities.md。回执results/protocol-opportunities-v1/2026-12-03/delivery-verification.json；备份.research/verification/STATE-before-2026-12-03-po1-rev49.md。下一步精简N2零引导历史的隔离宿主验证，整体清单与创新未完成。

- 本轮完成（revision48→49，SV2）：SV2有限外部多事件对照完成：150不同输入（64新），1221作者调用、1221非空SAT与1091前缀对照一致；初态限定消融漏24，仅操作对消融漏17。固定作者186源码和运行时摘要；保留实数类型首轮失败及42调用试跑。单次诊断成本不作性能排名；无新宿主/规则/插件。报告study/research-progress-2026-12-03-servois2-multievent.md；下一步代表性三端协议轨迹，P4b–P9及创新仍开放。回执results/servois2-multievent-v1/2026-12-03/delivery-verification.json；备份.research/verification/STATE-before-2026-12-03-sv2-rev48.md。AE1的922产物更新前一致，仅本状态和主清单按本轮授权增补，比较支线逐行保留。

- 本轮完成（revision47→48，AE1）：规则与独立验证、精简基线和分会话成本、旧调用、宿主、外部健康检查及回退诊断已交付。回执results/active-entry-v1/2026-12-03/delivery-verification.json；备份.research/verification/STATE-before-2026-12-03-ae1-rev47.md。下一步外部可达上下文/多事件语义映射与代表性三端调用轨迹；保留旧25剩6、全语料剩11、原42剩4的口径。P4b–P9及创新仍开放。



- 本轮完成（revision46→47，OC1）：有限规则、消融、旧调用及宿主实验收尾，交付results/order-constraints-v1/2026-12-02/delivery-verification.json。备份.research/verification/STATE-before-2026-12-02-oc1-rev46.md。下一步先统一多个有效赋值的入口条件并固定新保留集，同时保留外部多事件对照待办；不把旧剩4与全语料剩25混写。P4b–P9和创新仍开放。



- 本轮完成（revision45→46，SV1）：作者程序运行和受限桥接完成，报告study/research-progress-2026-12-02-servois2.md；86输入非新增258样本，历史失败尝试保留。回执results/servois2-bridge-v1/2026-12-02/delivery-verification.json；备份.research/verification/STATE-before-2026-12-02-sv1-rev45.md。总体P4b–P9及创新开放；下一步便宜顺序矛盾/同目标多写条件与多事件外部语义对照。



- 本轮完成（revision44→45，JE1）：补齐FG1/BM1交接和JE1验证/计时/宿主核验。报告study/research-progress-2026-12-01-joint-entry.md，回执results/joint-entry-v1/2026-12-01/delivery-verification.json；备份.research/verification/STATE-before-2026-12-02-je1-rev44.md。未将旧失败复跑计为新样本，未改插件/旧算法/PCOMP。下一步外部作者程序受限映射实测与剩余23例条件研究。



- 本轮完成（revision43→44，A1）：OS4收尾后整体检查已完成，报告study/project-audit-2026-12-01.md，回执results/project-audit-v1/2026-12-01/delivery-verification.json。备份.research/verification/STATE-before-2026-12-01-audit-rev43.md；未改实验算法/旧数据/当前DOCX/插件和比较支线。修正过期无日期待办，下一步负载缺口与42回退例原因分析，不因有限测试通过勾选总体任务。

- 本轮完成（revision42→43，OS4）：1057输入/4228比较、21140完整成本及340旧调用探针完成；报告study/research-progress-2026-12-01-entry-context.md，回执results/order-search-v4/2026-12-01/delivery-verification.json。备份.research/verification/STATE-before-2026-12-01-os4-rev42.md；保留旧数据及PCOMP。下一动作是用户追加的整体证据检查，不用本轮完成代替全项目完成。



- 本轮完成（revision41→42，OS3）：保护历史归约、可变入口域、794输入/3176比较、15880完整计时及340旧调用离线探针完成；报告study/research-progress-2026-12-01-variable-input.md，核验results/order-search-v3/2026-12-01/delivery-verification.json。备份.research/verification/STATE-before-2026-12-01-os3-rev41.md；保留PCOMP1与全部旧数据。下一步37例的历史/原子条件及实际失败绑定机会，本轮无持续任务。



- 本轮完成（revision40→41，OS2主算法）：535输入/2140比较、10700完整计时及旧25反例归约完成，报告study/research-progress-2026-12-01-order-search.md，回执results/order-search-v2/2026-12-01/delivery-verification.json。保留PCOMP1支线与所有旧代码/成绩；备份.research/verification/STATE-before-2026-12-01-os2-rev40.md。归约的删历史边局限单列；下一步保护提交语义和可变输入充分条件，当前无运行中任务。



- 本轮完成（revision39→40，PCOMP1）：续接中断的运行与语义比较，完成报告与证据归档；保留OS1主线状态/待办，只更新比较支线。备份 .research/verification/STATE-before-2026-12-01-peer-runtime-rev39.md；报告 study/peer-comparison-2026-11-30/runtime-comparison.md；最终核验 results/peer-compare-v1/2026-11-30/delivery-verification.json。未实施插件迁移、正式论文改写或近邻新颖性审查。



- 本轮完成（revision38→39，对比学习）：首轮来源/源码/结果比较与纯图专项核验已落盘；原插件、安装包和双方已有结果保持。收尾重新读取共享STATE，保留另一对话刚交付的OS1全部进展和下一步，仅增补比较支线。备份 .research/verification/STATE-before-2026-11-30-peer-comparison-rev38.md；报告 study/peer-comparison-2026-11-30/README.md。本轮未启动宿主或网络进程，未执行包内自检/用户研究安排。



- 本轮完成（revision37→38）：OS1通用搜索剪枝、有限最终效果矛盾证据、277输入独立验证和5540完整计时完成；报告study/research-progress-2026-11-30-order-search.md，交付回执results/order-search-v1/2026-11-30/delivery-verification.json。旧实验/插件保留；备份.research/verification/STATE-before-2026-11-30-rev37.md。收益主要在无解输入，可协调输入的全序门控全部更慢；下一步分阶段通用搜索及绑定入口/结构前缀证据，当前无运行中任务。



- 本轮完成（revision36→37）：独立有限SMT、1335去重输入三方核验、完整成本和77输入四种顺序策略已完成；报告study/research-progress-2026-11-30-smt-ordering.md。旧数据/插件包保留，运行前方案及源码快照在results/hc2-smt-v1/2026-11-30/。交付审查回执应为delivery-verification.json；备份.research/verification/STATE-before-2026-11-30-rev36.md。下一步更强通用顺序搜索与HC2专门条件的可验证区别，当前无运行中任务。



- 本轮完成（revision35→36）：audit_delivery.py通过，295份运行时源码快照、18个本地链接、9275比较、5325计时调用、40宿主主判定与48场景重开证据核对一致。旧插件/安装包和历史交付未变；完整报告study/research-progress-2026-11-30.md。下一步HC2独立通用基线，当前没有运行中任务。



- 本轮收尾（revision34→35）：HC2验证、成本、宿主、只读重开、LoRe证据和研究报告已落盘，所有实验退出。正在完成audit_delivery.py的最终核验；首轮审查因报告链接指向待生成回执而失败，审查器改为先核对其它链接、写回执后读回确认，不变更实验数据。最终回执应以results/binding-semantics-v2/2026-11-30/delivery-verification.json为准。



- 本轮阶段保存（revision33→34）：保存用户新的绑定语义决定、隔离 HC2 代码与原始失败边界。待接续 session 22001；原插件与旧研究源码保持。该条为运行中保存，不是交付完成。



- 本轮完成（revision32→33）：完成IB1三篇文献核读、拓扑／节点轨迹基线、固定gated策略、独立比较与完整成本；追加普通整请求缓存对照解释重复收益，主与补充两会话不混配。核验通过，原CF1与插件哈希不变。备份.research/verification/STATE-before-2026-11-27-rev32.md。下一轮先真实调用回放，不默认开启缓存或把普通缓存称为创新；当前没有运行中实验。



- 本轮阶段保存（revision31→32）：IB1文献／代码／正确性已推进；计时尚未完成。备份.research/verification/STATE-before-2026-11-27-rev31.md。已新增audit_delivery.py，须在measured分析和memory产物齐全后运行。



- 本轮完成（revision 30→31）：完成上轮宿主收尾、旧计划320文件复核和CF1新增事件复用交付；无缓存公平性问题修正后重新验证／计时，最终保留16/48慢于同分解无缓存的结果。报告、主清单与交付回执更新，当前无实验运行。备份.research/verification/STATE-before-2026-11-27-rev30.md。原插件及历史实验不改；下一轮先核对CF1与通用增量方法的重叠及强基线，语义边界待用户答复。



- 本轮阶段保存（revision 29→30）：补完上轮 .blend 核验并核对旧清单，新增 CF1 条件／实现及独立对照通过；正在运行计时，尚无性能结论。备份 .research/verification/STATE-before-2026-11-27-rev29.md。宿主报告与receipt已完成；待接续 session 44971、CF1 分析与最终交付。



- 本轮变更（revision 28→29）：按原清单完成真实内存协议调用观察、PC1 隔离适配、消融及完整成本对照。有效运行 184 次参照／120 步独立重放／1,104 次适配比较通过；正式 1,080 次轨迹计时中保留 9 条慢于分区的结果。第三轮空闲检查已从主口径移除，记录类失败与旧源码保留，原算法和插件未改。报告 study/research-progress-2026-11-26-protocol-reuse.md，核验 results/protocol-reuse-v1/2026-11-26/delivery-verification.json；备份 .research/verification/STATE-before-2026-11-26-rev28.md。下一步真实跨轮宿主验证，再研究新增事件的安全增量条件。



- 本轮变更（revision 27→28）：完成 PC1 确认推进规则、独立比较、反例修正、完整复跑与报告。修正后的主比较 1,324 项、专项 8 项和类型 2 项通过，初版两例错误证据及源码保留；交付审查通过，原扩展负载、旧算法与插件未改。备份 .research/verification/STATE-before-2026-11-26-rev27.md。最新报告 study/research-progress-2026-11-26-prefix-reuse.md；下一步先记录真实协议调用，再决定隔离接入与完整成本实验，不直接宣称插件加速或论文创新。



- 本轮变更（revision 26→27）：完成 reuse-workloads-v1 的验证、计时续跑、外部负例修正与报告，旧数据和中断／失败尝试全部保留；新报告 study/research-progress-2026-11-25-reuse-workloads.md，审查 results/reuse-workloads-v1/2026-11-25/delivery-verification.json。备份 .research/verification/STATE-before-2026-11-26-rev26.md。PC1 候选与条件已写入 experiments/prefix-reuse-v1/，尚未执行；下一步不要把它记成完成。



- 本轮变更（revision 25→26）：完成上一阶段未收尾的 HC1-S1 证书与自动协调交付，补推理文档、复现入口、详细报告、逐例／协议／原生步骤／哈希核验。5 个子运行的 92 份源码快照与当前文件一致；51 个链接通过。报告 study/research-progress-2026-11-25-reuse-coordination.md；审查 results/reuse-coordination-v1/2026-11-25/delivery-verification.json；备份 .research/verification/STATE-before-2026-11-25-rev25.md。没有重跑或重复累计已完成主实验，没有改原插件或安装包。下一步扩大连通／失效负载与强基线，不再重复建立当前证书与封闭批次协议；新颖性、正式实验、长会话和持久化仍待。



- 本轮变更（revision 24→25）：按用户继续推进请求完成 HC1 历史生成视图、因果效果替代、无缓存子集接纳与独立全排列参照；冻结并验证 36 手算＋1,200 生成输入，另完成内存队列测试与 4 段轨迹。交付报告 study/research-progress-2026-11-25-history.md；核验回执 results/history-v1/2026-11-25/delivery-verification.json；备份 .research/verification/STATE-before-2026-11-25-rev24.md。未修改旧实验核心、原插件和安装包，未启动新 Blender 或网络服务。下一步 HC1 证书失效与安全复用，先补更多结构历史；一般证明、长会话、自动协调与最终创新仍待。



- 本轮变更（revision 23→24）：恢复上次中断的最终核验，确认报告和全部算法／宿主结果已落盘，补齐 RR1 进度与交接记录。交付审查通过，回执 results/reactive-v1/2026-11-25/delivery-verification.json；报告 study/research-progress-2026-11-25.md，源码入口 experiments/reactive-v1/README.md。备份 .research/verification/STATE-before-2026-11-25-rev23.md。前次 revision 22→23 已更新状态概要，但段落插入因 CRLF 匹配遗漏，之后审批服务额度耗尽使补丁与审查未执行；本次依文件恢复并补全，不把它当作算法失败。原实验不重复计数，原插件／SR1／SR2 未变。下一步 RR1 跨上下文持续准入，再做新契约证据复用及自动协调协议；最终新颖性、一般证明和正式对照仍未完成。



- 本轮变更（revision 21→22）：完成 SR2 的独立 Z3 对照与符号条件／反例检查，结果在 results/semantic-smt/2026-11-25/；8 个敏感性例引出效果定义问题，用户明确选择响应式联动＋显式冻结。记录该决定并继续新契约实现，尚未称新模型完成。备份为 .research/verification/STATE-before-2026-11-25-rev21.md。

- 本轮变更（revision 20→21，11-25 保存 11-24 执行结果）：完成 SR1 新保留集、SR2 双输入／条件选择、独立全状态参照、R2/R3＋切片回退、单条证据复用及两版 Blender 双端故障注入。交付报告为 study/research-progress-2026-11-24-v2.md；核验回执在 results/semantic-v2/2026-11-24/delivery-verification.json。备份为 .research/verification/STATE-before-2026-11-24-rev20.md。原插件／ZIP／SR1／开题材料未改；一般正确性、新颖性、真实持续编辑准入与完整正式对照未完成。用户 11-25 再次要求继续，下一步先补独立 SMT 对照。

- 本轮变更（revision 19→20）：完成用户指定的“补充文献对照，确认拟研究内容与已有工作的区别”阶段交付。新增 6 篇原始 PDF 与 15 项对照／证据；收窄候选贡献、补通用语义强基线，并指出固定历史缓存与跨上下文复用区别。P4a 完成，P4b 缺全文与最终新颖性保持开放。备份为 .research/verification/STATE-before-2026-11-24-rev19.md。仅文献与研究计划更新，原插件、ZIP、SR1 契约／实验和开题材料未改；下一步 P5 独立语料与可论证规则族，不是直接宣称 R1 已创新。

- 本轮变更（revision 18→19）：按用户“回顾准备、列计划并执行”完成 P0–P3 的受限交付：前期核对、SR1 契约／独立快照解释器／26 手算与有限枚举、R1 探索规则、结果记录和 P4–P9 清单。备份为 .research/verification/STATE-before-2026-11-24-rev18.md。原版插件、ZIP、原研究报告及开题材料未改；本轮无新文献检索、宿主或网络实验。下一步为新语料验证与贡献排查，不应再记录“尚无任何独立参照”，也不得将 SR1 等同完整一般语义 oracle。

- 本轮变更（revision 17→18）：响应用户对口述表达和页间衔接的反馈，查阅相关技能后交付 v4 讲稿。以逐页事实、连续论述、主稿与压缩稿同义及最终七页排版为核对范围；没有将文字估时称为实测演练。原报告和 v3 PPT、讲稿保留，PPT 备注未同步写入新稿。revision 17 备份为 .research/verification/STATE-before-2026-11-18-rev17.md。下一步由用户按新稿实际演练并反馈难讲处；算法研究待办保持原范围。

- 本轮变更（revision 16→17）：完成导师新增的 Multi-user 架构与完整工作流要求，同步修订报告、PPT 和讲稿，新增文件集中在 study/proposal-2026-11-17/v3/。三份成品及其备注、源码版本、模板结构与旧文件保留已核对，交付无阻塞。revision 16 备份为 .research/verification/STATE-before-2026-11-17-rev16.md。保留另一窗口的算法交接和全部待研究项；本轮不增加插件功能、实验成绩或创新成立声明。下一步开题按 v3 演练，算法研究仍从语义契约与独立参照接续。

- 本轮变更（revision 15→16）：读完三个指定聊天的可用用户交互与最终答复，核对当前项目的算法契约、核心实现及交付记录，恢复“算法创新优先”和 Maya 功能对照范围；将下一步从开题演练切回语义契约、独立参照及反例。仅更新本状态、保存核验 JSON 与 revision 15 原文备份 .research/verification/STATE-before-2026-11-17-rev15.md。没有新增算法、测试运行、文献结论或宿主操作；历史测试通过数只按原记录承接。下轮先读本状态的“下一步”，按需打开 plugin/ALGORITHM.md 和研究报告第 8—10 节，无需重新载入三个完整聊天。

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

- 历史交接（IB1阶段，已被后续HC2/OS4接续，不是当前下一步）：IB1文献、七模式验证／计时、缓存资源、普通整请求缓存补充与审查全部完成，从真实协议query轨迹离线回放接续，不重跑同一语料寻求收益。CF1增长阶段总体不占优；多分量分散操作24流的有利交叉分组是探索性线索，同区链12流仍全部更慢。默认不接入日常插件，普通重复缓存不作为创新，P4b／P5–P9总体继续开放。


## 最近一次交接（2026-12-04 IS1）

IS1完成：2106继承输入语义一致（2103完整非work输出相等，3项非唯一SMT反例独立核验）；60新查询与独立重放一致、25边界通过。540完整计时、360准备计时、36内存流；增长流配对耗时比值中位0.06718，内存峰值增加。仅前缀求值次数线性化，不主张全算法线性或缓存创新；未改插件。

下一步：按已授权交接清单完成E2两版本原生浮点误差/阈值保护带验证，再完成E3只读证据汇总；E4/E5为可选，不自动展开。

## 最近一次交接（2026-12-04 FP1）

FP1完成：363不同场景、双版本×两映射1452最终执行、32只读重开，8进程退出0。定位5.2.3默认Bézier映射额外误差；无映射模式每版232放行、131数值拒收，42分支翻转均拒收；默认映射域外分列。两轮修订与初次失败保留，未接入日常插件。

下一步：完成已授权E3全链路封存回执只读核对、独立样本/调用/宿主次数分列、消融反例索引与贡献定界。总体清单保持未勾选。

## 最近一次交接（2026-12-04 TS1 / revision 60）

TS1完成E3限定收束：33研究阶段、35封存回执、193236哈希引用；193228定位匹配，8条历史版本引用缺口单列（5旧总账版本、同一旧辅助脚本3处引用），最新26424不可变产物通过。三张证据表及P5–P9验收对照保存，修正ME1单例355倍与90/7规划分母；E1/E2已封存，P4b–P9总体及最终原创性仍开放。

当前结论：IS1仅前缀状态记忆化有条件收益；FP1发现默认FCurve模型缺口，无映射双版本数值守卫通过但未接入网络；TS1不是理论或原创性认证。

下一轮建议动作：先冻结ME1三项性质独立细审范围，逐引理核对语义前提/位复杂度/求解预算；再单独冻结FP1保护带接入隔离宿主协议的实验，保留域外拒绝及重提日志。P4b全文缺口、总体P5–P9和正式汇报同步继续开放。E4/E5可选支线未执行。

## 最近一次交接（2026-12-04 TA1 / revision 61）

TA1完成ME1三项性质限定细审：2056新检测输入与独立前缀参照一致；12规划输入穷举49152直接边集、1618执行闭包，最少边数一致；40归约/600整数子集核对、2求解点与59规划调用位置UNKNOWN注入通过，90继承规划输入两模式180对正常输出一致。确认旧staged基线会将UNKNOWN误记为无解，新增隔离预算守卫；补跨偏序成功前缀唯一性论证，收窄相位区间、位复杂度及子句充分性表述。

本轮限定结论：独立有限重放与手写论证支持当前HC2-M1；不是形式化认证或原创性认证。70子句中43条有SAFE方案作3562对非空检查，27条来自无解输入；未知注入不代表真实超时发生。原ME1、插件、ZIP及TS1封存文件保持不变，继承8条历史版本引用缺口继续披露。

交付入口：study/research-progress-2026-12-04-me1-theory-audit.md；证明审查：experiments/me1-theory-audit-v1/THEORY_REVIEW.md；原始结果及回执：results/me1-theory-audit-v1/2026-12-04/。

下一步：先冻结FP1无映射数值守卫接入隔离宿主协议的输入和验收，使用TA1保守规划预算边界；验证NUMERIC_GUARD/UNSUPPORTED_FCURVE拒绝、原操作→重提ID→最终处置日志关联、双版本原生数值与保存重开一致性。本轮没有启动新宿主/网络实验。P4b全文缺口、总体P5–P9、正式正文同步与最终原创性仍开放；E4/E5未展开。

## 最近一次交接（2026-12-04 Antigravity / revision 62）

按用户要求交接回Antigravity，新增study/antigravity-handoff-2026-12-04-rev62.md，汇总rev57→61的IS1/FP1/TS1/TA1及原交接修正、复核入口和下一步隔离数值协议清单。本次仅交接登记，无新实验，研究成果仍截止rev61。

交接前在新进程运行TA1只读审计通过；随后两份rev61总账保存原字节备份，本交接另有.research/verification/2026-12-04-antigravity-handoff-rev62.json及配套只读核验。旧实验和回执保持原字节，历史8条版本引用缺口继续披露。

下一步仍是先冻结新隔离协议，再验证非整数数值守卫、映射域外拒绝、预算未知、原ID→重提ID→最终处置及双版保存重开。已核对的集成障碍：旧peer整数捕获、旧inspect精确数值比较、TA1 UNKNOWN返回字段不兼容MH1直接读取counts/base_label。不要只换函数名后宣称接入完成，不改原封存文件。P4b/P5–P9保持开放；没有新宿主或网络作业待接管。

## 最近一次交接（2026-12-05 FP2 / revision 63）

FP2完成FP1无映射数值守卫与TA1保守预算边界接入双版本Blender三客户端隔离宿主协议：新建experiments/float-protocol-v1/与子契约HC2-M1-FP2-rational-guarded-host-v1（不以epsilon近似替代HC2精确有理相等，统计与前序分列）。解决了旧peer整数限制、旧inspect精确float比较、TA1 UNKNOWN返回结构归一及笼统ABORTED四项障碍；实现三处无映射强制检查点（防过期证明重放）、含全部中间提交态的FP1误差包络/select保护带核验，以及Sidecar「原ID→重提新ID→最终提交revision」关联日志。

预检每模式27轮（52规划/64检测，去重23/29，44组逐步包络）全部通过独立参照与清洁室核验；Blender 4.5.15 LTS与5.2.3 LTS共28会话、108轮（68提交/40中止：NUMERIC_GUARD 16、SEMANTIC_CONFLICT 12、UNSUPPORTED_FCURVE 8、BUDGET_UNKNOWN 4）、每模式6条重提链、516步原生求值（已提交态实测最大绝对误差1/12582912≤1e-5，仅为有限语料观测值）、5036条TCP事件与324/324份.blend独立进程只读重开通过，8进程退出0、端口全关。保存rev62两份总账原字节备份，继承rev62回执26535项不可变哈希并继续披露8条旧版本引用缺口；未改日常插件、ZIP或任何旧实验文件，暂未同步git远端。

交付入口：study/research-progress-2026-12-05-float-protocol.md；协议与源码：experiments/float-protocol-v1/；原始结果与回执：results/float-protocol-v1/2026-12-05/。下一步：开展TA1+FP2增补证据总账收束与论文/开题正文口径同步（不覆盖原封存TS1表），继续合规跟进P12/P18全文（P4b）；P4b–P9总体与最终原创性仍开放。

## 最近一次交接（2026-12-05 TS2 / revision 64）

TS2完成SR1–FP2全36个研究阶段、39份封存回执、299710条SHA-256引用的增补只读证据总账与学位论文六章蓝图（不修改已封存TS1原表）：最新FP2链26943项不可变产物、CoDesign 0.1冻结包与10项WSL Ubuntu运行时哈希全部逐字节通过；299702条引用定位匹配（当前路径299642、封存同字节历史副本50、WSL运行时10），仅存既有披露的8条TS1前历史版本引用缺口（TS1→TA1→rev62→FP2零新增缺口）。

本轮闭合了TS1结尾指出的两项待补实验（TA1理论细审与预算边界、FP2数值/映射守卫与拒绝→重提关联接入双版本隔离网络协议）在总账中的定稿索引，交付更新版实验口径总表、反例与边界缺陷索引、贡献边界与P4b/P5–P9逐项验收达成度及论文第1–6章证据映射蓝图。保存rev63两份总账原字节备份；未改日常插件与历史封存文件，暂未同步git远端。

交付入口：study/thesis-evidence-2026-12-05/README.md；核验脚本：experiments/thesis-evidence-v2/ts2_audit.py；结果与回执：results/thesis-evidence-v2/2026-12-05/。下一步：由用户审阅确认论文六章结构与最终贡献表述，按需撰写正式学位论文各章正文或同步更新汇报材料；P4b（P12/P18全文缺口）、可选E4重设父级支线及总体P5–P9勾选状态仍保持开放。

## 最近一次交接（2026-12-05 CD2 / revision 65）

按用户“先有明确证据链与插件产出再着手论文”要求完成第二代可安装插件CoDesign 0.2（plugin-v0.2/与dist/CoDesign-0.2.0.zip，契约CoDesign-0.2-HC2-M1-FP2-Undo-v1）：原封不动保留CoDesign 0.1（plugin/与dist/CoDesign-0.1.0.zip）及TS2回执26966项不可变产物，集成1–2输入有理affine/select原生无映射驱动、IS1前缀检查点+poly_summary开箱即用/可选Z3 exact_summary自动兜底+cegar_plan_guarded批次偏序协调、逐步FP1数值/阈值保护带、重提关联链、反事实后缀重放等价受限协同撤销及hc2_v02/rw_v01/object_lock三策略开关。

三套Python运行时（3.11标准库、3.13标准库、3.12+Z3）各8/8核心与80随机反事实预言机全通；Blender 4.5.15 LTS+5.2.3 LTS同房间异构三客户端标准库15/15项（rev=34）、6/6跨版本独立进程只读.blend重开（最大绝对误差1/11010048≤1e-5）及Z3服务端耦合守卫升级验证全通。保存rev64两份总账原字节备份，继承披露8条旧版本引用缺口，暂未同步git远端。

交付入口：study/research-progress-2026-12-05-codesign-v0.2.md；插件目录与安装包：plugin-v0.2/、dist/CoDesign-0.2.0.zip；结果与封存回执：results/codesign-v0.2/2026-12-05/。下一步：开展保留多用户参数化协同建模工作负载下object_lock vs. rw_v01 vs. hc2_v02同环境公平A/B定量评测（AB1）；P4b–P9总体与最终原创性保持开放。
