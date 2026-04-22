# Walking Skeleton — Slice 14：左栏时间线卡片库（v2.1 §2.2 / §2.2.1 对齐 · UI 骨架）

**锚决策：** [kaoyan_agent_slice_plan.md](../kaoyan_agent_slice_plan.md)；[../../学习Agent产品设计文档_v2.2.docx](../../学习Agent产品设计文档_v2.2.docx) §2（两栏布局的决策过程）、§2.2（左栏信息层级）、§2.2.1（时间轴视觉设计）、§3.4（跳转对话实现）；[./walking_skeleton_slice_13.md](./walking_skeleton_slice_13.md)（goal/subject 数据就位）

**目标：** 把当前 `AgentHomeView.vue` 的 side-panel（运行状态）升级为 v2.1 §2.2 描述的**时间线卡片库**：左栏 240px 固定，从上到下依次为 Logo+新建 / 搜索框 / 类型筛选 / 钉住区占位 / 时间线；卡片按时间倒序 + 日期分组（今天 / 昨天 / MM/DD）+ 色点串联竖线。点击时间线卡片 → 右栏对话滚动到源消息 + 琥珀色 flash 2 秒（§3.4）。本切片**只做单 Goal 单 Subject 场景**（面包屑 / 层级切换延后 Slice 15；钉住区三层归属延后 Slice 16），让骨架先能用。

**前置：** Slice 13 已合入（`goals` / `subjects` 表就位，但 UI 不使用——时间线按 `subject_id=default_subject` 过滤即可，等效"全部"）

---

## 1. 产品口径（v2.1 §2.2 映射 + 本地 S14-A ~ S14-E）

v2.1 §2.2 的左栏信息层级 7 项，本切片落地状态：

| 区块 | v2.1 要求 | Slice 14 | 延后到 |
|---|---|---|---|
| ① Logo + 新建 | 顶部通用区，不随层级变化 | ✓ | — |
| ② 面包屑导航 | 永远告诉用户"我在哪" | — | Slice 15 |
| ③ 当前层级指示卡 | 蓝色高亮 + ▾ 切换 | — | Slice 15 |
| ④ 搜索框 | 搜索当前层级内卡片 | ✓（前端 client-side filter） | — |
| ⑤ 类型筛选 | 全部 / 计划 / 测试 / 网课 / 笔记 | ✓（单选 tab）| — |
| ⑥ 钉住区 | 三层归属 tab + 琥珀色区块 | 占位区块（空态）| Slice 16 |
| ⑦ 时间线 | 当前层级内卡片 · 时间倒序 · 日期分组 | ✓ | — |

Slice 14 本地决策（S14-A ~ S14-E）：

| # | 决策 | 含义 |
|---|---|---|
| **S14-A** | 时间线数据源 = 查 `messages` 表内的 `card.update` 消息聚合 | 不新建"卡片表"索引——已有 `messages.content.parts[].type='card'` 包含 card_id / type / title / payload；后端按 `thread.user_id` 跨 thread 查询最近 N 天 card 事件，去重（同 card_id 保留最新 state），返前端 |
| **S14-B** | 时间线 API = `GET /api/v1/timeline?limit=200&cursor=...` | 返回 `{items: [{card_id, card_type, title, state, color_token, source_message_id, thread_id, created_at}], next_cursor}`；200 条分页；cursor = `created_at + card_id`（稳定排序） |
| **S14-C** | 类型筛选 = 前端 client-side | 后端一次返回 200 条，前端按类型 filter；搜索同样 client-side（title / subtitle 模糊匹配）。超过 200 条用分页加载，MVP 不做后端搜索 |
| **S14-D** | 跳转对话 = 前端 `scrollIntoView` + `highlight-flash` 动效 | 每条 AI message DOM 加 `data-card-id` / `data-message-id`；点击时间线 item → 右栏 `document.querySelector('[data-message-id=...]').scrollIntoView({behavior:'smooth'})` → 添加 `.flash-amber` class 2 秒 → 移除 |
| **S14-E** | 色点颜色映射 = 复用 v2.1 §9.1 颜色语言系统 | 计划 `#185FA5` / 测试 `#D85A30` / 网课 `#1D9E75` / 笔记 `#534AB7` / 错题 `#639922` / 诊断 orange / 复盘 purple / 概念 teal；未知 type 兜底灰 |

---

## 2. 数据模型

**无新迁移。** 完全复用 `messages` / `threads` 现有表。

若后端查询性能不足（200 条 card.update 聚合），可在 **Slice 14 完成后**评估加一张只读物化表 `kaoyan_agent.timeline_cards`（card_id / card_type / title / last_state / last_updated_at / source_message_id / user_id），异步写入；本切片**先不加**，用 JSON 过滤 + 索引 `messages (thread_id, created_at DESC)` 验真实性能再决定。

---

## 3. 后端改动

### 3.1 新服务

