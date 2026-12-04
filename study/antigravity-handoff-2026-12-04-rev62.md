# 交接给 Antigravity：Codex 接手后的研究成果与下一步实验

交接日期：2026-12-04，Asia/Shanghai。项目：`C:/Users/control/Desktop/Blender-Plugin-project`。

**实验成果截止 revision 61；本次仅登记交接，项目状态推进到 revision 62。**
Antigravity 上次完成 CB1 → SS1 → ME1 → MH1，将项目从 revision 53 推进到57；
Codex 随后完成 IS1 → FP1 → TS1 → TA1，推进到61。
现在最明确的实验断点是：**把 FP1 数值守卫和 TA1 保守预算处理接入新的隔离宿主协议，
验证拒绝、重提及最终处置链。该接入尚未实现、未冻结、未运行。**

本文基于[上一份 Antigravity→Codex 交接文档](codex-handoff-2026-12-03-rev57.md)、
[当前项目状态](../.research/STATE.md)及各阶段原始记录。
上一份交接文档保留原样；其中部分性能、理论和浮点表述已由后续证据修正，见第4节。
不要从旧文档的 E1 重新启动，也不要把旧文档的“下一步”覆盖当前断点。

## 1. 接手时先看什么

建议按以下顺序恢复上下文，无须重新读取全部旧聊天或重跑全部历史实验：

1. 本文，尤其第4节“已修正的旧结论”和第6节“下一步实验”。
2. [STATE.md](../.research/STATE.md)的文件头与最末交接记录，以及
   [总计划](research-progress-2026-11-24.md)的最新进展和P4b–P9未完成项。
3. [FP1报告](research-progress-2026-12-04-float-boundary.md)和
   [FP1协议及两次修订](../experiments/float-boundary-v1/PROTOCOL.md)。
4. [TA1报告](research-progress-2026-12-04-me1-theory-audit.md)和
   [修订后的理论审查](../experiments/me1-theory-audit-v1/THEORY_REVIEW.md)。
5. [TS1证据总账入口](thesis-evidence-2026-12-04/README.md)，需要某项历史实验时再沿其链接定位。
6. 运行第8节的**当前交接只读核验**。历史实验审计器可能要求当时的两份总账哈希，
   不要对当前revision直接运行旧审计后把预期的总账变化误判成实验损坏。

## 2. 项目到底在做什么

课题暂定名为《面向多用户协同三维建模的依赖冲突检测算法研究》。
用户明确的主线是**算法创新优先**，Blender是实验宿主。
研究不止于对象同步或网络收敛，而是：在多用户带不同生成上下文的操作并发时，
怎样检测、解释和协调依赖关系与操作效果冲突，并给出可核验的语义与成本证据。

当前主契约为`HC2-M1-unbounded-same-value-binding-v1`：

- 对象自由值、1–2输入仿射依赖、select条件依赖；精确有理数模型。
- 操作生成视图为服务器前缀base与同客户端parent链，执行调度边不等于新增观察关系。
- 正常响应式跟随；显式解绑携带冻结值；同值绑定接管只在进入绑定时核对入口值。
- 因果替代使用原始生成观察；不能因排序而擅自丢弃仍活跃的效果。
- 数学模型解除旧k≤5、p≤3上限；有限机器资源、求解超时和受限宿主域仍存在。

候选核心为领域语义、充分摘要加单状态理想SMT、见证引导的最少显式加边规划，
以及它们在宿主协议中的受限验证。**最终原创性未确认**。
N2/C10已定位为经典前置保护、因果前沿和抽象值集方法的领域实例化；
偏序理想、抽象解释、CEGAR/命中集及普通状态记忆化本身不单独作创新主张。

CoDesign 0.1、原开题材料、旧论文学习资料均保留。研究核心的后续进展在隔离experiments中，
不能把实验代码当成已经集成进日常插件的产品功能。

## 3. Codex 接手后实际完成的四阶段

### 3.1 IS1：完成原清单 E1，revision 57 → 58

源码：[prefix-checkpoint-v1](../experiments/prefix-checkpoint-v1/PROTOCOL.md)。
报告：[生成视图前缀检查点与完整成本](research-progress-2026-12-04-prefix-checkpoint.md)。
回执：[26,245项](../results/prefix-checkpoint-v1/2026-12-04/delivery-verification.json)。

实现按初态、会话、完整事件前缀与Python类型区分的状态检查点，仅复用成功生成视图；
因果替代、活跃效果与完整判定仍重新计算。

