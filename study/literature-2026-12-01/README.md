# OS3 文献对照与来源核验

检索日：2026-12-01。沿用项目文献记录，不建立共享知识库。

## 新核读来源

Patrick Cousot、Radhia Cousot，*Abstract Interpretation: A Unified Lattice Model for Static Analysis of Programs by Construction or Approximation of Fixpoints*，POPL 1977，pp. 238–252。
[作者提供的 PDF](https://www.di.ens.fr/~cousot/COUSOTpapers/publications.www/CousotCousot-POPL-77-ACM-p238--252-1977.pdf)；
[本地全文](../../papers/related-work-2026-12-01/CousotCousot-POPL77.pdf)。
SHA-256：`5d2956eed13b2d40f6e15c2087fb870c3dea54a332fe46ee07cea608ca417238`。

本轮视觉核读 PDF 第 2 页（印刷 p.238，Introduction/Summary）与第 7 页（印刷 p.243，§7 及区间示例），不是全文逐页精读。
页面保存在 [p.238](Cousot1977-page-02.png) 和 [p.243](Cousot1977-page-07.png)。
原文明确从具体计算转到抽象对象，以及由取值集合得到闭区间的抽象。本轮有限集和区间判定归属于这一已有方法背景；不能把换成 Blender 数据或加一层范围判断称为原创算法。

以下是对本实现的分析，不是原论文对 Blender 的结论：

| 本轮机制 | 已有方法对应 | 本轮仍需研究的部分 |
|---|---|---|
| 可能值集合、区间及仿射传播 | 抽象域和保守传递 | HC2 绑定入口与普通赋值/显式冻结的条件对应 |
| 忽略时间和跨对象相关性 | 以精度换计算量 | 已提交历史、原子更新能否廉价收紧入口域 |
| 值集超过预算后回退 | 工程预算选择 | 收益和退化是否可由独立的新样本预测 |
| C5 排除后跳过顺序搜索 | 不可满足前提的剪枝应用 | 如何同通用求解/条件交换/不变量方法作公平比较 |

这些对应关系降低了可声称的创新范围，没有证明新颖性成立。

## 最近邻全文缺口的本次复查

- P12：Agustina、Chengzheng Sun、Dong Xu，2012，DOI `10.1145/2145204.2145412`。
  [HKU 机构条目](https://hub.hku.hk/handle/10722/321477)本次可读，明确该条目不附文件；只提供出版社和 Scopus 链接。
  元数据和摘要支持其研究依赖冲突 OT，但不能用于排除其完整算法与我们的重叠。
- P18：Xiao Lv、Fazhi He、Yuan Cheng、Yiqi Wu，2018，DOI `10.1016/j.aei.2018.08.008`。
  [出版社预览页](https://www.sciencedirect.com/science/article/abs/pii/S147403461730486X)搜索结果仍提供摘要，直接打开返回 403；没有得到完整算法全文。
  不据此声称它不存在某种冲突检测或意图保持机制。

此前 LoRe、P13、条件交换与增量方法的核对继续有效，原材料见 [11-30 报告](../research-progress-2026-11-30.md) 和 [11-27 基线报告](../research-progress-2026-11-27-incremental.md)。本轮没有重跑这些作者系统。

## 获取和核读边界

普通网络下载因沙箱 socket 限制失败，随后经工具权限审查成功下载作者公开 PDF。未绕过付费墙或登录限制。
用本机已有 Poppler 渲染两页并实际查看。默认 pdftotext 指向 MiKTeX，因注册表访问失败；未使用其抽取结果，也未修改系统配置。
资料摘要与数学式以已经查看的页面为准。以上记录只支持有限的机制归属，不是完整新颖性审查。
