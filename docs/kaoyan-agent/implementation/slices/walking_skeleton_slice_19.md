# Walking Skeleton — Slice 19：笔记卡（v2.1 §1.4 / 附录 B.4 · Core 四大核心卡之一）

**锚决策：** [kaoyan_agent_slice_plan.md](../kaoyan_agent_slice_plan.md)；[../../学习Agent产品设计文档_v2.2.docx](../../学习Agent产品设计文档_v2.2.docx) §1.4（四种核心卡片类型）、§3.2（打开方式决策表 · 笔记 drawer 默认）、附录 B.4（笔记卡数据结构）、§9.1（主色 `#534AB7`）；[./walking_skeleton_slice_9.md](./walking_skeleton_slice_9.md)（概念卡可"收藏为笔记"的入口）

**目标：** 补齐 v2.1 §1.4 列为核心的四大卡片类型中最后一种仍缺失的——📝 **笔记卡**。能力范围：① AI 在概念讲解 / 复盘 / 网课（未来）后推"收藏为笔记"→ 持久化成独立笔记卡；② 用户手动新建笔记（在 inline thread 或左栏新建）；③ 笔记支持 Markdown + KaTeX（复用 Slice 6 的 `MarkdownPart`）；④ 时间线（Slice 14）增"笔记"类型筛选；⑤ 钉住区（Slice 16）支持钉笔记。

**前置：** Slice 6（Markdown + KaTeX 渲染）+ Slice 9（概念卡）+ Slice 13（subject_id 数据）+ Slice 14（时间线）。建议在 Slice 16 合入后做（可以钉笔记到三层归属）。

---

## 1. 产品口径（v2.1 附录 B.4 + 本地 S19-A ~ S19-E）

v2.1 附录 B.4 笔记卡数据结构：
`{ id, type: "note", title, content: markdown, tags, parent_id, time_ref }`

Slice 19 本地决策（S19-A ~ S19-E）：

| # | 决策 | 含义 |
|---|---|---|
| **S19-A** | 笔记独立表，不挂 messages | 新表 `kaoyan_agent.notes`，便于搜索 / 分类 / 全文索引。笔记 card 渲染时只引 `note_id`，payload 精简 |
| **S19-B** | 笔记来源 3 种 | ① 从概念卡 / 复盘卡"收藏为笔记"按钮派生（parent_id = source_card_id，title 从源取）；② 用户在 inline thread 发"帮我整理笔记"命中新工具 `create_note`；③ 用户手动新建（右栏对话发话 / 笔记卡内编辑）|
| **S19-C** | 编辑体验 = drawer 打开 + 原地编辑 | §3.2 笔记卡默认 drawer；drawer 内 Markdown 编辑器（简单 textarea + preview split，MVP 不上富文本）；编辑保存即落库，不走 `/cards/action` 通道 |
| **S19-D** | 标签 = 扁平字符串数组 | `notes.tags JSONB`；MVP 不做标签管理面板，仅支持在编辑时输入逗号分隔 |
| **S19-E** | 关联卡 = 用 `parent_id` + `related_ids[]` | parent_id 记录派生来源（单一），related_ids 记录用户手动关联（多个，Slice 22 的"@ 引用 / 选区关联"来写）|

---

## 2. 数据模型

**新表：** `kaoyan_agent.notes`

- `id BIGSERIAL PK`
- `user_id BIGINT FK public.users NOT NULL`
- `goal_id BIGINT FK goals NULL`
- `subject_id BIGINT FK subjects NULL`
- `title VARCHAR(128) NOT NULL`
- `content TEXT NOT NULL`（Markdown 原文）
- `tags JSONB NOT NULL DEFAULT '[]'`
- `parent_card_id VARCHAR(64) NULL`（派生来源卡 ID）
- `parent_type VARCHAR(32) NULL`（`concept_explanation / daily_retrospective / manual / inline_summary`）
- `related_note_ids JSONB NOT NULL DEFAULT '[]'`
- `source_chain JSONB NULL`（复用 v2.1 §4.5.3 的溯源链）
- `created_at / updated_at`
- 索引：`(user_id, subject_id, created_at DESC)` / GIN on `tags`

**迁移：** `0011_slice19_notes.py`

### 2.1 卡片类型扩展

- `learning_activities.type` allowlist 扩 `note_created`（已有 CHECK 需扩）
- 卡 schema 新增 `docs/kaoyan-agent/protocol/card_schemas/note_card.schema.json`

---

## 3. 后端改动

### 3.1 新服务