- 2112条继承来源去重为2106输入。2103条非work完整输出一致；3条CONFLICT只有SMT理想见证不同，
  所有见证均独立重放成立。不能再写“2106条完整输出逐字节相同”。
- 60个新查询＝12条增长流×5档k（8/16/32/64/128），四族、固定12对象，全部SAFE，
  三模式输出及状态一致，并通过独立拓扑重放。另25项边界检查通过。
- 540次完整计时、360次准备阶段计时、36次内存流。增长复用/无检查点的完整流配对耗时比中位0.06718。
  k=128准备阶段状态求值次数8376–8384→129。
- Python分配峰值由约0.28–0.30 MiB增加到1.19–1.27 MiB；这不是进程RSS，也不包含Z3原生堆。

**范围限制**：线性化的是单链上的状态重放次数，整个算法仍有非线性工作。
这是经典前缀状态记忆化，有条件收益；单线程研究适配器、无有界淘汰，未接入协议/插件。

首次`validated`因非唯一SMT见证而停止；诊断和失败保留，最终协议作了显式修订。
正式继承回归在
[validated-final/summary.json](../results/prefix-checkpoint-v1/2026-12-04/validated-final/summary.json)，
正式计时在
[measured/summary.json](../results/prefix-checkpoint-v1/2026-12-04/measured/summary.json)。
无需重跑来追求更漂亮的性能数字。

### 3.2 FP1：完成原清单 E2 的数值边界实验，revision 58 → 59

源码：[float-boundary-v1](../experiments/float-boundary-v1/PROTOCOL.md)。
报告：[浮点、驱动映射与阈值保护带](research-progress-2026-12-04-float-boundary.md)。
回执：[26,425项](../results/float-boundary-v1/2026-12-04/delivery-verification.json)。

**正式结果只使用**
[verified-final/summary.json](../results/float-boundary-v1/2026-12-04/verified-final/summary.json)，
不能用根目录首轮或`verified/`代替。

363个不同场景：48条仿射链、315个阈值场景；涉及1/3、1/6、2/7、深度与尺度变化，
以及阈值两侧和等值点。双版本×两映射模式共1452次最终场景执行、17904个对象观测，
32份.blend由独立进程只读重开，最终8个进程退出0。这不是1452个独立输入或多用户会话。

- 无映射identity模式：**每版本232放行、131 NUMERIC_GUARD拒收**，42次分支翻转全部在拒收区。
  所有放行场景分支一致、所指定输出误差≤1e-5；两版本无映射对象读数无差异场景。
- default模式：每版本363项全部UNSUPPORTED_FCURVE域外。4.5.15默认含GENERATOR；
  5.2.3默认含两点BEZIER映射。后者出现13个场景超出原表达式误差模型，默认读数跨版本也有13场景不同。
  全部域外拒绝不能算成有用数值放行覆盖。
- 仿射链叶输出最大实测误差约0.00660785147；计入分支翻转时最大约1.95238091。
  这是有限样本最大值，不能写成普遍上界。

模型在[model.py](../experiments/float-boundary-v1/model.py)：
根节点含float64转换与float32写入误差；仿射逐层传播系数、源误差和舍入界；
select要求`|c-tau| > E_c + |float(tau)-tau|`，等值和带内拒收，指定输出界还须≤1e-5。
前提是有限、无溢出、规定简单表达式运算、最近舍入以及已核对的无映射状态。

完整保留的两次修订：

1. 首轮5.2.3在第22场景发现误差越界；诊断定位到FCurve，而非凭猜测归因于中间float32运算。
2. 第二轮只清空关键帧，4.5.15仍有GENERATOR，导致全部域外的空泛“pass”。
   最终同时清空关键帧和modifier，并增加每版本非空放行断言，未放宽epsilon或改变输入追求通过。

**当前断点**：数值守卫仅在隔离场景模型中验证，尚未接入MH1网络协议或日常插件。
简单SCRIPTED表达式可走Blender原生求值路径，不能统一表述为CPython执行。

### 3.3 TS1：完成原清单 E3 的限定证据整理，revision 59 → 60

入口：[三张证据表及总说明](thesis-evidence-2026-12-04/README.md)。
源码：[thesis-evidence-v1/PROTOCOL.md](../experiments/thesis-evidence-v1/PROTOCOL.md)。
回执：[26,470项](../results/thesis-evidence-v1/2026-12-04/delivery-verification.json)。

