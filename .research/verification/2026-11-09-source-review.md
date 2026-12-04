# 源码研究交付核验

时间：2026-11-09T13:37:27+08:00

- 入口：study/source-review/README.md。
- 详细证据与边界：study/source-review/verification.md。
- 来源与交付 SHA-256：references/sources.lock.json。
- 三仓库完整当前跟踪树 512 文件，浅历史，固定 HEAD，工作树干净，fsck 返回 0。
- 随附 replication wheel SHA-256：4a4097920c199d7a81b97839e92bf77f1407f83cf45871bbb58ed66f5b01dd81；19 个提取文件与 wheel 逐字节一致。
- 两版 Blender 各 14/14 预期观察成立，退出码 0；函数/数据级见证，不是完整双端插件测试。
- 原状态备份：.research/backups/STATE-r7-before-source-review.md。
- 本轮没有注册完整插件、修改上游源码或新建后台服务。
