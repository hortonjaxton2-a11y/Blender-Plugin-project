# 文献对照与拟研究内容的贡献边界

核对日期：2026-11-24。对应项目：面向多用户协同三维建模的依赖冲突检测算法研究。

**本轮结论：研究问题仍有继续验证的价值，但现有初版和 R1 规则尚不能认定为论文算法创新。** 历史上下文、按状态判定操作兼容、显式语义前提、增量依赖维护，都有直接相关的已有工作。下一阶段应回答一个更具体的问题：在明确的三维求值与操作效果契约下，能否设计一组可证明、可组合的兼容判定规则，在保持相同正确性标准的前提下，减少不必要协调或降低判定成本？

本报告补充了 6 篇原始论文 PDF，并对 15 项相关工作建立来源记录。其中 11 项有本地全文、2 项核对出版社在线正文的相关章节，另 2 项仍只有书目／摘要／预览。这里的“取得全文”不表示逐页完成精读；实际核对位置见 [sources.json](sources.json) 和 [evidence.json](evidence.json)。这是一轮有针对性的贡献排查，不是穷尽性系统综述，也不是新颖性认证。

## 1. 我们究竟在比较什么

本轮沿用 [SR1 v1 契约](../../experiments/semantic-reference/CONTRACT.md)，不追溯修改已完成的实验口径。它处理同一生成上下文中的 2–3 个操作、受限单输入仿射依赖、有效引用和无环约束，以及精确数值下的快照效果保持。

需要区分三个目标：

1. **副本一致**：各客户端最后看到相同状态。
2. **操作合法**：执行过程不出现无效引用、非法赋值或结构环。
3. **效果保持**：操作的哪些显式修改和求值结果必须保留。

一致并不自动满足后两项。另一方面，SR1 选择的效果保持也不是所有用户都必然认同的“意图”：例如改变驱动参数，有时用户期待后续重新求值，而不是永久保留操作当时的数值。后续须用具体 Blender 操作解释该选择，必要时建立新契约并重新比较，不能靠改变标准制造算法优势。

下文的四种判断含义如下：**已有机制**表示已有原文支撑；**实现选择**表示我们采用或实例化已有思想；**待验证候选**表示尚需算法、证明和比较；**证据不足**表示尚不能判断重叠程度。

## 2. 文献与我们工作的直接对照

表中页码一律为本地 PDF 从 1 开始的文件页码；括号中另列印刷页。在线正文使用章节号。每行的“对我们意味着什么”是本项目的分析，不是原作者结论。

