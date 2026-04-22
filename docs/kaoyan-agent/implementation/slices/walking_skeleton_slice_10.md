# Walking Skeleton — Slice 10：Ad-hoc 刷题（Journey #12 `practice_topic` 分支 · 首个跨 thread 副作用工具）

**锚决策：** [kaoyan_agent_slice_plan.md](../kaoyan_agent_slice_plan.md)；[journey_12_ad_hoc_learning.md](../../journeys/journey_12_ad_hoc_learning.md)（A8 + `practice_topic` 分支 + A11 学概念后测验）；[./walking_skeleton_slice_9.md](./walking_skeleton_slice_9.md)（concept_explanation_card 上的 `practice_with_concept` 占位按钮 + `_execute_tool_call.emit_card_part`）；[./walking_skeleton_slice_4.md](./walking_skeleton_slice_4.md)（practice 主链路 + `practice_sessions` 表 + 三档选题策略）；[journey_5_practice.md](../../journeys/journey_5_practice.md)（P1–P10）

**目标：** 在 Slice 9 落地的 home-origin tool-calling 编排环路上，把 Journey #12 的 **`practice_topic`** 分支接通——用户在 home-origin inline thread 说"刷 3 题 B+ 树" / "我想做点计组的题"，LLM 调 `classify_ad_hoc_intent`（Slice 9 已就位）拿到 `practice_topic` 分支 + 候选 pointIds → 调 `search_questions_by_point` 按 pointId 查 408 题库（只读）→ 调 **首个跨 thread 副作用工具** `create_ad_hoc_practice_session` 在数据库里 **新建 practice thread + practice_session（status='in_progress'，origin='ad_hoc_topic'）+ 写 LearningActivity** → emit `ad_hoc_practice_launch_card` 到 home inline thread → 用户点击卡片 → 跳 `/agent/practice/<thread_id>` 后**全链路复用 Slice 4** 的 PracticeQuestionCard / 提交 / 错题入本 / 完成回路，无需新 UI 流。同时把 Slice 9 在 concept_explanation_card 上占位的 `practice_with_concept` 按钮接上 handler（→ 复用 `create_ad_hoc_practice_session`，pointId 取自卡片所在概念）。

**前置：** `feature/kaoyan-agent` 含 Slice 1–9。Slice 9 commit 已就绪 `classify_ad_hoc_intent` / `fetch_concept_explanation` / `write_learning_activity` 三工具 + `_execute_tool_call.emit_card_part` 回调 + `concept_explanation_card`（其上 `practice_with_concept` 按钮 disabled 占位）。Slice 10 **不再分叉新 runtime**，只新增 2 个工具 + 1 张卡 + 1 个 handler + practice_sessions 加 2 列。

---

## 1. 产品口径（Journey #12 A8 / A11 + 本地 S10-A ~ S10-G）

Journey #12 已确认的 12 项 sub-decisions 中 Slice 10 做的：

| # | 决策 | Slice 10 落地 |
|---|---|---|
| **A8** | 练一练题单来源 = 纯题库按 pointId 抽，LLM 生成延后 | `search_questions_by_point` 查 `public.questions` （legacy 408 题库）按 `point_ids @> ARRAY[<pointId>]` + 题型 filter；返候选 question_uid 列表（≤ 30 条），LLM 决定取哪 3-10 道交给 `create_ad_hoc_practice_session` |
| **A11** | 学概念后测验 = 可选，按钮触发 | concept_explanation_card 的 `practice_with_concept` handler 接上：从 card payload 取 `point_id` → 直接调 `create_ad_hoc_practice_session(point_ids=[point_id], desired_count=3)`，跳过 search 步骤（已知 pointId）|

Slice 10 本地决策（S10-A ~ S10-G）：

