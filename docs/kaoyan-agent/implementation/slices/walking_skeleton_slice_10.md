# Walking Skeleton — Slice 10：Ad-hoc 刷题（Journey #12 `practice_topic` 分支 · 首个跨 thread 副作用工具）

**锚决策：** [web_first_pivot.md](../../decisions/web_first_pivot.md)（2026-04-22 pivot）；[kaoyan_agent_slice_plan.md](../kaoyan_agent_slice_plan.md)；[journey_12_ad_hoc_learning.md](../../journeys/journey_12_ad_hoc_learning.md)（A8 + `practice_topic` 分支 + A11 学概念后测验）；[journey_5_practice.md](../../journeys/journey_5_practice.md)（P1–P10 主动刷题规范）；[./walking_skeleton_slice_9.md](./walking_skeleton_slice_9.md)（`classify_ad_hoc_intent` / `_execute_tool_call.emit_card_part / emit_card_patch` / 两阶段 alignment / 副作用工具硬前置 §11 四条）；[./walking_skeleton_slice_8.md](./walking_skeleton_slice_8.md)（Tool Registry / 3 轮编排循环）；[./walking_skeleton_slice_4.md](./walking_skeleton_slice_4.md)（`practice_sessions` / 三档选题策略 / PracticeService）；[agent_protocol_1_dialogue.md](../../protocol/agent_protocol_1_dialogue.md)（D4 tool-calling）；[agent_protocol_2_cards.md](../../protocol/agent_protocol_2_cards.md)。

**目标：** 在 Slice 9 落地的 home-origin tool-calling 编排环路上，把 Journey #12 的 **`practice_topic`** 分支接通。用户在 home-origin inline thread 打字「刷 3 题 B+ 树」或「我想做点计组的题」→ LLM 调 `classify_ad_hoc_intent`（Slice 9 已就位）拿到 `practice_topic` 分支 + 候选 `pointIds` → 调只读工具 `search_questions_by_point` 按 pointId 查 `public.questions` 返候选题 → 调 **首个跨 thread 副作用工具** `create_ad_hoc_practice_session`：**同事务** 新建 practice thread（`kind='practice'`, `parent_thread_id=<home.id>`）+ INSERT `practice_sessions`（`origin='ad_hoc_topic'`, `strategy_json={'origin':'ad_hoc',...}`, `ad_hoc_intent_id=<intent>`）+ 写 `LearningActivity(type='practice_session', alignment, ad_hoc_intent_id)` + emit 1 张 `ad_hoc_practice_launch_card` 到当前 home inline thread → 用户点卡片 → router push `/agent/practice/<thread_id>` **全链路复用 Slice 4** 的 PracticeQuestionCard / 提交 / 错题入本 / summary，无新 UI 流。同时把 Slice 9 在 `concept_explanation_card` 上占位的 `practice_with_concept` 按钮接上 handler，直接跳过 `search` 步（pointId 已知）调 `create_ad_hoc_practice_session`。

**前置：** `feature/kaoyan-agent` 含 Slice 1–9。Slice 9 commit（`33c6fe4` / `e727249` / `35792fb` / `7967272`）已就绪 `classify_ad_hoc_intent` / `fetch_concept_explanation` / `write_learning_activity` 三工具 + `_execute_tool_call.emit_card_part` / `emit_card_patch` 回调 + `concept_explanation_card`（其上 `practice_with_concept` 按钮 `disabled=True`，builder 内已带注释「Slice 10 上线后启用」）+ alignment 两阶段 patch 协议 + 副作用工具硬前置 4 条。Slice 10 **不再分叉新 runtime**，只新增 2 个工具 + 1 张卡 + 1 个 card handler + `practice_sessions` 加 2 列 + PracticeService 扩 kwargs + prompt 升 v1.3。

---

## 0. Slice 9 落地实况（Slice 10 的前置基线）

| 项 | 落地状态 | Slice 10 关系 |
|---|---|---|
| [tools/classify_ad_hoc_intent.py](../../../../apps/agent/app/services/tools/classify_ad_hoc_intent.py) | DeepSeek json_object 意图分类 | Slice 10 **不改** classify 工具本体；分类输出 `intent_type='practice_topic'` + `point_ids_detected[]` 直接被 LLM 后续 tool call 复用 |
| [tools/fetch_concept_explanation.py](../../../../apps/agent/app/services/tools/fetch_concept_explanation.py) | 概念缓存 + LLM 生成 + emit 概念卡 | Slice 10 不调；concept 卡按钮按钮路径跳过 classify 直接走 create |
| [tools/write_learning_activity.py](../../../../apps/agent/app/services/tools/write_learning_activity.py) | 首个副作用工具；写 `LearningActivity` + `AdHocIntent` + alignment patch | Slice 10 **不调**该工具；`create_ad_hoc_practice_session` 直接在自己事务里写 LA（保持"一事务一工具"） |
| [services/alignment_service.py](../../../../apps/agent/app/services/alignment_service.py) `compute_alignment(db, user_id, point_ids) -> Literal[...]` | 三档判定（aligned / ad_hoc_nearby / ad_hoc_far） | Slice 10 **复用**；`create_ad_hoc_practice_session` 写 LA 前调 |
| [services/syllabus_service.py](../../../../apps/agent/app/services/syllabus_service.py) | `load_syllabus()` + 进程 lru | Slice 10 不直接调（search 走 `point_id` 直接查表） |
| [services/concept_service.py](../../../../apps/agent/app/services/concept_service.py) | 概念讲解缓存 / upsert | 不调 |
| [services/inline/tool_runner.py](../../../../apps/agent/app/services/inline/tool_runner.py) `_execute_tool_call(emit_card_part, emit_card_patch)` | 反射式 kwargs 路由 + SAVEPOINT + statement_timeout + httpx read timeout | Slice 10 **不改**；新工具实现按签名 `(db, *, caller_user_id, arguments, tool_context, emit_card_part)` 落地即可 |
| [services/inline/events.py](../../../../apps/agent/app/services/inline/events.py) `content.delta type=card` / `card.update` 两通道 | Slice 9 已贯通 | Slice 10 复用；`ad_hoc_practice_launch_card` 走 `content.delta type=card` 一次 emit，**不需**两阶段 patch（alignment 在 emit 前已算出，无 pending 态） |
| [cards/concept_explanation_card.py](../../../../apps/agent/app/cards/concept_explanation_card.py) `actions[practice_with_concept].disabled=True` | 占位按钮 + reason "Slice 10 上线后启用" | Slice 10 `disabled=False` + `unlock_reason` 删除；新增 handler 接 `concept_explanation_card.practice_with_concept` action |
| [models/ad_hoc_intent.py](../../../../apps/agent/app/models/ad_hoc_intent.py) `AdHocIntent(classified_type, point_ids_detected, alignment, ...)` | Slice 9 落库 | Slice 10 不加字段；`create_ad_hoc_practice_session` 的入参 `ad_hoc_intent_id` 来自 classify 工具 tool_result |
| [models/learning_activity.py](../../../../apps/agent/app/models/learning_activity.py) `ad_hoc_intent_id FK NULL` + `alignment CHECK` | Slice 9 已加 | Slice 10 复用；`type='practice_session'` 已在 Slice 4 allowlist |
| [models/practice_session.py](../../../../apps/agent/app/models/practice_session.py) `PracticeSession`（`plan_task_id` NOT NULL 隐含；无 `origin` 列） | Slice 4 落库 | **Slice 10 加 2 列** `origin VARCHAR(16)` + `ad_hoc_intent_id BIGINT FK`；迁移 `0008_slice10_ad_hoc_practice.py` |
| [services/practice_service.py](../../../../apps/agent/app/services/practice_service.py) `create_practice_session_for_thread(db, *, user_id, thread, plan_task)` | Slice 4 入口；外部传入 thread；走 `select_practice_questions` 三档策略；finish 时写 `LearningActivity` | Slice 10 **扩**新入口 `create_ad_hoc_practice_session_core(db, *, user_id, ad_hoc_intent_id, point_ids, preselected_question_uids, source) -> PracticeSession`；不破坏旧入口签名；finish 时复用 `_finish_session` |
| [services/practice_selection.py](../../../../apps/agent/app/services/practice_selection.py) 三档策略常量 `STRATEGY_BY_POINTS / BY_SECTION / RELAXED` + 私有 `_point_pool(db, point_ids)` 方言兼容（PG `json_ops @>` / SQLite `json_each`） | Slice 4 落地 | Slice 10 **提炼** `_point_pool` 成公开 API `select_questions_by_points(db, *, point_ids, limit, exclude_question_uids) -> list[Question]`；不改旧三档策略调用路径 |
| [models/question.py](../../../../apps/agent/app/models/question.py) `public.questions` 列：`question_uid / point_ids JSON / answer_type / score / answer` | apps/api 主，apps/agent mirror | Slice 10 只 SELECT；**无 `difficulty` 列**（MVP 不做难度过滤，见 S10-H） |
| [prompts/home_orchestrator.md](../../../../apps/agent/app/prompts/home_orchestrator.md) v1.2 | Slice 9 升级（概念学习引导） | Slice 10 升 v1.3：补段"刷题意图引导"：用户说「刷 X 题」时优先 `classify_ad_hoc_intent` → practice_topic 分支则按 `search → create` 二步；concept 卡按钮直达 create |
| Slice 9 §11 副作用工具硬前置（`statement_timeout` / httpx timeout / 线程池监控 / 连接泄漏断言） | 已就位 | Slice 10 新副作用工具 `create_ad_hoc_practice_session` 自动继承；**不需再落硬前置**，只需复用 |
| [useAgentInlineStore.js](../../../../apps/web/src/stores/useAgentInlineStore.js) inline 内渲染 `content.delta type=card` | Slice 9 贯通 | Slice 10 `ad_hoc_practice_launch_card` 走同路径，无前端 store 改动 |
| [useAgentPracticeStore.js](../../../../apps/web/src/stores/useAgentPracticeStore.js) + `/agent/practice/:threadId` | Slice 4 落地 | Slice 10 **不新增路由**；practice view 加载时识别 `session.origin==='ad_hoc_topic'` → header 弱视觉 badge「计划外练习」 |