| 工作与原文位置 | 已有工作直接处理的机制 | 对我们意味着什么 |
|---|---|---|
| **P08：CoMaya，2008**；PDF 第 1 页摘要，承接既有学习报告 | 将商业三维工具接入协同能力的适配架构 | 把 Blender 接入同步服务和做出可安装插件，是实现基础，不能单独充当算法贡献。 |
| **P13：依赖冲突检测，2013**；PDF 第 4、13 页（718、727），定义 4–5、算法 9 | 根据操作上下文查询相应历史依赖；正文明确讨论多属性、多输入与一般函数的推广 | “查历史图”“比当前图更准确”“扩展到多个输入”都不足以证明新颖性；需说明新增判定规则到底是什么。 |
| **PM21：Multi-user 作者的框架论文，2021**；PDF 第 4–7 页（94–97），§3.3–3.5、§4 | 数据块表示、依赖解析、owner 写权限，以及 COMMIT→PUSH→APPLY 的复制过程 | 可以用来解释实际工程基线。数据差分和权限协调已有设计；论文机制不能直接等同当前版本的严格原子依赖闭包锁。 |
| **P17：协同 CAD 建模过程同步，2017**；在线 §5.2.2–5.2.3、§6 | 因果／操作队列、站点及依赖优先级；检查拓扑实体、操作对象和依赖条件；部分语义问题交给设计者处理 | 依赖检查、顺序调整、保留设计者介入均不是新概念。应比较具体合法性与效果契约，不能仅比较“是否出现冲突提示”。 |
| **PC18：Servois，2018**；PDF 第 6、10 页，§3、§5 | 用方法前后条件、状态、参数和返回值描述语义，并合成可交换／不可交换的充分条件 | “根据权重或当前值放行一个原本有读写交集的操作对”属于已有问题类别。R1 需要接受这一强基线的检验。 |
| **PC23：Servois2，2023**；PDF 第 12 页（104），§5–6 | 改进谓词选择与条件合成；提前结束仍可输出不完整但有效的条件 | 只给出部分安全规则、其他情况暂缓，并非独有设计。覆盖率、生成成本、运行成本应分开比较。 |
| **PV22：Veracity，2022**；PDF 第 15 页，§5.3–5.4、定理 5.5 | 将条件交换与有作用域的可串行化要求结合 | 局部两个操作可交换，不等于任意并发组合都可直接接受；必须补组合条件。 |
| **PQ25：Counterexample-Guided Commutativity，2025**；出版社摘要、§1 | 利用反例及证明按需扩展上下文交换关系，用于并发程序验证约简 | “从反例学习兼容规则”本身已有方法。我们手工分析差异只是研究步骤，尚不是新的规则合成算法。 |
| **P26：Semantic Conflict Model，2026**；PDF 第 3、5–6 页（26、28–29），§3–4 | 用语义前提与丢弃关系显式表示冲突；区分历史图收敛和解决冲突后的状态收敛 | “记录操作依赖、保留冲突、显式处置”不能单列新贡献。其 register 模型与我们的求值图仍须作具体映射。 |
| **PA14：Adapton，2014**；PDF 第 7–8 页，§5.1 | 记录动态计算依赖，输入变化后标脏，按需检查并重算，重新建立实际依赖 | 一般依赖缓存、失效、惰性计算都是已有技术；需说明冲突判定证据与普通求值依赖的区别。 |
| **PD23：DBSP，2023**；PDF 第 1、8 页（1601、1608），§5 | 对丰富查询进行增量维护，包括递归／图可达性及否定相关查询能力 | “新增边后更新查询”“维护不存在路径的条件”并非天然新问题；先判断能否直接交给既有增量框架。 |
| **PI14：I-confluence，2014**；PDF 第 5 页（189），§4.1–4.2 | 在给定事务、合并语义与不变量下分析何时可避免协调 | 免协调必须相对于不变量和模型条件讨论。不能以成对无冲突代替全局无环或合法性。 |
| **PT22：Replicated-tree move，2022**；PDF 第 1 页摘要／引言 | 树移动的并发处理、无环结构与副本收敛 | 并发父级修改是已有强近邻。树无环保证不自动覆盖一般求值图和几何效果保持；也不能声称“防环”本身是新贡献。 |

以上材料的正式书目与原始入口见第 8 节。P08、P13、P26、PI14、PT22 已在此前研究中收集；本轮补充并核对的是新的交叉领域依据及其对本项目的约束，没有把旧材料重新算成新成果。

P26 的收敛口径尤其需要保留条件：其寄存器状态收敛论证涉及不再生成新操作、汇总历史及完成冲突消解；证明采用集中消解情形。不能把图的强最终一致直接说成任意并发消解下的数据状态自动强收敛。

### 两项必须保留的证据缺口

| 工作 | 本轮实际取得的证据 | 目前不能据此断言什么 |
|---|---|---|
| **P12：Operational transformation for dependency conflict resolution in real-time collaborative 3D design systems，2012** | HKU 机构记录、NTU 书目；ACM PDF 请求未取得全文。NTU 对应记录为 metadata.only，相关学位论文记录也未提供 ORIGINAL 正文包。 | 不能声称其 LOT／消解规则不覆盖某个候选操作；也不能声称完整复现了该算法。 |
| **P18：A novel CRDT-based synchronization method for real-time collaborative CAD systems，2018** | 出版社书目与摘要／章节预览；可确认讨论依赖冲突、互斥、兼容及特征 CAD 同步，完整算法正文未取得。 | 不能用摘要证明其缺少历史条件、函数判定或某一消解机制；不能给出伪造的逐算法差异。 |

检索路径、取得程度和排除原则另见 [retrieval-log.md](retrieval-log.md)。这两个缺口不阻止推进受限模型实验，但会限制最终论文中排除重叠的论断。

## 3. 对现有 R1 的重新定位

