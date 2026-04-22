# Walking Skeleton — Slice 16：钉住区三层归属 + 408 `group_tag` 聚合（v2.1 §2.2.3 / §4.6.2 对齐）

**锚决策：** [kaoyan_agent_slice_plan.md](../kaoyan_agent_slice_plan.md)；[../../学习Agent产品设计文档_v2.1.docx](../../学习Agent产品设计文档_v2.1.docx) §2.2.3（钉住区的三层归属）、§4.6.2（组合型 Goal 的 `group_tag` 机制）、§4.7.3（计划卡 scope 字段）；[./walking_skeleton_slice_13.md](./walking_skeleton_slice_13.md)（goal/subject + `subjects.group_tag`）；[./walking_skeleton_slice_15.md](./walking_skeleton_slice_15.md)（面包屑骨架）

**目标：** 落地 v2.1 §2.2.3 的钉住区设计：用户点卡片 📌 时选"钉到本学科 / 本目标 / 全局"，对应三个 scope；钉住区内部三个 tab（学科 / 目标 / 全局）。同时在 Goal 视图中按 `group_tag='408'` 聚合 4 个 Subject（紫色竖线 + 408 组合标题 + 合计进度条），让 MVP 场景的组合考试表达清晰。

**前置：** Slice 13（Subject.group_tag 已存在）+ Slice 14（左栏骨架）+ Slice 15（面包屑 + Goal 视图 stub）。本切片把 Slice 14 占位的 `TimelinePinArea.vue`、Slice 15 的 Goal 视图 stub 都填上实际内容。

---

## 1. 产品口径（v2.1 §2.2.3 映射 + 本地 S16-A ~ S16-E）

v2.1 §2.2.3 的钉住归属矩阵：

| 归属层级 | 可见范围 | 典型场景（408 化后）|
|---|---|---|
| 学科级（subject）| 只在该 Subject 可见 | 数据结构 Ch5 笔记、408 数二常错公式 |
| 目标级（goal）| 该 Goal 下所有 Subject 可见 | 408 真题时间表、目标院校信息 |
| 全局级（user）| 所有 Goal 都可见 | 英语词汇书（考研英二 + 未来雅思共享）、总调度表 |

Slice 16 本地决策（S16-A ~ S16-E）：

| # | 决策 | 含义 |
|---|---|---|
| **S16-A** | 钉住记录用新表 `pinned_cards` | 不直接往 `messages.meta` 加字段，避免跨 message 聚合成本；独立表 + 软删（`unpinned_at`）；详见 §2 |
| **S16-B** | 钉住 scope 默认 = 本学科 | 用户点 📌 后弹 `PinScopePicker` 三选一 popover，默认高亮"本学科"。用户主动升级成 Goal / 全局时显式选择（降低误钉打扰）|
| **S16-C** | 全局钉住卡 → 时间线里带 🌐 图标 | 用户在学科视图里仍能看到全局钉住的卡，只是加角标区分（§2.2.3 最后一条）|
| **S16-D** | Goal 视图的 408 组合聚合 = 前端样式级 | 后端 `subjects_summary` 按 `group_tag` 分组返回 → 前端收到 `{independent_subjects, groups: [{tag, name, subjects, aggregate_progress}]}`；408 渲染为紫色竖线 + "408 组合" header + 4 卡 + 合计进度条；非组合 Subject 平铺 |
| **S16-E** | group_weight 参与合计进度 = 加权平均 | 合计进度 = Σ(subject.progress × group_weight) / Σ(group_weight)；不是算术平均。MVP 下 4 科权重 30/25/25/20，合计更贴近真实 408 分数占比 |

---

## 2. 数据模型

**新表：** `kaoyan_agent.pinned_cards`

- `id BIGSERIAL PK`
- `user_id BIGINT FK public.users NOT NULL`
- `card_id VARCHAR(64) NOT NULL`（逻辑卡 ID；卡片的稳定 identifier，而非 message_id）
- `card_type VARCHAR(32) NOT NULL`
- `source_message_id UUID FK messages NULL`（用于跳转回对话）
- `scope VARCHAR(16) NOT NULL CHECK (scope IN ('subject','goal','user'))`
- `scope_ref_id BIGINT NULL`（scope='subject' → subjects.id；scope='goal' → goals.id；scope='user' → NULL）
- `pinned_at TIMESTAMPTZ NOT NULL DEFAULT now()`
- `unpinned_at TIMESTAMPTZ NULL`
- `display_order SMALLINT DEFAULT 100`
- `UNIQUE (user_id, card_id) WHERE unpinned_at IS NULL`（一张卡同时只能有一个活跃 pin 归属，改归属 = 解钉 + 重钉）

