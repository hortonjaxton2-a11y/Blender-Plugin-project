# 实验索引

本索引由 experiments 目录自动生成（2026-12-04）。每个目录是一个隔离实验阶段：包含协议、算法源码、参照实现与运行入口；原始结果在 results 目录，见 [仓库范围](REPO_MAP.md)。

| 阶段 | 标题 | 实验目录 | 结果摘要（首个匹配） |
|---|---|---|---|
| — | 2026-11-10-plugin-experience | 2026-11-10-plugin-experience （无 README/PROTOCOL） | — |
| AE1 | AE1：多个有效赋值与绑定入口 | active-entry-v1 [README](../experiments/active-entry-v1/README.md) | [active-entry-v1/2026-12-03](../results/active-entry-v1/2026-12-03/validated/summary.json) |
| HC2 | HC2：绑定接管语义、实际调用回放与隔离宿主验证 | binding-semantics-v2 [README](../experiments/binding-semantics-v2/README.md) | [binding-semantics-v2/2026-11-30](../results/binding-semantics-v2/2026-11-30/native/summary.json) |
| CB1 | CB1：C10 证明义务分解与通用/作者基线对照 | c10-baseline-v1 [README](../experiments/c10-baseline-v1/README.md) | [c10-baseline-v1/2026-12-03](../results/c10-baseline-v1/2026-12-03/validated/summary.json) |
| CF1 | CF1：新增事件的分量证据复用实验 | component-reuse-v1 [README](../experiments/component-reuse-v1/README.md) | [component-reuse-v1/2026-11-27](../results/component-reuse-v1/2026-11-27/validated/summary.json) |
| FG1 | FG1: OS4 remaining cases and observed-call coverage | fallback-gap-v1 [PROTOCOL](../experiments/fallback-gap-v1/PROTOCOL.md) | [fallback-gap-v1/2026-12-01](../results/fallback-gap-v1/2026-12-01/summary.json) |
| FP1 | FP1 / E2：有理数与原生驱动数值边界 | float-boundary-v1 [PROTOCOL](../experiments/float-boundary-v1/PROTOCOL.md) | [float-boundary-v1/2026-12-04](../results/float-boundary-v1/2026-12-04/verified-final/summary.json) |
| FP2 | FP2：有理数值/映射守卫与 TA1 预算边界接入双版本三端宿主协议 | float-protocol-v1 [README](../experiments/float-protocol-v1/README.md) | [float-protocol-v1/2026-12-05](../results/float-protocol-v1/2026-12-05/native/summary.json) |
| HS1 | HS1：独立 SMT 与执行顺序对照 | hc2-smt-v1 [README](../experiments/hc2-smt-v1/README.md) | [hc2-smt-v1/2026-11-30](../results/hc2-smt-v1/2026-11-30/measured/summary.json) |
| HC1 | HC1：历史上下文接纳原型 | history-v1 [README](../experiments/history-v1/README.md) | [history-v1/2026-11-25](../results/history-v1/2026-11-25/initial/summary.json) |
| PC1 | PC1 的跨轮 Blender 验证 | host-prefix-v1 [README](../experiments/host-prefix-v1/README.md) | [host-prefix-v1/2026-11-26](../results/host-prefix-v1/2026-11-26/native/summary.json) |
| IB1 | IB1：已有增量机制、基线与启用条件 | incremental-baselines-v1 [README](../experiments/incremental-baselines-v1/README.md) | [incremental-baselines-v1/2026-11-27](../results/incremental-baselines-v1/2026-11-27/validated/summary.json) |
| JE1 | JE1：联合来源入口排除 | joint-entry-v1 [README](../experiments/joint-entry-v1/README.md) | [joint-entry-v1/2026-12-01](../results/joint-entry-v1/2026-12-01/validated-final/summary.json) |
| TA1 | TA1：ME1 理论与实现对应独立细审 | me1-theory-audit-v1 [PROTOCOL](../experiments/me1-theory-audit-v1/PROTOCOL.md) | [me1-theory-audit-v1/2026-12-04](../results/me1-theory-audit-v1/2026-12-04/primary/summary.json) |
| MH1 | MH1：超五事件多轮持续编辑双版本 Blender 三客户端宿主与故障网络验证 | multievent-host-v1 [README](../experiments/multievent-host-v1/README.md) | [multievent-host-v1/2026-12-03](../results/multievent-host-v1/2026-12-03/native/summary.json) |
| ME1 | ME1：超五事件可扩展冲突判定与见证引导顺序规划 | multievent-scale-v1 [README](../experiments/multievent-scale-v1/README.md) | [multievent-scale-v1/2026-12-03](../results/multievent-scale-v1/2026-12-03/validated/summary.json) |
| NH1 | NH1 精简 N2 宿主实验 | n2-host-v1 [README](../experiments/n2-host-v1/README.md) | [n2-host-v1/2026-12-03](../results/n2-host-v1/2026-12-03/native/summary.json) |
| NB1 | NB1：一般前提保护与 N2 对照 | necessity-baseline-v1 [README](../experiments/necessity-baseline-v1/README.md) | [necessity-baseline-v1/2026-12-03](../results/necessity-baseline-v1/2026-12-03/validated/summary.json) |
| OC1 | OC1：必要顺序与绑定前赋值冲突 | order-constraints-v1 [README](../experiments/order-constraints-v1/README.md) | [order-constraints-v1/2026-12-02](../results/order-constraints-v1/2026-12-02/validated/summary.json) |
| OS1 | OS1：顺序搜索基线 | order-search-v1 [README](../experiments/order-search-v1/README.md) | [order-search-v1/2026-11-30](../results/order-search-v1/2026-11-30/measured/summary.json) |
| OS2 | OS2：分阶段搜索、结构环和绑定入口证据 | order-search-v2 [README](../experiments/order-search-v2/README.md) | [order-search-v2/2026-12-01](../results/order-search-v2/2026-12-01/measured/summary.json) |
| OS3 | OS3：可变来源的绑定入口排除 | order-search-v3 [README](../experiments/order-search-v3/README.md) | [order-search-v3/2026-12-01](../results/order-search-v3/2026-12-01/measured/summary.json) |
| OS4 | OS4：历史末状态与绑定原子更新 | order-search-v4 [README](../experiments/order-search-v4/README.md) | [order-search-v4/2026-12-01](../results/order-search-v4/2026-12-01/measured/summary.json) |
| — | PCOMP1：平行插件的隔离运行与语义对照 | peer-compare-v1 [PROTOCOL](../experiments/peer-compare-v1/PROTOCOL.md) | [peer-compare-v1/2026-11-30](../results/peer-compare-v1/2026-11-30/binding/summary.json) |
| AB1 | AB1：CoDesign 0.2 四档策略保留建模工作负载端到端公平 A/B 评测 | plugin-ab-v1 [README](../experiments/plugin-ab-v1/README.md) | [plugin-ab-v1/2026-12-05](../results/plugin-ab-v1/2026-12-05/layer_a_summary.json) |
| IS1 | IS1 / E1：生成视图前缀检查点实验 | prefix-checkpoint-v1 [PROTOCOL](../experiments/prefix-checkpoint-v1/PROTOCOL.md) | [prefix-checkpoint-v1/2026-12-04](../results/prefix-checkpoint-v1/2026-12-04/validated-final/summary.json) |
| PC1 | PC1：确认推进证书研究原型 | prefix-reuse-v1 [README](../experiments/prefix-reuse-v1/README.md) | [prefix-reuse-v1/2026-11-26](../results/prefix-reuse-v1/2026-11-26/corrected/summary.json) |
| A1 | A1：2026-12-01 整体证据核查 | project-audit-v1 [README](../experiments/project-audit-v1/README.md) | [project-audit-v1/2026-12-01](../results/project-audit-v1/2026-12-01/semantic-rerun/summary.json) |
| PO1 | PO1：协议实际规划调用与 N2/C10 机会 | protocol-opportunities-v1 [README](../experiments/protocol-opportunities-v1/README.md) | [protocol-opportunities-v1/2026-12-03](../results/protocol-opportunities-v1/2026-12-03/validated-final/summary.json) |
| — | 确认推进复用：实际协议调用与成本对照 | protocol-reuse-v1 [README](../experiments/protocol-reuse-v1/README.md) | [protocol-reuse-v1/2026-11-26](../results/protocol-reuse-v1/2026-11-26/measured-fixed/summary.json) |
| RR1 | RR1：响应式协同判定原型 | reactive-v1 [README](../experiments/reactive-v1/README.md) | [reactive-v1/2026-11-25](../results/reactive-v1/2026-11-25/holdout-initial/summary.json) |
| — | 新语义下的缓存复用与自动协调实验 | reuse-coordination-v1 [README](../experiments/reuse-coordination-v1/README.md) | [reuse-coordination-v1/2026-11-25](../results/reuse-coordination-v1/2026-11-25/benchmark-isolated/summary.json) |
| — | 相关区域与失效频度的扩展实验 | reuse-workloads-v1 [README](../experiments/reuse-workloads-v1/README.md) | [reuse-workloads-v1/2026-11-25](../results/reuse-workloads-v1/2026-11-25/benchmark-with-partition/summary.json) |
| SR1 | SR1：从操作语义到可回放反例 | semantic-reference [README](../experiments/semantic-reference/README.md) | [semantic-reference/2026-11-24](../results/semantic-reference/2026-11-24/summary.json) |
| SR2 | SR2 独立 SMT 对照 | semantic-smt [README](../experiments/semantic-smt/README.md) | [semantic-smt/2026-11-25](../results/semantic-smt/2026-11-25/initial/summary.json) |
| SR2 | SR2 算法与宿主实验入口 | semantic-v2 [README](../experiments/semantic-v2/README.md) | [semantic-v2/2026-11-24](../results/semantic-v2/2026-11-24/benchmark/summary.json) |
| SV1 | SV1：Servois2 作者程序与 HC2 受限桥接 | servois2-bridge-v1 [README](../experiments/servois2-bridge-v1/README.md) | [servois2-bridge-v1/2026-12-02](../results/servois2-bridge-v1/2026-12-02/antecedent-check/summary.json) |
| SV3 | SV3 历史上下文的外部验证 | servois2-history-v1 [README](../experiments/servois2-history-v1/README.md) | [servois2-history-v1/2026-12-03](../results/servois2-history-v1/2026-12-03/validated/summary.json) |
| SV2 | SV2 外部多事件对照 | servois2-multievent-v1 [README](../experiments/servois2-multievent-v1/README.md) | [servois2-multievent-v1/2026-12-03](../results/servois2-multievent-v1/2026-12-03/validated/summary.json) |
| SS1 | SS1：Servois2 参数化谓词合成（synth）与静态 O1–O4 义务分析对照 | servois2-synth-v1 [README](../experiments/servois2-synth-v1/README.md) | [servois2-synth-v1/2026-12-03](../results/servois2-synth-v1/2026-12-03/synthesized-final/summary.json) |
| TS1 | TS1 / E3：只读证据总账 | thesis-evidence-v1 [PROTOCOL](../experiments/thesis-evidence-v1/PROTOCOL.md) | [thesis-evidence-v1/2026-12-04](../results/thesis-evidence-v1/2026-12-04/summary.json) |
| TS2 | TS2：SR1–FP2 全 36 阶段增补证据总账与论文六章蓝图 | thesis-evidence-v2 [README](../experiments/thesis-evidence-v2/README.md) | [thesis-evidence-v2/2026-12-05](../results/thesis-evidence-v2/2026-12-05/summary.json) |
| CD2 | CD2：第二代可安装插件 CoDesign 0.2 交付与跨版本三端验证 | ../plugin-v0.2 [README](../plugin-v0.2/README.md) | [codesign-v0.2/2026-12-05](../results/codesign-v0.2/2026-12-05/summary.json) |

> 「结果摘要（首个匹配）」按 validated → validated-final → verified-final → synthesized-final → primary → native 的目录名精确匹配；一个阶段可能有多组结果（如 measured、diagnosed、failure），完整列表见 results/ 下的阶段目录。

## 阅读顺序建议

1. 先读该目录的 PROTOCOL.md / CONTRACT.md：确认契约、输入域、失败分类与预注册判据。
2. 再读 README.md 或阶段报告：确认本轮实际完成范围与未完成项。
3. 最后看 results/.../summary.json 与 delivery-verification.json：确认数字与封存哈希。

> 网页端模型阅读时不必打开每份 4 MB 左右的 delivery-verification.json——它们是纯 SHA-256 清单，只在审计时有用；先读 summary.json 与阶段报告即可。

历史实验不可原位修改；新阶段应新建目录并保留旧失败记录。