R1 的实际作用，是在一个很窄但可解释的条件下，减少通用读写集合判定造成的保守拒绝。它尚未接入插件；12 组／24 顺序是前一阶段的探索性对照，本轮没有新增运行。

以下是手工代数分析，不是新实验结果。只取两个对象、精确数值和合法初态：

```text
S.x = s
T.x = w × s + b
u：解绑 T，保留解绑时的 T.x
v：把自由对象 S.x 绝对赋值为 a
```

先 `u` 后 `v`，最终 `T.x = w × s + b`；先 `v` 后 `u`，最终 `T.x = w × a + b`。两者相等的条件是：

```text
w × (a − s) = 0
```

在这个两对象受限模型里，条件满足时解绑的冻结效果和源赋值效果也一致。R1 选择的是其中 `w = 0` 的分支。这个式子说明，R1 可以被写成一个状态相关的交换条件；它没有脱离 PC18／PC23 已经研究的基本问题。

这里尤其要避免一个不公平的比较：**Servois 并非只比较最后的几个数值。** 它的形式化方法能够表达状态、部分操作、返回结果和前后条件。我们的效果要求也可以尝试编码成状态、观察量或额外谓词。SR1 更严格的检查不自动意味着通用框架无力表达它。

SR1 中的控制激活案例也说明了这一点：初态 `S.x=0，T.x=0×S.x`；一个操作把 `S.x` 改成 3，另一个把权重改成 1。两个顺序最后都是 `T.x=3`，但权重修改单独执行时的目标值是 0；SR1 因此要求协调。这体现的是我们选定的效果契约。若用户期待的是持续响应新输入，则可能应采用另一种契约；不能把这个选择直接叫作“发现所有现有方法遗漏的冲突”。

**现阶段可以说：R1 是一个有原型证据的充分兼容规则实例。现阶段不宜说：R1 是已确认的新型依赖冲突算法。**

## 4. 哪些差异值得继续研究

| 拟研究内容 | 目前应如何定位 | 要成为算法贡献还缺什么 |
|---|---|---|
| 用操作生成／转换上下文判断历史依赖 | 已有机制，P13 是直接基础 | 若提出新历史表示或查询方法，需给出相对 SDG 差异查询的具体改进与等价性证明；当前未做到。 |
| 对控制参数、解绑、重连等操作推导兼容条件 | **优先候选**；一般条件交换已有 PC18／PC23 | 从一条特例发展成明确操作类上的规则体系；证明充分性、说明覆盖边界，并对比相同语义的通用判定。 |
| 区分冻结数值与持续求值的操作效果 | 语义建模选择，可能成为规则设计的前提 | 用实际操作说明合理性；新契约版本单列。只有建模描述，没有新判定方法，不足以独立支撑算法创新。 |
| 保证规则组合后的引用、无环及效果正确 | 必需的正确性条件；与 PV22／PI14／PT22 对照 | 明确在哪个当前状态检查什么条件，或给出能推广到多操作的组合定理。不能只验证操作对。 |
| 对判定证据进行增量复用 | **第二候选，后置**；一般增量维护已有 PA14／PD23 | 指明变化对象、查询与复用关系；给出证据充分性、失效完备性和成本优势，不能只维护一个版本号。 |
| 插件界面、服务端排序、日志、冲突提示 | 工程实现与实验基础 | 用来展示与测量算法；不冒充新理论。 |

据此，当前建议保留题目《面向多用户协同三维建模的依赖冲突检测算法研究》，但把拟贡献陈述收窄为：

> 面向受限三维求值图中的参数与结构编辑，研究在明确历史上下文和操作效果约束下的充分兼容判定及安全组合；以减少不必要协调为目标，并在无缓存方法成立后评估判定证据的增量复用。

这是**待检验的研究目标**，不应改写成“本文首次提出”或“已实现显著提升”。

### 候选 A：有条件兼容规则，而不是不断增加特判

建议优先回答：哪些“修改源值＋改变依赖定义”的组合，虽然访问相同字段，仍能保留约定效果？哪些控制改变会使原本无影响的路径重新生效？

下一步首先使用现有 SR1 做独立保留样本，再选择一种明确扩展。负权重、长链和分支可以检验规则范围；多输入或控制切换需要另行冻结操作定义。每条规则应给出输入前提、可检查条件、充分性推导、失败见证和未覆盖范围。仅按观察案例增加 `if` 分支，不构成一般方法。

