# N2 近邻与贡献边界核验（2026-12-03）

本文件区分原文陈述、项目推导和本地实验。它不是系统性查新结论，也不替代缺失全文。
本地文献的 SHA-256、PDF 页数见 [local-sources.json](local-sources.json)，获取状态见 [retrieval.json](retrieval.json)。

## 1. 新增的直接近邻：PP91

David McAllester and David Rosenblitt. **Systematic Nonlinear Planning**. AAAI-91, pp. 634–639.
[AAAI 原文](https://cdn.aaai.org/AAAI/1991/AAAI91-099.pdf)；[固定 PDF](../../papers/related-work-2026-12-03/snlp-1991.pdf)。

原文位置：PDF 第3页 / 纸面636的 causal link、threat、complete plan 定义；第4页 / 637的拓扑顺序、成环判断和 FIND-COMPLETION 第3步；第5页 / 638的安全但不完整偏序反例。
已逐页核对渲染：[636](pages/PP91-3.png)、[637](pages/PP91-4.png)、[638](pages/PP91-5.png)，没有依赖扫描文字中混乱的变量名。

**原文支持的事实**：保护因果链接 `s --P--> w` 时，将威胁动作 v 排在支持者 s 之前，或消费者 w 之后。START 必须最先。SNLP 把添加或删除 P 都视为威胁；原文另说明 Tate 的较弱定义只包含删除。顺序约束成环意味着没有拓扑排列。完整因果链接计划的保证不等于覆盖所有最少约束的安全偏序。

**我们作出的特化推导**，原文没有使用 Blender、HC2 或 N2 这些名词：

- 固定批次中的命题 `Free(t)` 表示目标 t 没有绑定；初态它为真。
- 普通赋值 a 需要 `Free(t)`；绑定 b 删除这个命题；批次中没有可以恢复它的操作。
- 因而初态 START 是 a 该前提的唯一支持者。保护 `START --Free(t)--> a` 需要 `b<START` 或 `a<b`。
- 第一个分支与 START 最先矛盾，所以只能 `a<b`。对每个普通赋值分别应用即可得到 N2。

在这个固定动作集合中，这些边是必要条件。若允许增加解绑操作、已有恢复者或修改操作语义，必须重新分析。NB1 实现的是该片段，没有实现完整规划器的动作选择、支持者选择或 lifted search。

**当前判定**：N2 不宜作为独立的算法原创点；可写为已有前提保护思想在 HC2 操作语义下的特化、实现与验证。依据是上述推导与可执行对照，而不是因为“思路看起来相似”。NB1 的有限实验也不能排除所有尚未找到的相关工作。

## 2. 与其他近邻逐项对照

| 项目机制或拟主张 | 已有工作与核读位置 | 关系和当前可主张范围 |
|---|---|---|
| N1 / N2：普通赋值先于破坏其自由前提的绑定 | PP91，PDF3–4，因果链接保护 | N1 是单赋值情形；N2 的多赋值必要边由同一原则逐条得到。NB1覆盖本语料N2证据，不能单独称新算法。 |
| C8 / N2 成环排除 | PP91，PDF4，order inconsistency | 必要顺序约束合并成环是通用无解证据；新宿主适配本身不改变这一归属。 |
| 按操作原有观察上下文判断依赖 | P13，PDF4 定义4；PDF13 算法9 | 操作上下文和在匹配历史图上搜索早有明确研究。HC2固定生成视图、追加执行边不改变观察关系，是本项目的具体契约；不能把记录历史称为创新。 |
| 多输入依赖、函数变换 | P13，PDF4 / 纸面718，Definition 6之后的讨论 | 原文分析以单输入恒等传播简化模型，同时明确讨论多属性、多输入、内部函数的适配。不能仅以“加入函数、改用Blender”声称首次解决。精确函数条件仍需与已有方法比较。 |
| 依据语义判断兼容 | Servois PC18，PDF6 §3；Servois2 PC23，PDF10 §5 | 前后置条件、返回值、状态转换及交换条件已有通用框架。SV3已在固定有限历史映射上运行作者 verify；它不等于参数化条件合成，也不是完整的通用对应证明。 |
| 两两兼容推广到整个并行执行 | Veracity PV22，PDF15，定义5.3 / 定理5.5 | 其充分条件还包括 scoped serializability。不能把初态的一次两操作交换检查当成我们所有历史前缀的保证。模型不同，不能据本表宣称性能或能力胜出。 |
| 依赖图筛选 + 语义验证 + 必要时协调 | LoRe arXiv v2，PDF13–14 §4 / 图7 | LoRe以数据流重叠缩减证明义务，验证不变量并生成协调。这个总体组合不是新思路。HC2的运行时批次、原始观察与效果契约是否形成有价值的特殊算法问题，仍需单独论证。 |
| C4–C7入口值域、C10有效效果集合与入口约束 | 已有[抽象值域归属说明](../research-progress-2026-12-01-variable-input.md)及[AE1推理](../../experiments/active-entry-v1/PROOF_NOTES.md) | 域过近似和因果效果替代是基础方法。NB1只检验局部合法性必要边，没有检验C10整体可由哪个外部算法直接导出；此项待继续，不以N2结论代替。 |

上述 PDF 页码对应本地固定版本，原文页渲染也已核读：
[P13 定义](pages/P13-4.png)、[P13 算法9](pages/P13-13.png)、[Servois](pages/PC18-6.png)、
[Servois2](pages/PC23-10.png)、[Veracity](pages/PV22-15.png)、[LoRe §4](pages/PL24-13.png)、[LoRe 图7](pages/PL24-14.png)。

原始在线入口：[Servois 作者版](https://erickoskinen.com/papers/ccr.pdf)、[Servois2 作者版](https://erickoskinen.com/papers/servois2.pdf)、
[Veracity 作者版](https://erickoskinen.com/papers/veracity.pdf)、[LoRe arXiv](https://arxiv.org/abs/2304.07133)。
LoRe 这里核读的是本地 arXiv v2；该预印本保留了 `PL'18` 模板页眉，不能把它当作出版年份。正式书目信息与预印本版本应分开引用。

## 3. 两处全文缺口仍然存在

| 来源 | 本轮实际取得 | 仍不能据此判断 |
|---|---|---|
| P12，Operational transformation for dependency conflict resolution in real-time collaborative 3D design systems，2012，DOI 10.1145/2145204.2145412 | NTU item 元数据成功；bundles接口只列LICENSE。ACM PDF请求HTTP403。相关博士论文bundles只列THUMBNAIL。 | 未获得该论文或学位论文完整算法，不宣称其没有前提保护、入口约束或相同规则。 |
| P18，A novel CRDT-based synchronization method for real-time collaborative CAD systems，2018，DOI 10.1016/j.aei.2018.08.008 | 可核对出版页摘要/预览；PDF请求HTTP403。 | 不能从摘要推断其冲突规则与HC2/C10的完整差异。 |

入口：[P12 HKU条目](https://hub.hku.hk/handle/10722/321477)、[P12 DOI](https://doi.org/10.1145/2145204.2145412)、
[P18出版页](https://www.sciencedirect.com/science/article/abs/pii/S147403461730486X)。
请求失败只说明这些入口本轮没有取得全文，不代表全文不存在或不可通过其他合规渠道获得。

## 4. 下一轮应回答的窄问题

先将 C10 的“仍有效赋值/观察替代/绑定入口要求”列成明确的状态与证明义务，并与通用前提保护及作者语义基线对齐。
验收不是再产生一批通过数，而是说明：已有方法能直接覆盖什么、额外的特殊结构究竟减少了哪一类计算、在已有真实调用轨迹上是否有足够机会。
若同一契约下通用方法覆盖它且完整成本不劣，应将其降为领域实现，不继续为获得创新结论堆叠规则。
原11个回退仍是待解释材料，不能把消除它们本身当作研究贡献；新规则应在这种归属排查后决定。
