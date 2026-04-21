# Walking Skeleton — Slice 3：LLM + 完整 Onboarding（Web-first 版）

**锚决策：** [../decisions/web_first_pivot.md](../decisions/web_first_pivot.md)（2026-04-22 pivot）；[../decisions/walking_skeleton_plan.md](../decisions/walking_skeleton_plan.md) §Slice 3；[../decisions/journey_1_onboarding.md](../decisions/journey_1_onboarding.md)；[../decisions/journey_2_daily_first_open.md](../decisions/journey_2_daily_first_open.md)；[../decisions/agent_protocol_2_cards.md](../decisions/agent_protocol_2_cards.md)

**目标：** 新用户从 0 走到"有一份 14 天可执行计划"的端到端链路 — `onboarding_welcome` 进度条卡 → `self_assessment` 卡（Slice 2 已做）→ `diagnostic_test` 8 题卡 → `plan_card preview`（DeepSeek 生成）→ 用户 adopt → `study_plans.is_active=TRUE`；次日再访问 → `greeting` 卡（规则引擎，streak=1 + 3 条 bubbles）。

**前置：** `feature/kaoyan-agent` 含 Slice 1 / Slice 2 合入。本 Slice 在 sub-branch `feature/kaoyan-agent-slice-3` 开发。

---

## 0. 前置 — Slice 2 实际实现与 Slice 3 的接口

Slice 3 必须以 Slice 2 合入后的实际代码为基线，下面几个点是 Slice 3 落地时最容易踩坑的"Slice 2 现状":

| 项 | Slice 2 现状 | Slice 3 影响 |
|---|---|---|
| `execute_card_action` 路由 | [card_service._execute_uncached_card_action](../../../apps/agent/app/services/card_service.py) 硬编码 `if card_type != "self_assessment" or command.action_id != "submit"` | Slice 3 **必须**改成 handler registry（见 §6.1），否则加 3 种卡的 7 个 action 会让这行变成 7 路 if |
| `ensure_initial_home_messages` | [thread_service.ensure_initial_home_messages](../../../apps/agent/app/services/thread_service.py) 硬编码发 welcome text + self_assessment 卡，只看 `thread.last_event_seq > 0` 跳过 | Slice 3 改造成 stage-based dispatcher（见 §5），但保持"幂等 / 不重推"的外层语义 |
| `_execute_self_assessment_submit` 在 card_service 中 | 写死 handler 调用路径（`if settings.agent_force_action_error == ...`、`handle_self_assessment_submit(...)`），状态机 active→completed 也写死 | Slice 3 抽出通用 `CardActionHandler` 协议（见 §6.2），让每个 handler 自描述 `allowed_state / required_payload_schema / output_patch`，card_service 只负责公共流程（idempotency、card 定位、patch 落库、emit event） |
| 卡片 state 生命周期 | Slice 2 只用 `active` ↔ `completed` | Slice 3 启用 `pending`（LLM 流式）→ `active`（LLM 完成、用户可操作）→ `completed`（用户 adopt），见 §4.3 |
| SSE 推送模型 | "POST 200 后前端立即重连 SSE 带 `Last-Event-ID`"（hack，见 Slice 2 §6.4） | Slice 3 的 plan 生成是异步（LLM 耗时 5~30s），单靠重连无法解决"后端异步完成后主动推送"。**Slice 3 实现 DB short-polling SSE**（见 §11），不引入 in-memory pub-sub；单进程下满足 MVP |
| 卡片部分在 `messages.content` JSONB | Slice 2 的 `_patch_message_card` 已实现浅合并 JSONB 就地更新 | Slice 3 复用；不需要新的持久化机制 |
| `useAgentHomeStore.applyCardPatch` | Slice 2 已实现 `state / payload / actions / meta` 任意 patch | **前端 store 层 Slice 3 零改动**；只新增 3 个 renderer + 注册到 `cards/registry.js` |
| `idempotency_keys.action` 字段 | Slice 2 统一写 `"self_assessment.submit"` | Slice 3 的 `diagnostic_test.submit` / `plan_card.adopt` / `plan_card.regenerate` 都写各自的 `"<card_type>.<action_id>"` |

---

## 1. 产品口径（8 项决策 — P3/P4/P5 + S3-A~E）

| # | 决策 | 含义 |
|---|------|------|
| **P3** | **8 题诊断题单 = 预先 curate 的 seed JSON**（每科 2 题，全 single_choice，1 简单 + 1 中等） | 落在 `apps/agent/app/data/diagnostic_seed_408.json`，题目从 `public.questions` 挑选一次性写入；**不做在线随机抽题**（v1.1 再上） |
| **P4** | **计划生成范围 = 从用户 adopt 日起 14 天**（`valid_from=today`, `valid_to=today+13`） | 7 天展示不出学习弧线；到考试日让 LLM 生成 200+ 任务不可控；14 天 ≈ 20~30 task 是 LLM 可靠处理的区间 |
| **P5** | **Greeting 模板 = 固定 1 条**（填 streak / pinned refs / 3 条 bubbles） | 时段变种（早/中/晚）延后 v1.1；MVP 只需证明规则引擎跑通 |
| **S3-A** | **`study_goals` / `study_baselines` Slice 3 不落库**（默认值硬编码） | `exam_code="408"`，`target_exam_date="2026-12-19"`（2026 年全国硕士研究生入学统一考试日），`daily_minutes_weekday=60`，`daily_minutes_weekend=120`，`phase="first_pass"`。这两张表留给"目标设置卡"/"基线设置卡"未来 slice 承接 |
| **S3-B** | **不建 `onboarding_states` 表，从数据存在性派生 stage** | `has_self_assessment` / `has_diagnostic_completed` / `has_active_plan` 三个查询组合出 stage。单一事实源是业务数据本身，避免双写不一致（见 §5.2） |
| **S3-C** | **`onboarding_welcome` 是进度指示条而非欢迎文案**（Slice 2 的欢迎文案保留） | 一张 active 态、无 action 的卡片，payload 含 `steps[]` + `current_step`；stage 流转时后端 push `card.update` 把 `current_step` 往前推，`steps[i].status` 同步更新。到 `completed` stage 时 patch 为 `archived` 让前端隐藏 |
| **S3-D** | **diagnostic_test Slice 3 只做 `basic` phase 8 题**（不做 deep 15 题） | `diagnostic_test.schema.json` 的 `phase` 字段固定 `"basic"`；deep phase 延后 v1.1 |
| **S3-E** | **`user_knowledge_states` Slice 3 仅写"被诊断命中的 points"** | 未被 8 题覆盖的 points 不入表；`mastery_score` 公式见 §7.3。未覆盖 points 的初始化延后到"首次 practice_session"或 v1.1 |

---

## 2. 范围

**做：**

- 0003 迁移：7 张表（`diagnostic_tests` / `diagnostic_answers` / `study_plans` / `plan_tasks` / `user_knowledge_states` / `user_activity_streaks` / `plan_generations`）+ `learning_activities` 的 CHECK 补 `daily_open` / `plan_adoption` 两个 type 枚举
- 后端：
  - card_service 重构为 handler registry（先重构，再添加新 handler）
  - 4 个新 handler：`onboarding_welcome.acknowledge`（可选，见 S3-C）/ `diagnostic_test.submit` / `plan_card.adopt` / `plan_card.regenerate`
  - DeepSeek 封装：`services/deepseek.py`（httpx AsyncClient + 重试 + 降级）
  - LLM 计划生成：`services/llm_plan.py`（function calling + Pydantic 校验 + 日志入 `plan_generations`）
  - Prompt 文件：`app/prompts/plan_generate.md`（frontmatter `version: 1.0`，由 python frontmatter 解析器读）
  - 诊断题单加载器：`services/diagnostic_seed.py`（读 JSON + JOIN `public.questions` 取题面）
  - Onboarding stage 判定：`services/onboarding_service.py`（§5）
  - Greeting 规则引擎：`services/greeting_service.py`（streak + pinned refs + bubbles）
  - SSE 短轮询改造：`services/stream_service.py`（§11）
  - `ensure_initial_home_messages` 改造为 stage dispatcher
- 前端：
  - cards registry 新增 3 个 renderer：`OnboardingWelcomeCard.vue` / `DiagnosticTestCard.vue` / `PlanCard.vue` / `GreetingCard.vue`
  - pending 态 skeleton UI 新增（Slice 2 没用到）
  - 顶部 onboarding 进度条单独抽 `OnboardingProgressRail.vue` 组件
- 验收：§15 共 18 条 merge gate；覆盖 4 张卡的完整交互 + 降级路径 + 次日 greeting

**不做（明确推迟）：**

- `onboarding_states` 表（S3-B 派生替代）
- `study_goals` / `study_baselines` 表的数据写入（S3-A 硬编码）
- `agent_greetings` 表（Slice 3 greeting 不 LLM 化，不需要持久化上下文；Journey #2 D3 改用 LLM 时再建）
- `daily_open_events` 表（Slice 3 用更轻的方式：用 `user_activity_streaks.last_active_date` 判今日首次；`daily_open_events` 是 Journey #2 v1.1 精细化时才需要）
- Deep 诊断（15 题、parent_test_id 关联）
- Plan preview 的局部编辑（比如拖拽任务日期、调整时长）
- Plan 任务点击进入 practice/lecture 页面（Slice 4+ 承接）
- 章节级自评 / `chapter_id` 字段
- Greeting 的时段变种、情感连接（≥3 天断档加一句）
- 推荐气泡 P0~P4 完整规则（Slice 3 固定 3 条模板）
- Pinned Cards 规则引擎（Slice 3 pinned_cards_ref 留空数组）
- jsonschema 运行时校验（Slice 3 继续用 Pydantic 镜像 schema）
- 多进程部署 / Redis（SSE 短轮询 + 单进程内 task 队列）
- Plan 历史版本（regenerate 是 overwrite 当前 preview，不保留历史）
- LLM 流式渲染 plan（Slice 3 是"pending → (LLM 跑完) → active 整包替换"，不做 token-by-token 流）

---

## 3. 数据模型（新增 7 张表 + 1 处 ALTER）

### 3.1 迁移文件 `0003_slice3_onboarding_llm.py`

| 项 | 值 |
|---|---|
| revision | `0003_slice3_onboarding_llm` |
| down_revision | `'0002_slice2_card_round_trip'` |
| 范围 | 仅 `kaoyan_agent.*` schema（`public.*` 不动） |
| 操作 | 1) 7 张 `CREATE TABLE` 2) `ALTER learning_activities` 扩 `type` / `ref_type` 的 CHECK 加 `plan_adoption` |

### 3.2 `diagnostic_tests`

```python
class DiagnosticTest(Base):
    __tablename__ = "diagnostic_tests"
    __table_args__ = (
        CheckConstraint("level IN ('basic','deep')", name="ck_diag_level"),
        CheckConstraint(
            "(level = 'basic' AND parent_test_id IS NULL) OR "
            "(level = 'deep' AND parent_test_id IS NOT NULL)",
            name="ck_diag_level_parent",
        ),
        Index("idx_diag_tests_user_started", "user_id", "started_at"),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("public.users.id", ondelete="CASCADE"))
    level: Mapped[str] = mapped_column(String(16), nullable=False, server_default="basic")
    parent_test_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("kaoyan_agent.diagnostic_tests.id", ondelete="CASCADE"), nullable=True
    )
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    question_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="8")
    score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    stats_json: Mapped[dict | None] = mapped_column(JSONB_TYPE, nullable=True)
```

