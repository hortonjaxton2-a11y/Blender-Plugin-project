# HC2-M1：解除五事件与三提案基数上限的同值绑定接管契约

日期：2026-12-03。契约标识：`HC2-M1-unbounded-same-value-binding-v1`。

## 1. 与 `HC2-S1-same-value-binding-v1` 的精确关系

本契约保持 `HC2-S1-same-value-binding-v1`（见 `../binding-semantics-v2/CONTRACT.md`）的全部对象模式、精确有理数求值、1–2 输入仿射与 `select` 条件选择、生成视图重构（原始服务器前缀 `base` 加同客户端 `parent` 链）、单步合法性、因果替代（`removed_by`）、显式解绑捕获（`expr=None` 含 `x`）以及自由→绑定首次接管同值检查规则 **100% 不变**。

**唯一变更的范围限制**：
1. 解除冲突判定入口 `len(history) + len(proposals) <= 5` 的五事件硬上限，允许任意有穷事件总数 $k = |H| + |P| \ge 1$；
2. 解除顺序协调规划入口 `len(proposals) <= 3` 的三提案硬上限，允许任意有穷并发提案数 $p = |P| \ge 1$（搜索目标仍为仅在提案之间添加最少有向调度边 $\Delta E \subseteq P \times P$ 使整批判定为 `SAFE`）。

## 2. 契约隔离与口径纪律

- 在 $k \le 5$（判定）及 $k \le 5, p \le 3$（规划）范围内，`HC2-M1` 的理论定义及输出标签、`min_edges`、终态必须与 `HC2-S1` **逐例完全一致**。
- 原 `HC2-S1` 语料中仅因触发 `five-event bound exceeded` 或 `len(proposals) > 3` 而返回 `UNKNOWN` 的控制样本，在本契约下单独归入“原超限控制样本在新契约下的重评估”，**不回写、不混算进 `HC2-S1` 的历史统计数字**。
- 在纯多项式摘要模式（`poly_summary`）下，若遇到耦合多源抵消或跨越 `select` 阈值的未决守卫，允许返回显式保守标签 `UNKNOWN_GUARD`（绝不猜测为 `SAFE` 或 `CONFLICT`）；完备模式（`exact_summary`）通过局部单状态序理想 SMT 兜底给出精确 `SAFE` / `CONFLICT`。