扫描33个研究阶段、35份封存回执、193236条哈希引用；193228条定位到匹配文件/留存内容，
8条历史版本引用缺口明确单列。10项WSL作者运行时文件哈希经现有Ubuntu只读核对匹配。
这些是文件引用数，不是实验输入数。统计是TS1冻结时的范围，不自动包含后来TA1或此次交接。

三张表分别是[实验口径](thesis-evidence-2026-12-04/experiment-ledger.md)、
[反例与消融](thesis-evidence-2026-12-04/counterexamples.md)、
[贡献边界及P5–P9验收](thesis-evidence-2026-12-04/contribution-boundaries.md)。
TS1表已封存；新结果应做增补阶段，不直接覆盖旧表。

8条缺口：5条旧可变总账版本未在限定留存路径定位；3条指向同一旧SV1辅助脚本closeout.py的版本差异，
该差异在OC1/AE1已披露。不是8个当前核心算法文件损坏，也不是全部历史字节都通过。
不要猜测差异原因、重写旧回执或用现文件覆盖历史内容。

TS1修正了ME1的两处统计分母，见第4节；未同步正式论文/开题正文。
E1–E3的限定交付完成不等于P4b–P9总体完成。

### 3.4 TA1：追加理论与实现细审，revision 60 → 61

源码：[me1-theory-audit-v1/PROTOCOL.md](../experiments/me1-theory-audit-v1/PROTOCOL.md)。
报告：[理论审查与预算边界](research-progress-2026-12-04-me1-theory-audit.md)。
理论：[THEORY_REVIEW.md](../experiments/me1-theory-audit-v1/THEORY_REVIEW.md)。
原始结果：[primary/summary.json](../results/me1-theory-audit-v1/2026-12-04/primary/summary.json)。
实验回执：[26,522项](../results/me1-theory-audit-v1/2026-12-04/delivery-verification.json)。

- 2056个新检测输入＝2048个小域组合+8个手工输入；942 SAFE、957 CONFLICT、157 INVALID，
  与独立前缀重放逐例一致；11447次成功前缀访问未发现同集合终态差异。
- 12个四提案规划输入完整枚举49152个显式边集；排除44134个有环集后，
  5018个无环集归为1618个执行闭包。9例可修复、3例无解，候选最少边数一致。
- 70条失败前缀子句记录中，43条在783个SAFE直接边集上形成3562对非空检查；
  27条来自无解输入，没有SAFE方案可作该方向的非空检查。
- 40个SUBSET-SUM归约实例、600个整数子集核对一致；4条长有理数链记录位长。
- 2个求解器返回点、59个已观察规划检测调用位置作确定性UNKNOWN注入；
  90个既有规划输入的两模式180对正常status/min_edges/state一致，所有返回方案独立重放通过。

确认旧`staged_enum_unbounded`的预算边界漏洞：一个已知一边可修复的输入，
候选检测被注入UNKNOWN时，旧总序门却返回UNRESOLVED及all_total_orders_fail证书。
反例见[unknown-counterexample.json](../results/me1-theory-audit-v1/2026-12-04/primary/unknown-counterexample.json)。

修订在新的[guarded.py](../experiments/me1-theory-audit-v1/guarded.py)，原ME1不改：
`plan(q, mode='cegar'或'staged', detector=...)`在独立模块命名空间包装检测边界；
遇UNKNOWN/UNKNOWN_GUARD/BUDGET_EXCEEDED时返回无最小值、无无解证书的UNKNOWN。
正常确定结果下搜索结果不变。注入不是实测超时频率，也不证明旧90输入实际受过超时影响。

**集成注意**：此包装器UNKNOWN输出有detector_calls/interrupted_decision，
并不保证有旧结果中的counts/base_label。
MH1 `Session.make_plan`会直接读取这些旧字段，不能只替换函数名就宣称集成完成。
新适配层需显式归一返回值和原因证书，保证未知不会被升级为“已证明无解”。

## 4. 上一份交接中必须修正的结论

后续论文/汇报使用以下口径；旧封存文件维持历史原貌。

1. **355倍是单例**：对应k=16宽并发组20个输入中的1个SAFE输入，不能代表整组中位加速。
   全组exact/bfs配对比值中位约0.78175。