对这个方向的否定条件也应提前写清：如果在相同模型下，通用交换条件合成直接得到相同规则，且领域方法没有更好的覆盖、复杂度或运行成本依据，那么贡献主要是已有方法的实例化，需调整论文表述或继续寻找更实质的问题。

### 候选 B：先说清楚缓存了哪个问题

假设历史上下文 `c` 已经固定，操作语义和查询也固定，那么历史查询结果不会因后来发生的编辑而改变。以 `(c, 操作定义, 查询)` 为键保存结果，首先是普通记忆化，不应包装为需要复杂失效的新问题。

真正需要另行研究的，是这些不同情形：

| 情形 | 需要回答的问题 |
|---|---|
| 同一个不可变历史上下文再次查询 | 能否直接命中完整键；无需因为无关的新编辑使旧答案失效。 |
| 将旧判定证据用于另一个上下文 | 哪些属性、关系和控制前提保持，足以保证答案仍然成立？ |
| 历史条件不变，但接受操作还需检查当前无环／引用 | 历史兼容证据与当前合法性证据应分开；不能用前者跳过后者。 |
| 基于可变当前图重建历史查询结果 | 重建与缓存规则是否仍等价于独立完整历史参照？ |

“原先不存在路径”也是一种依赖条件；新增边可能改变结果。但 PA14／PD23 已提供相关通用思路，不能预设它们无法表示空邻接或否定查询。若要主张领域证据更小或维护更快，必须给出可比较的编码、成本和反例。

## 5. 下一轮必须加入的强基线

只优于对象锁或当前图检查，不能排除已有语义方法已经做到相同效果。建议在原有基线外补充以下口径；这些是待实现／待运行项目，本轮没有伪装成已复现结果。

| 基线 | 用途与公平比较要求 |
|---|---|
| **独立全快照参照 SR1** | 为受限实例给出合法性、效果与顺序结果；保留原始见证。它是正确性参照，不直接等同可扩展在线算法。 |
| **历史结构／读写集合检测** | 测量利用函数条件到底减少了哪些保守拒绝。当前图版本仅作缺失历史信息的消融，不能充当最强对手。 |
| **语义编码的通用判定** | 将同样的状态转移、有效性和效果谓词编码为有限模型／SMT 查询；必要时接入 Servois2。若只是自己编写的语义求解器，应据实命名，不能冒称运行了原作者实现。 |
| **严格原子对象／依赖闭包锁模型** | 作为协调策略比较，明确加锁集合、原子授予与释放规则。与 Multi-user 原版 owner 路径分列，不假设二者相同。 |
| **无缓存候选及缓存消融** | 先证明／检验相同答案，再比较成本。记录建模、规则合成、证据维护、在线判定的不同开销，避免只报缓存命中时间。 |

不能把不同时限、不同支持域或不同效果标准混成一张胜负表。求解器超时、未知输入、规则未覆盖应分别记录；不计作已证明安全。既有 746 个过度协调顺序只适用于 SR1 首轮生成语料，不能作为真实使用误报率或本轮文献分析的新实验成绩。

三个操作构成环的例子继续保留：在同一个初态下，两两可接受不代表三者组合合法。这既是我们检测器的必要检查，也与已有不变量／组合研究相呼应；发现这个例子本身并不是新贡献。

## 6. 继续推进的具体清单

- [x] **P4a：完成本轮文献对照与贡献边界表。** 原始来源、读取位置、取得程度和本项目推论分开保存。
- [ ] **P4b：补齐 P12／P18 算法全文与逐规则对照。** 需要可合法取得的正文；当前不能关闭最终重叠排查。
- [ ] **P5a：先做独立保留语料。** 预先固定新 3–4 节点图、负权重／分支、短历史前缀和正反例；不使用首轮 R1 挑选语料来充当独立验证。
- [ ] **P5b：确认下一种操作的效果约定。** 区分解绑的冻结语义与参数修改的持续求值语义；若改变 SR1，另立版本，并解释实际宿主动作。
- [ ] **P5c：设计一组可论证的规则。** 写出至少一类操作的符号条件、证明草稿及组合边界；不以特例数量替代理论覆盖。
- [ ] **P6a：建立相同语义的强基线。** 先比较独立参照、历史结构检测与通用语义判定，再比较协调量及成本；记录采用原工具还是自行编码。
- [ ] **P7：只在无缓存判定稳定后做增量复用。** 先限定跨上下文复用的问题，证明／验证与重算相同，再统计维护收益。

