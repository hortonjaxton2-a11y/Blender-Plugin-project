# TS1：论文证据总账与交接必做项收束

2026-12-04。交接清单 E1、E2、E3 已完成各自限定交付；总体课题 P4b–P9 与最终原创性仍开放。
没有同步修改正式开题/论文正文，也没有把未验收的总体目标勾选完成。

## 三张主表

1. [实验规模、独立参照与统计口径](experiment-ledger.md)
2. [消融、反例与负结果索引](counterexamples.md)
3. [原创候选与既有方法边界、P5–P9验收对照](contribution-boundaries.md)

## 本轮实际完成

- IS1：2106继承输入判定一致，60新查询独立重放通过，25边界检查。3个继承SMT反例并非逐字节相同，已独立验证。
  540完整计时中，12条增长流耗时比值中位0.06718；Python分配峰值增加。  [完整报告与成本曲线](../research-progress-2026-12-04-prefix-checkpoint.md)。
- FP1：363不同数值场景、双版两模式1452最终执行、32只读重开。默认FCurve是额外误差来源；  无映射模式每版232放行/131数值拒收，放行分支和1e-5容差均满足，42分支翻转均拒收。  前两轮修订保留，保护带尚未接入网络。[完整报告](../research-progress-2026-12-04-float-boundary.md)。
- TS1：33研究阶段、35回执、193236条哈希引用；最新26424项不可变证据匹配。  193228条引用定位到匹配内容，8条旧版本引用缺口单列。未重跑历史宿主或作者工具。

## 两处会影响论文表述的统计修正

ME1约355倍只对应k=16宽并发组的1个SAFE输入，该组共20输入；全组配对比值中位约0.78175。1415→178为全部90个规划输入的检测调用总数；其中7个多次检查输入的子集是1332→95。依据[原始记录重算](../../results/thesis-evidence-v1/2026-12-04/corrections.json)，旧封存报告保持原样，后续正文采用此处明确分母。

## 明确披露的历史缺口

| 原回执 | 字段指针 | 分类 |
|---|---|---|
| [active-entry-v1](../../results/active-entry-v1/2026-12-03/delivery-verification.json) | /known_prior_drift/0/recorded_sha256 | 同一旧辅助脚本版本差异 |
| [hc2-smt-v1](../../results/hc2-smt-v1/2026-11-30/delivery-verification.json) | /artifacts/study/research-progress-2026-11-24.md | 旧总账版本未定位 |
| [order-constraints-v1](../../results/order-constraints-v1/2026-12-02/delivery-verification.json) | /known_prior_delivery_drift/0/recorded_sha256 | 同一旧辅助脚本版本差异 |
| [order-search-v1](../../results/order-search-v1/2026-11-30/delivery-verification.json) | /artifacts/study/research-progress-2026-11-24.md | 旧总账版本未定位 |
| [order-search-v2](../../results/order-search-v2/2026-12-01/delivery-verification.json) | /artifacts/study/research-progress-2026-11-24.md | 旧总账版本未定位 |
| [order-search-v3](../../results/order-search-v3/2026-12-01/delivery-verification.json) | /artifacts/study/research-progress-2026-11-24.md | 旧总账版本未定位 |
| [servois2-bridge-v1](../../results/servois2-bridge-v1/2026-12-02/delivery-verification.json) | /artifacts/experiments/servois2-bridge-v1/closeout.py | 同一旧辅助脚本版本差异 |
| [servois2-bridge-v1](../../results/servois2-bridge-v1/2026-12-02/delivery-verification.json) | /artifacts/.research/STATE.md | 旧总账版本未定位 |

限定路径包括项目 .research/verification、相关实验源码与当轮source-snapshot。5份旧总账版本和1份旧辅助脚本版本的缺口不应被掩盖，也不能据此推断核心实验结果已损坏。最新链与本轮源码/原始结果仍逐字节核验。

## 复核与下一步

只读复核入口：python -B -X utf8 experiments/thesis-evidence-v1/audit.py；需当前Windows Python可调用现有WSL Ubuntu读取旧运行时哈希，不启动作者实验。

建议下一轮先独立细审ME1三项性质的前提和完整证明，再将FP1无映射前提与NUMERIC_GUARD接入隔离宿主协议、关联拒绝/重提日志。另P12/P18全文缺口继续限制最终查新结论。这些是后续任务，本轮没有将它们记为完成；E4/E5可选支线未自动展开。