---

## 1. 产品口径（Journey #12 A8 + A11 + 本地 S10-A ~ S10-J）

Journey #12 已确认的 12 项 sub-decisions 中 **Slice 10 做** 的：

| # | 决策 | Slice 10 落地 |
|---|---|---|
| **A8** | 练一练题单来源 = 纯题库按 pointId 抽 | `search_questions_by_point` 查 `public.questions`（`point_ids` JSON 包含 `<pointId>`）+ `answer_type='single_choice'` filter；返候选 `question_uid` 列表 ≤ 30；LLM 自决取 3-10 题交给 `create_ad_hoc_practice_session`。**不做 LLM 生题**（A8 明示延后） |
| **A11** | 学概念后测验 = 可选，按钮触发 | `concept_explanation_card.practice_with_concept` handler 接上：取 `payload.point_id` → 直接调 `create_ad_hoc_practice_session(point_ids=[point_id], desired_count=3, source='concept_card', concept_card_id=<id>)`，跳过 `search`（pointId 已知） |

Journey #12 **Slice 10 不做**（延后 / scope-cut）：

| # | 决策 | 推迟到 |
|---|---|---|
| A5 / A6 / `switch_plan` 分支 | 今日换科 / 永久换计划 / 撤销 | Slice 12 |
| A7 | 连续 5 次 `ad_hoc_far` → replan 推送 | Slice 11 |
| A9 | 首页"计划外学习"独立分组 UI | 独立 UI 补丁 slice |
| A10 | 超范围内容（Slice 9 已覆盖 learn_concept 分支） | Slice 10 继承 Slice 9 行为：classify 返 `out_of_scope` 时 LLM 直接兜底，不 search / create |
| `watch_lecture` 分支 | 依赖 Journey #3 数据连接器 | Journey #3 track |

Slice 10 本地决策（S10-A ~ S10-J）：

| # | 决策 | 含义 |
|---|---|---|
| **S10-A** | `practice_sessions` 加 2 列（origin + ad_hoc_intent_id）+ 新 partial unique | 0008 迁移：`origin VARCHAR(16) NOT NULL DEFAULT 'plan_aligned' CHECK origin IN ('plan_aligned','ad_hoc_topic')`；`ad_hoc_intent_id BIGINT NULL FK→kaoyan_agent.ad_hoc_intents(id) ON DELETE SET NULL`；新加 **partial unique** `uq_ps_user_ad_hoc_in_progress (user_id) WHERE status='in_progress' AND origin='ad_hoc_topic'`；已存在的 `uq_ps_user_plan_task_in_progress WHERE status='in_progress' AND plan_task_id IS NOT NULL` 不动（ad-hoc session `plan_task_id IS NULL` 自动跳过该约束）。历史行回填 `origin='plan_aligned'` |
| **S10-B** | `search_questions_by_point` = 只读工具（`is_side_effect=False`） | 不写 DB；只 SELECT `public.questions`；返候选 ≤ 30；MVP **只收 `single_choice`**（与 Slice 4 一致）；不做难度过滤（见 S10-H）；不做 mastery 加权；不做"最近做过题"过滤（调用方可通过 `exclude_question_uids` 传入但 MVP 调用方不传） |
| **S10-C** | `create_ad_hoc_practice_session` = 跨 thread 副作用工具 | 在 home inline thread 内被调，但效果是**新建 practice thread**（kind='practice', parent_thread_id=<home.id>）+ INSERT practice_session（origin='ad_hoc_topic', plan_task_id=NULL, strategy_json=`{"strategy":"ad_hoc_topic","source":"<source>","source_intent_id":...,"source_point_ids":[...],"question_uids":[...]}`, ad_hoc_intent_id=...）+ 写 1 条 `LearningActivity(type='practice_session', alignment, ad_hoc_intent_id, ref_type='practice_session', ref_id=<session.id>, point_ids=[...])` + emit 1 张 `ad_hoc_practice_launch_card` 到当前 inline thread。**单事务保证 4 写入**；任一失败 SAVEPOINT 全回滚；emit 发生在事务 commit **后**（见 §6.5），避免"卡可见但未落库" |
| **S10-D** | `ad_hoc_practice_launch_card` = 跳转入口卡，不承载题目本身 | 卡 payload：`{practice_thread_id, practice_session_id, point_ids[], point_names[], question_count, est_minutes, alignment, source}`；UI 单按钮"开始练习" → router push `/agent/practice/<practice_thread_id>`；不在 inline thread 内直接渲染题目（避免重实现 Slice 4 PracticeQuestionCard 流程；保持 inline 与 practice 职责分离）|
| **S10-E** | LLM 选题 = 在编排内决定 | runtime 不强制 `search → create` 顺序；prompt 引导 LLM"先 search 看候选，再决定 `desired_count`（默认 3，上限 10）与 `question_uids[]`，再 create"；LLM 有权**直接调 create**（如 concept 卡按钮路径，pointId 已知）跳过 search；`create` 内部若收到 `question_uids=None` 则 fallback 调 `select_questions_by_points` 自选 |
| **S10-F** | 复用 Slice 4 PracticeService | 新增服务层入口 `create_ad_hoc_practice_session_core` 在 `practice_service` 里，直接产出 PracticeSession 行；现有 `create_practice_session_for_thread`（plan-driven）**签名与行为不变**；练习开始之后所有流程（`PracticeQuestionSubmitHandler` / `_finish_session` / 错题入本 / summary）**完全共用**，仅 `_finish_session` 写 LA 时识别 `origin` 决定 `ref_type`（`plan_task` vs `practice_session`）与 `alignment` 来源 |
| **S10-G** | concept 卡按钮 handler 幂等口径 | 幂等键 = `(user_id, concept_card_id, UTC day bucket)`；24h 内同一 concept_card_id 重复点击返已建 practice_session；未跨天则不创建第 2 行；跨天视为新 session；handler 以独立 `idempotency_key` 入 5min `idempotency_keys` 缓存（沿用 Slice 2 约束）|
| **S10-H** | MVP 不做难度过滤 | `public.questions` **无 difficulty 列**；search 工具 schema 不接 `difficulty_range` 参数；想做难度加权延后到题库扩字段（独立 issue）。替代方案：若未来要粗分档，沿用 `questions.score` 做二档 split，**不在本 slice 实现** |
| **S10-I** | 并发 Ad-hoc 会话锁 | 同用户同一时刻只能有 1 个 `origin='ad_hoc_topic' AND status='in_progress'` 会话（见 S10-A partial unique）；`create_ad_hoc_practice_session` 在 `begin_nested` 内 INSERT 触 IntegrityError → 查已有 in_progress ad_hoc session → 返 `tool_result.error={code:'ad_hoc_session_in_progress', existing_practice_thread_id, existing_practice_session_id}`；LLM 收到后告知"你还有一个计划外练习没做完"并**不** emit 新卡 |
| **S10-J** | `messages.meta.tool_rounds[].side_effects` 枚举扩展 | Slice 9 定义的 `side_effects: list[str]` 追加 `practice_session_created:<session_id>` / `practice_thread_created:<thread_id>` / `learning_activity_written:<la_id>` / `ad_hoc_practice_launch_card_emitted:<card_id>` 四类；search 工具无副作用不写 |

**固定参数（代码常量 / settings）：**

- `search_questions_by_point_max_results = 30`
- `ad_hoc_practice_desired_count_default = 3`
- `ad_hoc_practice_desired_count_max = 10`
- `ad_hoc_practice_min_questions = 3`（候选 < 3 时返 `tool_result.error={code:'insufficient_questions'}`）
- `search_questions_by_point_llm_timeout_seconds = N/A`（不调 LLM）
- `search_questions_by_point_tool_timeout_seconds = 8`
- `create_ad_hoc_practice_session_tool_timeout_seconds = 12`
- `concept_card_practice_idempotency_window_hours = 24`
- Prompt 版本：`prompts/home_orchestrator.md` 升 v1.3（v1.2 保留 learn_concept 段，附加 practice_topic 段）；`prompts/classify_intent.md` **不动**（v1.0 已覆盖 `practice_topic` 分类标签）

---

## 2. 范围

**做：**