2. **1415→178的分母是全部90规划输入**；7个多次检查输入子集是1332→95。
   数据来源：[corrections.json](../results/thesis-evidence-v1/2026-12-04/corrections.json)。
3. **IS1只让特定单链状态重放次数线性化**，不意味着整个算法时间线性。
4. **FP1不能忽略FCurve**；默认映射与无映射严格分列。实测最大误差不是普遍上界。
5. **相位不能过强解释**：同值表达式可在绑定→解绑→再绑定中重复，
   同值并发写入也可产生多个最小理想，不能把某值的所有理想称为一个严格相位区间。
6. **理想阻断子句是必要条件**，命中一条子句不保证全批SAFE。
   最少边数还需可靠检测、完整搜索和有效下界。
7. **复杂度名称要准确**：支持域内数学SAFE判定的coNP完全性有归约及证书论证；
   “存在失败前缀”的冲突存在性是其补问题。充分多项式片段不是所有容易/困难情形的穷尽二分。
   原O(k+Cone²)不能作完整程序的位复杂度紧界。
8. **exact_summary仍有预算**：环检查10秒、接管SMT15秒，可能返回UNKNOWN。
   单状态编码精确不等于预算内一定得到二值结论，也不等于一般组合复杂度被消除。
9. **理论审查不是最终认证**：TA1补上跨偏序成功前缀状态唯一性论证，
   但仍是手写论证加有限独立实验，不是形式化证明工具、第三方评审或最终查新结论。

## 5. 保持不变的边界与文件纪律

- `plugin/`与[CoDesign-0.1.0.zip](../dist/CoDesign-0.1.0.zip)冻结，不把研究改动直接写入日常插件。
- 已封存实验源码、协议、原始结果、failure.json及回执不可原位修改。
  新阶段另建源码和结果目录；修订运行另用子目录并保留旧失败。
- 两份可变总账是`.research/STATE.md`及`study/research-progress-2026-11-24.md`；
  修改前保存原字节备份，并与当前交接回执核对；不能用换行规范化后的内容冒充字节备份。
- STATE的`- 比较支线状态：`与`- 本对话的比较学习支线：`行保持原字。
- 总计划P0–P3、P4a已勾选；**P4b、P5–P9仍未勾选**。阶段完成不能自动替代总体验收。
- 独立oracle不调用候选摘要、必要边规则、切片、缓存或冲突判定函数；
  新输入、继承输入、模式比较、计时重复、宿主场景执行、网络轮次和重开次数分别统计。
- P12/P18全文缺口仍开放；此次没有新增全文获取或最终文献查新，不能凭摘要推断对方无某机制。
- 本次只是交接整理。TA1及前阶段作业已完成，无需接管正在运行的实验；未启动新Blender或网络服务。

## 6. Antigravity 下一步实验：FP1 守卫接入隔离宿主协议

这是下一项待做工作，**下面是接续建议及验收方向，尚不是已冻结或已验证的实验**。
建议新目录`experiments/float-protocol-v1/`与相应日期结果目录；交接时该目录不存在。
先定新阶段代号、输入/输出契约和失败分类，再实现和运行。

### 6.1 可复用入口与已确认的集成障碍

- [MH1 Session](../experiments/multievent-host-v1/mh_common.py)：`Session.new_round/make_plan`，
  现有三客户端多轮编排、exact_summary/规划连接和调用记录。
- [MH1宿主编排](../experiments/multievent-host-v1/mh_host.py)：真实TCP、分片重复、重连、延期及保存重开流程。
- [原Round](../experiments/reuse-coordination-v1/protocol.py)：collect→seal→prepare→ready→commit，
  非PLANNED结果当前统记ABORTED；新协议要保留更细原因，不把UNKNOWN或数值域外记作语义无解。
- [FP1模型](../experiments/float-boundary-v1/model.py)：`predictions(case)`提供值、界、分支及指定输出放行。
  这是静态场景接口，不是现成的多轮准入器；需冻结每个提交中间状态和受保护输出的检查范围。
- [FP1宿主](../experiments/float-boundary-v1/host.py)：同时处理关键帧和modifier，并记录valid/simple、映射、分支和binary32读数。
- [TA1预算包装](../experiments/me1-theory-audit-v1/guarded.py)：保守终止不确定规划，注意第3.4节字段差异。
- [旧peer](../experiments/n2-host-v1/peer.py)的capture显式要求数值为整数；
  [旧host_client](../experiments/reuse-coordination-v1/host_client.py)的inspect要求宿主值与模型float精确相等；
  [旧reopen_peer](../experiments/host-prefix-v1/reopen_peer.py)也不能直接当作非整数新协议的完成证据。
  **MH1“客户端零改动”结论只属于当时整数域，下一阶段需要新的隔离适配。**