**与 [mvp_schema.sql](mvp_schema.sql) §6 的偏差：** 无。完全对齐（包括 `parent_test_id` CHECK 约束），尽管 Slice 3 只用 `basic` phase，保留 `parent_test_id` 列让 v1.1 无需 migration。

### 3.3 `diagnostic_answers`

```python
class DiagnosticAnswer(Base):
    __tablename__ = "diagnostic_answers"
    __table_args__ = (
        UniqueConstraint("test_id", "question_uid", name="uq_diag_ans_test_question"),
        UniqueConstraint("test_id", "sequence_number", name="uq_diag_ans_test_sequence"),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    test_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("kaoyan_agent.diagnostic_tests.id", ondelete="CASCADE"), nullable=False
    )
    question_uid: Mapped[str] = mapped_column(
        String(64), ForeignKey("public.questions.question_uid"), nullable=False
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    user_answer: Mapped[dict] = mapped_column(JSONB_TYPE, nullable=False)  # {"selected": "A"}
    correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    time_spent_ms: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
```

**评分口径：** Slice 3 只支持 `answer_type='single_choice'`（P3 决策）；`correct` 由后端根据 `public.questions.answer` 与 `user_answer.selected` 字符串相等判定，**不考虑大小写 / 空格归一**（题库已规范）。

### 3.4 `study_plans`

```python
class StudyPlan(Base):
    __tablename__ = "study_plans"
    __table_args__ = (
        CheckConstraint("valid_to >= valid_from", name="ck_plans_valid_range"),
        Index("uq_plans_user_active", "user_id", unique=True,
              postgresql_where=text("is_active = TRUE")),
        Index("idx_plans_user_validfrom", "user_id", "valid_from"),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("public.users.id", ondelete="CASCADE"))
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    valid_from: Mapped[date] = mapped_column(Date, nullable=False)
    valid_to: Mapped[date] = mapped_column(Date, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    manual_override: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("FALSE"))
    override_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    generation_context_json: Mapped[dict | None] = mapped_column(JSONB_TYPE, nullable=True)
```

**`is_active` 初始 FALSE（与 mvp_schema.sql 默认值 TRUE 偏差）：** Slice 3 的 `plan_card` preview 态对应 `is_active=FALSE`；用户 adopt 才切 TRUE。此偏差必须在 0003 迁移里显式写 `server_default=text("FALSE")`。

**部分唯一索引 `uq_plans_user_active WHERE is_active=TRUE`：** 保证每个 user 同一时刻只有 1 个 active plan，天然防止并发 adopt 产生两个激活 plan。

**`generation_context_json` 字段：** 保存生成这个 plan 时的输入快照（self_assessment + diagnostic + mastery 摘要），便于后续 debug LLM 质量。

### 3.5 `plan_tasks`

```python
class PlanTask(Base):
    __tablename__ = "plan_tasks"
    __table_args__ = (
        CheckConstraint("task_type IN ('lecture','practice','review','diagnostic')",
                        name="ck_tasks_type"),
        CheckConstraint("task_source IN ('auto','manual','rollover','ad_hoc')",
                        name="ck_tasks_source"),
        CheckConstraint("rolled_count BETWEEN 0 AND 3", name="ck_tasks_rolled_count"),
        CheckConstraint(
            "NOT (completed_at IS NOT NULL AND skipped_at IS NOT NULL)",
            name="ck_tasks_not_both_states",
        ),
        Index("idx_tasks_user_date", "user_id", "date"),
        Index("idx_tasks_plan", "plan_id"),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    plan_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("kaoyan_agent.study_plans.id", ondelete="CASCADE")
    )
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("public.users.id", ondelete="CASCADE"))
    date: Mapped[date] = mapped_column(Date, nullable=False)
    section: Mapped[str] = mapped_column(String(16), nullable=False)
    task_type: Mapped[str] = mapped_column(String(16), nullable=False)
    task_source: Mapped[str] = mapped_column(String(16), nullable=False, server_default="auto")
    source: Mapped[str | None] = mapped_column(String(32), nullable=True)
    ref_json: Mapped[dict | None] = mapped_column(JSONB_TYPE, nullable=True)
    point_ids: Mapped[list] = mapped_column(ARRAY(Text), nullable=False, server_default="{}")
    estimated_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    narrative: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    skipped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    manual_completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    rolled_to_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    rolled_from_task_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("kaoyan_agent.plan_tasks.id"), nullable=True
    )
    rolled_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
```

**Slice 3 字段取值约束：**

- `task_source` Slice 3 只会写 `"auto"`（LLM 生成）；`manual/rollover/ad_hoc` 留给 Slice 4+
- `ref_json` Slice 3 不填（`source` 也不填）；Slice 4+ 需要"该任务对应哪个 lecture / question_set / wrong_book 切片"时再用
- `rolled_*` / `skipped_at` / `completed_at` Slice 3 不会写（adopt 后 task 都是 pending）
- `sort_order` Slice 3 按 `(date, section, task_type)` 升序赋值

### 3.6 `user_knowledge_states`

```python
class UserKnowledgeState(Base):
    __tablename__ = "user_knowledge_states"
    __table_args__ = (
        CheckConstraint("mastery_score BETWEEN 0 AND 1", name="ck_uks_mastery"),
        CheckConstraint("confidence BETWEEN 0 AND 1", name="ck_uks_confidence"),
        UniqueConstraint("user_id", "point_id", name="uq_uks_user_point"),
        Index("idx_uks_user_mastery", "user_id", "mastery_score"),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("public.users.id", ondelete="CASCADE"))
    point_id: Mapped[str] = mapped_column(String(64), nullable=False)
    mastery_score: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False, server_default="0.000")
    confidence: Mapped[Decimal] = mapped_column(Numeric(4, 3), nullable=False, server_default="0.500")
    last_activity_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
```

Slice 3 只在 `diagnostic_test.submit` 时 UPSERT 这张表（见 §7.3 的公式），其他 slice 再扩。

### 3.7 `user_activity_streaks`

```python
class UserActivityStreak(Base):
    __tablename__ = "user_activity_streaks"
    __table_args__ = (
        CheckConstraint("current_streak_days >= 0", name="ck_streaks_current"),
        CheckConstraint("longest_streak_days >= 0", name="ck_streaks_longest"),
        {"schema": "kaoyan_agent"},
    )

    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("public.users.id", ondelete="CASCADE"), primary_key=True
    )
    current_streak_days: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    longest_streak_days: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    last_active_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
```

**更新时机：** 每次 `GET /threads/{id}/stream` 被拉流且 stage=completed 时，`greeting_service.tick_streak(user_id, today)` 判断：

- `last_active_date == today` → noop
- `last_active_date == today-1` → `current_streak_days += 1`，更新 `longest_streak_days = max(longest, current)`
- 其他 → `current_streak_days = 1`（断档重置）
- UPSERT 写回，`last_active_date = today`

**"today" 定义：** `D1` 决策的 UTC+8 本地 4:00AM 日界点。Slice 3 简化为 `(now_utc + 8h - 4h).date()`。

### 3.8 `plan_generations`

```python
class PlanGeneration(Base):
    __tablename__ = "plan_generations"
    __table_args__ = (
        CheckConstraint("status IN ('pending','succeeded','failed')", name="ck_pg_status"),
        Index("idx_pg_user_created", "user_id", "created_at"),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("public.users.id", ondelete="CASCADE"))
    plan_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("kaoyan_agent.study_plans.id", ondelete="SET NULL"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default="pending")
    model: Mapped[str | None] = mapped_column(String(64), nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(16), nullable=True)
    input_context_json: Mapped[dict] = mapped_column(JSONB_TYPE, nullable=False)
    raw_response_json: Mapped[dict | None] = mapped_column(JSONB_TYPE, nullable=True)
    parsed_plan_json: Mapped[dict | None] = mapped_column(JSONB_TYPE, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_prompt: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tokens_completion: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
```

**为什么要记日志：** 此表是 Slice 3 最核心的调试工具 — LLM 返回不合 schema 时这是唯一能看到"LLM 真实输出"的地方。每次 `llm_plan.generate()` 都产生一行，不管成败；`raw_response_json` 即使 parse 失败也落。

### 3.9 `learning_activities` ALTER

Slice 2 建了 6 个 type 枚举 + 7 个 ref_type 枚举（加 `self_assessment`）。Slice 3 补：

```sql
-- 新增 type 枚举
ALTER TABLE kaoyan_agent.learning_activities DROP CONSTRAINT ck_learning_activities_type;
ALTER TABLE kaoyan_agent.learning_activities ADD CONSTRAINT ck_learning_activities_type
    CHECK (type IN ('lecture','practice','review','concept_explained','diagnostic',
                    'self_assessment','plan_adoption'));
```

`ref_type` 不需要补 — `diagnostic_test` / `self_assessment` Slice 2 已含，新增的 `plan_adoption` 的 ref_type 复用 `plan_task`（Slice 3 新值）：

```sql
ALTER TABLE kaoyan_agent.learning_activities DROP CONSTRAINT ck_learning_activities_ref_type;
ALTER TABLE kaoyan_agent.learning_activities ADD CONSTRAINT ck_learning_activities_ref_type
    CHECK (ref_type IN ('watch_session','practice_session','question_attempt','review_session',
                        'review_attempt','concept_explanation','diagnostic_test',
                        'self_assessment','plan_task'));
```

**语义：** `type='plan_adoption'` 且 `ref_type='plan_task'`，`ref_id` 指向 plan 里的首个 plan_task.id。一次 adopt 只写一行 learning_activity（同 Slice 2 `self_assessment` 的简化口径）。

---

## 4. 协议扩展

### 4.1 Slice 3 使用的 SSE 事件（复用 Slice 2 的全部 + 约定新 payload 字段）

| 事件名 | 来源 | 时机 | payload 形态 |
|--------|------|------|------|
| `message.start` | Slice 1 | 一条 message 开始 | `{"message_id":"...","role":"assistant"}` |
| `content.delta` | Slice 1/2 | 一条 message 内的某个 part | text / card（Slice 2 已支持）|
| `message.end` | Slice 1 | message 完成 | `{"message_id":"...","stop_reason":"complete"}` |
| `card.update` | Slice 2 | 卡片 state/payload 局部变化 | `{"card_id":"...","patch":{...},"updated_at":"..."}` |
| `card.update`（Slice 3 新 patch 场景）| Slice 3 | **LLM 异步完成** 推 `pending → active` 态；**Regenerate** 推 `active → pending → active` 双 patch；**Adopt** 推 `active → completed` | patch 内容见 §4.3 |

**Slice 3 不引入新事件名。** 所有 LLM 异步结果都复用 `card.update`，这让前端 store `applyCardPatch` 零改动。

### 4.2 4 张新卡片的包络范式

| 字段 | `onboarding_welcome` | `diagnostic_test` | `plan_card` | `greeting` |
|------|---------------------|-------------------|-------------|-----------|
| `card_type` | `"onboarding_welcome"` | `"diagnostic_test"` | `"plan_card"` | `"greeting"` |
| `card_version` | `"1.0"` | `"1.0"` | `"1.0"` | `"1.0"` |
| `state`（Slice 3 使用集） | `active` / `archived` | `active` / `completed` | `pending` / `active` / `completed` | `active` |
| `meta.source` | `"system"` | `"system"` | `"llm"` | `"system"` |
| `meta.journey` | `"journey_1_onboarding"` | `"journey_1_onboarding"` | `"journey_1_onboarding"` | `"journey_2_daily_first_open"` |