| # | 决策 | 含义 |
|---|---|---|
| **S10-A** | `practice_sessions` 加 2 列：`origin VARCHAR(16) DEFAULT 'plan_aligned' CHECK (origin IN ('plan_aligned','ad_hoc_topic'))` + `ad_hoc_intent_id BIGINT FK NULL` | 不破坏 Slice 4 的 plan_task_id 主路径；ad-hoc session `plan_task_id IS NULL AND origin='ad_hoc_topic' AND ad_hoc_intent_id IS NOT NULL`；`practice_sessions` 现有 partial unique `uq_ps_user_plan_task_in_progress` 保持，不冲突（plan_task_id NULL 跳过该约束）；新增 partial unique `uq_ps_user_ad_hoc_in_progress (user_id) WHERE status='in_progress' AND origin='ad_hoc_topic'` 防止用户同时挂多个 ad-hoc 会话 |
| **S10-B** | `search_questions_by_point` = 只读工具 | 不写 DB；只查 `public.questions` 按 pointId + answer_type + difficulty range；返候选 `[{question_uid, point_ids, difficulty, answer_type}]` 列表 ≤ 30；不做评分；MVP 仅 `answer_type='single_choice'`（与 Slice 4 一致），其他题型 filter 掉 |
| **S10-C** | `create_ad_hoc_practice_session` = 跨 thread 副作用工具 | 在 inline thread 内被调，但效果是**新建 practice thread**（kind='practice'，parent_thread_id=home.id）+ INSERT practice_session（origin='ad_hoc_topic', strategy_json={'origin':'ad_hoc','source_intent_id':...,'source_point_ids':[...]}）+ 写 1 条 `LearningActivity(type='practice_session', alignment, ad_hoc_intent_id)`（alignment 由 Slice 9 `_compute_alignment` 服务复用）+ emit 1 张 `ad_hoc_practice_launch_card` 到当前 inline thread。同事务保证 4 写入；任一失败回滚 |
| **S10-D** | `ad_hoc_practice_launch_card` = 跳转入口卡，不承载题目本身 | 卡 payload：`{practice_thread_id, practice_session_id, point_ids[], question_count, est_minutes, source: 'inline_ad_hoc'}`；UI 单按钮 "开始练习" → router push `/agent/practice/<id>`；不在 inline thread 内直接出题（避免重复实现 Slice 4 PracticeQuestionCard 流程） |
| **S10-E** | LLM 选题 = 在 LLM 编排内决定 | runtime 不强制 `search → create` 顺序；prompt 引导 LLM"先 search 看候选，再决定 desired_count（默认 3，最多 10）和 question_uids[]，再 create"；LLM 完全有权直接调 create（如来自 concept 卡按钮，pointId 已知）跳过 search |
| **S10-F** | 复用 Slice 4 PracticeService | `create_ad_hoc_practice_session` 内部直接调 `practice_service.create_session(plan_task_id=None, origin='ad_hoc_topic', preselected_question_uids=[...])`，不新写 PracticeService；扩 PracticeService 接受 `preselected_question_uids` 参数（既有三档 strategy 跳过，直接用预选题）|
| **S10-G** | concept 卡按钮接 handler | `ConceptExplanationCardPracticeWithConceptHandler`（action `concept_explanation_card.practice_with_concept`）：从 card.payload 取 point_id → 调 `create_ad_hoc_practice_session(point_ids=[point_id], desired_count=3, source='concept_card')`；幂等：同一 concept_card_id 24h 内重复点击返已建会话 |

固定参数（代码常量 / settings）：

- `search_questions_by_point_max_results = 30`
- `ad_hoc_practice_desired_count_default = 3` / `ad_hoc_practice_desired_count_max = 10`
- `ad_hoc_practice_min_questions = 3`（候选 < 3 时返 `tool_result.error={code:'insufficient_questions'}`）
- `search_questions_by_point_tool_timeout_seconds = 8`
- `create_ad_hoc_practice_session_tool_timeout_seconds = 12`

---

## 2. 数据模型

### 2.1 迁移 `0008_slice10_ad_hoc_practice.py`（以 alembic head 为准命名）

- `practice_sessions` 加 `origin` + `ad_hoc_intent_id`（含 CHECK + FK）
- `practice_sessions` 新增 partial unique `uq_ps_user_ad_hoc_in_progress`
- `learning_activities.type` allowlist 已含 `practice_session`，**不动**
- 历史行回填 `origin='plan_aligned'`

### 2.2 卡 schema

- `docs/kaoyan-agent/protocol/card_schemas/ad_hoc_practice_launch_card.schema.json` 新增；payload 字段见 S10-D

### 2.3 `practice_sessions.strategy_json` schema 扩展

- 既有 plan_aligned 三档保留；新增 `{"origin":"ad_hoc","source_intent_id":1,"source_point_ids":["kp_btree"],"source":"inline_ad_hoc"|"concept_card"}` 形式

---

## 3. 后端改动

### 3.1 新工具

- `apps/agent/app/services/tools/search_questions_by_point.py`（只读，`is_side_effect=False`）
  - 参数：`point_id: str` 必填 / `desired_count: int=10` / `difficulty_range: tuple[int,int]?` / `exclude_question_uids: list[str]?`
  - 返回：`{"candidates": [{question_uid, point_ids, difficulty, answer_type}], "total": int}`
- `apps/agent/app/services/tools/create_ad_hoc_practice_session.py`（副作用，`is_side_effect=True`）
  - 参数：`point_ids: list[str]` 必填 / `question_uids: list[str]?` / `desired_count: int=3` / `source: 'inline_ad_hoc'|'concept_card'='inline_ad_hoc'` / `concept_card_id: str?`（用于 G 幂等）
  - 返回：`{"practice_thread_id": uuid, "practice_session_id": int, "ad_hoc_practice_launch_card_id": str}`
  - 内部：① 调 `_compute_alignment(point_ids)` 拿 alignment；② 创建 practice thread；③ 调 `practice_service.create_session(preselected_question_uids=...)`；④ 写 LearningActivity；⑤ 通过 `emit_card_part` 回调推 ad_hoc_practice_launch_card

