# Craft Anything 与三插件研究交付核验

时间：2026-11-09T18:21:55+08:00

- 来源与便携运行：tools/craft-anything/README.md；源码标签 v0.5.0，提交 622d023cdfdb91c00df8b9a37c486a2a18fb0917；ZIP SHA-256 与官方清单一致，23 个解压文件逐一匹配 ZIP，CLI 和 GUI EXE 签名 Valid。GUI 未实机启动。
- Craft 17 项 CLI 复跑证据：results/craft-anything/verified-rerun/manifest.json；四个源码目录导入，12 个自生成 pyc，1 个 wheel；Python/Rust 未进行语义解析。初次 Multiuser 导入因默认单文件限制 partial，复跑提高上限后在过滤范围内 complete。
- 临时 MCP 成功调用 app_source_import，原始结果 results/craft-anything/2026-11-09/mcp-meerkat.json；未修改全局 Codex 注册。
- Meerkat 原仓库跟踪 22 个 pyc，21 个与当前源码可编译比较，test_reconnect.py 在 Python 3.11.15 与 3.13.13 有语法错误；初次脚本因这一错误中止，最终脚本记录错误并继续。原始与生成 pyc 信息见 meerkat-pyc-comparison-final/comparison.json。
- Blender 4.5.15 与 5.2.3 各 3/3 预期受控观察通过；均非完整插件网络实验。交付总校验：results/craft-anything/2026-11-09/delivery-verification.json。
- 三插件与 Craft 源码工作树干净；未运行外部 AI 构建、未创建新插件，未知完整双端表现。旧状态备份 .research/backups/STATE-r9-before-craft-analysis.md。