- 0008 迁移 `0008_slice10_ad_hoc_practice.py`：`practice_sessions` 加 `origin` + `ad_hoc_intent_id` + partial unique `uq_ps_user_ad_hoc_in_progress`
- 后端：
  - `services/tools/search_questions_by_point.py`（新工具，只读）
  - `services/tools/create_ad_hoc_practice_session.py`（新工具，跨 thread 副作用）
  - `services/tools/__init__.py` 追加 2 个 import 触发注册
  - `services/practice_selection.py` 提炼 `select_questions_by_points(db, *, point_ids, limit, exclude_question_uids) -> list[Question]` 公开 API（`_point_pool` 逻辑公开化，保留内部调用路径兼容）
  - `services/practice_service.py` 扩 `create_ad_hoc_practice_session_core(db, *, user_id, ad_hoc_intent_id, point_ids, preselected_question_uids, source, concept_card_id) -> PracticeSession`
  - `services/practice_service._finish_session` 分支：`session.origin=='ad_hoc_topic'` 时 `ref_type='practice_session'` / `ref_id=session.id`（不再指向 plan_task）；`alignment` 从 `session.ad_hoc_intent.alignment` 读（session 创建时已算出），**不再** `_finish_session` 内重算
  - `services/handlers/concept_explanation_card.py`（新 handler 文件）`ConceptExplanationCardPracticeWithConceptHandler`
  - `services/handlers/__init__.py` 注册
  - `app/cards/ad_hoc_practice_launch_card.py`（卡 builder）
  - `app/cards/concept_explanation_card.py` 把 `practice_with_concept.disabled` 由 `True` 改为 `False`，删 `unlock_reason`
  - `app/models/practice_session.py` 加 `origin` / `ad_hoc_intent_id` Mapped 字段 + 新 relationship
  - `app/prompts/home_orchestrator.md` 升 v1.3
- 协议：
  - `docs/kaoyan-agent/protocol/card_schemas/ad_hoc_practice_launch_card.schema.json`（新）
  - `docs/kaoyan-agent/protocol/card_schemas/concept_explanation.schema.json` 把 `actions[practice_with_concept].disabled` 从 `{const: true}` 改为 `{enum: [true, false]}`（schema 宽松化），同时把"disabled 注释 Slice 10"删除
- 前端：
  - `components/agent/cards/AdHocPracticeLaunchCard.vue`（新）
  - `components/agent/cards/registry.js` 注册 `ad_hoc_practice_launch_card`
  - `components/agent/cards/ConceptExplanationCard.vue` 把按钮 disabled 绑定由硬编码改为 payload-驱动；点击时 `submitAction({action:'practice_with_concept', card_id, payload:{}})`；response 的 `practice_thread_id` → `router.push(/agent/practice/<id>)`
  - `views/AgentPracticeView.vue`（或 header 组件）识别 `session.origin==='ad_hoc_topic'` → 顶部弱视觉 badge「计划外练习」（灰底小标签，不影响题目区）
- 测试：
  - `apps/agent/tests/test_ad_hoc_practice_slice10.py`（新，≥ 6 个场景，见 §12）
  - `apps/agent/tests/test_slice9_alignment.py` / `test_slice9_concept.py` 等 **回归通过**，不改
  - `apps/web/tests/unit/components/agent/AdHocPracticeLaunchCard.spec.js`（新）
  - `apps/web/tests/slice10-ad-hoc-practice.edge.spec.js`（Playwright，新）
  - Slice 4 `test_practice_slice4.py` 全部保持绿

**不做：**

- `switch_plan` / `watch_lecture` 分支（Slice 12 / Journey #3）
- LLM 现场生题（候选不足时不兜底生成；直接报 `insufficient_questions`）
- 题目难度过滤（S10-H 已解释，延后）
- concept 卡 `mark_helpful` 持久化（v1.1）
- ad_hoc session 完成后在 home inline thread 推"你刚做完 X"提示（Slice 11 复盘融合时统一处理）
- ad_hoc 练习自带"加入今日计划"按钮（Slice 12 `switch_plan`）
- 连续 `ad_hoc_far` 计数与主动推 replan 卡（Slice 11）
- 首页"计划外学习"独立分组（独立 UI 补丁）
- 多 pointId 同时出卡（LLM 只能一次 create 一个 session；多个 pointIds 传入视为一组）
- ad_hoc session 支持 `review` mode / 多选 / 主观题（MVP 只 single_choice）
- 单独可调用的 "`set_practice_strategy`" 工具（LLM 不暴露选题策略 knob）

**明确延后**（见 §14 详表）

---

## 3. 数据模型

### 3.1 迁移 `0008_slice10_ad_hoc_practice.py`

```python
"""slice10 ad-hoc practice: practice_sessions.origin + ad_hoc_intent_id + partial unique

Revision ID: 0008_slice10_ad_hoc_practice
Revises: 0007_slice9_adhoc_learning
Create Date: 2026-04-2x ...
"""
from alembic import op
import sqlalchemy as sa

revision = "0008_slice10_ad_hoc_practice"
down_revision = "0007_slice9_adhoc_learning"
branch_labels = None
depends_on = None

def upgrade() -> None:
    # 1) 加 origin 列（先 NULL, 回填后加 NOT NULL + CHECK）
    op.add_column(
        "practice_sessions",
        sa.Column("origin", sa.String(length=16), nullable=True),
        schema="kaoyan_agent",
    )
    op.execute("UPDATE kaoyan_agent.practice_sessions SET origin='plan_aligned' WHERE origin IS NULL")
    op.alter_column(
        "practice_sessions", "origin",
        existing_type=sa.String(length=16),
        nullable=False,
        server_default="plan_aligned",
        schema="kaoyan_agent",
    )
    op.create_check_constraint(
        "ck_practice_sessions_origin",
        "practice_sessions",
        "origin IN ('plan_aligned','ad_hoc_topic')",
        schema="kaoyan_agent",
    )

    # 2) 加 ad_hoc_intent_id FK
    op.add_column(
        "practice_sessions",
        sa.Column("ad_hoc_intent_id", sa.BigInteger(), nullable=True),
        schema="kaoyan_agent",
    )
    op.create_foreign_key(
        "fk_practice_sessions_ad_hoc_intent",
        source_schema="kaoyan_agent",
        source_table="practice_sessions",
        referent_schema="kaoyan_agent",
        referent_table="ad_hoc_intents",
        local_cols=["ad_hoc_intent_id"],
        remote_cols=["id"],
        ondelete="SET NULL",
    )

    # 3) ad-hoc 并发 partial unique
    op.create_index(
        "uq_ps_user_ad_hoc_in_progress",
        "practice_sessions",
        ["user_id"],
        unique=True,
        schema="kaoyan_agent",
        postgresql_where=sa.text("status='in_progress' AND origin='ad_hoc_topic'"),
        sqlite_where=sa.text("status='in_progress' AND origin='ad_hoc_topic'"),
    )

    # 4) CHECK：ad_hoc_topic session 必须带 ad_hoc_intent_id
    op.create_check_constraint(
        "ck_practice_sessions_adhoc_has_intent",
        "practice_sessions",
        "(origin='plan_aligned') OR (origin='ad_hoc_topic' AND ad_hoc_intent_id IS NOT NULL)",
        schema="kaoyan_agent",
    )

def downgrade() -> None:
    op.drop_constraint("ck_practice_sessions_adhoc_has_intent", "practice_sessions", schema="kaoyan_agent", type_="check")
    op.drop_index("uq_ps_user_ad_hoc_in_progress", "practice_sessions", schema="kaoyan_agent")
    op.drop_constraint("fk_practice_sessions_ad_hoc_intent", "practice_sessions", schema="kaoyan_agent", type_="foreignkey")
    op.drop_column("practice_sessions", "ad_hoc_intent_id", schema="kaoyan_agent")
    op.drop_constraint("ck_practice_sessions_origin", "practice_sessions", schema="kaoyan_agent", type_="check")
    op.drop_column("practice_sessions", "origin", schema="kaoyan_agent")
```

历史数据：`practice_sessions` 现有行全部 `origin='plan_aligned'`（server_default 兜底 + 显式 UPDATE 双保险）；无需回填 `ad_hoc_intent_id`。

### 3.2 ORM 改动

[apps/agent/app/models/practice_session.py](../../../../apps/agent/app/models/practice_session.py)：

```python
# 新增字段
origin: Mapped[str] = mapped_column(
    String(16), nullable=False, server_default="plan_aligned"
)
ad_hoc_intent_id: Mapped[int | None] = mapped_column(
    BigInteger,
    ForeignKey("kaoyan_agent.ad_hoc_intents.id", ondelete="SET NULL"),
    nullable=True,
)

# 新增 relationship
ad_hoc_intent: Mapped["AdHocIntent | None"] = relationship(
    "AdHocIntent",
    foreign_keys=[ad_hoc_intent_id],
    lazy="selectin",
)
```

**既有** partial unique `uq_ps_user_plan_task_in_progress WHERE status='in_progress' AND plan_task_id IS NOT NULL` 不动；ad-hoc session `plan_task_id IS NULL` 自动不触该约束。

### 3.3 卡 schema

新增 `docs/kaoyan-agent/protocol/card_schemas/ad_hoc_practice_launch_card.schema.json`：