阶段性通过标准：不存在已知的错误接受见证；充分条件的假设可核查；相对已有方法的差别能够落实到规则、证明或成本，而不只是更换宿主、数据结构名称或演示效果。有限测试通过仍不等同一般正确性证明。

## 7. 可以怎样向导师汇报

可以使用以下表述：

> 我们已经完成插件原型和受限模型的独立参照，并观察到通用读写集合会保守拒绝一部分可兼容操作。补充文献后发现，历史上下文和条件交换都已有研究，因此目前不把零权重规则直接作为创新。下一阶段将聚焦三维求值中参数和结构共同变化的兼容条件，明确操作效果与组合安全要求，并用同语义的通用判定方法作为强对照。只有证明或实验表明存在实质差别后，才确定最终算法贡献。

不宜使用的表述包括：“现有插件都不处理冲突”“CoMaya 完全没有考虑一般函数”“语义框架只能保证最终一致”“我们首次提出依赖缓存”“已证明 R1 具有论文新颖性”。

## 8. 参考资料与阅读顺序

建议先读 **PC18 → PC23 → P13 → P26 → PM21** 的对应章节，分别理解通用语义判定、条件覆盖、历史定位、效果／前提和工程流程；讨论缓存时再读 PA14／PD23。P12／P18 保留为必须补齐的近邻，不用摘要替代算法。