**`archived` 态启用：** `onboarding_welcome` 在 stage 走到 `completed` 时 patch 为 `archived` — 前端 renderer 在 `archived` 态下**不渲染**（返回空节点）。这比删 message 干净 — message 历史照样保留"我这里曾经有一张进度条"。

### 4.3 各 card 的 state 迁移与 patch 语义

```
onboarding_welcome
    active (current_step='welcome') ─┬─ card.update {current_step:'self_assessment', steps[...].status}
                                     ├─ card.update {current_step:'diagnostic_test', ...}
                                     ├─ card.update {current_step:'plan_preview', ...}
                                     └─ card.update {current_step:'done', state:'archived'}

diagnostic_test
    active ── (submit) ──── card.update {state:'completed', payload.answers, payload.completed_at}

plan_card
    pending ── (LLM 完成) ─ card.update {state:'active', payload.tasks, payload.rationale, payload.study_plan_id, actions:[adopt, regenerate]}
    active  ── (regenerate) ── card.update {state:'pending', payload.tasks:[], payload.rationale:'正在重新生成...', actions:[]}
            └─ (LLM 完成) ── card.update {state:'active', payload:{...新 tasks}, actions:[adopt, regenerate]}
    active  ── (adopt) ────── card.update {state:'completed', actions:[]}
    pending ── (LLM 3 次全失败) ── card.update {state:'active', payload.rationale:'LLM 暂不可用', actions:[regenerate]}（降级）

greeting
    active  （只读；无 action；次日或手动刷新才会重新 emit）
```

**Regenerate 的双 patch 时序：**
1. 用户点 regenerate → POST 返回 202 → 后端**同步** emit `card.update {state:'pending', ...}` → 前端 skeleton UI
2. 后端 background task 跑 LLM → 完成后 emit `card.update {state:'active', ...}` → 前端渲染新 plan

前端必须正确处理"同一 card 从 active 回到 pending 再到 active"，`applyCardPatch` 已经支持（它只做浅合并，不关心前置 state）。

### 4.4 4 张新卡的 payload 结构

#### 4.4.1 `onboarding_welcome` payload

active 态：

```json
{
  "welcome_text": "欢迎使用 408 备考 Agent。我们将分 3 步了解你的基础并生成计划。",
  "current_step": "self_assessment",
  "steps": [
    {"id": "self_assessment", "title": "自我评估", "description": "4 科水平快问", "status": "active"},
    {"id": "diagnostic_test", "title": "8 题诊断", "description": "每科 2 题冷启动", "status": "pending"},
    {"id": "plan_preview", "title": "初始计划", "description": "AI 生成 14 天节奏", "status": "pending"}
  ]
}
```

`steps[i].status` 可选值：`pending` / `active` / `done`（对齐 `onboarding_welcome.schema.json`）。

archived 态：payload 不变，但前端不渲染。

#### 4.4.2 `diagnostic_test` payload

active 态（首次推送时）：

```json
{
  "phase": "basic",
  "diagnostic_test_id": "01938e8c-...",
  "time_limit_s": 1200,
  "questions": [
    {
      "question_uid": "408-2023-1",
      "type": "single_choice",
      "stem_md": "下列关于链表的说法正确的是：",
      "options": ["A. ...", "B. ...", "C. ...", "D. ..."],
      "point_ids": ["ds_linked_list_basic"]
    },
    ...（共 8 题）
  ]
}
```

completed 态（提交后 patch）：

```json
{
  "phase": "basic",
  "diagnostic_test_id": "01938e8c-...",
  "time_limit_s": 1200,
  "questions": [...（同上，不变）],
  "answers": {
    "408-2023-1": {"user_answer": {"selected": "C"}, "submitted_at": "2026-04-22T16:30:00+08:00", "time_spent_s": 45},
    ...
  },
  "completed_at": "2026-04-22T16:40:00+08:00",
  "score": 62.5
}
```

**`score` 字段 schema.json 未定义 → Slice 3 的 Pydantic schema 镜像里允许额外字段，PR review 时同步更新 schema.json。**

#### 4.4.3 `plan_card` payload

pending 态（诊断 submit 后立即推的占位）：

```json
{
  "variant": "preview",
  "tasks": [],
  "rationale": "正在根据你的诊断结果生成 14 天计划…"
}
```

active 态（LLM 完成后 patch）：

```json
{
  "variant": "preview",
  "study_plan_id": "01938e8c-...",
  "for_date": "2026-04-22",
  "rationale": "你的 DS 链表知识点较弱，前 3 天重点补链表 + 树；OS 基础较好，第二周安排综合练习。",
  "tasks": [
    {
      "id": "T1",
      "type": "lecture",
      "title": "DS - 链表的插入删除",
      "description": "王道视频 Ch4 §2.3（无 lecture_ref，Slice 3 只记标题）",
      "point_ids": ["ds_linked_list_basic", "ds_linked_list_op"],
      "estimated_minutes": 60
    },
    ...（约 20~30 条）
  ]
}
```

**14 天分布约束（Pydantic 后处理）：**
- 至少 10 天有 ≥1 task（不能堆在 3 天）
- 每天 estimated_minutes 总和 ≤ 120min（weekday）或 180min（weekend）
- 4 科覆盖均匀（每科至少 3 条 task）

违反约束 → 视为 LLM schema drift，触发降级（§8.4）。

completed 态：payload 不变（`variant` 仍 `preview`），仅 `state` 从 active → completed。

#### 4.4.4 `greeting` payload

```json
{
  "greeting_text": "距离 408 考试还有 241 天；昨天完成了 0 条任务。今天开始第 1 天的计划，需要从哪一项开始？",
  "streak": {
    "current_streak_days": 1,
    "longest_streak_days": 1,
    "last_active_date": "2026-04-22"
  },
  "emotional_tone": "default",
  "pinned_cards_ref": [],
  "suggestion_bubbles": [
    {"id": "B1", "label": "从今日计划第一项开始", "kind": "action", "priority": "P1"},
    {"id": "B2", "label": "查看本周计划", "kind": "inquiry", "priority": "P2"},
    {"id": "B3", "label": "刷 3 题 DS", "kind": "action", "priority": "P3"}
  ]
}
```

**P5 决策下固定模板：** `greeting_text` 由 `greeting_service.format(streak, plan, yesterday_completion)` 从字符串模板填充；非 LLM。

---

## 5. Onboarding Stage 机器

### 5.1 Stage 派生（S3-B 决策）

```python
# apps/agent/app/services/onboarding_service.py

SelfAssessedFlag = bool
DiagnosticDoneFlag = bool
PlanActiveFlag = bool

def derive_stage(db: Session, user_id: int) -> str:
    has_sa = bool(db.scalar(select(SelfAssessment.id).where(SelfAssessment.user_id == user_id).limit(1)))
    has_diag = bool(db.scalar(
        select(DiagnosticTest.id).where(
            DiagnosticTest.user_id == user_id,
            DiagnosticTest.completed_at.is_not(None),
        ).limit(1)
    ))
    has_plan = bool(db.scalar(
        select(StudyPlan.id).where(StudyPlan.user_id == user_id, StudyPlan.is_active == True).limit(1)
    ))

    if has_plan:
        return "completed"
    if has_diag:
        return "plan_preview"
    if has_sa:
        return "diagnostic"
    return "self_assessment"  # welcome + self_assessment 同时展示，stage 命名以下一步为准
```

**边界：** `"welcome"` stage **不作为独立 stage**。用户第一次进 `/agent` 时直接推 welcome_progress 卡（`current_step='self_assessment'`）+ self_assessment 卡。理由：welcome 本身无 action，没必要单独占一个 stage。

### 5.2 `ensure_initial_home_messages` 改造

```python
def ensure_initial_home_messages(db: Session, *, thread: Thread) -> list[StreamEvent]:
    if thread.kind != "home":
        return []
    if int(thread.last_event_seq or 0) > 0:
        return []  # 已初始化过；后续 stage 流转通过 card.update 推

    user_id = int(thread.user_id)
    stage = derive_stage(db, user_id)

    events: list[StreamEvent] = []

    if stage == "completed":
        # 次日进入路径
        events += greeting_service.emit_greeting_message(db, thread=thread)
        # 注意：welcome / self_assessment / diagnostic / plan 卡也要补推（历史消息）
        # — 但 Slice 1 的 messages 表已经有历史，前端从 messages API 拿到；
        # 这里 ensure_initial 只推"当次首次打开产生的新东西"
        return events

    # 首次登录路径（stage != 'completed'）
    events += onboarding_service.emit_welcome_progress_card(db, thread=thread, stage=stage)
    events += self_assessment_service.emit_self_assessment_card(db, thread=thread, user_id=user_id)

    if stage in {"diagnostic", "plan_preview"}:
        events += diagnostic_service.emit_diagnostic_card(db, thread=thread, user_id=user_id)

    if stage == "plan_preview":
        events += plan_service.emit_plan_card(db, thread=thread, user_id=user_id)

    return events
```

**关键点：**
- Slice 2 的"首次登录发 welcome+self_assessment，之后靠 last_event_seq 跳过"语义保留；只是 welcome 换成进度条
- 中途断开重连（任何 stage），`last_event_seq > 0` 依然跳过，靠 `Last-Event-ID` 续传
- **stage 从 self_assessment → diagnostic 的流转触发点**：`self_assessment.submit` handler 在事务内额外 emit `onboarding_welcome` 的 card.update + 推一条新 message（带 diagnostic_test 卡）。见 §7.1
- 同理，`diagnostic_test.submit` 会 emit 两个 patch + 推 plan_card pending 消息（见 §7.4）

### 5.3 Stage 流转责任划分

| 流转 | 触发点 | 后端动作 |
|------|--------|---------|
| welcome → self_assessment active | `ensure_initial_home_messages` 首次初始化 | 直接发两张卡（§5.2） |
| self_assessment → diagnostic | `self_assessment.submit` 成功事务内 | ① 推 `card.update` 把 welcome 的 `current_step` 切到 `diagnostic_test`，steps[0].status=done、steps[1].status=active ② 新建 assistant message 挂 diagnostic_test 卡 |
| diagnostic → plan_preview | `diagnostic_test.submit` 成功事务内 | ① welcome.current_step=plan_preview ② 新建 assistant message 挂 plan_card pending 卡 ③ 提交 background task 触发 LLM（见 §8） |
| plan_preview → completed | `plan_card.adopt` 成功事务内 | ① welcome patch `state=archived` ② plan_card patch `state=completed` ③ 新建 assistant message text="计划已采纳，明天开始按计划学习吧"（optional, 增强感知） |

---

## 6. POST /api/v1/cards/action 路由重构

### 6.1 Handler Registry

Slice 2 的 `_execute_uncached_card_action` 现状是一整块 if/else 硬编码 `self_assessment.submit`。Slice 3 第一步：**抽注册表**。

```python
# apps/agent/app/services/handlers/__init__.py

from app.services.handlers.base import CardActionHandler, HandlerResult
from app.services.handlers.self_assessment import SelfAssessmentSubmitHandler
from app.services.handlers.diagnostic_test import DiagnosticTestSubmitHandler
from app.services.handlers.plan_card import PlanCardAdoptHandler, PlanCardRegenerateHandler

HANDLERS: dict[tuple[str, str], CardActionHandler] = {
    ("self_assessment", "submit"): SelfAssessmentSubmitHandler(),
    ("diagnostic_test", "submit"): DiagnosticTestSubmitHandler(),
    ("plan_card", "adopt"): PlanCardAdoptHandler(),
    ("plan_card", "regenerate"): PlanCardRegenerateHandler(),
}

def resolve(card_type: str, action_id: str) -> CardActionHandler | None:
    return HANDLERS.get((card_type, action_id))
```