```json
{
  "$schema": "http://json-schema.org/draft-07/schema#",
  "title": "ad_hoc_practice_launch_card",
  "type": "object",
  "properties": {
    "card_type": {"const": "ad_hoc_practice_launch_card"},
    "version": {"const": 1},
    "state": {"enum": ["pending", "active", "completed"]},
    "payload": {
      "type": "object",
      "required": [
        "practice_thread_id", "practice_session_id",
        "point_ids", "point_names", "question_count",
        "est_minutes", "alignment", "source"
      ],
      "properties": {
        "practice_thread_id": {"type": "string", "format": "uuid"},
        "practice_session_id": {"type": "integer"},
        "point_ids": {"type": "array", "items": {"type": "string"}, "minItems": 1},
        "point_names": {"type": "array", "items": {"type": "string"}},
        "question_count": {"type": "integer", "minimum": 3, "maximum": 10},
        "est_minutes": {"type": "integer", "minimum": 3},
        "alignment": {"enum": ["aligned", "ad_hoc_nearby", "ad_hoc_far"]},
        "source": {"enum": ["inline_ad_hoc", "concept_card"]}
      }
    },
    "actions": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["action", "label"],
        "properties": {
          "action": {"enum": ["start_practice"]},
          "label": {"type": "string"},
          "disabled": {"type": "boolean", "default": false}
        }
      }
    }
  },
  "required": ["card_type", "version", "state", "payload", "actions"]
}
```

修改 `concept_explanation.schema.json`：把 `actions[practice_with_concept].disabled` 由 `{"const": true}` 改为 `{"type": "boolean"}`；删字段 `unlock_reason`（若有）。

### 3.4 `practice_sessions.strategy_json` 扩展

Slice 4 既有形态（保留）：
```json
{"strategy": "plan_aligned_by_points", "question_uids": ["..."]}
{"strategy": "plan_aligned_by_section", ...}
{"strategy": "plan_aligned_relaxed", ...}
```

Slice 10 新增形态：
```json
{
  "strategy": "ad_hoc_topic",
  "source": "inline_ad_hoc" | "concept_card",
  "source_intent_id": 123,
  "source_point_ids": ["ds.tree.bptree"],
  "concept_card_id": "card_7f3a..." ,
  "question_uids": ["Q_0042", "Q_0157", "Q_0988"]
}
```

后端 validator：`strategy ∈ {'plan_aligned_by_points','plan_aligned_by_section','plan_aligned_relaxed','ad_hoc_topic'}`；`ad_hoc_topic` 时 `source_intent_id` 必填。

---

## 4. 协议扩展

### 4.1 SSE 事件

Slice 10 **无新 SSE 事件**。沿用 Slice 9 已开通的通道：

- `tool.call` / `tool.result`（Slice 8 起通用；Slice 10 两个新工具复用）
- `content.delta type=card`（Slice 9 起通用；Slice 10 `ad_hoc_practice_launch_card` 走此通道一次性 emit，**不**用两阶段 patch，因为 alignment 在 service 层算好才 emit）
- `card.update`（Slice 1 起通用，本 slice 不用）

### 4.2 卡事件时序

```
LLM round 1: classify_ad_hoc_intent
  → SSE: tool.call → tool.result (intent_type='practice_topic', point_ids_detected=['ds.tree.bptree'])
LLM round 2: search_questions_by_point(point_id='ds.tree.bptree')
  → SSE: tool.call → tool.result (candidates=[{question_uid, point_ids, answer_type}, ...])
LLM round 3: create_ad_hoc_practice_session(
    point_ids=['ds.tree.bptree'],
    question_uids=['Q_042','Q_157','Q_988'],
    ad_hoc_intent_id=<intent_id_from_round1>,
    source='inline_ad_hoc'
  )
  → SSE: tool.call
  → (事务内) INSERT thread / session / LA
  → (事务 commit 后) SSE: content.delta type=card (ad_hoc_practice_launch_card state='active')
  → SSE: tool.result (practice_thread_id, practice_session_id, card_id)
LLM round 4: tool_choice='none' 兜底，LLM 出一段总结文本
```

### 4.3 错误码

新工具错误码：

| 工具 | code | 触发 | 行为 |
|---|---|---|---|
| `search_questions_by_point` | `unknown_point_id` | `point_id` 不在 syllabus | LLM 反问用户 |
| `search_questions_by_point` | `no_candidates` | 题库无 ≥ 1 题符合 filter | 非错误，返 `{"candidates":[]}`，由 LLM 决定是否调 create |
| `create_ad_hoc_practice_session` | `insufficient_questions` | 可用候选 < `ad_hoc_practice_min_questions` | LLM 告知用户"该知识点题目不足" |
| `create_ad_hoc_practice_session` | `ad_hoc_session_in_progress` | partial unique 冲突 | 返 `{existing_practice_thread_id, existing_practice_session_id}`；LLM 告知"你还有未完成的计划外练习" |
| `create_ad_hoc_practice_session` | `invalid_ad_hoc_intent_id` | `ad_hoc_intent_id` 不存在或非本用户 | LLM 兜底回复 |
| `create_ad_hoc_practice_session` | `unknown_point_id` | 任一 pointId 不在 syllabus | LLM 反问 |

通用错误（Slice 8 / 9 已定）：`tool_timeout` / `tool_failed` / `validation_error` 继续适用。

---

## 5. Tool 设计

### 5.1 `search_questions_by_point`（只读）

**位置：** `apps/agent/app/services/tools/search_questions_by_point.py`

**注册：**
```python
@register_tool(
    name="search_questions_by_point",
    schema=SearchQuestionsByPointArgs,
    description="Query the 408 question bank by knowledge point id. Returns up to 30 single-choice candidates with metadata. Use before create_ad_hoc_practice_session to let the LLM pick question_uids.",
    is_side_effect=False,
    timeout_seconds=8.0,
)
def execute(db: Session, *, caller_user_id: int, arguments: dict, tool_context: ToolContext) -> dict:
    ...
```

**参数 schema（Pydantic）：**
```python
class SearchQuestionsByPointArgs(BaseModel):
    point_id: str = Field(..., description="syllabus 中的 point_id（如 'ds.tree.bptree'）")
    desired_count: int = Field(10, ge=1, le=30)
    exclude_question_uids: list[str] = Field(default_factory=list, max_length=100)
```

**返回形状：**
```json
{
  "point_id": "ds.tree.bptree",
  "point_name": "B+ 树",
  "subject": "data_structure",
  "candidates": [
    {"question_uid": "Q_0042", "point_ids": ["ds.tree.bptree","ds.tree.btree"], "answer_type": "single_choice", "score": 2},
    ...
  ],
  "total": 27
}
```

**内部逻辑：**
1. 校验 `point_id` ∈ `syllabus_service.load_syllabus()`；否则 `unknown_point_id`
2. 调 `practice_selection.select_questions_by_points(db, point_ids=[point_id], limit=min(desired_count*3, 30), exclude_question_uids=arguments.exclude_question_uids)`（返最多 30 条，filter `answer_type='single_choice'`）
3. `syllabus_service.point_metadata(point_id)` 取 `point_name` / `subject`
4. candidate 列表按 `question_uid` ASC 稳定排序（幂等）
5. 返上面形状；`total = len(candidates_all_before_slice)`

### 5.2 `create_ad_hoc_practice_session`（副作用 · 跨 thread）

**位置：** `apps/agent/app/services/tools/create_ad_hoc_practice_session.py`

**注册：**
```python
@register_tool(
    name="create_ad_hoc_practice_session",
    schema=CreateAdHocPracticeSessionArgs,
    description="Create a new practice thread + practice_session (origin='ad_hoc_topic') for the given knowledge points. Also writes a LearningActivity and emits ad_hoc_practice_launch_card to the current inline thread. Prefer calling search_questions_by_point first to populate question_uids; if omitted, this tool auto-selects from the question bank.",
    is_side_effect=True,
    timeout_seconds=12.0,
)
def execute(
    db: Session,
    *,
    caller_user_id: int,
    arguments: dict,
    tool_context: ToolContext,
    emit_card_part: Callable[[dict], None],
) -> dict:
    ...
```

**参数 schema：**
```python
class CreateAdHocPracticeSessionArgs(BaseModel):
    point_ids: list[str] = Field(..., min_length=1, max_length=5)
    ad_hoc_intent_id: int = Field(..., description="来自 classify_ad_hoc_intent tool_result")
    desired_count: int = Field(3, ge=3, le=10)
    question_uids: list[str] | None = Field(None, max_length=10)
    source: Literal["inline_ad_hoc", "concept_card"] = "inline_ad_hoc"
    concept_card_id: str | None = None
```

**返回形状：**
```json
{
  "practice_thread_id": "a7f3...-uuid",
  "practice_session_id": 1234,
  "ad_hoc_practice_launch_card_id": "card_abc123",
  "question_count": 3,
  "point_names": ["B+ 树"],
  "alignment": "aligned"
}
```

**内部逻辑**（详见 §6.2 / §6.5）：