### 3.2 PracticeService 扩展

- `practice_service.create_session` 增 kwargs `preselected_question_uids: list[str] | None = None`、`origin: Literal['plan_aligned','ad_hoc_topic'] = 'plan_aligned'`、`ad_hoc_intent_id: int | None = None`
- 当 `preselected_question_uids` 不空时跳过三档 strategy 直接用预选题；不足 3 题报 `insufficient_questions`

### 3.3 新 handler

- `ConceptExplanationCardPracticeWithConceptHandler` 注册在 [handlers/__init__.py](../../../../apps/agent/app/services/handlers/__init__.py)
- handler 路径 `concept_explanation_card.practice_with_concept`；幂等键 = `(user_id, concept_card_id, day_bucket)`

### 3.4 Prompt

- `home_orchestrator.md` v1.3：补段"用户提'刷题/做题/练一下 X' 时优先 `classify_ad_hoc_intent`，分类为 `practice_topic` 时按 candidate point 走 `search → create` 二步；用户已点 concept 卡按钮时跳过 search"

### 3.5 LearningActivity 写入

- alignment 三档判定复用 Slice 9 `_compute_alignment`
- `ref_type='practice_session'` / `ref_id=<practice_session_id>` / `ad_hoc_intent_id` 来自 `classify_ad_hoc_intent` 结果

---

## 4. 前端改动

### 4.1 组件

- `apps/web/src/components/agent/cards/AdHocPracticeLaunchCard.vue`：标题 / 知识点 chip / 题数 / 预估时长 / 单按钮"开始练习"
- 注册到 [registry.js](../../../../apps/web/src/components/agent/cards/registry.js)

### 4.2 ConceptExplanationCard 改造

- Slice 9 占位 `disabled=true` 的 `practice_with_concept` 按钮去 disabled；点击调 `submitAction({action:'practice_with_concept', card_id, payload:{}})`，response 内 `practice_thread_id` → router push

### 4.3 路由 & store

- 无新路由（直接复用 `/agent/practice/:threadId`）
- `useAgentPracticeStore` 不动；练习 thread 加载时识别 `origin='ad_hoc_topic'` → header 显示"计划外练习" badge（弱视觉）

---

## 5. 验收

1. **inline 流：** home-origin inline 输入"刷 3 题 B+ 树" → tool.call `classify_ad_hoc_intent` → tool.call `search_questions_by_point` → tool.call `create_ad_hoc_practice_session` → inline thread 内出现 `ad_hoc_practice_launch_card` → 点"开始练习" → 跳 `/agent/practice/<id>` → 题目正确加载 → 提交 → 完成回路（错题入本 + summary）与 Slice 4 一致
2. **concept 按钮路径：** Slice 9 的概念卡 → 点 "刷 3 题巩固" → 直接出 ad_hoc_practice_launch_card 在 inline thread；DB `practice_sessions` 1 行 origin='ad_hoc_topic'
3. **幂等：** 同一 concept 卡 24h 内重复点击 → 返已建会话，不创建第 2 行
4. **并发约束：** 已有 in_progress ad_hoc session 时再调 `create_ad_hoc_practice_session` → tool_result.error={code:'ad_hoc_session_in_progress', existing_session_id}；LLM 据此告知用户
5. **insufficient_questions：** 选择冷门 pointId 无 ≥ 3 题 → tool_result.error={code:'insufficient_questions'}；LLM 自然语言告知"该知识点题目不足"
6. **alignment 三档：** ad-hoc session 写 LA 时 alignment 与 Slice 9 一致（同 plan task → aligned，同科 → ad_hoc_nearby，跨科 → ad_hoc_far）
7. **回归：** Slice 4 plan-driven practice 主链路全绿；Slice 9 concept 链路全绿；新增 `tests/test_ad_hoc_practice_slice10.py` 覆盖以上 6 项

---

## 6. 明确不做 / 延后

| 功能 | 延后到 |
|---|---|
| `switch_plan` / `watch_lecture` 分支 | Slice 12 / Journey #3 track |
| LLM 生成题（`practice_topic` 候选不足时由 LLM 现造）| Post-MVP |
| ad_hoc_practice 完成后回写到原 inline thread "你刚做完 X"提示 | Slice 11（复盘融合时统一处理）|
| 主观题 / 多选 ad-hoc 练 | Practice 增强 slice |
| 首页"计划外学习"独立分组 UI（Journey #12 A9）| 独立 UI 补丁 slice |
| 连续 ad_hoc_far 计数与 replan 推送（A7）| Slice 11 |
| concept_card 上 `mark_helpful` 写 DB | v1.1（与用户画像一起）|
