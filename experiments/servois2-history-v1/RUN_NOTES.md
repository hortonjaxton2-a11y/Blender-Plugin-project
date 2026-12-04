# SV3 运行后核验说明

本文在 prepared/validated 完成后新增，与 sh_audit.py、sh_runtime_audit.py、CORRESPONDENCE.md 一并纳入交付摘要，不追记进已冻结的运行源码清单。

预检与主作者运行均一次通过。Windows 首次交付审查失败于 `sysroot/usr/bin/ocamlc` 的 Linux 符号链接读取；这是核验跨系统路径错误，未触发作者算法重跑。原审查代码及错误保存在 `results/servois2-history-v1/2026-12-03/audit-attempt-1/`。

在主实验之后，运行以下命令核验完整 Linux 运行时及 186 个作者源码摘要：

```powershell
wsl.exe -d Ubuntu -- python3 /mnt/c/Users/control/Desktop/Blender-Plugin-project/experiments/servois2-history-v1/sh_runtime_audit.py
```

本次已经执行并保存 `runtime-postcheck.json`，脚本拒绝覆盖它。随后 Windows 的 `sh_audit.py` 只读核对该记录、当前可直接读取的作者/Z3 二进制，以及全部研究来源和实验产物。不能把 Windows 跳过直接读取 Linux 链接理解为未核验这些链接；对应核验在 WSL 中实际执行。

现有交付的日常只读检查按 README 的 `sh_audit.py` 命令运行。完整重现应在独立副本/新结果根目录准备固定运行时并依次执行预检、作者运行、WSL 运行时核验与交付审查。两个审查脚本当前核验本次 `prepared/validated` 的固定交付；用不同 stage 名探索时，须保留原交付并明确调整审查目标，不能把旧回执当作新运行的证明。