1. 校验 `ad_hoc_intent_id` 存在且属当前 user（否则 `invalid_ad_hoc_intent_id`）
2. 校验所有 `point_ids` ∈ syllabus
3. `alignment = compute_alignment(db, user_id=caller_user_id, point_ids=arguments.point_ids)`
4. 若 `question_uids` 为空 → `select_questions_by_points(limit=desired_count)` 自取
5. 若候选 < `ad_hoc_practice_min_questions` → `insufficient_questions`
6. `begin_nested` SAVEPOINT 打开 → 调 `practice_service.create_ad_hoc_practice_session_core(...)` → 拿 `(thread, session, learning_activity)`
7. 若 IntegrityError（partial unique 冲突）→ rollback SAVEPOINT → 查已有 in_progress ad-hoc session → 返 `ad_hoc_session_in_progress`
8. SAVEPOINT 释放（但**事务总提交**由 `_execute_tool_call` 外层决定；因本工具独占 SAVEPOINT，实际上等效于 commit）
9. 构造 `ad_hoc_practice_launch_card` dict（alignment 已就位，无 pending 态）
10. 调 `emit_card_part(card_dict)`（emit 在 SAVEPOINT 提交**之后**，tool_result 返回**之前**；见 §6.5 顺序讨论）
11. 返结果；`tool_context.side_effects.extend([...])`（S10-J 列的四类）

### 5.3 LLM 编排流程（home_orchestrator.md v1.3 新增段）

```text
【ad-hoc 刷题流】
用户说"刷题 / 做几道题 / 练一下 X / 测一下" 时：
1) 调 classify_ad_hoc_intent 拿分类；
2) 若 intent_type='practice_topic'：
   a) 若 point_ids_detected 非空：调 search_questions_by_point 看候选（每个 pointId 一次，最多 3 个 pointId）；
   b) 根据候选数量与用户请求的题数，自选 3-10 个 question_uid；
   c) 调 create_ad_hoc_practice_session(point_ids=[...], question_uids=[...], ad_hoc_intent_id=<from step 1>, source='inline_ad_hoc')；
   d) 工具成功后你会看到卡已 emit；简短一句话收尾（"已创建练习，点卡片开始"），**不要**复述题目；
3) 若 intent_type='out_of_scope' / confidence < 0.7：不调后续工具，自然语言回复。

【concept 卡按钮路径】
用户点 concept_explanation_card 的"刷 3 题巩固"按钮时，系统直接触发 create_ad_hoc_practice_session，
不经过 LLM；你不会在此时看到任何 tool 调用。
```

---

## 6. Service / Runtime 实现要点

### 6.1 `practice_selection.select_questions_by_points`（新公开 API）

提炼自 `_point_pool`；保留后者为内部调用兼容：

```python
def select_questions_by_points(
    db: Session,
    *,
    point_ids: list[str],
    limit: int = 30,
    exclude_question_uids: list[str] | None = None,
) -> list[Question]:
    """Ad-hoc 选题：返 <= limit 条 single_choice Question，按 question_uid 稳定升序。

    Args:
        point_ids: syllabus point_id 列表；match 规则 = Question.point_ids 中至少包含一个。
        limit: 截断上限（默认 30）。
        exclude_question_uids: 排除已做过/不想重复的 question_uid。
    """
    dialect = db.bind.dialect.name
    base_q = select(Question).where(Question.answer_type == "single_choice")
    # PG: Question.point_ids.op("?|")(array(point_ids))
    # SQLite: json_each(Question.point_ids) 展开后 IN point_ids
    ...
    if exclude_question_uids:
        base_q = base_q.where(Question.question_uid.notin_(exclude_question_uids))
    base_q = base_q.order_by(Question.question_uid.asc()).limit(limit)
    return list(db.scalars(base_q))
```

`_point_pool` 改为 thin wrapper 调用新 API，保持既有 behavior。

### 6.2 `practice_service.create_ad_hoc_practice_session_core`

```python
def create_ad_hoc_practice_session_core(
    db: Session,
    *,
    user_id: int,
    ad_hoc_intent_id: int,
    point_ids: list[str],
    preselected_question_uids: list[str] | None,
    source: Literal["inline_ad_hoc", "concept_card"],
    concept_card_id: str | None = None,
    parent_thread_id: uuid.UUID,  # = home inline thread
) -> tuple[Thread, PracticeSession, LearningActivity]:
    """新建 practice thread + session + LA；同事务。由 create_ad_hoc_practice_session 工具调。"""

    # 1) 选题（若 preselected 为空）
    if preselected_question_uids:
        questions = _load_questions_by_uids(db, preselected_question_uids, require_single_choice=True)
    else:
        questions = select_questions_by_points(
            db, point_ids=point_ids, limit=settings.ad_hoc_practice_desired_count_default
        )
    if len(questions) < settings.ad_hoc_practice_min_questions:
        raise InsufficientQuestionsError(point_ids=point_ids, available=len(questions))

    # 2) alignment
    alignment = compute_alignment(db, user_id=user_id, point_ids=point_ids)

    # 3) 新建 practice thread（kind='practice'，parent=home_thread_id）
    thread = Thread(
        id=uuid.uuid4(),
        user_id=user_id,
        kind="practice",
        parent_thread_id=parent_thread_id,
        status="active",
        created_at=utcnow(),
    )
    db.add(thread)
    db.flush()

    # 4) INSERT practice_session（SAVEPOINT 内）
    session = PracticeSession(
        user_id=user_id,
        thread_id=thread.id,
        plan_task_id=None,
        origin="ad_hoc_topic",
        ad_hoc_intent_id=ad_hoc_intent_id,
        section=None,
        mode="practice",
        total_questions=len(questions),
        strategy_json={
            "strategy": "ad_hoc_topic",
            "source": source,
            "source_intent_id": ad_hoc_intent_id,
            "source_point_ids": point_ids,
            "concept_card_id": concept_card_id,
            "question_uids": [q.question_uid for q in questions],
        },
        status="in_progress",
    )
    db.add(session)
    try:
        db.flush()  # 触 partial unique
    except IntegrityError as e:
        raise AdHocSessionInProgressError() from e

    # 5) 写 LearningActivity（此处只写，不判 alignment；alignment 已算出）
    la = LearningActivity(
        user_id=user_id,
        type="practice_session",
        ref_type="practice_session",
        ref_id=session.id,
        point_ids=point_ids,
        alignment=alignment,
        ad_hoc_intent_id=ad_hoc_intent_id,
        created_at=utcnow(),
    )
    db.add(la)
    db.flush()

    return thread, session, la
```

### 6.3 `_finish_session` 分支

Slice 4 原逻辑：
```python
# 原：写 LA 时固定 ref_type='plan_task', alignment='aligned'
```

Slice 10 改为：
```python
if session.origin == "ad_hoc_topic":
    # ad-hoc session：alignment 来自创建时写入的 LA（不重复写同一 session 的 LA）
    # 完成动作本身复用同一 session 的 LA（刷新其 completion metadata 即可）
    # ↑ 决策：ad-hoc session 只在创建时写 1 条 LA，不在 finish 时再写第 2 条，
    #   避免"一次 ad-hoc 练习产生两条 practice_session type 的 LA"
    return  # 或只更新既有 LA 的 completed_at 字段（扩 LA schema 的 optional 字段，见 S10-A 不扩展）
else:
    # plan_aligned：保持 Slice 4 原逻辑（写 LA type='practice_session', ref_type='plan_task'）
    ...
```

**决策锁定：** ad-hoc session 的 LA **只在 session 创建时写一条**（表达"用户开启了一次 ad-hoc 练习"）；finish 时**不**再写。这与 plan-driven session"finish 时写"口径不同，但符合 Journey #12 "ad-hoc 证据一次性记录"的语义。trade-off：复盘卡聚合"今日学习证据"时，ad-hoc 未完成的 session 也会被计入（用户开了就算），视为**接受**；Slice 11 复盘融合时再视情况扩"只统计 status='completed'"口径。

### 6.4 prompt 升 v1.3

[apps/agent/app/prompts/home_orchestrator.md](../../../../apps/agent/app/prompts/home_orchestrator.md)：

- frontmatter `version: 1.3`
- 保留 v1.2 所有段（concept 学习引导）
- 新增"ad-hoc 刷题流"段（见 §5.3 正文）
- 工具列表更新：追加 `search_questions_by_point` / `create_ad_hoc_practice_session` 的简要行

### 6.5 事务 / emit 顺序讨论（接 Slice 9 §13 "卡可见但未落库"风险）

Slice 9 的 `fetch_concept_explanation` 因为**先** emit 卡（`alignment='pending'`）**再** write，需要两阶段 patch。Slice 10 不走这条路：

**Slice 10 顺序：**
1. SAVEPOINT 开
2. service 内 INSERT thread / session / LA
3. SAVEPOINT release（等效 commit 该批写入）
4. `emit_card_part(card)`（此时 DB 已落，卡 payload 直接带真实 alignment）
5. 工具返 `tool_result`

**理由：** ad-hoc practice 创建时 alignment 就可算出（不依赖未来任何写入），且卡本身承载的 ID（practice_thread_id / practice_session_id）必须等 DB 落库后才能知道——不存在 Slice 9 "先 emit 后写"的时序理由。一次性 emit 更简单，无需 patch。

**风险：** emit 之后工具函数若因 bug 抛异常，SAVEPOINT 不回滚（已 release），但整个外层事务（`_execute_tool_call` 管控）会 rollback——此时卡已 emit 到前端但 DB 反而回滚。Slice 10 接受"emit 发生在 service commit 后 / tool return 前"作为一个**小窗**；该窗只覆盖"构造 card dict → 发 SSE event"这几行纯内存代码，异常面窄。若要更稳可把 emit 放到 `_execute_tool_call` 的 `after_commit` 回调，Slice 10 **不做**（保持 emit 在工具内，与 Slice 9 一致）。

