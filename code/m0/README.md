# M0：在 Blender 中复现论文图 2 / 图 3 的依赖场景

## 目的

用 Blender 原生的依赖语义（自定义属性驱动器 + Copy Location 约束）搭建论文 P13 的图 2 场景，验证：

1. 两个站点执行同一组操作、顺序不同，最终"边相同、值不同"；
2. 断开依赖（DC）后保留现值（Blender 侧需要显式 bake）；
3. 图 3 的结构场景下，"直接用原始操作累积差异"会丢失历史边，而"先变换再累积"能恢复历史可达性。

本阶段不实现网络、不实现完整 COT/LOT，只建立"Blender 能表达论文依赖语义"的最小证据。

## 文件

    code/m0/consistency.py    结构层：算法 1（差异累积）与算法 8/9 的历史查询
    code/m0/blender_m0.py     在 Blender 内运行的场景脚本（图 2/图 3）
    code/m0/run_m0.ps1        在 D:\Blender 下所有版本上运行，输出日志与结果
    results/m0/result-*.json  每个 Blender 版本的结果
    results/m0/run-*.log      运行日志

## 运行

    powershell -NoProfile -ExecutionPolicy Bypass -File .\code\m0\run_m0.ps1

或单独运行某个版本（单行命令）：

    D:\Blender\5.2.3\blender-5.2.3-windows-x64\blender.exe --background --factory-startup --python .\code\m0\blender_m0.py

## 判定

脚本输出 PASS/FAIL 行，并以退出码 0/1 表示全部通过/有失败；结果同时写入 results/m0/result-<version>.json。

## 已知边界

- 图 3 的 O5 空变换仍是"给定输入"，脚本没有实现 COT/LOT 自动求值；
- 只覆盖两种绑定：自定义属性驱动器、Copy Location 约束；
- 网格编辑、材质、节点图不在 M0 范围内。