还须先固定“理想有理数意图值”与“宿主实际binary32捕获值”的对应，尤其显式冻结。
不要悄悄以epsilon近似相等替代HC2的精确效果相等；若改变语义，新增契约标识并分列统计。
服务器sidecar日志可保存数值证书和重提关系；未经新契约定义，不直接向严格信封
`id/client/base/parent/writes`内塞入未知字段。

### 6.2 推荐执行顺序及最小验收

1. **冻结纯模型协议**：明确支持的表达式/映射/舍入域、受保护对象集合、每步与最终检查点、
   数值拒绝/域外/语义冲突/预算未知四类原因。确定初始检查、PREPARE及实际提交前的复核时机。
   映射前提不能只依赖过期客户端报告。
2. **实现纯Python预检与独立参照**：从FP1已知边界挑选固定案例，并新增真正的跨轮查询；
   保存精确输入、预测界、预期拒绝原因、候选顺序和每个中间状态。不要只检最终状态。
3. **冻结非空对照组**：至少包括远离阈值的可放行非整数链、阈值带内与等值拒收、
   分支稳定但误差界超过1e-5的大尺度输入、默认映射域外，以及求解UNKNOWN控制。
   正反样本均须非空，不能全拒绝后称有效覆盖。
4. **实现拒绝→重提关联**：保留原始不可变信封及原因；参数或上下文改变的重提使用新ID，
   日志明确关联原ID、新ID、epoch/round、base/parent、决策、最终提交revision。
   原信封重复投递是幂等重试，不能伪装成新操作；原封重试仍不安全时应继续拒绝。
5. **双版本真实宿主/TCP验证**：在全新后台场景运行，验证被接受步骤的实际数值、分支、驱动源、
   表达式与映射前提；被拒绝批次不能推进已提交历史。复用必要的重复/乱序、重连、
   过期READY及迟到提案情形，检查证书失效与重提关联是否仍正确。
6. **保存并独立重开**：核对数值、分支、源、表达式与映射；保存实际宿主读数及与理想模型的差值，
   不只看视口或文件能否打开。全部进程退出码和监听端口状态作为本轮结果记录。
7. **封存与交接**：核验受控哈希、失败原件、源码快照、输入/重复计数及旧产物未变，
   更新两份总账并说明新的限定支持域。通过这些检查仍不自动勾选总体P5–P9。

数值容差沿用FP1的1e-5作为初始实验基线；要更改，事前写明研究理由和新协议，不能为通过结果临时调宽。
FP1已有误差界是有条件推导；协议接入须验证其前提，不把场景测试提升为对全部Blender驱动的普遍保证。

### 6.3 后续优先级

完成上述接入后，再按其新证据增补论文总账、贡献界限与正式正文。
P4b的P12/P18全文获取可作为独立待办；E4重设父级仍为可选支线，暂不扩展主契约。
原E5的处置关联部分与本次协议任务衔接，但不表示E5全文获取或协同撤销已完成。
IS1已经有独立效果与成本证据，没有理由在数值协议任务中同时强制引入缓存，增加归因混杂。

## 7. 环境与复现注意事项

已使用的Windows Python：
`C:/Program Files/WindowsApps/OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt/dependencies/python/python.exe`
（TA1记录3.12.14）。
Z3 4.15.4固定依赖在`tools/research-smt/oc1-python-20261202/`，以installation.lock.json为准；
实验入口会设置路径，不保证任意全局Python能直接import z3。
不要默认改用D盘Anaconda；本轮此前尝试该Python未成功执行。

Blender既有二进制：

- `D:/Blender/blender-4.5.15-windows-x64/blender.exe`
  SHA256 `935e4bed28e51d08b8e1fbcc31dcccc000cc1c3dd065d82dcb1da813e75db795`。
- `D:/Blender/blender-5.2.3-windows-x64/blender.exe`
  SHA256 `e546b2a0d81ae19bd5b306b668733102d91d23db2e2be02d68b7ecbe548af0a1`。