### 6.6 concept 卡 handler

**位置：** `apps/agent/app/services/handlers/concept_explanation_card.py`

```python
class ConceptExplanationCardPracticeWithConceptHandler(CardActionHandler):
    action = "concept_explanation_card.practice_with_concept"

    def handle(self, db, *, user_id, card_id, payload, idempotency_key) -> dict:
        # 1) 5min idempotency_keys 缓存查（若命中直接返上次结果）
        cached = idempotency_lookup(db, key=idempotency_key, user_id=user_id)
        if cached: return cached

        # 2) 24h 幂等：同 (user_id, card_id) 今日是否已建 session
        existing = db.scalar(
            select(PracticeSession).where(
                PracticeSession.user_id == user_id,
                PracticeSession.strategy_json["concept_card_id"].as_string() == card_id,
                PracticeSession.created_at >= utcnow() - timedelta(hours=24),
            ).order_by(PracticeSession.created_at.desc()).limit(1)
        )
        if existing:
            return {
                "practice_thread_id": str(existing.thread_id),
                "practice_session_id": existing.id,
                "reused": True,
            }

        # 3) 从 concept card 取 point_id（concept card payload 里有）
        concept_card = load_card(db, card_id)
        point_id = concept_card.payload["point_id"]

        # 4) 找对应 ad_hoc_intent（concept card 创建时的 fetch_concept_explanation round 一定来自某 intent）
        #    如果找不到（比如 concept 是用户直接点别的 card 触发），则本地创建一条占位 intent：
        ad_hoc_intent = _ensure_ad_hoc_intent_for_concept_card(db, user_id, card_id, point_id)

        # 5) 调 service core
        thread, session, la = create_ad_hoc_practice_session_core(
            db, user_id=user_id, ad_hoc_intent_id=ad_hoc_intent.id,
            point_ids=[point_id], preselected_question_uids=None,
            source="concept_card", concept_card_id=card_id,
            parent_thread_id=<user's current home inline thread or concept_card's origin thread>,
        )
        return {
            "practice_thread_id": str(thread.id),
            "practice_session_id": session.id,
            "reused": False,
        }
```

**关键点：**

- handler 走 `POST /cards/action`（Slice 2 已定），**不**走 inline tool-calling 通道；因此**不** emit `ad_hoc_practice_launch_card`（用户已经在 concept 卡上下文，直接跳转比再出一张卡更简洁）
- response 里 `practice_thread_id` 由前端 `router.push` 处理
- 幂等窗口 = 24h；跨天视为新 session

---

## 7. 前端架构

### 7.1 `AdHocPracticeLaunchCard.vue`

```vue
<template>
  <div class="ad-hoc-practice-launch-card">
    <header>
      <Badge :variant="alignmentVariant">{{ alignmentLabel }}</Badge>
      <h3>计划外练习</h3>
    </header>
    <section class="points">
      <Chip v-for="name in payload.point_names" :key="name">{{ name }}</Chip>
    </section>
    <section class="meta">
      <span>{{ payload.question_count }} 题 · 约 {{ payload.est_minutes }} 分钟</span>
    </section>
    <footer>
      <Button @click="onStart" :disabled="card.state !== 'active'">开始练习</Button>
    </footer>
  </div>
</template>

<script setup>
const props = defineProps({ card: Object });
const router = useRouter();
function onStart() {
  router.push(`/agent/practice/${props.card.payload.practice_thread_id}`);
}
const alignmentVariant = computed(() =>
  ({ aligned: 'positive', ad_hoc_nearby: 'neutral', ad_hoc_far: 'warning' })[props.card.payload.alignment]
);
const alignmentLabel = computed(() =>
  ({ aligned: '计划内', ad_hoc_nearby: '同科邻近', ad_hoc_far: '跨科' })[props.card.payload.alignment]
);
</script>
```

### 7.2 `ConceptExplanationCard.vue` 解锁改动

- 第 40-48 行：`:disabled="action.disabled"` 保持 binding（Slice 9 已如此写）；由于 card builder 改 disabled=False，前端**无需改 JS**，只改 backend card 生成即可
- `@click` handler：原占位不触发，改为调 `submitAction({action:'practice_with_concept', card_id, payload:{}})`
- response 回 `{practice_thread_id, reused}` → `router.push(/agent/practice/<id>)`；若 `reused=true` 顶部 toast「已恢复上次的计划外练习」

### 7.3 `AgentPracticeView` "计划外练习" badge

practice view 加载 `session` 详情（Slice 4 已有 `/agent/practice/sessions/:id` 或等价 API）时，若 `session.origin==='ad_hoc_topic'` → header 显示灰底 chip「计划外练习」。

实现位置：[apps/web/src/views/agent/AgentPracticeView.vue](../../../../apps/web/src/views/agent/AgentPracticeView.vue)（或等价），从 `useAgentPracticeStore` 的 `session` 读。

### 7.4 registry 注册

[apps/web/src/components/agent/cards/registry.js](../../../../apps/web/src/components/agent/cards/registry.js)：

```js
import AdHocPracticeLaunchCard from './AdHocPracticeLaunchCard.vue';

export const cardRegistry = {
  ...existing,
  ad_hoc_practice_launch_card: AdHocPracticeLaunchCard,
};
```

---

## 8. 配置新增

[apps/agent/app/core/config.py](../../../../apps/agent/app/core/config.py)：

```python
# Slice 10 Ad-hoc Practice
search_questions_by_point_max_results: int = 30
search_questions_by_point_tool_timeout_seconds: float = 8.0
ad_hoc_practice_desired_count_default: int = 3
ad_hoc_practice_desired_count_max: int = 10
ad_hoc_practice_min_questions: int = 3
create_ad_hoc_practice_session_tool_timeout_seconds: float = 12.0
concept_card_practice_idempotency_window_hours: int = 24
```

`.env.example` 若需对应 env var 只追加少量（大部分使用代码默认常量，不加 env）。

---

## 9. 文件清单

### 新增

| 路径 | 用途 |
|---|---|
| `apps/agent/alembic/versions/0008_slice10_ad_hoc_practice.py` | 迁移 |
| `apps/agent/app/services/tools/search_questions_by_point.py` | 只读工具 |
| `apps/agent/app/services/tools/create_ad_hoc_practice_session.py` | 跨 thread 副作用工具 |
| `apps/agent/app/cards/ad_hoc_practice_launch_card.py` | 卡 builder |
| `apps/agent/app/services/handlers/concept_explanation_card.py` | concept 卡 action handler |
| `apps/agent/tests/test_ad_hoc_practice_slice10.py` | 后端测试 |
| `docs/kaoyan-agent/protocol/card_schemas/ad_hoc_practice_launch_card.schema.json` | 卡协议 |
| `apps/web/src/components/agent/cards/AdHocPracticeLaunchCard.vue` | 前端卡 |
| `apps/web/tests/unit/components/agent/AdHocPracticeLaunchCard.spec.js` | 前端单测 |
| `apps/web/tests/slice10-ad-hoc-practice.edge.spec.js` | Playwright |

### 修改

| 路径 | 变更 |
|---|---|
| `apps/agent/app/services/tools/__init__.py` | 追加 2 个 import |
| `apps/agent/app/services/practice_selection.py` | 提炼 `select_questions_by_points` 公开 API；`_point_pool` 改 wrapper |
| `apps/agent/app/services/practice_service.py` | 新增 `create_ad_hoc_practice_session_core`；`_finish_session` 加 origin 分支 |
| `apps/agent/app/services/handlers/__init__.py` | 注册新 handler |
| `apps/agent/app/models/practice_session.py` | 加 `origin` / `ad_hoc_intent_id` / `ad_hoc_intent` relationship |
| `apps/agent/app/cards/concept_explanation_card.py` | `practice_with_concept.disabled=False` + 删 unlock_reason |
| `apps/agent/app/prompts/home_orchestrator.md` | v1.2 → v1.3 |
| `apps/agent/app/core/config.py` | Slice 10 常量 |
| `docs/kaoyan-agent/protocol/card_schemas/concept_explanation.schema.json` | `practice_with_concept.disabled` schema 宽松化 |
| `apps/web/src/components/agent/cards/registry.js` | 注册 ad_hoc_practice_launch_card |
| `apps/web/src/components/agent/cards/ConceptExplanationCard.vue` | 按钮 click handler 调 submitAction + router push |
| `apps/web/src/views/agent/AgentPracticeView.vue` | origin badge |
| `docs/kaoyan-agent/implementation/kaoyan_agent_slice_plan.md` | 翻 Slice 10 为"已完成"（由 Slice 10 最终 PR 做） |

### 不动

- `apps/agent/app/services/inline/tool_runner.py` / `events.py`（Slice 9 已够用）
- `apps/agent/app/services/inline_service.py`（Slice 9 已拆；本 slice 不再碰）
- `apps/agent/app/services/alignment_service.py` / `syllabus_service.py` / `concept_service.py`（复用）
- Slice 4 `PracticeQuestionSubmitHandler` / PracticeSummaryCard / 错题入本链路
- `useAgentPracticeStore` / `/agent/practice/:threadId` 路由配置

---

## 10. 提交序列（推荐 PR 分片）

