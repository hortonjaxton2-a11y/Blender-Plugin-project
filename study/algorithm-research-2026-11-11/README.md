# 本次研究交付（v2：修正 Maya 候选范围）

先读 [PDF 报告](算法研究报告.pdf)，需要检索或继续修改时读 [Markdown 报告](算法研究报告.md)。内容按算法定位、三插件源码、CoMaya 两文、相关研究、Maya 相关源码、创新假设、实验方案组织。

本版按用户澄清，以“功能相似的 Maya 多用户协同工具”为对照，不要求直接基于 CoMaya。第 6 节补充 Omniverse Maya、BeeHive 和 P4 for Maya，并区分源码、SDK 示例与官方产品资料。第 8.5 节补充对算法创新边界的影响。

- [源码分类入口](../../references/maya-related/README.md)：新下载仓库，不替换原三插件。
- [source-manifest.json](source-manifest.json)：7 个仓库固定提交与干净状态、38 个关键文件／PDF 的哈希，以及 replication wheel 的 19 个展开文件逐字节核对。
- [maya-functional-sources.json](maya-functional-sources.json)：v2 新增 Omniverse 历史版示例、P4 for Maya 两仓库的固定提交／哈希与功能候选筛查；总计 9 个固定仓库，原清单保留不覆盖。
- [github-search-maya-functional.json](github-search-maya-functional.json) 与 [补充检索](github-search-maya-functional-extra.json)：按协同功能检索的 GitHub API 记录，大集合只取前 100 项。另存 [Aesel 相关仓库](aesel-repos.json)。
- [github-search.json](github-search.json) 与 [github-search-extra.json](github-search-extra.json)：GitHub API 搜索原始候选记录。大结果集合只读取第一页，不是全站穷尽检索。
- [filmakademie-repos.json](filmakademie-repos.json)：核对 TRACER／DataHub 相关仓库身份。
- [crosscoop-upstream-tests.txt](crosscoop-upstream-tests.txt)：上游 7 个测试通过。两个 TCP 协议客户端不代表 Maya 宿主。
- [probe_mechanisms.py](probe_mechanisms.py) 与 [mechanism-probes.json](mechanism-probes.json)：3 个限定原函数探针，分别观察完整快照覆盖、正旧版本拒绝和本人回声跳过。通过代表观察符合预期，不是软件无缺陷。
- [补充论文来源](../../papers/related-work-2026-11-11/sources.json)：四份 PDF 的原始 URL 与 SHA-256。
- [delivery-verification.json](delivery-verification.json)：PDF 结构、渲染与交付文件检查。
- [修订前存档](history/v1-before-scope-correction/)：保留 v1 报告、验证、清单与 STATE revision 11，便于追溯范围修订。

可用当前项目 Python 环境或 Python 3.12+ 重跑无第三方依赖的探针：

```powershell
python study/algorithm-research-2026-11-11/probe_mechanisms.py
```

请使用实际 Python 可执行文件路径；本机 `python` 命令可能落到 Windows 应用别名。本轮使用 Codex 捆绑 Python 3.12.14。探针不导入 Maya，不连接已有 Blender 服务，不修改上游源码；会重写同目录结果 JSON。

复跑 Cross-DCC 原测试：在 `references/maya-related/cross-dcc-live-coop` 执行 `python -m unittest discover -s tests -v`。PDF 构建脚本为 `.research/scripts/build_algorithm_report.py`，依赖 ReportLab 与 Windows 宋体／黑体，沿用项目已有报告样式。

本轮结论没有确认新算法新颖性。优先研究方向是历史上下文中函数／控制感知的依赖判定与安全增量复用；正式推进条件在报告第 8–10 节。新增比较没有新增宿主或网络实测；7 项测试与 3 项探针均为 v1 既有记录。
