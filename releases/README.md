# 发包归档

这个目录保存已经对外发布或可回滚使用的完整站点发包 zip。

## 归档规则

- `packages/` 只放不可变的版本包，文件名使用 `jujutsu-sci-vX.Y.Z.zip`。
- 每个 zip 必须在本文件登记版本、用途、大小和 SHA-256，方便校验与回滚。
- 如果重新打包同一个版本，不要覆盖旧文件；应提升版本号并补充更新说明。
- 当前 zip 是完整静态站点包，不是 CloudBase 专用包。CloudBase 发布仍以仓库静态文件同步到 `personal-homepage/academy/` 后再部署为准。

## 版本包

| 版本 | 文件 | 大小 | SHA-256 | 说明 |
| --- | --- | ---: | --- | --- |
| v1.0.0 | `packages/jujutsu-sci-v1.0.0.zip` | 4.1 MB | `0bd49d37b3bcad92b2f3a469dc3bbe8fdc71c1c33eef75e5cf3bc7de69397955` | GitHub 源同步与自动任务基线版本。 |
| v2.0.0 | `packages/jujutsu-sci-v2.0.0.zip` | 7.2 MB | `b4988431f573f3cdcdc1e3e444eefc5ba7b8c1b921cc1106fffba23f33cbc1e7` | Hermes 迁移与 IA 2.0 发布版本。 |
| v2.1.0 | `packages/jujutsu-sci-v2.1.0.zip` | 7.5 MB | `78ebd5fd06d75c7ef5771535ab4c79814f9e346ac3f63608d7a4a9ccc0700d78` | Agent 能力升级：引用溯源、结构审查、方法论沉淀。 |
| v2.2.0 | [`packages/jujutsu-sci-v2.2.0.zip`](packages/jujutsu-sci-v2.2.0.zip) | 19.4 MiB | `e367fb1866c34c91b77a6500bcbc2084d24a1251614c8777d56eba6bd5506f04` | 442 篇中文导读，统一目录、榜单和筛选。[更新说明](v2.2.0.md) |

## 更新摘要

### v2.2.0

**[线上 Hotfix 说明](v2.2.0-hotfix.md)** · 2026-12-27 补齐高星论文正文，修订导读和收录日期。原始 ZIP 和 SHA-256 保持不变，包内不含本次修复。

保留 442 篇论文、26 篇高星论文，修复筛选数字、日会日期跳转和手机目录。解压后打开 `index.html` 即可阅读。包内含更新说明和逐文件校验清单。生成器和测试可从 [v2.2.0 源码](https://github.com/zijianxcode/jujutsu-sci/tree/v2.2.0) 获取。

### v2.1.0

- Agent 研究能力系统性升级：引用溯源校验、论文结构完整性审查、领域调研方法论沉淀。
- 新增 `verify_citations.py`（arXiv / CrossRef API 引用验证）和 `check_paper_quality.py`（独立完整性检查工具）。
- 新增 `tests/test_verify_citations.py`（24 个测试），`test_pure_functions.py` 追加 12 个测试。
- `sync_from_source.py` 新增 `--check-quality` 模式、策略提取与聚合函数。
- 更新 `site.css` 策略章节卡片样式，成员页自动展示方法论内容。
- 更新 Hermes 六个 cron 采集 Agent 的 prompt，嵌入引用校验、结构自检和策略沉淀步骤。
- 更新 `docs/COLLECTION_POLICY.md`、`docs/HERMES_MIGRATION.md`、`README.md` 和 `docs/VERSION_HISTORY.md`。

### v2.0.0

- 完成 Hermes 内容采集迁移说明与 IA 2.0 信息架构整理。
- 更新首页、论文页、归档页、主题页、成员页和高星论文页等生成结果。
- 改进 `site-detail.js` 与 `site.css`，支撑更清晰的详情页阅读、导航和搜索体验。
- 补充 IA 与详情页改版截图资产，便于复盘和后续设计回归。
- 更新同步生成脚本和测试，确保新的内容结构可以稳定生成静态站点。

### v1.0.0

- 建立 GitHub 源同步后的静态站点基线。
- 固化首页、归档、论文、主题、成员、讨论、升级迭代和高星论文等核心页面。
- 保留自动同步脚本、内容同步配置、部署文档、问题日志和基础测试。

更多版本说明见 `../docs/VERSION_HISTORY.md`。
