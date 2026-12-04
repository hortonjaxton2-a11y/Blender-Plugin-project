# SV1：Servois2 作者程序与 HC2 受限桥接

完整解释见 [本轮报告](../../study/research-progress-2026-12-02-servois2.md)。
本目录不修改 CoDesign 插件、HC2/OS/JE1 候选或作者源码原件。

- `bootstrap.py`：APT 仅读取包计划，Windows 下载并校验，WSL 在工作区解包/构建。
- `bridge.py`：不依赖候选/重放的受限符号转移编码。
- `sv_cases.py`：14 手算和固定种子72生成输入，7个范围拒绝检查。
- `execute.py`：作者 counter 自检、三模式对照、原始输出和逐查询耗时。
- `nonvacuity.py`：从作者实际SMT核验转移前提非空。
- `audit.py`：重算结果并校验归档、构建路径差异、二进制/链接库和快照。
- [PROTOCOL.md](PROTOCOL.md)、[PROOF_NOTES.md](PROOF_NOTES.md)：先行方案与限定对应关系。

## 本机复查

从项目根目录在 PowerShell 执行（不需要 sudo）：

```powershell
wsl.exe -d Ubuntu -- python3 /mnt/c/Users/control/Desktop/Blender-Plugin-project/experiments/servois2-bridge-v1/audit.py
```

复跑验证须使用新名称，脚本拒绝覆盖已有结果：

```powershell
wsl.exe -d Ubuntu -- python3 /mnt/c/Users/control/Desktop/Blender-Plugin-project/experiments/servois2-bridge-v1/execute.py smoke smoke-user-1
wsl.exe -d Ubuntu -- python3 /mnt/c/Users/control/Desktop/Blender-Plugin-project/experiments/servois2-bridge-v1/execute.py mapped mapped-user-1
```

重新建立环境须使用空的 `tools/servois2-runtime-v1` 目录，不直接删除现有证据。
先在 WSL 执行 bootstrap.py plan，再在 Windows 的项目 Python 执行 fetch，最后 WSL 执行 build。
已固定的下载版本见 [dependencies.lock.json](../../tools/servois2-runtime-v1/dependencies.lock.json)；
若将来重新执行 plan 生成不同版本，就属于另一环境，不能覆盖当前冻结结果。
当前可执行文件内有本工作区 Z3 的绝对路径，移动目录需重新构建并记录新摘要。

## 保留的尝试

- `mapped-1`：12条输入的部分结果，最后有理数词法错误；排除出主成绩。
- `mapped-exact`：借 preamble 修正后，86条输入的两模式探索验证成功。
- `mapped-returns`：同86条输入的最终三模式验证。重复不计新增输入。
- `antecedent-check`：同86条输入的前提可满足性诊断，不计新输入。

计时为一次固定模式顺序的运行日志，包含每个作者进程启动，不足以作性能排名。
本轮不执行 Blender，也不宣称完整 Servois2 论文复现或算法创新成立。