### 6.2 CardActionHandler 协议

```python
# apps/agent/app/services/handlers/base.py

from dataclasses import dataclass
from typing import Protocol
from sqlalchemy.orm import Session

@dataclass(frozen=True)
class HandlerResult:
    response_result: dict           # 进入 200 response "result" 字段
    card_patch: dict                # 用于 _patch_message_card（同步部分）
    post_commit_async: callable | None = None   # 事务提交后异步触发（如 LLM 任务）

class CardActionHandler(Protocol):
    card_type: str
    action_id: str
    allowed_states: tuple[str, ...]          # 卡片当前 state 必须在此集合内，否则返 409
    idempotency_action: str                  # 写入 idempotency_keys.action 字段

    def validate_payload(self, payload: dict) -> object: ...
    def execute(
        self,
        db: Session,
        *,
        user_id: int,
        card: dict,
        message,
        thread,
        parsed_payload: object,
    ) -> HandlerResult: ...
```

**为什么暴露 `allowed_states`：** card_service 在进入 handler 前校验，统一返 409 `card_state_invalid`，避免每个 handler 重复写。

**为什么 `post_commit_async`：** Slice 3 的 `diagnostic_test.submit` / `plan_card.regenerate` 需要在事务提交**之后**才触发 LLM 后台任务（防止 LLM 看到未提交的数据或事务回滚后还在跑）。card_service 封装"commit → then fire async"。

### 6.3 新的 card_service.execute_card_action 骨架

```python
def execute_card_action(db, *, user_id, command):
    try:
        now = _now()

        # 1. idempotency 查 + 校验 user（同 Slice 2）
        cached = db.scalar(select(IdempotencyKey).where(...).with_for_update())
        if cached is not None:
            if cached.user_id != user_id:
                raise _error(422, "idempotency_key_user_mismatch", ...)
            if _normalize_expires_at(cached.expires_at) > now:
                db.rollback()
                return int(cached.status_code), cached.response_json
            db.delete(cached); db.flush()

        # 2. 定位 card（同 Slice 2）
        located = _find_owned_card(db, user_id=user_id, card_id=command.card_id)
        card = located.card
        card_type = str(card.get("card_type") or "")
        current_state = str(card.get("state") or "")

        # 3. 路由 handler
        handler = handlers.resolve(card_type, command.action_id)
        if handler is None:
            raise _error(422, "unknown_action", "未知卡片操作")

        # 4. 校验 state
        if current_state not in handler.allowed_states:
            raise _error(409, "card_state_invalid", "当前卡片状态不允许该操作")

        # 5. 校验 payload
        try:
            parsed = handler.validate_payload(command.payload)
        except ValidationError as exc:
            raise _error(422, "schema_invalid", "操作内容不合法", field=_validation_field(exc))

        # 6. 执行 handler
        result = handler.execute(db, user_id=user_id, card=card, message=located.message,
                                 thread=located.thread, parsed_payload=parsed)

        # 7. patch card in message.content + emit card.update event（同 Slice 2）
        _patch_message_card(located.message, card_id=command.card_id, patch=result.card_patch)
        _append_card_update_event(db, message=located.message, card_id=command.card_id, patch=result.card_patch)

        # 8. 写 idempotency
        response = {
            "card_id": str(command.card_id),
            "action_id": command.action_id,
            "status": "ok",
            "result": result.response_result,
        }
        db.add(IdempotencyKey(
            key=command.idempotency_key, user_id=user_id,
            action=handler.idempotency_action, response_json=response,
            status_code=200,
            expires_at=now + timedelta(seconds=settings.idempotency_ttl_seconds),
        ))
        db.commit()

        # 9. 触发 post-commit 异步任务
        if result.post_commit_async is not None:
            background_tasks.submit(result.post_commit_async)

        return 200, response
    except HTTPException:
        db.rollback(); raise
    except Exception as exc:
        db.rollback(); raise _server_error() from exc
```

**`background_tasks` 模块：** `app/services/background_tasks.py`，封装 `asyncio.get_event_loop().create_task(coro)` + 失败日志；不引入 Celery。单进程内 asyncio 跑。

### 6.4 新增错误码（Slice 2 之外）

| HTTP | code | 触发 |
|------|------|------|
| 404 | `diagnostic_question_not_found` | `diagnostic_test.submit` 时 payload.answers 的 question_uid 不属于该 diagnostic_test_id |
| 409 | `plan_preview_missing` | `plan_card.adopt` 时该 card 没有关联 `study_plan_id`（理论不会发生，防御性） |
| 503 | `llm_unavailable` | `plan_card.regenerate` 时最近 10s 内已有一次 regenerate 在 pending（防狂点） |

---

## 7. Handler 实现细节

### 7.1 self_assessment.submit（复用 Slice 2 + 扩 post-commit）

Slice 2 已有 `handle_self_assessment_submit`，Slice 3 改造：

1. 保留原逻辑（写 4 条 self_assessments + 1 条 learning_activity）
2. 在同事务内额外：
   - emit welcome 卡的 `card.update`：`{current_step: "diagnostic_test", steps[0].status: "done", steps[1].status: "active"}`
   - 新建 assistant message 挂 `diagnostic_test` active 态卡（调用 `diagnostic_service.build_active_card(db, user_id)`）
3. `card_patch` 保持 Slice 2 口径（返 completed payload + state）

`diagnostic_service.build_active_card(db, user_id)`：
- 查 seed JSON → 拿 8 个 question_uid
- JOIN `public.questions` 取 `stem / options / point_ids / answer_type`
- 创建 `diagnostic_tests` 记录（`started_at=now, completed_at=NULL, question_count=8`）
- 返回 card envelope（state='active', actions=[{submit}]）

### 7.2 diagnostic_seed JSON 格式

`apps/agent/app/data/diagnostic_seed_408.json`：

```json
{
  "version": "1.0",
  "exam_code": "408",
  "phase": "basic",
  "questions": [
    {"section": "DS", "question_uid": "408-2023-1", "difficulty": "easy"},
    {"section": "DS", "question_uid": "408-2022-3", "difficulty": "medium"},
    {"section": "CO", "question_uid": "408-2023-12", "difficulty": "easy"},
    {"section": "CO", "question_uid": "408-2021-14", "difficulty": "medium"},
    {"section": "OS", "question_uid": "408-2023-22", "difficulty": "easy"},
    {"section": "OS", "question_uid": "408-2022-25", "difficulty": "medium"},
    {"section": "CN", "question_uid": "408-2023-32", "difficulty": "easy"},
    {"section": "CN", "question_uid": "408-2021-34", "difficulty": "medium"}
  ]
}
```

**difficulty 字段**：`public.questions` 目前没有 difficulty 字段（[query apps/api/app/models/question.py](../../../apps/api/app/models/question.py:11) 确认）—— 这里的 easy/medium 由 curator 主观标定，仅用于 PR review 时核对覆盖度，**后端不依赖此字段**。

**Curator 选题的一次性脚本**（不进 repo，只在 PR 中贴执行记录）：

```sql
-- 每 section 人工挑 2 题，要求 answer_type='single_choice'
SELECT question_uid, section, LEFT(stem, 80)
FROM public.questions
WHERE exam_code='408' AND answer_type='single_choice'
ORDER BY section, year DESC, question_id
LIMIT 200;
```

### 7.3 diagnostic_test.submit handler

**Pydantic 校验：**

```python
# apps/agent/app/cards/diagnostic_test.py

class DiagnosticAnswerEntry(BaseModel):
    user_answer: dict = Field(..., description="{'selected': 'A'} 或类似")
    submitted_at: datetime
    time_spent_s: int = Field(ge=0, le=3600)

class DiagnosticTestSubmitPayload(BaseModel):
    diagnostic_test_id: UUID
    answers: dict[str, DiagnosticAnswerEntry]  # key=question_uid

    @model_validator(mode="after")
    def validate_complete(self) -> "DiagnosticTestSubmitPayload":
        if len(self.answers) != 8:
            raise ValueError(f"必须回答 8 题，实际 {len(self.answers)}")
        return self
```

**handler 执行：**

```python
def execute(self, db, *, user_id, card, message, thread, parsed_payload):
    test = db.scalar(
        select(DiagnosticTest).where(
            DiagnosticTest.id == parsed_payload.diagnostic_test_id,
            DiagnosticTest.user_id == user_id,
        ).with_for_update()
    )
    if test is None:
        raise _error(404, "diagnostic_question_not_found", "诊断记录不存在")
    if test.completed_at is not None:
        raise _error(409, "card_state_invalid", "诊断已提交")

    # 1. 查 questions 批量取 answer + point_ids
    question_uids = list(parsed_payload.answers.keys())
    questions = db.scalars(
        select(Question).where(Question.question_uid.in_(question_uids))
    ).all()
    question_map = {q.question_uid: q for q in questions}

    # 2. 逐题判对错 + 写 diagnostic_answers
    correct_count = 0
    answer_rows = []
    for idx, uid in enumerate(sorted(question_uids), start=1):
        if uid not in question_map:
            raise _error(404, "diagnostic_question_not_found", f"题目 {uid} 不存在")
        entry = parsed_payload.answers[uid]
        q = question_map[uid]
        selected = str(entry.user_answer.get("selected", "")).strip()
        is_correct = selected == str(q.answer).strip()
        if is_correct:
            correct_count += 1
        row = DiagnosticAnswer(
            test_id=test.id,
            question_uid=uid,
            sequence_number=idx,
            user_answer=entry.user_answer,
            correct=is_correct,
            time_spent_ms=entry.time_spent_s * 1000,
            submitted_at=entry.submitted_at,
        )
        db.add(row)
        answer_rows.append((row, q))

    # 3. 更新 diagnostic_tests 汇总
    score = Decimal(correct_count) / Decimal(8) * Decimal(100)
    test.completed_at = datetime.now(UTC)
    test.score = score
    test.stats_json = _build_stats(answer_rows)

    # 4. UPSERT user_knowledge_states（§7.3 公式）
    _upsert_mastery(db, user_id=user_id, answer_rows=answer_rows)

    # 5. 写 learning_activities
    la = LearningActivity(
        user_id=user_id, type="diagnostic", ref_type="diagnostic_test",
        ref_id=str(test.id), duration_ms=sum(r.time_spent_ms for r, _ in answer_rows),
        alignment="aligned", occurred_at=test.completed_at,
    )
    db.add(la)

    # 6. 推 welcome patch + 挂 plan_card pending message（§5.3）
    _emit_welcome_patch(db, thread=thread, current_step="plan_preview",
                       steps_done=["self_assessment", "diagnostic_test"])
    plan_card_envelope = plan_service.build_pending_card(user_id=user_id)
    _emit_assistant_message(db, thread=thread, content=[plan_card_envelope])

    db.flush()

    # 7. 准备 post-commit 异步 LLM 任务
    async def _trigger_llm():
        await plan_service.generate_plan_async(
            user_id=user_id,
            thread_id=thread.id,
            plan_card_id=plan_card_envelope["card_id"],
        )

    return HandlerResult(
        response_result={
            "diagnostic_test_id": str(test.id),
            "score": float(score),
            "correct_count": correct_count,
            "learning_activity_id": str(la.id),
        },
        card_patch={
            "state": "completed",
            "payload": {
                "answers": {uid: parsed_payload.answers[uid].model_dump(mode="json")
                           for uid in question_uids},
                "completed_at": test.completed_at.isoformat(),
                "score": float(score),
            },
            "actions": [],
        },
        post_commit_async=_trigger_llm,
    )
```

