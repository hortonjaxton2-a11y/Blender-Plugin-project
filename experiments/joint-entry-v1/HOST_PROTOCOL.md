# JE1 宿主机制验证

仅在 validated-final 通过后执行；不改已安装插件，不操作用户现有 Blender 窗口。
复用旧 HC1 三客户端 localhost TCP harness 和原生 driver 客户端，私有适配服务器
Round 到 HC2 与 C7。服务器同时比较 C6；预检用独立最少边枚举与HS1，客户端只执行提交。

固定6例：sum_unreachable_mixed、sum_before_vector、sum_after_vector、
control_correlated_threshold、control_reachable_threshold、explicit_freeze。
三例无解保留待处理操作并恢复提交前状态；三例接纳，逐原子事件在原生宿主求值。
其中分片、重连、旧确认和重复提案沿用既有 harness；不增加人为检测查询。
每版本三个独立后台Blender、独立临时profile，分别4.5.15与5.2.3。

记录协议输入、规划结果、TCP轨迹、全部提交步骤、三个客户端最终值/driver来源、
待确认操作、退出码；保存36个场景，并用对应版本只读重开验证值/来源/表达式。
主计时完成后再启动宿主，避免宿主负载干扰计时；宿主流程不作性能或广域网络结论。

三个执行者是脚本化客户端，第三个原子写入也来自客户端，不伪装为服务端状态修补。
来源双字段在同一操作内写完后才触发求值。数值限制为小整数，Blender浮点行为不扩展HC2有理数证明。