这是已运行实验记录的版本，不声称它们是当前公开最新版本；下一次宿主运行前重新核验。
后台启动用factory-startup、独立输出目录及隐藏窗口，不操作用户正在编辑的场景。
WSL发行版为Ubuntu；Servois2固定运行时继续沿旧桥接调用，必要时读SS1的RUN_NOTES，
不因交接去重建作者工具或改上游二进制。

IS1图表使用过临时绘图依赖目录
`C:/Users/control/AppData/Local/Temp/codex-is1-plot-env`，可被系统清理；正式图与安装记录已保存在结果目录。
图表重绘不是下一阶段实验的前置条件。
新代码导入多个旧阶段时注意generic模块名common/model可能冲突，使用独立模块名或现有隔离加载方式。

## 8. 当前交接核验、旧总账备份与新阶段封存

最新实验回执仍为TA1的26,522项；本次交接另保存：

- [交接回执](../.research/verification/2026-12-04-antigravity-handoff-rev62.json)。
- [只读交接核验脚本](../.research/verification/audit-antigravity-handoff-2026-12-04-rev62.py)。
- [STATE revision 61字节备份](../.research/verification/STATE-before-2026-12-04-antigravity-handoff-rev61.md)。
- [总计划 revision 61字节备份](../.research/verification/plan-before-2026-12-04-antigravity-handoff-rev61.md)。

登记revision 62前已在新进程运行TA1只读审计，结果为pass_with_inherited_disclosed_gaps。
此后两份总账是合法变更，旧版本由上述备份对照TA1回执；旧实验、原始结果及旧回执保持原字节。
本交接额外把rev57原交接文档纳入当前引用哈希，之前TA1回执没有包含它。

首次交接检查还发现ZIP不在TA1的artifacts映射中，导致“本文链接全部受控”的检查停止。
随后核对ZIP及4个插件源码文件，均与
[2026-11-24准备审计](../.research/verification/2026-11-24-preparation-audit.json)的哈希相符，
将这些文件及依据补入交接回执；首次待完成回执与审计脚本副本按before-package-inclusion后缀保留。
这是交接文件清单的补全，没有修改插件，也不是新的算法实验或新增历史缺口。

在项目根目录运行：

```powershell
$ProjectPython = 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe'
& $ProjectPython -B -X utf8 .research/verification/audit-antigravity-handoff-2026-12-04-rev62.py
```

预期结果：`status=pass_with_inherited_disclosed_gaps`、`revision=62`、
`latest_experiment_revision=61`；文件数以交接回执实际字段为准。
它只读核对当前文件、rev61备份、继承链及本文链接，不重新执行宿主或实验搜索。
8条旧版本引用缺口仍披露，不会被包装成全历史零缺口。

后续新阶段第一次修改总账前：保存rev62原字节并与本交接回执匹配；
继承本交接回执中除两份可变总账之外的全部artifacts，再加入本交接回执自身哈希。
不要再从MH1的rev57哈希清单起步，也不要编辑TA1审计器让旧校验“适应”新总账。
旧实验确需重跑时用隔离副本和对应冻结输入/源码/旧总账，结果另存新目录，不能回滚当前工作项目。

## 9. 可直接复制给 Antigravity 的接手提示

```text
请接手 C:/Users/control/Desktop/Blender-Plugin-project。
先读 study/antigravity-handoff-2026-12-04-rev62.md、.research/STATE.md 的文件头和末尾交接，
以及文中 FP1、TA1 报告和修订理论审查，再运行文中当前交接只读核验。

你此前完成 CB1→SS1→ME1→MH1 到revision 57；Codex接着完成IS1、FP1、TS1、TA1到revision 61。
revision 62仅是本次交接登记，没有新增实验。不要重做原E1–E3。
重点吸收旧结论修正：355倍是单例、IS1不代表全算法线性、FP1必须处理FCurve前提、
阻断子句只是必要条件、SMT允许UNKNOWN，以及旧staged规划的未知误判无解边界。

接下来先冻结FP1数值守卫接入隔离宿主协议的实验，再推进实现与验证：
双版本非整数数值、域外/数值拒绝、预算未知、原操作→重提ID→最终处置、保存重开。
注意旧peer只支持整数、旧inspect要求精确相等、TA1 UNKNOWN返回字段与MH1适配不兼容，
不能仅替换函数后宣称已完成接入。新目录中修改，保留旧源码/失败/回执，不改plugin或ZIP。
先简要说明已恢复的断点与新阶段验收，再按用户授权继续执行；P4b和总体P5–P9仍开放。
```