**`_upsert_mastery` 公式（S3-E）：**

```python
def _upsert_mastery(db, *, user_id, answer_rows):
    # 聚合每个 point_id 的正确率
    point_stats: dict[str, tuple[int, int]] = {}  # point_id -> (correct, total)
    for row, question in answer_rows:
        for point_id in (question.point_ids or []):
            correct, total = point_stats.get(point_id, (0, 0))
            point_stats[point_id] = (correct + (1 if row.correct else 0), total + 1)

    # 查 self_assessment level → confidence 映射
    SelfAssessment = ...  # from models
    sa_levels: dict[str, str] = {  # section -> level
        r.section: r.self_level
        for r in db.scalars(
            select(SelfAssessment).where(
                SelfAssessment.user_id == user_id,
                SelfAssessment.exam_code == "408",
            )
        ).all()
    }
    confidence_from_level = {"none": 0.1, "basic": 0.3, "intermediate": 0.6, "advanced": 0.9}

    for point_id, (correct, total) in point_stats.items():
        mastery = Decimal(correct) / Decimal(total)
        # section 从 point_id 推断（Slice 3 简化: point_id 前缀 ds_/co_/os_/cn_）
        section = _infer_section_from_point_id(point_id)
        confidence_base = Decimal(str(confidence_from_level.get(sa_levels.get(section, "none"), 0.1)))
        confidence = confidence_base * Decimal(total) / Decimal(total + 1) + Decimal("0.1")
        confidence = min(Decimal("1.000"), confidence)

        stmt = pg_insert(UserKnowledgeState).values(
            user_id=user_id, point_id=point_id,
            mastery_score=mastery, confidence=confidence,
            last_activity_at=datetime.now(UTC),
        ).on_conflict_do_update(
            index_elements=["user_id", "point_id"],
            set_={
                "mastery_score": mastery,
                "confidence": confidence,
                "last_activity_at": datetime.now(UTC),
            },
        )
        db.execute(stmt)
```

### 7.4 plan_card Handler 对

**`PlanCardAdoptHandler`:**

```python
allowed_states = ("active",)
idempotency_action = "plan_card.adopt"

def validate_payload(self, payload):
    return PlanCardAdoptPayload.model_validate(payload)  # 空 schema, payload 可为 {}

def execute(self, db, *, user_id, card, ...):
    study_plan_id_str = str(card.get("payload", {}).get("study_plan_id") or "")
    if not study_plan_id_str:
        raise _error(409, "plan_preview_missing", "计划数据缺失")

    plan = db.scalar(
        select(StudyPlan).where(
            StudyPlan.id == UUID(study_plan_id_str),
            StudyPlan.user_id == user_id,
        ).with_for_update()
    )
    if plan is None:
        raise _error(409, "plan_preview_missing", "计划数据缺失")

    # 激活 plan
    plan.is_active = True  # 有部分唯一索引守护，如果并发会触发 IntegrityError
    db.flush()

    # 写 learning_activities（§3.9 的 plan_adoption 枚举）
    first_task = db.scalar(
        select(PlanTask).where(PlanTask.plan_id == plan.id).order_by(PlanTask.sort_order).limit(1)
    )
    la = LearningActivity(
        user_id=user_id, type="plan_adoption", ref_type="plan_task",
        ref_id=str(first_task.id) if first_task else str(plan.id),
        duration_ms=0, alignment="aligned", occurred_at=datetime.now(UTC),
    )
    db.add(la)

    # welcome patch → archived
    _emit_welcome_patch(db, thread=card_thread, current_step="done",
                       state_override="archived",
                       steps_done=["self_assessment", "diagnostic_test", "plan_preview"])

    return HandlerResult(
        response_result={
            "study_plan_id": str(plan.id),
            "learning_activity_id": str(la.id),
            "task_count": db.scalar(select(func.count(PlanTask.id)).where(PlanTask.plan_id == plan.id)),
        },
        card_patch={"state": "completed", "actions": []},
        post_commit_async=None,
    )
```

**`PlanCardRegenerateHandler`:**

```python
allowed_states = ("active",)  # 不允许 pending 时重复点（前端也应 disable 按钮）
idempotency_action = "plan_card.regenerate"

def validate_payload(self, payload):
    return PlanCardRegeneratePayload.model_validate(payload)  # {} 即可

def execute(self, db, *, user_id, card, ...):
    study_plan_id_str = str(card.get("payload", {}).get("study_plan_id") or "")
    plan = db.scalar(select(StudyPlan).where(StudyPlan.id == UUID(study_plan_id_str)).with_for_update())
    if plan is None or plan.is_active:
        raise _error(409, "card_state_invalid", "当前计划不可重新生成")

    # 最近 10s 内已有 pending 的 plan_generations -> 防狂点
    recent = db.scalar(
        select(PlanGeneration).where(
            PlanGeneration.user_id == user_id,
            PlanGeneration.status == "pending",
            PlanGeneration.created_at > datetime.now(UTC) - timedelta(seconds=10),
        ).limit(1)
    )
    if recent is not None:
        raise _error(503, "llm_unavailable", "正在生成中，请稍后")

    # 清空旧 tasks
    db.execute(delete(PlanTask).where(PlanTask.plan_id == plan.id))
    db.flush()

    async def _trigger_llm():
        await plan_service.generate_plan_async(
            user_id=user_id, thread_id=card_thread.id,
            plan_card_id=UUID(card["card_id"]),
            study_plan_id=plan.id,
        )

    return HandlerResult(
        response_result={"study_plan_id": str(plan.id)},
        card_patch={
            "state": "pending",
            "payload": {"rationale": "正在重新生成…", "tasks": []},
            "actions": [],
        },
        post_commit_async=_trigger_llm,
    )
```

---

## 8. DeepSeek + LLM Plan 服务

### 8.1 `services/deepseek.py` 职责

```python
class DeepSeekClient:
    def __init__(self, settings):
        self._base_url = settings.deepseek_base_url.rstrip("/")
        self._api_key = settings.deepseek_api_key
        self._default_model = settings.deepseek_model
        self._timeout = httpx.Timeout(30.0, connect=5.0)

    async def chat_completion_with_tool(
        self,
        *,
        messages: list[dict],
        tool: dict,          # 单个 tool（function calling）
        max_tokens: int = 2048,
        temperature: float = 0.3,
        model: str | None = None,
    ) -> DeepSeekResponse:
        ...
```

**重试策略：** 最多 3 次尝试（原始 + 2 retry），指数退避 1s / 2s；每次失败写一行 `plan_generations.status='failed'`，最后一次 attempts 耗尽才 raise。

**错误分类（`DeepSeekErrorCode`）：**
- `timeout` — 连接 / 请求 timeout
- `http_5xx` — 服务端 5xx
- `http_4xx` — 鉴权 / 限流（不重试）
- `invalid_json` — response.choices[0].message.tool_calls[0].function.arguments 不是 valid JSON
- `no_tool_call` — 模型没走 function calling（返了纯 text）
- `schema_violation` — Pydantic 校验 tool_call.arguments 失败

### 8.2 `services/llm_plan.py`

```python
# apps/agent/app/services/llm_plan.py

PROPOSE_PLAN_TOOL = {
    "type": "function",
    "function": {
        "name": "propose_plan",
        "description": "为用户生成 14 天 408 考研学习计划",
        "parameters": {
            "type": "object",
            "required": ["tasks", "rationale"],
            "properties": {
                "rationale": {
                    "type": "string",
                    "description": "简述排期策略，100-300 字",
                    "maxLength": 500,
                },
                "tasks": {
                    "type": "array",
                    "minItems": 10, "maxItems": 40,
                    "items": {
                        "type": "object",
                        "required": ["date_offset", "section", "task_type", "title",
                                     "estimated_minutes", "point_ids"],
                        "properties": {
                            "date_offset": {"type": "integer", "minimum": 0, "maximum": 13},
                            "section": {"enum": ["DS", "CO", "OS", "CN"]},
                            "task_type": {"enum": ["lecture", "practice", "review", "diagnostic"]},
                            "title": {"type": "string", "minLength": 4, "maxLength": 80},
                            "description": {"type": "string", "maxLength": 300},
                            "estimated_minutes": {"type": "integer", "minimum": 15, "maximum": 180},
                            "point_ids": {
                                "type": "array", "minItems": 1, "maxItems": 5,
                                "items": {"type": "string"},
                            },
                        },
                    },
                },
            },
        },
    },
}


class LLMPlanTask(BaseModel):
    date_offset: int = Field(ge=0, le=13)
    section: Literal["DS", "CO", "OS", "CN"]
    task_type: Literal["lecture", "practice", "review", "diagnostic"]
    title: str = Field(min_length=4, max_length=80)
    description: str | None = Field(default=None, max_length=300)
    estimated_minutes: int = Field(ge=15, le=180)
    point_ids: list[str] = Field(min_length=1, max_length=5)

class LLMPlanResponse(BaseModel):
    rationale: str
    tasks: list[LLMPlanTask] = Field(min_length=10, max_length=40)

    @model_validator(mode="after")
    def validate_distribution(self):
        # 至少 10 天有 task
        dates_covered = {t.date_offset for t in self.tasks}
        if len(dates_covered) < 10:
            raise ValueError(f"计划日期覆盖不足（{len(dates_covered)}/14 天）")
        # 每科至少 3 条
        by_section = Counter(t.section for t in self.tasks)
        for sec in ["DS", "CO", "OS", "CN"]:
            if by_section[sec] < 3:
                raise ValueError(f"{sec} 科任务数不足（{by_section[sec]}/3）")
        return self


async def generate_plan_async(
    *,
    user_id: int,
    thread_id: UUID,
    plan_card_id: UUID,
    study_plan_id: UUID | None = None,
):
    """后台任务：调 LLM → 写 plan_tasks → emit card.update"""
    async with AsyncSessionLocal() as db:
        # 1. 构建 input context
        context = await _gather_context(db, user_id=user_id)

        # 2. 创建 plan_generations 行（status=pending）
        pg = PlanGeneration(
            user_id=user_id, plan_id=study_plan_id,
            status="pending", model=settings.deepseek_model,
            prompt_version="1.0", input_context_json=context,
        )
        db.add(pg); await db.commit()

        # 3. 调 DeepSeek
        try:
            prompt_messages = _build_prompt_messages(context)  # from plan_generate.md
            response = await deepseek_client.chat_completion_with_tool(
                messages=prompt_messages,
                tool=PROPOSE_PLAN_TOOL,
            )
            parsed = LLMPlanResponse.model_validate(response.tool_call_arguments)
        except (DeepSeekError, ValidationError) as exc:
            await _persist_failure(db, pg, exc)
            await _emit_degraded_plan_patch(
                thread_id=thread_id,
                plan_card_id=plan_card_id,
                message="计划生成暂不可用，请稍后点击重新生成。",
            )
            return

        # 4. 写 plan_tasks + study_plans
        if study_plan_id is None:
            plan = StudyPlan(
                user_id=user_id,
                valid_from=_today(),
                valid_to=_today() + timedelta(days=13),
                is_active=False,
                generation_context_json=context,
            )
            db.add(plan); await db.flush()
            study_plan_id = plan.id
        tasks_payload = _materialize_tasks(db, plan_id=study_plan_id, user_id=user_id, llm_tasks=parsed.tasks)
        pg.status = "succeeded"
        pg.parsed_plan_json = parsed.model_dump(mode="json")
        pg.plan_id = study_plan_id
        await db.commit()

        # 5. emit card.update
        await _emit_plan_active_patch(
            thread_id=thread_id,
            plan_card_id=plan_card_id,
            payload={
                "variant": "preview",
                "study_plan_id": str(study_plan_id),
                "for_date": _today().isoformat(),
                "rationale": parsed.rationale,
                "tasks": tasks_payload,
            },
        )
```

