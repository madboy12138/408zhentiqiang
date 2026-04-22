# Walking Skeleton — Slice 22：用户主动关联 · @ 引用 + 选区生成（v2.1 §6）

**锚决策：** [kaoyan_agent_slice_plan.md](../kaoyan_agent_slice_plan.md)；[../../学习Agent产品设计文档_v2.2.docx](../../学习Agent产品设计文档_v2.2.docx) §6（用户主动建立关联 · 四种方式）、§6.3（@ 引用）、§6.4（选区生成）、§6.6（关联不等于生成）；[./walking_skeleton_slice_19.md](./walking_skeleton_slice_19.md)（笔记卡）

**目标：** 落地 v2.1 §6 用户主动关联四种方式中的**两种最高频**：**@ 引用**（§6.3）与**选区生成**（§6.4）。用户在对话中 `@` 触发卡片下拉引用（LLM 读引用卡的完整内容作上下文）；选中任意卡 / 笔记 / 题干文本浮起四按钮菜单（出题 / 笔记 / 提问 / 关联）。**拖拽组合**（§6.2）与**多选批处理**（§6.5）延后到下一 slice，在 Slice 22 不做。关键原则：§6.6 "关联不等于生成"——所有关联操作默认有"只关联不生成"兜底。

**前置：** Slice 8（tool-calling runtime）+ Slice 9（concept_explanation tool）+ Slice 19（笔记卡）+ Slice 14（时间线能列所有卡）。

---

## 1. 产品口径（v2.1 §6 映射 + 本地 S22-A ~ S22-E）

v2.1 §6.1 四种方式对比，本切片范围：

| 方式 | Slice 22 | 说明 |
|---|---|---|
| 拖拽组合 | — | Slice 23+ |
| @ 引用 | ✓ | 最自然、跟对话流融合 |
| 选区生成 | ✓ | 最深挖、触发 4 种 follow-up 动作 |
| 多选批处理 | — | Slice 23+ |

Slice 22 本地决策（S22-A ~ S22-E）：

| # | 决策 | 含义 |
|---|---|---|
| **S22-A** | `@` 下拉 = 前端 composer 浮层，按"最近使用优先 + 时间倒序" | MVP 一律用 client-side 过滤（复用 Slice 14 的 timeline items cache），不建新的搜索 API；输入字符即时 filter title；选中后对话 body 插入彩色 tag（`<span class="card-ref" data-card-id="...">【测试 · 导数综合】</span>`）|
| **S22-B** | 引用的卡片内容 = 后端扩充 system prompt | 用户消息发到 `/threads/{id}/messages` 时，前端同时传 `referenced_card_ids[]`；后端 `run_orchestrated_turn` 内读这些卡片 payload → 追加到 system snapshot 的 `referenced_cards` 字段；LLM 直接可见完整内容，不需另调工具 |
| **S22-C** | 选区菜单 4 按钮 | 用户框选任意可选区文本（笔记 / 概念卡 / 题干）→ 浮起 toolbar：`✍ 出题` / `📝 笔记` / `💭 提问` / `🔗 关联`；四按钮分别走不同落点：出题 = `search_questions_by_point`（Slice 10）；笔记 = `create_note`（Slice 19）；提问 = 预填 inline composer；关联 = `link_cards` 新 tool |
| **S22-D** | 关联关系 = 新表 `card_relations` | 统一存储用户建立的关联 + AI 建议的关联（L1-L4 框架下也写这张表）；字段 `card_a / card_b / relation_type(manual_link / ai_suggested)`；双向查询（都返 A-B 和 B-A）|
| **S22-E** | "关联不等于生成"兜底 = 四按钮之外永远保留"🔗 只关联" | 出题 / 笔记 / 提问的 follow-up 流程里最后一步都有"只是想关联，不生成新内容"兜底按钮，点击落一行 `card_relations`，不触发任何 tool / 生成新卡 |

---

## 2. 数据模型

### 2.1 新表：`kaoyan_agent.card_relations`

- `id BIGSERIAL PK`
- `user_id BIGINT FK NOT NULL`
- `card_a_id VARCHAR(64) NOT NULL`
- `card_b_id VARCHAR(64) NOT NULL`
- `relation_type VARCHAR(32) NOT NULL`（`manual_link / ai_suggested / derived_from`）
- `source_selection JSONB NULL`（选区生成时保存原文片段，便于未来溯源）
- `created_at`
- `UNIQUE (user_id, card_a_id, card_b_id, relation_type)`

**迁移：** `0014_slice22_card_relations.py`

---

## 3. 后端改动