| ID | 正式资料与原始入口 |
|---|---|
| P08 | Agustina, Fei Liu, Steven Xia, Haifeng Shen, Chengzheng Sun. *CoMaya: Incorporating Advanced Collaboration Capabilities into 3D Digital Media Design Tools*. CSCW 2008: 5–8。[用户提供 PDF](../../papers/2008-CoMaya%20Incorporating%20Advanced%20Collaboration%20Capabilities%20into%203D%20Digital%20Media%20Design%20Tools.pdf)。 |
| P13 | Agustina, Chengzheng Sun. *Dependency-conflict Detection in Real-time Collaborative 3D Design Systems*. CSCW 2013: 715–728。[用户提供 PDF](../../papers/2013%20Dependency-conflict%20Detection%20in%20Real-time%20Collaborative%203D%20Design%20Systems.pdf)。 |
| P12 | Agustina, Chengzheng Sun, Dong Xu. *Operational transformation for dependency conflict resolution in real-time collaborative 3D design systems*. CSCW 2012: 1401–1410。[HKU 机构记录](https://hub.hku.hk/handle/10722/321477)；[DOI](https://doi.org/10.1145/2145204.2145412)。 |
| P17 | Yiqi Wu, Fazhi He, Soonhung Han. *Collaborative CAD Synchronization Based on a Symmetric and Consistent Modeling Procedure*. Symmetry 9(4), 59, 2017。[出版社正文](https://www.mdpi.com/2073-8994/9/4/59)。 |
| P18 | Xiao Lv, Fazhi He, Yuan Cheng, Yiqi Wu. *A novel CRDT-based synchronization method for real-time collaborative CAD systems*. Advanced Engineering Informatics 38, 381–391, 2018。[出版社预览](https://www.sciencedirect.com/science/article/abs/pii/S147403461730486X)；[DOI](https://doi.org/10.1016/j.aei.2018.08.008)。 |
| PM21 | Swann Martinez, Chu-Yin Chen. *A Framework Enabling Real-time Multi-user Collaborative Workflow in 3D Digital Content Creation Software*. WSCG 2021: 91–100。[机构全文](https://naos-be.zcu.cz/server/api/core/bitstreams/955cc24a-2738-4f79-9c29-5ad71657af40/content)；[本地 PDF](../../papers/related-work-2026-11-24/multi-user-2021.pdf)；DOI: 10.24132/CSRN.2021.3101.10。 |
| PC18 | Kshitij Bansal, Eric Koskinen, Omer Tripp. *Automatic Generation of Precise and Useful Commutativity Conditions*. TACAS 2018。[作者全文](https://erickoskinen.com/papers/ccr.pdf)；[本地 PDF](../../papers/related-work-2026-11-24/servois-2018.pdf)；DOI: 10.1007/978-3-319-89960-2_7。 |
| PC23 | Adam Chen, Parisa Fathololumi, Mihai Nicola, Jared Pincus, Tegan Brennan, Eric Koskinen. *Better Predicates and Heuristics for Improved Commutativity Synthesis*. ATVA 2023: 93–113。[作者全文](https://erickoskinen.com/papers/servois2.pdf)；[本地 PDF](../../papers/related-work-2026-11-24/servois2-2023.pdf)；DOI: 10.1007/978-3-031-45332-8_5。 |
| PV22 | Adam Chen, Parisa Fathololumi, Eric Koskinen, Jared Pincus. *Veracity: Declarative Multicore Programming with Commutativity*. PACMPL 6(OOPSLA2), Article 186, 2022。[作者全文](https://erickoskinen.com/papers/veracity.pdf)；[本地 PDF](../../papers/related-work-2026-11-24/veracity-2022.pdf)；DOI: 10.1145/3563349。 |
| PQ25 | Marcel Ebbinghaus, Dominik Klumpp, Andreas Podelski. *Counterexample-Guided Commutativity*. CAV 2025: 347–369。[出版社正文](https://link.springer.com/chapter/10.1007/978-3-031-98682-6_18)。出版页注明公式曾修正；本轮只核对摘要与 §1，不依赖未核对的公式。 |
| P26 | Georgii Semenov, Vitaly Aksenov. *Semantic Conflict Model for Collaborative Data Structures*. PaPoC 2026: 25–31。[机构全文](https://openaccess.city.ac.uk/id/eprint/38469/1/3806077.3806700.pdf)；[本地 PDF](../../papers/related-work-2026-11-11/semantic-conflict-2026.pdf)；DOI: 10.1145/3806077.3806700。 |
| PA14 | Matthew A. Hammer, Khoo Yit Phang, Michael Hicks, Jeffrey S. Foster. *Adapton: Composable, Demand-Driven Incremental Computation*. PLDI 2014: 156–166。[作者全文](https://matthewhammer.org/adapton/adapton-pldi2014.pdf)；[本地 PDF](../../papers/related-work-2026-11-24/adapton-2014.pdf)；DOI: 10.1145/2594291.2594324。 |
| PD23 | Mihai Budiu, Tej Chajed, Frank McSherry, Leonid Ryzhyk, Val Tannen. *DBSP: Automatic Incremental View Maintenance for Rich Query Languages*. PVLDB 16(7), 1601–1614, 2023。[期刊全文](https://www.vldb.org/pvldb/vol16/p1601-budiu.pdf)；[本地 PDF](../../papers/related-work-2026-11-24/dbsp-2023.pdf)；DOI: 10.14778/3587136.3587137。本轮使用 2023 版本，不混入扩展版本的作者／结果。 |
| PI14 | Peter Bailis, Alan Fekete, Michael J. Franklin, Ali Ghodsi, Joseph M. Hellerstein, Ion Stoica. *Coordination Avoidance in Database Systems*. PVLDB 8(3), 185–196, 2014。[期刊全文](https://www.vldb.org/pvldb/vol8/p185-bailis.pdf)；[本地 PDF](../../papers/related-work-2026-11-11/coordination-avoidance.pdf)。 |
| PT22 | Martin Kleppmann, Dominic P. Mulligan, Victor B. F. Gomes, Alastair R. Beresford. *A Highly-Available Move Operation for Replicated Trees*. IEEE TPDS 33(7), 1711–1724, 2022。[作者全文](https://martin.kleppmann.com/papers/move-op.pdf)；[本地 PDF](../../papers/related-work-2026-11-11/move-op-trees.pdf)。本轮复核摘要范围，详细算法复现不计为本轮完成。 |

机器可核对的来源、证据和文件哈希分别见 [sources.json](sources.json)、[evidence.json](evidence.json)、[audit.json](audit.json)。结构核验只证明来源条目、路径、页码和文件一致，不替代人工学术审查。项目后续动作以 [.research/STATE.md](../../.research/STATE.md) 为准。