- `apps/agent/app/services/note_service.py`：
  - `create_note(db, user_id, *, title, content, parent_card_id=None, parent_type='manual', subject_id=None, tags=[]) → Note`
  - `update_note(db, user_id, note_id, **patch) → Note`
  - `delete_note(db, user_id, note_id) → None`（软删：`deleted_at`）
  - `list_notes(db, user_id, subject_id=None, tag=None, limit=50, cursor=None)`
  - `search_notes(db, user_id, query: str)`（MVP 用 PG `ILIKE`；后续换 pg_trgm）

### 3.2 新 handler

- `NoteCardSaveHandler`（action `note_card.save`）：保存编辑内容
- `NoteCardDeleteHandler`
- `ConceptExplanationCardSaveAsNoteHandler`（action `concept_explanation.save_as_note`）：从概念卡一键生成笔记
- `DailyRetrospectiveCardSaveAsNoteHandler`（action `daily_retrospective.save_as_note`）：从复盘卡的 agent_summary 生成笔记

### 3.3 新 tool（供 inline LLM 调用）

- `apps/agent/app/services/tools/create_note.py`：副作用工具
  - 参数：`{title, content, subject_code?, tags?}`
  - 返回：`{note_id, card_id}`
  - emit `content.delta type=card note_card` 到当前 inline thread（复用 Slice 9 `emit_card_part` 回调）
  - 写 `LearningActivity(type='note_created')`
- Slice 8 `to_deepseek_tools` 注册这个工具；`home_orchestrator.md` v1.4 prompt 增"用户明确说'帮我记笔记 / 整理成笔记'时调用 create_note"

### 3.4 API

- `GET /api/v1/notes?subject_id=&tag=&q=` 列表
- `POST /api/v1/notes` / `PATCH /api/v1/notes/{id}` / `DELETE /api/v1/notes/{id}`

---

## 4. 前端改动

### 4.1 组件

- `apps/web/src/components/agent/cards/NoteCard.vue`：卡片预览态（标题 + 首段 + 标签 chip + 时间 + "编辑" 按钮）
- `apps/web/src/components/agent/cards/NoteDrawer.vue`：drawer 打开态，分左编辑右预览
  - 编辑区 = 简单 `<textarea>`（MVP）
  - 预览区复用 `MarkdownPart.vue`（Slice 6）
  - 顶栏：📌 钉住 / 🔗 关联（Slice 22 才可点）/ ✕ 关闭
- `apps/web/src/components/agent/cards/ConceptExplanationCard.vue`（Slice 9 已存在）追加"📝 收藏为笔记"按钮
- `apps/web/src/components/agent/cards/DailyRetrospectiveCard.vue` 同样补按钮

### 4.2 Store

- `apps/web/src/stores/agent/useNoteStore.js`：notes 列表 + CRUD actions + drawerOpen 状态

### 4.3 时间线 & 钉住区

- `TimelineSearch.vue`（Slice 14）类型筛选 tab 追加"笔记"
- `TimelinePinArea.vue`（Slice 16）天然支持（因为钉住走通用 card_id，笔记有 card_id）

### 4.4 路由

- 无新路由；笔记通过时间线 / 钉住区 / inline thread 内卡片三个入口打开

---

## 5. 验收

1. **从概念卡收藏：** Slice 9 的概念讲解卡 → 点"📝 收藏为笔记" → 笔记立刻出现在时间线（筛选"笔记"能看到）；DB `notes` 多 1 行 + `learning_activities` 多 1 行 type=note_created
2. **编辑：** 点击笔记卡 → drawer 打开 → 改内容保存 → 刷新后持久化
3. **Markdown + KaTeX：** 内容含 `$$E=mc^2$$` / ` ```c\nint x;\n``` ` 能渲染
4. **inline 创建：** 在 home-origin inline 说"帮我记一下 B+ 树的特点"→ LLM 调 `create_note` tool → 笔记即时出现在 inline thread + 时间线
5. **钉住：** 笔记卡顶栏点 📌 → 三层归属弹窗 → 钉到"本学科" → 钉住区出现
6. **搜索：** 左栏搜索框输入"B+ 树"能模糊匹配到笔记
7. **回归：** Slice 1-18 主链路不受影响

---

## 6. 明确不做 / 延后

| 功能 | 延后到 |
|---|---|
| 富文本编辑器（所见即所得）| Post-MVP |
| 笔记双链（[[wikilink]]）| Post-MVP |
| 笔记目录树视图 | Post-MVP |
| 笔记导出（Markdown / PDF）| Post-MVP |
| 全文检索（pg_trgm / pgvector）| MVP 用 `ILIKE` 够用 |
| 笔记版本历史（回滚到旧版）| Post-MVP |
| AI 主动总结"这周笔记"|  Slice 20 (L3 整理页) |
| 笔记内图片上传 | Post-MVP（需对象存储） |
