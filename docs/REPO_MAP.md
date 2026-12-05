# 仓库范围与取舍

## 为什么需要裁剪

工作区完整体积约 **3.58 GB / 86,000 个文件**，其中绝大多数是原始实验产物、本地运行时与第三方源码。原样上传既超过 GitHub 的常规使用范围（单文件上限 100 MB），也不利于网页端模型按文件阅读。

本仓库因此采用「**源码 + 文档 + 摘要 + 回执 + 对话导出**」的最小可读集合，预计约 60 MB。

## 入库与不入库

| 路径 | 本地体积 | 处理 | 原因 |
|---|---|---|---|
| `experiments/` | 8.9 MB | **全部源码与文档入库** | 算法与协议是研究主体 |
| `study/` | 29.7 MB | Markdown 与 PDF 入库；PPTX/DOCX/PNG 不入库 | 报告可读；二进制演示文稿对网页模型无增量信息 |
| `plugin/` | 0.26 MB | 入库（排除 `__pycache__`） | CoDesign 0.1 冻结基线，需可审阅 |
| `plugin-v0.2/` | 0.25 MB | 入库（排除 `__pycache__`） | CoDesign 0.2 第二代可安装插件源码、测试与演示脚本 |
| `dist/` | 0.05 MB | 入库 | `CoDesign-0.1.0.zip` 与 `CoDesign-0.2.0.zip` 安装包及 SHA-256 清单 |
| `code/` | 0.05 MB | 入库 | M0 环境一致性复现 |
| `results/` | 1,350+ MB | **只入库** `summary.json`、`delivery-verification.json`、`failure(s).json`、`RUN_NOTES.md`、`README.md`、`plan.lock.json`、`catalog.json`、`corrections.json`、`reconciliation.json`、`recomputations.json`、`core-tests.json`、`layer_a_summary.json` | 保留结论与审计链；原始 `records.jsonl`、`inputs.json`、`.blend`、结果快照体积过大 |
| `.research/` | 98 MB | `STATE.md`、`verification/`、`scripts/`、`notes/`、`backups/` 入库；`*-build*/`、`extracted/`、图片/PDF/PPTX 不入库 | 总账与核验记录是权威状态；构建中间物无价值 |
| `logs/` | 新增约 0.4 MB | 入库 | 对话记录是本仓库要解决的核心缺口 |
| `scripts/` | 新增 | 入库 | 日志导出脚本可复现 |
| `papers/` | 25.4 MB | **不入库** | 第三方论文 PDF，版权与体积 |
| `references/` | 121.7 MB | **只入库** `README.md`、`sources.lock.json`、`source-files.csv` | 第三方源码仓库与 PDF，含嵌套 `.git`，且有许可证约束 |
| `tools/` | 1,893.9 MB | **不入库** | REA、Craft Anything、Servois2 运行时的本地副本 |
| `tmp/` | 69.8 MB | **不入库** | 临时文件 |
| `.venv/` | 104.7 MB | **不入库** | 本地虚拟环境，可由依赖重建 |

> 以上体积为 2026-12-04 的实测值，会随实验继续增长。

## 这对「证据链」意味着什么

- `results/**/delivery-verification.json` 里的 SHA-256 指向**完整原始产物**；这些产物大多没有入库。因此本仓库可以核对「回执之间是否自洽、报告引用了哪些文件」，但**不能单靠本仓库重放全部实验**。
- 需要完整重放时，必须回到原始工作区（`results/`、`references/`、`tools/` 仍在本地）。
- 不要为了让哈希对上而修改回执或删除缺口记录；TS1 已明确列出 8 条历史版本引用缺口。

## `.gitignore` 的规则

- 大目录整体忽略：`tools/`、`tmp/`、`papers/`、`.venv/`、`references/*`、`results/**`。
- `results/` 用「先忽略全部、再逐类放行」的写法保留摘要与回执；新增结果类型时，需要同时更新 `.gitignore` 与本节。
- Blender 场景（`*.blend`）、安装包、二进制与 `__pycache__` 一律忽略。
- `references/` 仅放行三个清单文件，避免把嵌套仓库变成 gitlink。

## 重新生成对话日志

```powershell
python scripts/export_agent_logs.py --dry-run
python scripts/export_agent_logs.py
```

脚本会：

1. 扫描 `~/.codex/sessions/**/rollout-*.jsonl`，保留 `cwd` 指向本项目（或最早的 `Desktop\new project`）且非 guardian 子代理的会话；
2. 扫描 `~/.gemini/antigravity/brain/*/.system_generated/logs/transcript*.jsonl`，保留正文提到本项目的会话；
3. 提取用户/助手消息，换算时区，脱敏后写入 `logs/codex/` 与 `logs/antigravity/`。

如果会话库被清理，重新运行不会补回缺失内容；`logs/` 中已有文件应视为**已归档记录**，不要随意覆盖。

## 如果之后要公开仓库

至少需要额外处理：

1. 开题/组会材料中的人名与导师信息；
2. 对话日志里仍然存在的本机路径、项目名与个人信息；
3. 未发表结论的优先级风险（论文/专利）。

当前建议保持 **private**；Gemini Web 支持在关联 GitHub 账号后导入私有仓库（见仓库根目录的说明）。