### 8.3 Prompt 文件（`app/prompts/plan_generate.md`）

```markdown
---
version: 1.0
model: deepseek-chat
max_tokens: 2048
temperature: 0.3
---

# System

你是 408 考研学习规划专家。根据学生的自我评估和 8 题诊断结果，为接下来 14 天生成分日任务清单。

输出约束：
1. 任务总数在 15-30 条之间
2. 覆盖 DS / CO / OS / CN 四科，每科至少 3 条
3. 至少 10 天有任务（不能堆在少数几天）
4. 每天总时长不超过 120 分钟（工作日）或 180 分钟（周末 = 周六日）
5. 优先薄弱科目：mastery_score < 0.5 的知识点要在前 7 天覆盖
6. 任务类型：lecture（看课/补概念）/ practice（练习题）/ review（回顾错题）/ diagnostic（阶段自测）
7. 每个 task 必须填 point_ids（1-5 个已学科目内的 id）

必须通过 propose_plan 函数返回结构化结果，不要返回自由文本。

# User

用户基础信息：
- 考试：{exam_code}，目标考试日期：{target_exam_date}
- 备考阶段：{phase}
- 学习节奏：工作日 {daily_minutes_weekday} 分钟 / 周末 {daily_minutes_weekend} 分钟

自我评估：
{self_assessment_block}

8 题诊断结果（得分 {diag_score}/100）：
{diagnostic_block}

薄弱知识点（mastery_score 由低到高，top 10）：
{mastery_block}

请生成从 {today_iso} 起 14 天的计划。
```

**`_build_prompt_messages(context)`** 用 Python `frontmatter` 库读 .md → `str.format(**context)` 填变量 → 拆 `# System` / `# User` 两段返回 OpenAI messages。

**`prompt_version` 字段在 plan_generations 表中冗余保存**，便于 prompt 版本漂移时做回溯分析。

### 8.4 降级路径测试

`tests/test_llm_plan_degrade.py` 必须覆盖：

| # | 场景 | mock | 预期 |
|---|------|------|------|
| 1 | DeepSeek 5xx 三次都失败 | `httpx.MockTransport` 返 503 | `plan_generations` 3 行 status=failed；plan_card state=active，payload.rationale 含"暂不可用"，actions=[regenerate] |
| 2 | 第一次 4xx 401 | mock 返 401 | 立即放弃（4xx 不重试），1 行 failed |
| 3 | 返 valid JSON 但 tasks 只有 5 条 | mock tool_call.arguments | ValidationError → 降级 |
| 4 | 返 valid JSON 但 DS 只有 1 条 task | mock | distribution 校验失败 → 降级 |
| 5 | 返 valid tool_call 但 day coverage=8 天 | mock | distribution 校验失败 → 降级 |
| 6 | 返纯文本不走 function call | mock message 无 tool_calls | `no_tool_call` → 降级 |
| 7 | 前两次 timeout，第三次成功 | mock | `plan_generations` 2 行 failed + 1 行 succeeded；plan 正常生成 |

---

## 9. Greeting 规则引擎

### 9.1 `services/greeting_service.py`

```python
DEFAULT_GREETING_TEMPLATE = (
    "距离 408 考试还有 {days_remaining} 天；"
    "{yesterday_completion_clause}。"
    "今天开始{today_phrase}的计划，需要从哪一项开始？"
)

def format_greeting(*, user_id: int, db: Session) -> dict:
    streak = _get_or_init_streak(db, user_id)
    plan = _get_active_plan(db, user_id)

    today = _local_today()
    days_remaining = (plan.valid_to if plan else _default_exam_date()) - today

    yesterday_completion_clause = _yesterday_completion_clause(db, user_id, today)
    today_phrase = _today_phrase(db, user_id, plan, today)

    text = DEFAULT_GREETING_TEMPLATE.format(
        days_remaining=max((_default_exam_date() - today).days, 0),
        yesterday_completion_clause=yesterday_completion_clause,
        today_phrase=today_phrase,
    )

    return {
        "greeting_text": text,
        "streak": {
            "current_streak_days": streak.current_streak_days,
            "longest_streak_days": streak.longest_streak_days,
            "last_active_date": streak.last_active_date.isoformat() if streak.last_active_date else None,
        },
        "emotional_tone": "default",
        "pinned_cards_ref": [],   # Slice 3 不实现
        "suggestion_bubbles": _build_bubbles(plan),
    }
```

### 9.2 `_build_bubbles` 固定 3 条（P5 决策）

```python
def _build_bubbles(plan):
    # Slice 3 硬编码 3 条，不用查 plan 细节
    return [
        {"id": "B1", "label": "从今日计划第一项开始", "kind": "action", "priority": "P1"},
        {"id": "B2", "label": "查看本周计划", "kind": "inquiry", "priority": "P2"},
        {"id": "B3", "label": "刷 3 题 DS", "kind": "action", "priority": "P3"},
    ]
```

**Slice 3 气泡点击行为：** 前端纯展示，点击**什么也不做**（只 console.log）。真实 action / inquiry 路由延后到 Journey #5 / Journey #12 切片。

### 9.3 `_yesterday_completion_clause` 实现

```python
def _yesterday_completion_clause(db, user_id, today):
    yesterday = today - timedelta(days=1)
    completed = db.scalar(
        select(func.count(PlanTask.id)).where(
            PlanTask.user_id == user_id,
            PlanTask.date == yesterday,
            PlanTask.completed_at.is_not(None),
        )
    )
    if completed is None or completed == 0:
        return "昨天没有完成记录"
    return f"昨天完成了 {completed} 条任务"
```

### 9.4 Emit greeting 的时机

仅在 `ensure_initial_home_messages` 判定 stage=completed **且** 今日首次访问（`streak.last_active_date != today`）时推一条 `greeting` 卡。更新 streak 在同事务内。

**今日再次访问：** `last_active_date == today`，`ensure_initial_home_messages` 直接跳过 greeting emit（last_event_seq > 0 已经跳过，greeting 是 emit 判断的额外一层）。

---

## 10. 前端架构

### 10.1 目录扩展

```
apps/web/src/
├── components/agent/
│   ├── MessageItem.vue                        # Slice 2 已有
│   ├── parts/{TextPart.vue,CardPart.vue}      # Slice 2 已有
│   ├── cards/
│   │   ├── registry.js                        # 改：注册 4 个新 renderer
│   │   ├── SelfAssessmentCard.vue             # Slice 2 已有
│   │   ├── OnboardingWelcomeCard.vue          # 新
│   │   ├── DiagnosticTestCard.vue             # 新（含 pending 态 skeleton）
│   │   ├── PlanCard.vue                       # 新（含 pending 态 skeleton）
│   │   └── GreetingCard.vue                   # 新
│   └── OnboardingProgressRail.vue             # 新：顶部进度条，纯展示由 onboarding_welcome 卡 payload 驱动（optional，可以让 OnboardingWelcomeCard 直接渲染）
├── services/
│   └── cardActionClient.js                    # 不改
├── stores/
│   └── useAgentHomeStore.js                   # 不改（applyCardPatch 已通用）
└── composables/agent/
    └── useAgentHomePage.js                    # 不改
```

**前端 store 零改动** — 验证了 Slice 2 parts-based 架构的扩展性。

### 10.2 OnboardingWelcomeCard.vue（进度条 UI）

```vue
<template>
  <article v-if="state !== 'archived'" class="onboarding-rail">
    <header>
      <h3>首次使用 · 3 步完成初始化</h3>
      <p>{{ welcomeText }}</p>
    </header>
    <ol class="steps">
      <li v-for="step in steps" :key="step.id" :data-status="step.status">
        <span class="step-icon">{{ iconFor(step.status) }}</span>
        <div class="step-body">
          <strong>{{ step.title }}</strong>
          <span class="step-desc">{{ step.description }}</span>
        </div>
      </li>
    </ol>
  </article>
</template>
```

**状态语义：** 这张卡永远跟在 welcome message 里；随着 stage 流转被 `card.update` 修改；到 `archived` 时组件返回空。

### 10.3 DiagnosticTestCard.vue 要点

- active 态：8 题 radio（每题 4 个选项），右下角"提交"按钮
- pending 态（Slice 3 诊断本身不会是 pending，此分支保留 skeleton 但不出触发）
- completed 态：每题显示"✓ 已选 X"或"✗ 已选 Y（正确是 Z）"+ 顶部"共答对 N/8"
- 提交前校验：8 题全答 → 按钮才 enable
- 计时：组件内 `startAt = performance.now()` 每题记 `time_spent_s`；提交 payload 按 §4.4.2 格式

### 10.4 PlanCard.vue 要点

三态：

| state | 渲染 |
|-------|------|
| `pending` | Skeleton（灰色占位条 + "AI 正在根据你的诊断结果生成计划..."）+ spinner |
| `active` | 顶部 rationale → 14 天按日分组的 task 列表（每天一张子卡，task 按 section 排序）→ 底部两按钮 `[采纳][重新生成]` |
| `completed` | 同 active 但按钮 disabled + 顶部加"✓ 已采纳 2026-04-22"badge |

**Regenerate 交互：** 点击后前端**不做乐观 UI**，立即 disable 两按钮 → 等 `card.update state=pending` 回来 → skeleton 显示 → 再等 `card.update state=active` → 重新展示 plan。

**降级态识别：** state=active 但 `tasks.length === 0` **且** rationale 含"暂不可用" → 展示简化错误 UI（"生成失败，请点击重新生成"），保留 regenerate 按钮。

### 10.5 GreetingCard.vue 要点

- 顶部 `emotional_tone` 图标（default = 👋）
- `greeting_text`（Slice 3 纯字符串）
- streak 胶囊："连续学习 {current_streak_days} 天"
- `suggestion_bubbles[]` 横排胶囊按钮（Slice 3 点击只 console.log）
- **无主动作**，`actions = []`

### 10.6 registry.js 改造

```js
import SelfAssessmentCard from './SelfAssessmentCard.vue'
import OnboardingWelcomeCard from './OnboardingWelcomeCard.vue'
import DiagnosticTestCard from './DiagnosticTestCard.vue'
import PlanCard from './PlanCard.vue'
import GreetingCard from './GreetingCard.vue'

const CARD_REGISTRY = new Map([
  ['self_assessment:1', SelfAssessmentCard],
  ['onboarding_welcome:1', OnboardingWelcomeCard],
  ['diagnostic_test:1', DiagnosticTestCard],
  ['plan_card:1', PlanCard],
  ['greeting:1', GreetingCard],
])

export function resolveCardRenderer(card = {}) {
  const cardType = String(card?.card_type || '').trim()
  const versionMajor = String(card?.card_version || '1').split('.')[0] || '1'
  return CARD_REGISTRY.get(`${cardType}:${versionMajor}`) || null
}
```

