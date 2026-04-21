---
name: 408zhentiqiang 已有项目结构
description: 用户已有的考研真题 monorepo（Vue + FastAPI），是 kaoyanAgent 题库来源和潜在复用资产
type: project
originSessionId: 119638de-ebfc-49f8-b735-becd1e146a2f
---
**路径：** `D:/StudyProgram/408zhentiqiang/`

**性质：** 未上线的多学科考研真题 monorepo。不保留老数据/老 API 兼容性（见该项目 AGENTS.md 第一条）。

**仓库结构：**

| 目录 | 内容 |
|------|------|
| `apps/web` | 学习端 Vue 应用（已有 `/exam-select`、`/wrong-book`、`/mock-exam` 等路由）|
| `apps/admin` | 管理端 Vue 应用（内容录入）|
| `apps/api` | FastAPI 后端（`/api/v1/*`、`/question-assets/*`、`/uploads/*`）|
| `packages/frontend-shared` | 前端共享考试配置、Markdown、session 能力 |
| `config/exams` | 考试定义、结构配置、学习端卡片配置 |
| `content/questions` | 题目 Markdown 源 |
| `content/guides` | 题目讲解 |
| `assets/question-assets/{408,396,301}` | 题图 SVG，按 `{年份}/{题号}/stem_N.svg`、`analysis_N.svg` 组织 |

**已有题库覆盖：**

| examCode | 年份 | 题目数 |
|----------|------|--------|
| 408 | 2009-2026 | 846 |
| 396 | 2011-2020、2022-2026 | 656 |
| 333 | 2024-2026 | 80 |
| 199 | 2026 | 10 |
| 301 | 2010、2026 | 32 |
| 302 | 2026 | 1 |
| 303 | 2026 | 1 |

**题库文件格式（已读样例确认）：**

题目为 Markdown + YAML frontmatter，每题一个文件，路径 `content/questions/{examCode}/{year}/{questionId}.md`。

关键 frontmatter 字段：

| 字段 | 说明 |
|------|------|
| examCode | 考试代码，如 '408' |
| year, questionId | 年份 + 题号 |
| answerType | `single_choice` / `multiple_choice` / `structured_text` / `formula_text` |
| questionType | `choice` / `comprehensive` / `blank` / `essay` |
| section | 科目代码，408 为 `ds / co / os / cn` |
| score | 分值 |
| pointIds | 知识点 ID 数组，如 `['408-DS-2-1']` |
| options / answer | 客观题选项与答案 |
| subQuestions | 综合题分小问数组，含 stem、answer |
| gradingRubric | 评分细则（含 scoringPoints、maxScore、strictness、acceptableAliases、deductionNotes） |
| gradingRubricDraft | AI 生成的评分草稿（updatedBy: ai） |

正文包含"题干"+"解析"两个 markdown 段，支持代码块与引用 SVG 图片。

**考试元数据（`config/exams/core.json`）：**

| 考试 | 名称 | 学科分区 |
|------|------|---------|
| 408 | 计算机学科专业基础 | ds / co / os / cn |
| 396 | 经济类综合能力 | math / logic / writing |
| 333 | 教育综合 | principles / cn_history / foreign_history / psychology |
| 其他 | 199 / 301 / 302 / 303 | — |

每个 section 通过 `knowledgeTaxonomyKey`（如 `408_ds`）指向一个独立的知识点树，实际数据在 `config/question-bank/syllabus.json`。

**知识点树 `syllabus.json` 现状：**

| taxonomy | 章数 | 知识点数 |
|---------|------|---------|
| 408_ds（数据结构） | 7 | 20 |
| 408_co（计算机组成原理） | 7 | 14 |
| 408_os（操作系统） | 5 | 11 |
| 408_cn（计算机网络） | 6 | 11 |
| **408 合计** | **25** | **56** |

每个知识点字段：`id`（如 `408-DS-2-1`）、`name`、`chapterNumber`、`pointNumber`、`legacyIds`、`searchAliases`、`sourceRefs`。文件含 `sourceCatalog`（考纲出处引用）。

**粒度说明：** 知识点是章节-小节级（粗粒度），不是概念细节级。掌握度只能做到"章-节"分辨率，做不到"KMP next 数组"这种细节层。

**与 kaoyanAgent 的关系（2026-04-21 初版，2026-04-22 Web-first pivot 后调整）：**

- kaoyanAgent **就地改造 `apps/web`**（不新开 `apps/web-agent`，不再走"替代" `apps/web` 的叙事；详见 [web_first_pivot.md](./web_first_pivot.md)、[repo_structure.md](./repo_structure.md)）
- `apps/admin`（管理端）作为过渡保留，MVP 跑通后评估删除
- 题库、知识点体系（pointIds）、评分细则（gradingRubric）直接复用 408zhentiqiang 已有资产
- `apps/api` 后端**保留不动**，kaoyanAgent 另起独立新服务 `apps/agent` 承载 Agent 能力（LLM 调度、学习证据管理、错题分析、知识点掌握度、推荐等）
- 两个后端分层：`apps/api` 服务题库 CRUD / 批改 / 展示 / **登录和 JWT 签发**；`apps/agent` 服务学习体验层，按需调用 `apps/api`，**只验 JWT 不签发**
- 前端登录一律走 `apps/api` 的 `/auth/login` 和 `/auth/refresh`（见 [tech_stack.md](./tech_stack.md)）
- **待确认**：知识点树（`knowledgeTaxonomyKey` 指向的数据）实际存储位置

**How to apply:**
- 不要在 kaoyanAgent 里重建题库、知识点体系或评分系统，直接复用 408zhentiqiang。
- 读取题目时走 `content/questions/{examCode}/{year}/{qid}.md` 路径，或通过 `apps/api` 提供的接口（视后端复用决策）。
- 不要在 `apps/agent` 里重建登录/注册/token 签发/token 刷新，认证一律下沉到 `apps/api`。
- 408zhentiqiang 的 AGENTS.md 中的个人规范（禁用词、回复风格、表格规范）适用于所有对话。