单个 sub-branch `feature/kaoyan-agent-slice-10`，但建议 commit 分 4 片，便于 review：

| 提交 | 范围 | 回滚粒度 |
|---|---|---|
| **C1** 数据地基 | 0008 迁移 + `PracticeSession` ORM 改动 + `select_questions_by_points` 公开化 + 单元测试覆盖迁移 up/down + 公开 API | 独立可回滚；不影响 Slice 4 |
| **C2** 只读工具 | `search_questions_by_point` 工具 + 注册 + 测试（unknown_point_id / 0 候选 / exclude_question_uids / timeout）| 独立；LLM 即使先看到此工具也不会破坏流程 |
| **C3** 副作用工具 + 卡 + service core | `create_ad_hoc_practice_session_core` + 工具 + `ad_hoc_practice_launch_card` builder + schema + `_finish_session` 分支 + prompt v1.3 + 后端测试（6 场景）| 主逻辑；需与 C1 / C2 串联运行 |
| **C4** 前端 + concept 按钮 + Playwright | `AdHocPracticeLaunchCard.vue` + registry + `ConceptExplanationCard` 解锁 + concept handler + `practice_view` badge + Playwright edge spec + docs 最终翻状态 | 最外层；独立验证 UI |

---

## 11. 并发 / 幂等矩阵

| 场景 | 约束 | 行为 |
|---|---|---|
| 同 user 已有 in_progress ad-hoc session，LLM 再调 `create_ad_hoc_practice_session` | `uq_ps_user_ad_hoc_in_progress` | IntegrityError → `tool_result.error={code:'ad_hoc_session_in_progress', existing_...}` |
| 同 user 已有 in_progress plan-driven session + 调 `create_ad_hoc_practice_session` | **不冲突**（两条 partial unique 互不相交）| 成功；两 session 并存，各自 thread |
| LLM 同一 round 连续调 `create_ad_hoc_practice_session` 两次（buggy LLM）| 第二次触 partial unique | 第二次返 error；第一次返成功；LLM 收到 error 自然兜底 |
| concept 卡按钮 24h 内重复点 | `idempotency_keys` 5min + `(user_id, concept_card_id, day)` 24h 双查 | 返已建 session；不创建 |
| concept 卡按钮跨天点 | 上个 session `created_at < 24h ago` | 视为新 intent，创建新 session（旧 session 仍在 / 仍 in_progress 则触 partial unique → 冲突；此时 response 返 reused=true + existing_session） |
| ad-hoc session 创建后用户关闭 tab / 不做题 | `status='in_progress'` 挂起 | 下次登录 in_progress ad-hoc session 仍存在；新 ad-hoc 触 partial unique；需要手动 abort（不在 Slice 10 实现） |
| classify 返 `practice_topic` 但 `point_ids_detected=[]` | LLM 层应反问；若 LLM 傻傻传 `point_ids=[]` 到 create | Pydantic validation (`min_length=1`) 拒绝 → `validation_error` |

**手动 abort 能力：** 超时/挂起会话的 abort/cleanup 不在 Slice 10 范围；若需要，走 DB 层手动 `UPDATE status='aborted'`；用户侧 UI 不提供 abort 按钮（延后）。

---

## 12. 验收脚本（PR merge gate）

| # | 操作 | 预期 |
|---|---|---|
| 0 | `cd apps/agent && alembic upgrade head` | head = `0008_slice10_ad_hoc_practice`；`practice_sessions.origin` / `ad_hoc_intent_id` 列存在；`uq_ps_user_ad_hoc_in_progress` partial unique 生效；`ck_practice_sessions_adhoc_has_intent` CHECK 生效 |
| 1 | 登录用户已完成 Slice 3 onboarding；今日计划含 `ds.tree.bptree` plan_task；home-origin inline 输入 "刷 3 题 B+ 树" | SSE：`tool.call classify_ad_hoc_intent → tool.result {intent_type:'practice_topic', point_ids_detected:['ds.tree.bptree'], confidence ≥ 0.7}` → `tool.call search_questions_by_point(point_id='ds.tree.bptree') → tool.result {candidates:[...], total: N}` → `tool.call create_ad_hoc_practice_session` → **`content.delta type=card ad_hoc_practice_launch_card`**（payload `practice_thread_id / practice_session_id / point_ids / alignment='aligned' / source='inline_ad_hoc'`）→ `tool.result {practice_thread_id,...}` → 文本收尾 |
| 2 | DB 断言 | 1 条 `threads(kind='practice', parent_thread_id=<home.id>)`；1 条 `practice_sessions(origin='ad_hoc_topic', plan_task_id=NULL, ad_hoc_intent_id NOT NULL, strategy_json->>'strategy'='ad_hoc_topic', status='in_progress')`；1 条 `learning_activities(type='practice_session', alignment='aligned', ad_hoc_intent_id NOT NULL, ref_type='practice_session')`；**不**在 `ad_hoc_intents` 再插新行（复用 classify 的那条） |
| 3 | 点 `ad_hoc_practice_launch_card` 的 "开始练习" | 路由跳到 `/agent/practice/<id>`；Slice 4 `PracticeQuestionCard` 正常加载；题目数 = 3；submit 流程全绿 |
| 4 | 10 题全做完 | Slice 4 finish 链路触；`practice_sessions.status='completed'`；**不新增** `learning_activities` 行（§6.3 决策）；错题入 `public.wrong_book_items` |
| 5 | 跨科 query "讲讲 TCP 拥塞然后做 3 题" → 或直接 "刷 3 题 TCP 拥塞控制" | `classify` 返 `practice_topic` + `point_ids=['cn.transport.congestion']`；alignment='ad_hoc_far'；卡 payload alignment chip 显红色；DB LA alignment='ad_hoc_far' |
| 6 | 同科目跨章 "刷 3 题红黑树"（假设今日计划是 DS 其它章节）| alignment='ad_hoc_nearby'；chip 黄色 |
| 7 | 冷门 pointId（题库 < 3 题）| `tool.result create_ad_hoc_practice_session.error={code:'insufficient_questions'}`；无 thread / session / LA 写入；LLM 自然兜底 |
| 8 | 并发：已有 in_progress ad-hoc session 状态下再提 "刷题 X" | 第二次 `create` 返 `ad_hoc_session_in_progress`；`existing_practice_thread_id` 指向上一个；LLM 告知"还有未完成的计划外练习" |
| 9 | Slice 9 concept 卡按钮路径 | 从 Slice 9 生成的 concept 卡点 "刷 3 题巩固" → `POST /cards/action` → response `{practice_thread_id, reused:false}` → 前端 router push；DB 1 条 `practice_sessions(origin='ad_hoc_topic', strategy_json->>'source'='concept_card', strategy_json->>'concept_card_id'=<card_id>)`；**不** emit `ad_hoc_practice_launch_card`（concept 路径不出卡）；1 条新 LA |
| 10 | concept 按钮 24h 幂等 | 同 concept card 再点 → response `{practice_thread_id:<same>, reused:true}`；DB 不新增 session |
| 11 | concept 按钮跨天 | mock 时间 +25h → 再点 → 若旧 session 已 completed 则成功新建；若仍 in_progress 则触 partial unique → response `{reused:true, existing_session_id=<old>}` |
| 12 | `messages.meta.tool_rounds[].side_effects` 断言 | assistant message 的 `meta.tool_rounds` 中 `create_ad_hoc_practice_session` 那一项 `side_effects` 包含 `["practice_thread_created:<tid>","practice_session_created:<sid>","learning_activity_written:<la_id>","ad_hoc_practice_launch_card_emitted:<cid>"]` |
| 13 | `AGENT_FORCE_ACTION_ERROR=tool:create_ad_hoc_practice_session.fail` | `tool_result.error={code:'tool_failed'}`；SAVEPOINT 回滚；DB 无 thread / session / LA 新行；卡**不** emit（因 emit 在 service commit 后；service 抛异常时未到 emit 步）；LLM 兜底文本 |
| 14 | `TOOL_EXECUTION_TIMEOUT_SECONDS=1` + mock `select_questions_by_points` 模拟 `pg_sleep(3)` | `tool_timeout` error；连接泄漏断言（Slice 9 §11 脚本）通过（pg_stat_activity ± 1） |
| 15 | Slice 4 回归 | 点 `plan_card` 上 practice task → Slice 4 plan-driven 主链路全绿；`practice_sessions` 新行 `origin='plan_aligned'`（default 生效）；三档策略仍可选 |
| 16 | Slice 9 回归 | learn_concept 主链路（讲讲 B+ 树）全绿；concept 卡正常出；alignment 两阶段 patch 正常 |
| 17 | 全量回归 | `pytest apps/agent/tests -q` 全绿（含 Slice 1-9 所有测试）；`apps/web npm run test:unit && npm run build` 全绿；Playwright `slice10-ad-hoc-practice.edge.spec.js` 端到端绿 |

---

## 13. 已知风险 & 决策