Unknown card 处理：CardPart.vue 已有兜底（渲染灰色占位 + "未知卡片类型"），Slice 3 不改。

---

## 11. SSE 短轮询与异步结果交付

### 11.1 问题

Slice 2 是"用户操作 → 同步写库 → 返 200 + 前端重连拉 `card.update`"。Slice 3 plan 生成是**后端异步**：

1. 用户 POST diagnostic_test.submit → 后端写诊断结果 + 推 plan_card(pending) → 返 200
2. 后端 background task 跑 LLM ~20s
3. LLM 完成 → 后端写 plan_tasks + emit `card.update` 到 `thread_events`

前端在第 1 步末尾的重连已经完成，拿到 pending 卡；第 3 步的 card.update 如何到达前端？

### 11.2 方案：SSE endpoint 改成"事件循环 + DB 短轮询"

Slice 1 的 `iter_thread_stream` 是"把现有 events 吐完 + 心跳"；Slice 3 改造为：

```python
def iter_thread_stream(thread_id, user_id, *, initial_events, last_event_id, poll_interval_s=1.0):
    last_seq = last_event_id or 0
    # 1. 先吐 initial_events（历史补齐）
    for ev in initial_events:
        yield format_sse_event(seq=ev.seq, event_name=ev.event_name, payload=ev.payload)
        last_seq = ev.seq

    # 2. 轮询新事件
    while True:
        time.sleep(poll_interval_s)
        with SessionLocal() as db:
            new_events = db.scalars(
                select(ThreadEvent).where(
                    ThreadEvent.thread_id == thread_id,
                    ThreadEvent.seq > last_seq,
                ).order_by(ThreadEvent.seq.asc())
            ).all()
        for row in new_events:
            yield format_sse_event(seq=row.seq, event_name=row.event_name, payload=row.payload)
            last_seq = row.seq
        if not new_events:
            yield ": ping\n\n"  # 心跳
```

**poll_interval 配置：** `settings.sse_poll_interval_seconds = 1.0`（新增）。

**为什么 1s 可接受：** MVP 用户不会每秒操作；plan 生成 20s 的 overhead 是 LLM 本身，DB 轮询 1s 延迟相对很小。Slice 4 上 in-memory queue 降到 <100ms。

### 11.3 权衡

| 方案 | 优 | 缺 |
|------|----|----|
| ✅ **DB short polling（Slice 3 选）** | 单一数据源（thread_events）；进程重启不丢事件；单进程单元测试简单 | DB 查询压力（单用户 1 qps / 空闲连接）；事件延迟 0~1s |
| asyncio.Queue | 零延迟 | 进程重启丢队列；需要处理"正在 listen 但 queue 未注册"边界 |
| Redis pub/sub | 可横向扩 | 多一个基础设施依赖，违背 MVP 原则 |

**前端无感：** SSE 事件编码不变，`useAgentHomeStore.applyCardPatch` 照样处理。

### 11.4 连接管理

- SSE endpoint 仍然是 `GET /api/v1/threads/{id}/stream`（不变）
- 前端断连 → 5s 自动重连（Slice 1 已实现）→ 带 `Last-Event-ID` → 后端从该 seq 之后继续吐
- 单用户并发连接：Slice 3 不限制（低频 MVP 不会触发）；Slice 4 需要时加 per-thread 单连接锁

---

## 12. 配置新增

`apps/agent/.env.example` 追加：

```bash
# DeepSeek（config.py 字段 Slice 2 已留）
DEEPSEEK_API_KEY=              # 实际调用需要；为空时跳过 LLM 直接降级
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat

# Slice 3: SSE 短轮询间隔（秒）
SSE_POLL_INTERVAL_SECONDS=1.0

# Slice 3: LLM plan 生成超时（秒）
LLM_PLAN_TIMEOUT_SECONDS=30

# Slice 3: 测试钩子
# 可选值 'diagnostic_test.submit' / 'plan_card.adopt' / 'plan_card.regenerate' / 'llm_plan'
AGENT_FORCE_ACTION_ERROR=
```

`app/core/config.py` Slice 3 新增字段：

```python
sse_poll_interval_seconds: float = 1.0
llm_plan_timeout_seconds: int = 30
llm_plan_max_retries: int = 2   # 原始 + 2 retry = 3 次
llm_plan_prompt_version: str = "1.0"
default_exam_date: date = date(2026, 12, 19)
default_daily_minutes_weekday: int = 60
default_daily_minutes_weekend: int = 120
default_study_phase: str = "first_pass"
```

---

## 13. 文件清单

### apps/agent（新增 / 改动）

| 文件 | 作用 | 新/改 |
|------|------|-------|
| `alembic/versions/0003_slice3_onboarding_llm.py` | 7 表 + learning_activities ALTER | 新 |
| `app/models/diagnostic_test.py` | ORM `DiagnosticTest` | 新 |
| `app/models/diagnostic_answer.py` | ORM `DiagnosticAnswer` | 新 |
| `app/models/study_plan.py` | ORM `StudyPlan` | 新 |
| `app/models/plan_task.py` | ORM `PlanTask` | 新 |
| `app/models/user_knowledge_state.py` | ORM `UserKnowledgeState` | 新 |
| `app/models/user_activity_streak.py` | ORM `UserActivityStreak` | 新 |
| `app/models/plan_generation.py` | ORM `PlanGeneration` | 新 |
| `app/models/__init__.py` | re-export 7 个新 | 改 |
| `app/cards/onboarding_welcome.py` | Pydantic schema（step / current_step） | 新 |
| `app/cards/diagnostic_test.py` | Pydantic schema（submit payload） | 新 |
| `app/cards/plan_card.py` | Pydantic schema（adopt / regenerate 空 payload） | 新 |
| `app/cards/greeting.py` | Pydantic schema（payload 结构） | 新 |
| `app/data/diagnostic_seed_408.json` | 8 题种子 | 新 |
| `app/prompts/__init__.py` | frontmatter 读取辅助 | 新 |
| `app/prompts/plan_generate.md` | LLM prompt with frontmatter | 新 |
| `app/services/handlers/base.py` | `CardActionHandler` 协议 + `HandlerResult` | 新 |
| `app/services/handlers/__init__.py` | 注册表 + `resolve()` | 改（Slice 2 只有 1 行 import） |
| `app/services/handlers/self_assessment.py` | 改造为 Handler 类 + 扩 emit welcome patch & diagnostic emit | 改 |
| `app/services/handlers/diagnostic_test.py` | 新 handler（submit） | 新 |
| `app/services/handlers/plan_card.py` | 新 handler 对（adopt + regenerate） | 新 |
| `app/services/deepseek.py` | httpx AsyncClient + 重试 + 错误分类 | 新 |
| `app/services/llm_plan.py` | Prompt 构造 + function call + parse + plan 物化 | 新 |
| `app/services/diagnostic_seed.py` | 加载 seed JSON + JOIN questions | 新 |
| `app/services/diagnostic_service.py` | build_active_card / build_stats | 新 |
| `app/services/plan_service.py` | build_pending_card / generate_plan_async / emit_*_patch | 新 |
| `app/services/greeting_service.py` | format_greeting / bubbles / streak tick | 新 |
| `app/services/onboarding_service.py` | derive_stage / emit_welcome_progress_card / emit_welcome_patch | 新 |
| `app/services/background_tasks.py` | `submit(coro)` + 失败日志 | 新 |
| `app/services/stream_service.py` | iter_thread_stream 短轮询（替代 thread_service.iter_thread_stream） | 新 |
| `app/services/thread_service.py` | `ensure_initial_home_messages` 改为 stage dispatcher；移除旧 iter_thread_stream | 改 |
| `app/services/card_service.py` | 重构为 handler registry + post-commit async + 新增 errors | 改 |
| `app/api/v1/threads.py` | 换接 stream_service | 改（轻量） |
| `app/core/config.py` | Slice 3 新增 8 字段（见 §12） | 改 |
| `app/main.py` | 无改动（lifespan 已有） | — |
| `tests/test_0003_migration.py` | 迁移验证 | 新 |
| `tests/test_handlers_registry.py` | 注册表 + unknown_action / wrong_state | 新 |
| `tests/test_diagnostic_flow.py` | 全绿路径 + 错题率边界 | 新 |
| `tests/test_mastery_update.py` | §7.3 公式 | 新 |
| `tests/test_llm_plan_success.py` | mock 成功 | 新 |
| `tests/test_llm_plan_degrade.py` | §8.4 的 7 个降级用例 | 新 |
| `tests/test_plan_adopt.py` | adopt + 并发防护 | 新 |
| `tests/test_plan_regenerate.py` | regenerate + 防狂点 10s | 新 |
| `tests/test_greeting_rule.py` | 3 种 streak 场景 + 模板填充 | 新 |
| `tests/test_onboarding_stage_machine.py` | 各 stage 派生 | 新 |
| `tests/test_sse_polling.py` | 新事件在 1~2s 内吐到流 | 新 |
| `tests/test_initial_home_messages.py` | 从 Slice 2 扩展：各 stage 回填卡片 | 改 |

合计：约 32 新文件 + 8 改文件，后端 ~2500 行。

### apps/web（新增 / 改动）

| 文件 | 作用 | 新/改 |
|------|------|-------|
| `src/components/agent/cards/OnboardingWelcomeCard.vue` | 进度条 UI | 新 |
| `src/components/agent/cards/DiagnosticTestCard.vue` | 8 题作答 + 计时 + 结果回显 | 新 |
| `src/components/agent/cards/PlanCard.vue` | 三态 + regenerate 交互 | 新 |
| `src/components/agent/cards/GreetingCard.vue` | 问候 + bubbles | 新 |
| `src/components/agent/cards/registry.js` | 注册 4 个新 renderer | 改 |
| `src/components/agent/parts/CardPart.vue` | 补 pending 态 skeleton fallback（当 renderer 不处理 pending） | 改（轻） |
| `src/components/agent/cards/_shared/CardSkeleton.vue` | 通用 skeleton 组件 | 新 |
| `src/stores/useAgentHomeStore.js` | 不改 | — |
| `src/composables/agent/useAgentHomePage.js` | 不改 | — |
| `src/services/cardActionClient.js` | 不改 | — |

合计：约 6 新文件 + 1 改文件，前端 ~1200 行。

### 不动 / 明确 hands-off

- `src/services/agentSseClient.js`（断线重连已可用）
- `src/services/apiClient.js`、auth 相关
- `apps/api/*` — 零改动
- `src/router/index.js` — Slice 3 不加路由

---

## 14. 提交序列

| 顺序 | commit message | 范围 |
|---:|---|---|
| 1 | `docs(kaoyan-agent): Slice 3 design` | 本文件 |
| 2 | `feat(agent): Slice 3 schema migration and ORM` | 0003 migration + 7 ORM + models/__init__ + config |
| 3 | `refactor(agent): card action handler registry` | Slice 2 self_assessment 抽成 Handler 类；card_service 重构；注册表基础设施 |
| 4 | `feat(agent): diagnostic card flow` | seed JSON + diagnostic_service + DiagnosticTestSubmitHandler + mastery 更新 + 单测 |
| 5 | `feat(agent): DeepSeek client and LLM plan service` | deepseek.py + llm_plan.py + prompts + plan_generations 日志 + 降级 7 用例单测 |
| 6 | `feat(agent): plan_card adopt and regenerate` | plan_card handlers + background task + study_plan 激活 + 单测 |
| 7 | `feat(agent): SSE short polling and onboarding stage machine` | stream_service 改造 + onboarding_service + ensure_initial_home_messages 重构 + 单测 |
| 8 | `feat(agent): greeting rule engine` | greeting_service + streak tick + 单测 |
| 9 | `feat(web): Slice 3 card renderers` | 4 新 renderer + registry + skeleton 组件 |
| 10 | （可选）`fix(*): ...` | 手测验收脚本发现的 bug 专项修 |

