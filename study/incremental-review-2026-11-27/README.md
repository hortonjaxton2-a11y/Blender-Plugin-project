# 增量算法对照与本项目贡献边界

核对日期：2026-11-27。承接 [CF1报告](../research-progress-2026-11-27-components.md)。本轮只对直接相关的三项全文进一步对照，新增Build Systems论文；Adapton、DBSP为已有本地资料重新核读，不重复算新增文献。不是穷尽检索或最终新颖性审查。

## 来源事实

| 来源与正文定位 | 本轮核实的机制 | 对本项目的约束／启示（项目推论） |
|---|---|---|
| **Adapton，2014**，PDF 7–8页，§5.1–5.2、算法1；[作者全文](https://matthewhammer.org/adapton/adapton-pldi2014.pdf)、[本地PDF](../../papers/related-work-2026-11-24/adapton-2014.pdf) | 保存计算轨迹；输入修改后标记依赖，按需传播，比较依赖当前值，必要时重算并重建实际依赖。 | “依赖未变则复用”“动态维护读依赖”已有直接先行机制。不能把CF1缓存或条件分支求值缓存单独叫创新。 |
| **Build Systems à la Carte，2018**，PDF 14–15页／79:14–79:15，§4.2.2–4.2.3；[作者全文](https://simon.peytonjones.org/assets/pdfs/build-systems-original.pdf)、[本地PDF](../../papers/related-work-2026-11-27/build-systems-2018.pdf) | verifying trace记录依赖值／哈希以判断是否需要重算；constructive trace还保存结果，可从匹配记录取得结果。 | CF1的“局部输入身份→SAFE状态”与构造轨迹存在明显对应；专门的身份字段和语义条件仍须论证，但机制名称或移植宿主不构成新贡献。 |
| **DBSP，2023**，PDF 5、7页／1605、1607，算法4.6、§4.4.1；[期刊全文](https://www.vldb.org/pvldb/vol16/p1601-budiu.pdf)、[本地PDF](../../papers/related-work-2026-11-24/dbsp-2023.pdf) | 从查询电路生成增量计划；讨论计划的数据相关成本及切换有状态计划所需的状态构建。 | 应比较完整增量维护成本，不能只看跳过多少次求值。HC1的合法前缀／效果谓词尚未编码为DBSP查询，故本轮没有DBSP运行成绩。 |

本轮已检查上述六页的渲染图，记录在项目内 `.research/verification/2026-11-27-incremental-literature/`。冻结实验方案v1把Adapton定位写成“图9”，正确位置是**算法1**和§5.1–5.2；此处纠正，原冻结文本保留供审计，算法及实验规则没有随之改变。

## CF1与通用增量方法怎样对应

| CF1的组成 | 通用对应 | 剩余须验证的具体问题 |
|---|---|---|
| 将相互独立的状态分成闭合分量 | 将大任务拆成子任务 | 全历史定义引用、未选分支、原子写集是否足以保证分量独立 |
| 局部初态、事件与生成关系构成键 | 输入身份／依赖轨迹 | 历史角色、原始base／parent、因果与执行关系是否遗漏了判定前提 |
| 保存局部SAFE的完整状态 | 构造轨迹保存结果 | 只允许复用有充分证据的结论；不能用“最终值相等”替代上下文相等 |
| 新操作只使相关分量失效 | 变更后重算受影响任务 | 新桥接、原子多写、控制引用和历史扩展的影响范围 |
| 全局检查后组合局部结果，非SAFE回退 | 上层验证与保守回退 | 分量投影多探索的顺序不能直接变成全局拒绝；保留标签优先级 |

这些对应足以否定“只要有分量缓存就形成论文创新”的表述；并不足以证明整个研究没有创新空间。可继续检验的方向是：在明确协同语义下，是否能获得比保守结构分量更精确、成本可控、又不漏判的证据保持条件。该方向仍是假设，须继续对照CoMaya相关方法、语义交换和通用增量框架。

## 本轮如何补强基线

[新实验](../../experiments/incremental-baselines-v1/PROTOCOL.md)保留相同分量划分的无缓存基线，再增加：

1. **只缓存拓扑**：在表达式及全部结构引用完全相同时复用合法拓扑顺序，仍重算全部数值。这是分辨结构准备成本的消融。
2. **求值轨迹复用**：在同一检测器的多次场景求值中比较节点表达式与直接输入数值，复用未变结果；提供全量检测与分量检测两个版本。
3. **预先固定启用条件的CF1**：单分量或分区变化时不做CF1键／证据保存，结构稳定且多分量时才尝试复用。仍以完整证据键决定实际命中。

求值轨迹只改变计算方法；协同冲突仍由现行HC1-S1判定。条件分支的实际数值依赖可以较小，但当前契约的有效性要求检查全部结构引用；未选择分支中的缺引用、零权重环仍不能省略。新实现采用逐次扫描／拓扑排序和节点值轨迹，没有实现Adapton的完整惰性需求图、OCaml运行时或DBSP差分电路，不能把本轮数字标成“超过Adapton／DBSP”。

**本轮的“补强”是增加更有解释力的项目内基线，强外部系统实测仍未完成。** P12／P18全文缺口也没有因这次增量文献核对而关闭。结果与接入判断见 [本轮进展](../research-progress-2026-11-27-incremental.md)。

## 书目

- Matthew A. Hammer, Khoo Yit Phang, Michael Hicks, Jeffrey S. Foster. *Adapton: Composable, Demand-Driven Incremental Computation*. PLDI 2014: 156–166. DOI: [10.1145/2594291.2594324](https://doi.org/10.1145/2594291.2594324).
- Andrey Mokhov, Neil Mitchell, Simon Peyton Jones. *Build Systems à la Carte*. PACMPL 2(ICFP), Article79, 2018. DOI: [10.1145/3236774](https://doi.org/10.1145/3236774). 本轮使用2018版，未混用2020年扩展版的章节或结果。
- Mihai Budiu, Tej Chajed, Frank McSherry, Leonid Ryzhyk, Val Tannen. *DBSP: Automatic Incremental View Maintenance for Rich Query Languages*. PVLDB 16(7):1601–1614, 2023. DOI: [10.14778/3587136.3587137](https://doi.org/10.14778/3587136.3587137).
