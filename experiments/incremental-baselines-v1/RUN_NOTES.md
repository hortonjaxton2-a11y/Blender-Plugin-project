# 运行记录

2026-11-27，第一次启动在冻结输入或执行实验前出现ImportError：新目录support.py与旧reuse-workloads-v1/support.py同名，导致导入循环。只将新文件改为ib_support.py并更新本目录导入，不改旧文件。此为启动错误，未形成科学样本，不计为失败算法样本或通过结果。后续运行记录见results/incremental-baselines-v1/2026-11-27/。

原始PDF页面渲染核对后，确认PROTOCOL v1中Adapton“图9”的来源定位应为“算法1，§5.1–5.2，PDF7–8页”。冻结文本不回写；正文对照已纠正。该书目定位笔误不改变任何实现、实验输入、启用规则或统计方案。

交付审查的语料标签澄清：negative中的unselected_missing改的是low引用。原始gate=-1时low实际被选择，历史h0将gate改为1后low才成为未选分支。因此该变形只能用于缺引用／历史合法性检查，不能单独证明“初态未选分支”的覆盖。真正的未选分支检查是guards.json中的kernel:missing_inactive：初态gate=-1，删除high引用；该项比较新旧求值器均拒绝。保留已冻结输入与原标签，不改计数或计时。