---

## 15. 验收脚本（PR merge gate）

| # | 操作 | 预期 |
|---|------|------|
| 0 | `cd apps/agent && alembic upgrade head` | revision `0003_slice3_onboarding_llm` 在 `alembic_version_kaoyan_agent`；7 张表存在；`learning_activities` CHECK 已含 `plan_adoption` |
| 1 | 用全新用户进 `/agent` | 看到：①进度条卡（3 步 pending/active/pending）②self_assessment 卡 active（Slice 2 行为） |
| 2 | 提交 self_assessment | self_assessment 卡 completed；进度条卡第 1 步 → done、第 2 步 → active；新增 diagnostic_test 卡 active；DB self_assessments 4 行（同 Slice 2）|
| 3 | 作答 8 题（混对错）→ 提交 | diagnostic 卡 completed（显示对错 + 分数）；进度条第 2 步 done / 第 3 步 active；新增 plan_card(pending) skeleton；DB `diagnostic_tests.completed_at IS NOT NULL`、`diagnostic_answers` 8 行、`user_knowledge_states` ≥1 行、`plan_generations` 1 行 status=pending |
| 4 | 等待 5-30s（LLM 生成） | plan_card 从 pending → active；渲染 rationale + 14 天 tasks；DB `plan_generations` status=succeeded、`study_plans` 1 行 `is_active=FALSE`、`plan_tasks` 15-30 行；Pydantic 分布校验通过 |
| 5 | 点"采纳" | plan_card → completed（按钮消失 + ✓ 已采纳 badge）；进度条 state=archived（DOM 消失）；DB `study_plans.is_active=TRUE`、`learning_activities(type=plan_adoption)` 1 行 |
| 6 | 同 idempotency_key 再 POST adopt | 200 + 相同响应；DB 没重复写 |
| 7 | F5 刷新 | 历史消息回放（welcome message、self_assessment 完成卡、diagnostic 完成卡、plan 完成卡）；无新推送；连接状态 ok |
| 8 | `DEEPSEEK_API_KEY=invalid_key`，新用户走到第 3 步 | plan_card 先 pending 再转 active state，但 `tasks=[]` + rationale="LLM 暂不可用..." + `[重新生成]`按钮；`plan_generations` 3 行 failed + error_code/message 记录 |
| 9 | 同上，点"重新生成" | 按钮立即 disable；卡片再回 pending；5-30s 后再次 active；若仍失败则显示同样降级 UI |
| 10 | 抓 step 4 的 plan_card，用 curl 构造"返回 DS 只有 1 条"的假 LLM 响应（`AGENT_FORCE_ACTION_ERROR=llm_plan`）| `plan_generations` status=failed + error_code=`schema_violation`；plan 降级；`plan_tasks` 不写 |
| 11 | 等 plan 生成中（state=pending 期间）再点"重新生成" | 503 `llm_unavailable`（10s 防抖） |
| 12 | 调时钟 +1 天（或 psql 直接改 `user_activity_streaks.last_active_date = today-1`），重进 `/agent` | 看到：历史消息 + 1 张 greeting 卡；streak 显示"连续学习 2 天"；3 条气泡展示；无新 onboarding 卡（stage=completed 短路） |
| 13 | 同一日再次访问 `/agent` | 不重复推 greeting；last_event_seq > 0 跳过；历史消息回放 |
| 14 | 调时钟 +3 天（跳过 1 天）；重进 | greeting 显示"连续学习 1 天"（streak 重置） |
| 15 | curl `diagnostic_test.submit` 只传 7 条 answer | 422 `schema_invalid` + `field: answers` |
| 16 | curl 传不属于该 test 的 question_uid | 404 `diagnostic_question_not_found` |
| 17 | 重启 apps/agent 进程，前端 SSE 自动断线重连 | 不重复推 onboarding / greeting / plan；`Last-Event-ID` 续传 |
| 18 | `pytest apps/agent/tests/` | 全绿（12+ 新测试文件） |
| 19 | 访问 `/`、`/exam-select`、`/wrong-book`、`/mock-exam/*` | 同 Slice 2，无回归 |

---

## 16. 已知风险 & 决策

| 风险 | 缓解 |
|------|------|
| DeepSeek API 在国内网络下偶发超时 | 30s timeout + 2 次重试 = 最多 90s 总延迟；降级路径有完整测试；前端 pending 态有"正在生成…"友好提示 |
| LLM 返回 tasks 分布不合理（比如全堆前 3 天）| Pydantic `@model_validator` 强制"至少 10 天有 task / 每科至少 3 条"；违反 → schema_violation → 降级 |
| prompt 漂移（调 prompt 后旧代码不兼容新输出） | `prompt_version` 字段 + `plan_generations.prompt_version` 冗余落库；PR 修改 `plan_generate.md` MUST bump version |
| DB 短轮询 1s 间隔，高并发时 DB CPU 会被打到 | MVP 不做负载测试；记录为 Slice 4 事项（引入 in-memory queue 或 LISTEN/NOTIFY）|
| adopt 并发两次写入两个 is_active=TRUE plan | 部分唯一索引 `uq_plans_user_active WHERE is_active=TRUE` 天然拦截；第二次 `IntegrityError` → 500；前端按钮应该 disable 避免触发 |
| regenerate 并发（防抖只有 10s） | 10s 足够覆盖 LLM 生成；前端按钮在 pending 态 disable |
| `plan_adoption` 的 `ref_type="plan_task"` 但 `ref_id` 存 `StudyPlan.id` | 未来报表口径可能误读；后续 migration 新增 `study_plan` ref_type，并把 adopt 写入语义改为 `ref_type="study_plan"` |
| `plan_generations.status='pending'` 可能因后台线程异常退出而成为孤儿 | 后续按 `started_at + timeout_window < now()` 清理 orphan pending，再允许用户重新生成 |
| `user_knowledge_states` 公式 S3-E 未覆盖 8 题外的 points | 接受；Slice 4+ 首次 practice 时补；plan 生成 prompt 只用"已知的 points"，不假设全知识图谱 |
| diagnostic seed JSON 题目被运营删除 | JOIN `public.questions` 时缺失 → 启动时 `diagnostic_service.load_seed()` 校验，若有缺失直接报错阻止 app 启动；避免 runtime 发现 |
| `target_exam_date` 硬编码 2026-12-19 会过期 | config.py `default_exam_date` 字段，v1.1 改动。**Slice 3 不做"goal 设置卡"** |
| Welcome 进度条卡持久化在 `messages.content`，v1.1 给 welcome 加内容会带老用户一起迁移 | 接受；Slice 3 welcome schema 稳定（steps/current_step 结构通用）；后续变更走 card_version bump（`1.1`），前端 registry 按 MAJOR 兼容 |
| Welcome archived 态还保留在 messages 里，前端不渲染但仍占空间 | 接受；v1.1 若要收拾历史消息再补 DB `archived_at` 字段软删 |

---

## 17. Slice 3 明确不做

| 功能 | 延后 |
|------|-----|
| Deep 诊断（20+ 题；parent_test_id 链） | v1.1 |
| `study_goals` / `study_baselines` 落库 + 对应卡片 | Slice 4 或 Journey #1 精细化 |
| Onboarding `auth_set` / `goal_set` / `baseline_set` 显式卡片 | 同上 |
| LLM 流式 plan 渲染（token-by-token） | v1.1 |
| Plan 局部编辑（拖任务 / 换时长 / 跳过）| Slice 4 |
| plan_task 点击进入 practice / lecture 页面 | Slice 5 / 6 |
| Greeting 情感连接（≥3 天断档"X 天没见"） | v1.1 |
| Greeting 时段变种（早中晚） | v1.1 |
| Pinned Cards 规则引擎 | 合入 main 后 |
| 推荐气泡动态规则（P0~P4） | Slice 5+ |
| `agent_greetings` / `daily_open_events` 表 | Journey #2 精细化 |
| In-memory SSE pub-sub | Slice 4 性能优化 |
| 多进程部署 | 部署时 |
| jsonschema 运行时校验（验证 LLM 出参用 Pydantic 已足） | 真需要 schema 动态加载时 |
| Slice 3 内的 plan 历史版本 / 撤销 | v1.1 |
| `onboarding_states` 表 | 数据需要派生以外的额外属性时才补 |

---

## 18. PR 描述模板

```
## Summary

Walking Skeleton Slice 3 (Web-first): LLM + full Onboarding
— onboarding_welcome progress rail + diagnostic_test (basic, 8 questions) + plan_card (LLM-generated, preview → adopted) + greeting (rule-based).

apps/agent:
- Alembic 0003: 7 tables (diagnostic_tests / diagnostic_answers / study_plans / plan_tasks / user_knowledge_states / user_activity_streaks / plan_generations) + learning_activities CHECK extended with 'plan_adoption'
- Handler registry refactor: card_service routes via (card_type, action_id) → CardActionHandler; allowed_states / post_commit_async contract
- DeepSeek client (httpx async, 3-attempt retry, typed errors) + function-calling-based plan generator (plan_generate.md v1.0 prompt)
- Onboarding stage machine derived from data (no onboarding_states table); ensure_initial_home_messages replays appropriate cards per stage
- SSE short polling (1s) replaces Slice 2 "POST → reconnect" hack; delivers async LLM results via existing card.update event
- Greeting rule engine (streak tick + fixed 3 bubbles template)

apps/web:
- 4 new card renderers: OnboardingWelcomeCard (progress rail) / DiagnosticTestCard (8-question form with timer) / PlanCard (pending skeleton + active list + adopt/regenerate) / GreetingCard
- CardPart pending-state skeleton fallback
- Store / composable / SSE client unchanged (Slice 2's parts-based foundation already generic)

## Test plan
- [ ] alembic upgrade head → 7 tables + learning_activities CHECK has plan_adoption
- [ ] pytest apps/agent/tests/ green (~12 new test files)
- [ ] New user: welcome rail + self_assessment → 4 rows; submit → diagnostic card appears, rail step 1 done
- [ ] 8-question diagnostic submit → diagnostic_tests.completed_at set, plan_card(pending) appears
- [ ] LLM completes (5-30s) → plan_card active with 15-30 tasks, rationale text visible
- [ ] Adopt plan → study_plans.is_active=TRUE, welcome rail archived, plan_adoption learning_activity written
- [ ] Force DEEPSEEK_API_KEY=invalid → plan_card shows "LLM unavailable" state with regenerate button
- [ ] Regenerate during pending → 503 llm_unavailable (10s debounce)
- [ ] Same idempotency_key on adopt replay → 200 same response, no DB duplicates
- [ ] Time warp +1 day → greeting appears with streak=2, 3 bubbles; no onboarding cards
- [ ] Time warp +3 days → streak resets to 1
- [ ] Kill agent, reconnect → Last-Event-ID resumes without duplicate onboarding/plan cards
- [ ] /exam-select / /wrong-book / /mock-exam regression OK

## Rollback

Single-migration rollback: `alembic downgrade 0002_slice2_card_round_trip`. Frontend rollback = revert PR (Slice 2 store & registry are backwards compatible with unknown card_type).
```
