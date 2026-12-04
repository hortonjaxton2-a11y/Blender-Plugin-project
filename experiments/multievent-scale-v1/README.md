# ME1：超五事件可扩展冲突判定与见证引导顺序规划

本目录包含 `ME1` 阶段冻结契约、数学证明、预注册实验协议、非阶乘独立参照、相位链/锥区间摘要检测器、理想阻断子句最小边规划器、配对计时脚本与只读审计回执脚本。

## 目录结构

- [CONTRACT.md](CONTRACT.md)：`HC2-M1-unbounded-same-value-binding-v1` 契约定义（保持 `HC2-S1` 全部语义规则不变，仅解除 `k <= 5` 与 `p <= 3` 基数硬上限，严格隔离统计口径）
- [PROOF_NOTES.md](PROOF_NOTES.md)：定理 1（前缀汇合冗余性与单对象相位链坍缩）、定理 2（`SUBSET-SUM` `co-NP` 完全性归约与多项式/单状态序理想完备分解）、定理 3（理想阻断子句充要性与跨分量客户端链捷径保持）
- [PROTOCOL.md](PROTOCOL.md)：Cohorts A–D 分层语料、四项消融、随机种子与公平计时边界
- `me_cases.py`：24 个手算见证（含 `SUBSET-SUM` 小工具、多写幂等抵消、菱形共享源抵消、跨相位动态环、多轮协同与跨分量捷径）及固定种子生成的 240 检测样本与 90 规划样本
- `me_oracle.py`：完全不导入候选归约定理的独立符号步迹 Z3 参照（`trace_smt_oracle`）、拓扑线性扩展重放参照（`topo_replay_oracle`）与零信任规划最优性核验器
- `me_summary.py`：无上限位掩码基线（`bitmask_2k`）、可达序理想强基线（`ideal_bfs`）、纯多项式摘要检测器（`poly_summary`）与单状态序理想完备检测器（`exact_summary`）
- `me_plan.py`：泛化至任意规模的静态 `O1–O4` 义务提取、理想阻断子句最小边规划器（`cegar_plan`）、无引导分阶段边枚举基线（`staged_enum_unbounded`）与分量拆分消融
- `me_run.py`：冻结源码快照并执行全量正确性核验（输出至 `results/multievent-scale-v1/2026-12-03/validated/`）
- `me_measure.py`：独立会话随机顺序配对计时（输出至 `results/multievent-scale-v1/2026-12-03/measured/`）
- `me_audit.py`：只读重建统计、核对前序 `SS1` 全部非可变产物哈希并生成/复核交付回执

## 只读复核命令

```powershell
& 'C:\Program Files\WindowsApps\OpenAI.CodexPrimaryRuntime.v26-1130-87-0_26.1130.87.0_x64__3k8sg7r9htsxt\dependencies\python\python.exe' -X utf8 experiments/multievent-scale-v1/me_audit.py
```

## 结果与报告入口

- 阶段报告：[research-progress-2026-12-03-multievent-scale.md](../../study/research-progress-2026-12-03-multievent-scale.md)
- 验证汇总：[summary.json](../../results/multievent-scale-v1/2026-12-03/validated/summary.json)
- 计时汇总：[summary.json](../../results/multievent-scale-v1/2026-12-03/measured/summary.json)
- 交付核验回执：[delivery-verification.json](../../results/multievent-scale-v1/2026-12-03/delivery-verification.json)