| 风险 | 缓解 |
|---|---|
| LLM 跳过 `search_questions_by_point` 直接调 `create_ad_hoc_practice_session(question_uids=[...])` 乱写 question_uid | `create` 工具内 `_load_questions_by_uids(require_single_choice=True)` 兜底验证；非法 uid / 非 single_choice → `validation_error`；LLM 收到后会回退 |
| LLM 把 `ad_hoc_intent_id` 写错数字（比如用了别人的 intent_id） | 工具内 `select AdHocIntent where id=... and user_id=caller_user_id`；不匹配 → `invalid_ad_hoc_intent_id` |
| `point_ids` 数组太长（LLM 想一次练 5 个知识点）| Pydantic `max_length=5`；超了 → validation_error |
| 并发 2 个请求 同时 create ad-hoc session | partial unique 挡；第二个拿到 `ad_hoc_session_in_progress` |
| concept 卡幂等窗口内，旧 session 已 completed 但用户仍想重刷 | 24h 内 completed 状态下按 `reused=true` 返旧 session——行为一致；用户可去 practice view 看到 completed 态；不重新出题（trade-off：防刷题 spam；Slice 10 接受） |
| ad-hoc session 永远 in_progress（用户不做也不关）| 不阻碍（只阻碍再开新 ad-hoc）；不做自动 abort；独立 cleanup slice 再补 |
| search 工具返 0 候选 → LLM 仍调 create | `create` 内 `insufficient_questions` 兜底；双层防御 |
| LLM 选题 `question_uids` 里含重复 uid | Pydantic 去重（或服务内 `set()`）；实际题数 = len(set)；若去重后 < min 触 `insufficient_questions` |
| ad_hoc session 的 LA 只在 create 时写一条；若用户没做题就算有 LA | 接受；"开启即记录" 符合 Journey #12 "证据写入" 口径；复盘展示时可过滤 `status != 'completed'` 的 practice_session 类 LA（Slice 11 视情况实现） |
| `strategy_json` 的 `ad_hoc_topic` 形态没列进 validator | 后端 validator 增 `ad_hoc_topic` 分支；JSON schema 文件不更新（strategy_json 历来 free-form，MVP 接受） |
| concept 卡 handler 走 /cards/action 路径，tool_context / emit_card_part 不可用 | 故意设计；concept 路径不 emit launch card（用户已在卡上下文）；只返 `practice_thread_id` 供路由 |
| practice view 识别 `origin='ad_hoc_topic'` 时需要 /practice/sessions/:id 返回该字段 | Slice 4 session detail 已返 `strategy_json`；追加 `origin` 字段；前端读即可 |
| Slice 4 plan-driven 行 default `origin='plan_aligned'`；server_default 保证新行；回填 UPDATE 保证旧行；但 SQLite 开发环境未启 migration head 可能漏 | 测试环境统一 `alembic upgrade head`；CI 绿即认可 |
| 用户在 practice view 内按"退出" / 关闭 tab → ad-hoc session 仍 in_progress | 同上；不阻碍 |
| LLM 一次调 create 传 `source='concept_card'` 但没传 `concept_card_id` | validator 不强制关联（concept 路径走 handler 路径，不走 tool 路径）；若 LLM 乱传仅记 strategy_json 内无关字段，不影响功能 |

---

## 14. Slice 10 明确不做

| 功能 | 延后 |
|---|---|
| `switch_plan` 分支 / `propose_plan_swap` / `apply_plan_swap` / `undo_plan_revision` / `plan_swap_confirm_card` / `study_plans.manual_override` / `plan_revisions` 表 | Slice 12 |
| `watch_lecture` 分支（依赖 Journey #3 数据连接器） | Journey #3 track |
| LLM 现场生题（题库不足时不兜底生成） | Post-MVP |
| 题目难度过滤 / 难度加权 / 用户水平适配 | `questions` 扩 difficulty 字段的独立 issue；Slice 10 接受不分档 |
| ad-hoc 练习支持多选 / 主观题 | Practice 增强 slice |
| ad-hoc session 完成后在 home inline thread 自动推"你刚做完 X"提示 | Slice 11 复盘融合 |
| 连续 5 次 `ad_hoc_far` 触发 replan 卡（A7）| Slice 11 |
| 首页"计划外练习"独立分组 UI（A9）| 独立 UI 补丁 |
| ad-hoc session 撤销 / abort UI | 独立 cleanup slice |
| 多 pointId 并行出多张 launch 卡 | v1.1 |
| concept 卡 `mark_helpful` 持久化 / 用户画像 | v1.1 |
| ad-hoc session 完成后的 `next_ad_hoc_suggestion`（Agent 主动建议下一个练）| Slice 20 主动性框架 |
| 题目按 mastery 加权选择（与 `user_knowledge_states` 结合）| Journey #5 扩展 |
| 同一 user 多个 ad-hoc session 并存（放开 partial unique） | v1.1（需 UI 有 tab 切换） |
| ad-hoc session 的 LA 在 finish 时 update `completed_at` 字段 | 等 LA schema 扩 `completed_at` 字段的独立 issue；MVP 只在 create 时写 |
| LLM 在 classify 前先问用户"要刷几题？要什么难度？"的 disambiguation 对话 | Post-MVP（靠 prompt 引导已足够） |

---

## 15. PR 描述模板

```
## Summary

Walking Skeleton Slice 10 (Web-first): Ad-hoc Practice (Journey #12 practice_topic branch)
— from a home-origin inline thread, the user says "刷 3 题 B+ 树" → classify_ad_hoc_intent
(Slice 9) → search_questions_by_point (new readonly tool querying public.questions by
point_id) → create_ad_hoc_practice_session (FIRST cross-thread side-effect tool: creates
a new practice thread + practice_session(origin='ad_hoc_topic', ad_hoc_intent_id=...)
+ writes LearningActivity + emits ad_hoc_practice_launch_card to the current inline
thread) → user clicks card → /agent/practice/<id> reuses Slice 4 flow unchanged.
Also connects Slice 9 concept_explanation_card.practice_with_concept button to the same
service (bypassing search, pointId already known). Other Journey #12 branches (switch_plan
/ watch_lecture) remain deferred; LLM-generated practice also deferred (question bank only).

apps/agent:
- Migration 0008 ad_hoc_practice: practice_sessions.origin + ad_hoc_intent_id + partial
  unique uq_ps_user_ad_hoc_in_progress + CHECK constraints
- practice_selection.select_questions_by_points: public API promoted from private _point_pool
- practice_service.create_ad_hoc_practice_session_core: new service entry (Slice 4
  plan-driven entry unchanged); _finish_session branches on origin
- 2 new tools registered: search_questions_by_point (readonly) / create_ad_hoc_practice_session
  (FIRST cross-thread side-effect tool; inherits Slice 9 §11 hardening)
- ConceptExplanationCardPracticeWithConceptHandler: concept_card.practice_with_concept
  action handler with 24h (user_id, concept_card_id) idempotency
- ad_hoc_practice_launch_card builder + schema
- prompts/home_orchestrator.md v1.3 (appends ad-hoc practice flow guidance)

apps/web:
- AdHocPracticeLaunchCard.vue + registry registration
- ConceptExplanationCard.vue: button unlocked; click → submitAction → router.push
- AgentPracticeView: wears a grey "计划外练习" badge when session.origin='ad_hoc_topic'

protocol:
- card_schemas/ad_hoc_practice_launch_card.schema.json (new)
- card_schemas/concept_explanation.schema.json: practice_with_concept.disabled relaxed

## Test plan
- [ ] alembic upgrade head → 0008; origin/ad_hoc_intent_id columns + partial unique +
      CHECK constraints enforced
- [ ] pytest apps/agent/tests -q green (test_ad_hoc_practice_slice10.py covering the
      17 scenarios in §12 + Slice 1–9 regressions)
- [ ] Home-origin inline "刷 3 题 B+ 树" → 3-tool chain; ad_hoc_practice_launch_card
      rendered; click → Slice 4 practice view loads with 3 questions; finish flow works
- [ ] Cross-subject query → alignment='ad_hoc_far'; cross-chapter same-subject →
      'ad_hoc_nearby'; in-plan point → 'aligned'
- [ ] insufficient_questions (cold pointId <3 questions) → tool error, no DB writes,
      LLM graceful fallback
- [ ] ad_hoc_session_in_progress (concurrent attempt) → partial unique blocks, returns
      existing session id
- [ ] Concept card button path: click → POST /cards/action → practice_thread_id response
      → router push; no launch card emitted; 1 new practice_session with
      strategy_json.source='concept_card'
- [ ] Concept card 24h idempotency: re-click same concept card → reused=true, no new row
- [ ] AGENT_FORCE_ACTION_ERROR=tool:create_ad_hoc_practice_session.fail → SAVEPOINT rolls
      back, no thread/session/LA inserted, no card emitted
- [ ] Side-effect hardening (inherited from Slice 9 §11): pg_sleep(3) with timeout=1 →
      tool_timeout; pg_stat_activity stable ±1
- [ ] apps/web unit + build green; Playwright slice10-ad-hoc-practice.edge.spec.js green
- [ ] Slice 4 plan-driven practice regression green; Slice 9 learn_concept regression green

## Rollback

`alembic downgrade 0007_slice9_adhoc_learning` — drops ad_hoc partial unique + CHECK
constraints + origin/ad_hoc_intent_id columns (Slice 1–9 features unaffected). Revert PR
removes 2 new tools from registry + ConceptExplanationCardPracticeWithConceptHandler;
concept card button falls back to disabled placeholder. ad_hoc_practice_launch_card
registry entry + frontend component removed; practice view badge revert trivial. Slice 4
plan-driven flow stays unchanged throughout.
```
