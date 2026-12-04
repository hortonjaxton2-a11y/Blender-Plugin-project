# 本轮文献检索与取得记录

日期：2026-11-24。目的：核对历史依赖、状态相关兼容、语义冲突与增量复用是否已有直接研究。记录的是本轮检索的主要路线，不冒称完整数据库检索日志或穷尽性系统综述。

## 检索范围与选择原则

从已有 P08／P13 和 P12／P18 缺口出发，扩展到三组交叉领域：语义交换条件合成、依赖计算／查询增量维护、并发结构与不变量。主要检索词包括完整论文题名，以及 `commutativity conditions`、`Servois`、`semantic conflict collaborative data structures`、`incremental computation dependency graph`、`DBSP`、`Multi-user collaborative 3D framework`。对候选方法沿作者页面、出版社、会议／期刊和高校机构库查证。

技术结论使用论文正文、作者版本或作者发布的原始材料。检索引擎、OpenAlex、DBLP 和 ResearchGate 仅用于寻找记录与入口；存在官方全文时不以二手转述替代。未确认作者、出处和原文的网页不作为算法或新颖性证据。

## 已取得并保存的新增全文

六份 PDF 位于 `papers/related-work-2026-11-24/`：Servois 2018、Servois2 2023、Veracity 2022、Adapton 2014、Multi-user 框架 2021、DBSP 2023。下载 URL 与 SHA-256 保存在该目录 `downloads.json`，本报告 `sources.json` 再独立核对本地文件。没有下载或执行外部研究软件。

PDF 先提取文字，再对关键定义／公式／限制条件检查渲染原页。本轮实际目视核对页为：P13 第 4 页；P26 第 5、6 页；PC18 第 6 页；PC23 第 12 页；PM21 第 5 页；PA14 第 8 页；PV22 第 15 页；PD23 第 8 页。其余所引位置按文本与章节定位读取，不伪称全部逐页图像检查。原页预览保存在 `.research/literature-build-20261124/pages/`。

P17 使用 MDPI 在线正文 §5.2.2–5.2.3、§6；PQ25 使用 Springer 在线摘要与 §1。PQ25 出版页说明公式修正，本轮不据未核对公式作数学判断。未下载其 9 GB 实验虚拟机，也未称复现该方法。

## P12 的取得尝试与剩余限制

- [HKU 机构记录](https://hub.hku.hk/handle/10722/321477)：可核对正式题名、作者、会议信息和 DOI；页面说明没有关联文件。
- [ACM PDF 入口](https://dl.acm.org/doi/pdf/10.1145/2145204.2145412)：本轮请求返回 403，未取得 PDF。403 只说明此次访问失败，不证明论文在任何渠道都不可用。
- [NTU 原始记录 API](https://dr.ntu.edu.sg/server/api/core/items/c7ce45c3-dfaf-41c6-9bb6-29da92d5ab43)：记录对应 handle `10356/99016`，取得程度为 metadata.only。
- 进一步检索 Agustina 的相关学位论文 *Real-time collaborative technologies and systems for 3D digital media design over the internet*，对应 handle `10356/53705`。本轮记录包只有缩略图，未取得 ORIGINAL 正文。原始搜索与 bundles 响应保存在 [retrieval/](retrieval/)。
- OpenAlex 的 DOI 查询没有给出可取的开放全文；这只是补充找路证据，不是新颖性判断依据。

因此 P12 在本轮继续标为“书目／摘要级，算法全文待取得”。没有将 P13 对前作的描述替代 P12 原算法，也没有联络作者或绕过访问限制。

## P18 的取得尝试与剩余限制

- [ScienceDirect 出版社入口](https://www.sciencedirect.com/science/article/abs/pii/S147403461730486X)：通过出版社索引预览核对题名、摘要与部分章节介绍；直接访问未取得完整正文。
- DOI `10.1016/j.aei.2018.08.008` 的开放位置查询没有提供可下载全文。作者／题名补充检索也未找到可核实的原始完整算法版本。
- 可确认其讨论特征 CAD 的冲突关系与 CRDT 同步，但不能仅据摘要补写判定式、复杂度细节或规则覆盖范围。

后续可用学校图书馆的合法访问或作者公开稿补齐。当前先完成其余可核对工作；这项缺口限制最终贡献排查，不阻塞模型验证。

## 本轮没有作出的结论

- 没有证明所有相关论文已被覆盖。
- 没有因为关键词检索未命中就断定某规则从未出现。
- 没有将论文作者自报效果作为我们的实验成绩。
- 没有将公开全文可读等同于已复现算法。
- 没有因 P12／P18 暂缺全文就断言它们没有相同机制。

正式贡献判断还需要：补齐最近邻全文、将操作语义映射到已有框架、验证拟新增规则与强基线的实质区别。