**迁移：** `0009_slice16_pinned_cards.py`（以实际 alembic head 为准命名）；无 data migration。

---

## 3. 后端改动

### 3.1 新服务

- `apps/agent/app/services/pin_service.py`：
  - `pin_card(db, user_id, card_id, card_type, scope, scope_ref_id, source_message_id) → PinnedCard`
  - `unpin_card(db, user_id, card_id) → None`
  - `list_pins(db, user_id, scope, scope_ref_id=None) → list[PinnedCardDTO]`
  - `list_visible_pins(db, user_id, current_subject_id) → {subject: [...], goal: [...], user: [...]}`（三组返前端渲染 3 tab）

### 3.2 API

- `POST /api/v1/pins`：body `{card_id, card_type, scope, scope_ref_id?, source_message_id?}`
- `DELETE /api/v1/pins/{card_id}`
- `GET /api/v1/pins?subject_id=<current>` → 返回 3 组
- `GET /api/v1/goals/{id}/subjects_summary`（Slice 15 已存在）扩展返回结构：`{independent_subjects: [...], groups: [{tag, name, subjects, aggregate_progress_weighted}]}`

### 3.3 handler

- 卡片顶栏 📌 按钮走 `POST /api/v1/pins`（不走 `/cards/action` 通道，钉住是 meta 操作而非卡片业务 action）

---

## 4. 前端改动

### 4.1 组件

- `apps/web/src/components/agent/timeline/PinScopePicker.vue`：popover，三 radio（本学科 / 本目标 / 全局），默认高亮"本学科"
- `TimelinePinArea.vue`：从 Slice 14 占位升级为三 tab（Subject / Goal / User）内部渲染 `PinnedCardItem[]`；空态显示"还没钉住任何卡片，在卡片顶部点 📌 就能收藏到这里"
- `apps/web/src/components/agent/cards/parts/CardHeader.vue`（通用卡顶）：📌 按钮点击打开 `PinScopePicker`；已钉住的卡 📌 按钮变实心
- `GoalOverviewView.vue`（Slice 15 stub）补：`GroupTagCluster.vue`（紫色竖线 + header + 4 Subject 卡 + 合计进度条）

### 4.2 Store

- 新 `apps/web/src/stores/agent/usePinStore.js`：
  - state: `subject: []`, `goal: []`, `user: []`
  - actions: `fetch(currentSubjectId)` / `pin(cardId, type, scope, scopeRefId)` / `unpin(cardId)`
- `useTimelineStore.visibleItems` getter 增 `isPinnedGlobal: bool` 标记（全局钉住的卡在时间线里带 🌐 角标）

### 4.3 样式

- 琥珀色钉住区底色（`#FAEEDA`，v2.1 §9.1）
- 紫色组合竖线（`#534AB7`，group_tag header 色）
- 🌐 图标复用 heroicons `globe-alt`

---

## 5. 验收

1. **钉一张 Subject 卡：** 点 📌 → 弹 picker → 选"本学科" → 钉住区 Subject tab 多一张
2. **升级为 Goal 归属：** 先解钉再重钉选"本目标" → Subject tab 不显示该卡，Goal tab 出现
3. **全局钉住：** 选"全局" → User tab 出现 + 时间线里该卡多 🌐 角标
4. **切 Subject 后钉住区行为：** Subject tab 内容变（只显示当前 Subject 的 pins）；Goal / User tab 不变
5. **Goal 视图 408 组合：** 看到紫色竖线 + "408 组合 · 合计进度 X%" header + 4 科卡片；合计进度 = 加权平均
6. **唯一性：** 同一卡片不能同时有两个活跃 pin（DB partial unique）
7. **回归：** Slice 14-15 全部功能正常；Slice 1-12 主链路不受影响

---

## 6. 明确不做 / 延后

| 功能 | 延后到 |
|---|---|
| 钉住顺序拖拽排序 | Post-MVP（列 `display_order` 已预留）|
| 钉住区的"最多 N 张"限额 | Post-MVP |
| 跨 Goal 钉住视图（在 Goal A 里看到 Goal B 的 pins）| 永不做（§2.2.3 语义约束）|
| 钉住时发 SSE 多端同步 | Post-MVP（当前单窗口使用，F5 刷即可）|
| 多 Goal 用户的 `group_tag` 跨 Goal 合并（如考研英二 + 雅思共享词汇）| Post-MVP（MVP 只有 408 一个 group_tag）|
| 钉住历史 / 解钉记录的审计视图 | Post-MVP |