### 3.1 新服务

- `apps/agent/app/services/card_relation_service.py`：
  - `link(db, user_id, card_a, card_b, relation_type='manual_link', source_selection=None)`
  - `unlink(db, user_id, card_a, card_b)`
  - `list_related(db, user_id, card_id) → list[CardRelationDTO]`

### 3.2 新 tool

- `apps/agent/app/services/tools/link_cards.py`：副作用工具
  - 参数：`{card_a_id, card_b_id, note?}`
  - 返回 `{relation_id}`
  - 供 inline LLM 在用户说"把这两张卡关联起来"时调用

### 3.3 message 接口扩展

- `POST /api/v1/threads/{id}/messages` body 增 `referenced_card_ids: string[]`
- `inline_service.build_home_context_snapshot` / `build_inline_context_snapshot`：读 referenced_card_ids → 调 `card_service.get_card_by_id` 注入 `referenced_cards` 字段到 system message

### 3.4 API

- `POST /api/v1/card_relations`：body `{card_a_id, card_b_id, relation_type, source_selection?}`
- `DELETE /api/v1/card_relations/{id}`
- `GET /api/v1/card_relations?card_id=...` 返回相关卡（供 L1 角标 / selection 菜单"关联"展示）

---

## 4. 前端改动

### 4.1 组件

- `apps/web/src/components/agent/composer/AtMentionPopover.vue`：输入 `@` 时弹出；client-side filter timeline items；按 enter/click 插入 tag
- `apps/web/src/components/agent/composer/CardRefTag.vue`：彩色 tag 渲染，title 由 cardId 解析
- `apps/web/src/components/agent/selection/SelectionToolbar.vue`：浮起 4 按钮 + 选区文本上下文
- `apps/web/src/components/agent/selection/LinkCardsDialog.vue`："只关联不生成"对话框，列出候选卡选择

### 4.2 Composer 集成

- `AgentInlineView.vue` 的输入框改造为 `<InlineComposer />`，内部处理 `@` 触发 popover + 提交时打包 `referenced_card_ids`
- `AgentHomeView.vue` 通过 `home_ask_agent_card` 跳转 inline，后端已处理，前端无额外工作

### 4.3 Store

- `apps/web/src/stores/agent/useCardRelationStore.js`：relations per card + link/unlink actions
- `useAgentInlineStore.sendMessage` 接受 `referencedCardIds` 参数

### 4.4 样式

- 彩色 tag：复用卡片类型色（计划蓝 / 测试橙 / 笔记紫 / 概念青）
- 选区 toolbar：深色胶囊 bar，4 按钮等宽

---

## 5. 验收

1. **@ 引用：** 在 inline composer 输入 `@高数` → 下拉弹出匹配卡 → 选中某张 → 气泡显示彩色 tag；后端 system message 包含 `referenced_cards` 内容；LLM 回答体现对引用卡内容的理解
2. **选区 - 出题：** 选中笔记一段 → toolbar 浮起 → 点 "✍ 出题" → 跳转 practice 起点（复用 Slice 10 `create_ad_hoc_practice_session`）
3. **选区 - 笔记：** 选中概念卡一段 → 点 "📝 笔记" → 调 `create_note`（Slice 19）→ 笔记出现在时间线；`card_relations` 多 1 行 `derived_from`
4. **选区 - 提问：** 选中 → 点 "💭 提问" → composer 预填"关于【X】：" → 发送 → 后端 system message 含选区文本
5. **选区 - 关联：** 选中 → 点 "🔗 关联" → 弹 LinkCardsDialog 选另一张卡 → `card_relations` 多 1 行 `manual_link`；不触发任何新卡生成（验证 §6.6 "关联不等于生成"）
6. **双向查询：** `GET /api/v1/card_relations?card_id=A` 返回 A-B 和 B-A 的 relations 合并结果
7. **回归：** Slice 1-21 主链路不受影响；composer 对未识别 `@` 字符串（没选项可选）不影响发送

---

## 6. 明确不做 / 延后

| 功能 | 延后到 |
|---|---|
| 拖拽组合（§6.2）| Slice 23 |
| 多选批处理（§6.5）| Slice 23 |
| `@` 高级搜索（按 type / 日期过滤）| Post-MVP |
| 选区 toolbar 的"4 按钮自适应推荐"（根据选中内容类型推荐不同默认按钮）| Post-MVP |
| 关联的可视化（卡片间连线）| Post-MVP；需要知识图谱视图基础 |
| 关联的批量管理页 | Post-MVP |
| 跨用户的关联模板分享 | 永不做（隐私）|