- `apps/agent/app/services/timeline_service.py`：
  - `list_timeline_cards(db, user_id, limit=200, cursor=None, subject_id=None) → tuple[list[TimelineItem], next_cursor]`
  - 内部查询：`SELECT ... FROM messages JOIN threads ON ... WHERE threads.user_id=? AND role='assistant' AND jsonb_path_exists(content, '$.parts[*] ? (@.type == "card")')` 按 `created_at DESC` + dedupe by card_id
  - 可选 `subject_id` 过滤（从 card payload 里取 `subject_id` 字段）——Slice 14 传 None 即不过滤

### 3.2 新端点

- `GET /api/v1/timeline?limit=200&cursor=<opaque>&subject_id=<opt>`（`apps/agent/app/api/v1/timeline.py`）
- 返回结构见 S14-B

### 3.3 API router 注册

- `apps/agent/app/api/v1/__init__.py` 追加 `timeline.router`

---

## 4. 前端改动

### 4.1 组件

- 新建 `apps/web/src/components/agent/timeline/`：
  - `TimelineSidebar.vue`：左栏容器，240px 固定宽度
  - `TimelineHeader.vue`：Logo + "新建" 按钮占位（按钮 disabled，Slice 15 才启用）
  - `TimelineSearch.vue`：搜索框 + 类型筛选 tabs（`全部 / 计划 / 测试 / 笔记 / 网课 / 复盘 / 错题`）
  - `TimelinePinArea.vue`：占位区块（仅样式，无数据；Slice 16 填）
  - `TimelineList.vue`：按日期分组渲染 `TimelineItem.vue`
  - `TimelineItem.vue`：左侧色点 + 标题 + 类型 tag + 时间戳

### 4.2 Store

- 新建 `apps/web/src/stores/agent/useTimelineStore.js`：
  - state: `items: []`, `cursor: null`, `searchQuery: ''`, `filterType: 'all'`, `loading: bool`
  - actions: `fetchFirstPage()` / `fetchNextPage()` / `setFilter(type)` / `setSearch(q)`
  - getters: `visibleItems`（`items` 经 search + filter 后结果，按日期分组）

### 4.3 View 改动

- `AgentHomeView.vue`：
  - 布局改为 `grid-template-columns: 240px 1fr`（v2.1 §2.1 规格）
  - 左侧插入 `<TimelineSidebar />`
  - 右侧保留原 feed-panel；删除原 side-panel（运行状态面板改挪到对话气泡内部或 tooltip，非本切片范围）
- `AgentPracticeView.vue` / `AgentReviewView.vue` / `AgentInlineView.vue`：**不动**（这些是 thread 全屏模式，不走两栏布局）

### 4.4 跳转对话

- `MessagePart.vue` / `CardPart.vue` 渲染时添加 `data-message-id` / `data-card-id`
- `useTimelineStore.gotoCard(cardId)`：
  1. 若当前不在 home thread → `router.push('/agent')` + wait for mount
  2. `document.querySelector(\`[data-card-id="${cardId}"]\`).scrollIntoView({behavior: 'smooth', block: 'center'})`
  3. 添加 CSS class `flash-amber`，2s 后移除

### 4.5 样式

- 新 SCSS module `apps/web/src/styles/agent/timeline.scss`：色点 / 竖线 / 日期 sticky header / flash-amber keyframe（参考 v2.1 §9.3 动效规范 `highlight-flash` 2s）

---

## 5. 验收

1. **布局：** `/agent` 打开后左栏 240px、右栏填充；左栏从上到下 7 区块存在（钉住区为占位空态）
2. **时间线渲染：** 完成过 onboarding + 1-2 次 practice 的测试账号，能看到诊断 / 计划 / 练习 / 复盘 / 错题等卡片按时间倒序排列，今天 / 昨天 / MM-DD 分组明确
3. **类型筛选：** 切 "计划" tab 只剩 plan 卡；切 "全部" 恢复
4. **搜索：** 输入 "高数" 能过滤出标题含"高数"的卡
5. **跳转：** 点击任意时间线 item → 右栏对话滚动 + 目标消息琥珀色 flash 2 秒
6. **性能：** 200 条卡片首屏 < 1s；Playwright 覆盖主路径
7. **回归：** Slice 1-12 的主链路（onboarding / practice / review / inline / retrospective / tool-calling）全绿

---

## 6. 明确不做 / 延后

| 功能 | 延后到 |
|---|---|
| 面包屑导航 / 当前层级指示卡 | Slice 15 |
| 钉住区三层归属填充 | Slice 16 |
| 时间线按 Subject 过滤 UI | Slice 15 |
| 新建按钮功能 | Slice 15（触发切 Goal/Subject）|
| 知识图谱视图（图谱 / 列表 tab 切换）| Post-MVP（v2.1 §5.3 明确"每周打开一次"，优先级低）|
| 时间线物化表 | 性能评估后视需再加，不预做 |
| 移动端左栏抽屉 | 永久不做（ADR 移动端不做） |
