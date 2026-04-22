# Walking Skeleton — Slice 4：Plan-Driven Practice（Web-first 版）

**锚决策：** [../decisions/web_first_pivot.md](../decisions/web_first_pivot.md)（2026-04-22 pivot）；[../decisions/kaoyan_agent_slice_plan.md](../decisions/kaoyan_agent_slice_plan.md)（Slice 1–3 Walking Skeleton 闭环，Slice 4 按旅程扩展）；[../decisions/journey_5_practice.md](../decisions/journey_5_practice.md)（Journey #5 主动刷题，P1–P10 子决策）；[../decisions/agent_protocol_2_cards.md](../decisions/agent_protocol_2_cards.md)

**目标：** 打通"plan → practice → 数据回写"的第一条端到端链路 — 用户在 home thread 的 `plan_card` 上点某个 `plan_task` → 前端 POST `/threads {kind:"practice", parent_thread_id, ref:{plan_task_id}}` → 后端开出 practice thread + 10 题 → 用户逐题作答（学习模式、即时判分、错题自动入本、mastery 回写）→ 第 10 题提交后 emit `practice_summary` + plan_task 标记完成 + home 的 plan_card patch 对应任务打勾。

**前置：** `feature/kaoyan-agent` 含 Slice 1 / Slice 2 / Slice 3 合入。Slice 3 在 commit `fa6bbbc` 提交，后端验证 `34 passed`。Slice 4 从此基线向前走。

---

## 0. Slice 3 基线事实

| 项 | 事实 |
|---|---|
| 合入状态 | Slice 3 已在 `feature/kaoyan-agent` 合入（commit `fa6bbbc`）|
| 后端测试 | `cd apps/agent && py -m pytest tests -q` → `34 passed` |
| Slice 3 后的链路 | 四科自评 → 8 题诊断 → DeepSeek 生成 14 天计划（16 task）→ adopt → `study_plans.is_active=TRUE` |
| `plan_tasks` 形态 | Slice 3 LLM 产出字段：`date / section(DS/CO/OS/CN) / task_type / title / estimated_minutes / point_ids=[] / narrative / sort_order`；Slice 3 不使用 `ref_json / task_source(非 auto) / rolled_* / completed_at / skipped_at` |
| 后端题库 | `public.questions` 共 846 道；`single_choice` 720 道（ds 197 / co 199 / os 180 / cn 144）；`structured_text` 126 道；**`section` 字段为小写**（seed/plan_task 侧为大写，Slice 3 在序列化时 upper()） |
| 错题本遗产 | `public.wrong_book_items` 表已存在（`user_id / exam_code / question_uid / year / question_id / count / last_triggered_at`），由 legacy `apps/api/*` 写入；Web-first pivot 下 legacy exam session 路径正在被淘汰 |
| Handler 注册表 | `app/services/handlers/` 以 `CardActionHandler` 协议 + `_REGISTRY` 路由 4 个 action；加新卡 action 只需新增一个 handler 类 + 一行 `register()` |

---

## 0.1 前置 — Slice 3 实际实现与 Slice 4 的接口

Slice 4 必须以 Slice 3 合入后的实际代码为基线，下面是 Slice 4 实现时最容易误读的"Slice 3 现状"：

| 项 | Slice 3 现状 | Slice 4 影响 |
|---|---|---|
| `create_or_get_thread` 硬编码 | [thread_service.create_or_get_thread](../../../apps/agent/app/services/thread_service.py) 里 `if kind != "home": raise 422 unsupported_thread_kind` | Slice 4 **必须**放开 `kind="practice"`（见 §5.2）；保留 home 单例；practice 必须带 `parent_thread_id` + `ref.plan_task_id` |
| `ensure_initial_home_messages` | 只处理 home thread（`if thread.kind != "home": return []`） | Slice 4 引入 `ensure_initial_practice_thread_messages`（见 §5.3），按 `practice_sessions` 有无与 `question_attempts` 数量决定续推哪一题；home 逻辑不改 |
| `find_latest_card_by_type` | 按 `user_id` 跨所有 message 扫（见 [thread_events.py](../../../apps/agent/app/services/thread_events.py) L151），**不按 thread 过滤** | Slice 4 从 practice thread handler 里 patch home thread 的 `plan_card` 时直接复用；无需扩 API |
| `follow_up_messages` / `follow_up_card_type_patches` | [card_service._execute_uncached_card_action](../../../apps/agent/app/services/card_service.py) L101–113：前者 emit 到当前 action 所在 thread，后者按 user 范围查最新 `card_type` 并 patch | Slice 4 `practice_question.submit` handler 用 `follow_up_messages` 续推下一题到 practice thread，**用 `follow_up_card_type_patches` 把 `plan_card` 打勾落在 home thread**（因为 plan_card 只在 home）|
| `plan_tasks.completed_at` / `skipped_at` | Slice 3 CHECK 已允许但不写（`NOT (completed_at IS NOT NULL AND skipped_at IS NOT NULL)`） | Slice 4 在 practice session 完成时写 `completed_at=now()`；`skipped_at` 仍不用 |
| `LearningActivity` CHECK | type 允许 `lecture / practice / review / concept_explained / diagnostic / self_assessment / plan_adoption`；ref_type 允许 `watch_session / practice_session / question_attempt / review_session / review_attempt / concept_explanation / diagnostic_test / self_assessment / plan_task` | Slice 4 需扩 type 允许 `practice_session`；ref_type 需扩 `study_plan`（顺手修 Slice 3 `plan_adoption` 语义错位，见 §3.6） |
| Plan section 大小写 | `public.questions.section` 小写；`plan_tasks.section` 大写（Slice 3 LLM 写入时维持 prompt 口径） | Slice 4 选题函数必须先 `.lower()` 再 SQL `WHERE section = ?`；**不改数据面** |
| `idempotency_keys.action` | Slice 3 每 handler 写自己的 `"<card_type>.<action_id>"` | Slice 4 延续：`"practice_question.submit"` |
| SSE 短轮询 | [stream_service.py](../../../apps/agent/app/services/stream_service.py) 对 thread 无限制（按 `thread_id` 拉 `thread_events`） | Slice 4 **零改动** — practice thread 的 SSE 直接复用 |
| 前端 card registry | [registry.js](../../../apps/web/src/components/agent/cards/registry.js) 已注册 5 个卡 | Slice 4 新增 2 个 renderer（`practice_question` / `practice_summary`）+ 改 `PlanCard.vue` 加点击 |
| 前端路由 | [router/index.js](../../../apps/web/src/router/index.js) Slice 3 未加路由；Slice 4 页面 `/agent/practice/:threadId` 新增 | 新路由 + 新 view；home 页面不改 |
| `useAgentHomeStore` | Slice 3 未改；store 只处理 home thread 事件 | Slice 4 新增 `useAgentPracticeStore`（或轻量复用）承接 practice thread 事件；store 之间**不共享状态** |

---

## 0.2 实施校准（2026-04-22）

本节记录 Slice 4 实施与验收后需要固化到文档的口径，避免后续继续按旧草案实现：

| 项 | 当前口径 |
|---|---|
| 选题随机化 | `practice_selection.py` 对 point pool 与 section pool 分别执行 `random.shuffle`；同一 task 在 7 天 exclude 之外再次生成题单时不应稳定复现同一前 10 题 |
| point/section 过滤 | Postgres 使用 JSONB `?|`，SQLite 使用 `json_each` 子查询；只有未知 dialect 才回退 Python 侧过滤，避免常规路径全表载入 |
| `practice_summary.state` | 固定为 `active`，表示只读终态；不使用 `completed` |
| `practice_question` submitted patch | patch payload 必须包含 `submitted:true`、`selected`、`correct`、`correct_answer`、`answer`、`analysis`、`time_spent_ms`、`submitted_at` |
| finished session submit | session 已非 `in_progress` 时返回 409 `card_state_invalid`；session 不存在仍返回 404 `practice_session_not_found` |
| wrong book UPSERT | insert 时写 `exam_code/year/question_id`；冲突时只更新 `count/last_triggered_at/updated_at`，不覆盖 legacy 元数据 |
| mastery confidence | practice 证据使用 `0.650`，已有 `confidence` 写回 `max(existing, 0.650)` |
| summary action | `PracticeSummaryCard.vue` 从 `card.actions` 渲染 `back_to_home` client action，不在组件内硬编码独立信息源 |
| 临时 Playwright 验收 | `apps/web/tests/slice4-agent-practice.temp.edge.spec.js` 覆盖 home plan task → practice thread → submit → summary 链路；文件名含 `.temp`，提交前需决定保留、改名或删除 |

---

## 1. 产品口径（8 项决策 — P1/P7/P8/P10 + S4-A~D）

Journey #5 P1–P10 sub-decisions 中与 Slice 4 直接相关的：

| # | 决策 | 含义 |
|---|------|------|
| **P1** | **默认作答模式 = 学习模式**（提交即看答案+解析） | Slice 4 `practice_question.state` 从 `active` → `submitted` 后，payload 带 `answer / analysis / correct` 回显；无"测试模式（完卷后看）"切换 |
| **P7** | **客观题提交后锁定** | `practice_question.submit` handler `allowed_states={"active"}`；已 submitted 的卡重提 → 409 `card_state_invalid` |
| **P8** | **掌握度更新 = 简单加权** | `new = clamp(old + α × (+1 / -1) × confidence, 0, 1)`，`α=0.1`，本次 practice 证据 `confidence=0.650`；已有 mastery 的 `confidence` 只提升不下调，避免覆盖未来更高置信度证据 |
| **P10** | **题单长度 = 10 题**（Journey 范围 3–20，Slice 4 取固定 10） | `practice_sessions.total_questions=10`；固定常量 `settings.practice_questions_per_session=10` |

Slice 4 本地决策（S4-A ~ S4-D）：

| # | 决策 | 含义 |
|---|------|------|
| **S4-A** | **题单生成策略 = 100% Plan-aligned**（Slice 4 只做 Journey §"题单生成策略" 表里的 70% 那档，不做 20% 薄弱 + 10% 随机混合） | 原因：Slice 3 的 `plan_tasks.point_ids` 字段 Slice 3 LLM 写空（`[]`），Slice 4 `point_ids` 有值时按 point 选；为空时 fallback 到 `plan_task.section`（小写匹配）随机。混合策略延后 Slice 5 |
| **S4-B** | **Slice 4 只做 `answer_type='single_choice'`** | 全科 720 道 single_choice 够用；`structured_text` 前端展示题干但提交按钮 disable + tooltip "主观题评分开发中"；LLM grading 留 Slice 5 |
| **S4-C** | **错题本 Slice 4 只落库不做 UI** | 复用 `public.wrong_book_items`（最小字段 `user_id / question_uid / count / last_triggered_at` + legacy `exam_code / year / question_id`），不新建 `kaoyan_agent.wrong_book_items`；Slice 4 `practice_summary` 卡只展示"本次错 3 题，已加入错题本"文案；独立错题本页/卡延后 Journey #6 |
| **S4-D** | **plan_task 完成判定 = practice session finish**（不是单题提交） | 10 题全部提交 or 用户中途"结束练习" → `plan_tasks.completed_at=now()` + 写 `learning_activities(type='practice_session', ref_type='plan_task', ref_id=plan_task.id)`；home `plan_card.payload.tasks[i]` 对应条目打勾 |

B 档默认（不单列决策，在代码里是常量）：

- `practice_questions_per_session = 10`（P10 固定，前端不展示题数切换 UI）
- `practice_default_mode = "study"`（P1 固定，不显式 mode 选择）
- 选题策略由 `services/practice_selection.py` 单函数 `select_questions(plan_task) -> list[Question]` 承载；Slice 4 不暴露 difficulty 分桶（`public.questions` 无 difficulty 字段，20/60/15/5 规则延后至 Slice 5 先加字段再分桶）
- 汇总卡固定字段：`correct / total / accuracy / time_spent_ms / wrong_question_uids / wrong_book_added / next_suggestion / plan_task_title`
- 幂等：会话创建（POST `/threads` kind=practice）走 `Idempotency-Key` header；卡片 action（`practice_question.submit`）复用 Slice 3 注册表口径 `"<card_type>.<action_id>"` + caller-provided `idempotency_key`

---

## 2. 范围

**做：**

- 0004 迁移：
  - 新增 2 张表（`kaoyan_agent.practice_sessions` / `kaoyan_agent.question_attempts`）
  - `learning_activities` CHECK 扩 `type` 允许 `practice_session`；`ref_type` 扩 `study_plan`
  - 顺手修 Slice 3 遗产：`UPDATE learning_activities SET ref_type='study_plan' WHERE type='plan_adoption' AND ref_type='plan_task'`（此前 ref_id 是 StudyPlan.id 但 ref_type 写成 plan_task，见 Slice 3 §16 遗留项）
- 后端：
  - `thread_service.create_or_get_thread` 放开 `kind="practice"`（带 `parent_thread_id` + `ref.plan_task_id` 双校验）
  - `thread_service.ensure_initial_practice_thread_messages`：按 `practice_sessions` 与 `question_attempts` 派生续推点（见 §5.3）
  - `services/practice_service.py`：会话创建 + 下一题 emit + finish 语义（plan_task 打勾 + learning_activity + plan_card patch）
  - `services/practice_selection.py`：选题（§6）
  - `services/handlers/practice_question.py`：`PracticeQuestionSubmitHandler`
  - `app/cards/practice_question.py` / `app/cards/practice_summary.py`：Pydantic schema
  - `plan_service` 新增 `patch_plan_card_task_completed(db, user_id, plan_task_id)` 辅助（见 §7.2）
  - `app/api/v1/threads.py`：POST 扩 `parent_thread_id` / `ref` 字段校验 + `kind="practice"` 分支
- 前端：
  - `src/components/agent/cards/PlanCard.vue` 改：tasks 列表变可点击；仅 `task_type='practice'` 可点击；已完成任务（`completed=true` 或 `completed_at` 非空）不可点；lecture/review 灰显
  - `src/components/agent/cards/PracticeQuestionCard.vue` 新
  - `src/components/agent/cards/PracticeSummaryCard.vue` 新
  - `src/components/agent/cards/registry.js` 注册 2 个新 renderer
  - `src/views/AgentPracticeView.vue` 新（practice thread 容器页）
  - `src/router/index.js` 添加 `/agent/practice/:threadId` 路由
  - `src/stores/useAgentPracticeStore.js` 新（或复用 home store 抽公共层，见 §8.6）
  - `src/services/agentPracticeClient.js` 新（POST `/threads` 创建 practice thread 的封装）
- 验收：§12 共 16 条 merge gate

**不做（明确推迟）：**

- Mastery-driven（20%）+ Exploratory（10%）混合选题（Slice 5）
- 主观题（`structured_text`）作答 / LLM grading（Slice 5）
- 错题本独立 UI（Journey #6）
- 中途"结束练习"按钮（Slice 4 MVP：必须做完 10 题才 finish；用户退出 tab 就是放弃，session 停留在 `in_progress`，不做 orphan 清理）
- 分屏对话（Journey #7 inline question）
- 题单长度用户选择（3/5/10/15/20 tab）
- Mastery 实时柱状图对比
- 测试模式 / 计时限时 / 限制"可改答案" 窗口（P7 已在 state machine 里天然锁定）
- `questions.difficulty` 字段 + 20/60/15/5 分桶选题
- practice thread 的 SSE 在长时间空闲后主动关（复用 Slice 3 超时机制）
- plan_task 完成后的 mastery 前后对比图
- wrong_book 自动复习节奏（Journey #6 的 SRS）
- plan_card.payload.tasks 里的 per-task `completed_at` 字段（Slice 4 只在 patch 时加 `completed: true` flag；正式字段延后）

---

## 3. 数据模型（2 张新表 + 1 处 ALTER + 1 公有表复用 + 1 条数据修正）

### 3.1 迁移文件 `0004_slice4_practice.py`

| 项 | 值 |
|---|---|
| revision | `0004_slice4_practice` |
| down_revision | `'0003_slice3_onboarding_llm'` |
| 范围 | `kaoyan_agent.*` 新增 2 张表 + `kaoyan_agent.learning_activities` 两处 CHECK 替换；**`public.wrong_book_items` 不动**（复用 legacy schema） |
| 操作 | 1) `CREATE TABLE kaoyan_agent.practice_sessions` 2) `CREATE TABLE kaoyan_agent.question_attempts` 3) 两次 `DROP + ADD CHECK` 在 `learning_activities`；SQLite 分支同 Slice 3 直接跳过（SQLite 不支持 ALTER CHECK，重建旧表成本高，测试环境只依赖 ORM schema） 4) 一条 UPDATE 修 Slice 3 `plan_adoption` 行 |

### 3.2 `practice_sessions`

```python
class PracticeSession(Base):
    __tablename__ = "practice_sessions"
    __table_args__ = (
        CheckConstraint("status IN ('in_progress','finished','abandoned')", name="ck_ps_status"),
        CheckConstraint("mode IN ('study','test')", name="ck_ps_mode"),
        CheckConstraint("total_questions BETWEEN 1 AND 50", name="ck_ps_total"),
        CheckConstraint("correct_count BETWEEN 0 AND total_questions", name="ck_ps_correct"),
        UniqueConstraint("thread_id", name="uq_ps_thread"),
        Index("idx_ps_user_started", "user_id", "started_at"),
        Index("idx_ps_plan_task", "plan_task_id"),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("public.users.id", ondelete="CASCADE"))
    thread_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("kaoyan_agent.threads.id", ondelete="CASCADE"), nullable=False
    )
    plan_task_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("kaoyan_agent.plan_tasks.id", ondelete="SET NULL"), nullable=True
    )
    section: Mapped[str] = mapped_column(String(16), nullable=False)  # 小写，与 public.questions.section 对齐
    mode: Mapped[str] = mapped_column(String(16), nullable=False, server_default="study")
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False, server_default="10")
    correct_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    total_time_ms: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default="in_progress")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
```

**设计要点：**

- `thread_id` 唯一约束：一个 practice thread 对应至多一个 session（1:1 映射）。这样可以从 thread 反查 session，也能用 SQLite `IntegrityError` 拦截"误建两个 session 挂同一 thread"。
- `plan_task_id` `ON DELETE SET NULL`：用户 regenerate plan 后旧 plan_tasks 级联删除时，历史 session 记录不丢，但不再 dangling。S4-D 决策下 Slice 4 每个 session 必须有 plan_task_id；regenerate 时若旧 session 仍 `in_progress` 会变成 orphan，接受（Slice 4 不做后台清理）。
- `section` **小写字符串**：与 `public.questions.section` 一致。这个字段是为了让选题逻辑不再需要从 plan_task 二次派生。
- `total_questions` 默认 10；CHECK 上限放到 50 以便未来 Slice 5 放开题单长度时不需要 migration。
- `correct_count` 随 submit handler 实时累计；CHECK 防倒序越界。

### 3.3 `question_attempts`

```python
class QuestionAttempt(Base):
    __tablename__ = "question_attempts"
    __table_args__ = (
        UniqueConstraint("session_id", "question_uid", name="uq_qa_session_question"),
        UniqueConstraint("session_id", "sequence_number", name="uq_qa_session_sequence"),
        UniqueConstraint("card_id", name="uq_qa_card"),
        Index("idx_qa_user_submitted", "user_id", "submitted_at"),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("kaoyan_agent.practice_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("public.users.id", ondelete="CASCADE"))
    question_uid: Mapped[str] = mapped_column(
        String(64), ForeignKey("public.questions.question_uid"), nullable=False
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)  # 1..total_questions
    card_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    user_answer: Mapped[dict] = mapped_column(JSONB_TYPE, nullable=False)  # {"selected": "A"}
    correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    time_spent_ms: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
```

**设计要点：**

- **三个 unique 约束**：
  - `(session_id, question_uid)`：同一会话不重复选同一题
  - `(session_id, sequence_number)`：序号连续无缺漏
  - `card_id`：Slice 4 一题一卡，实现层需用此约束拦截"同一卡两次 submit"（虽然 handler state check 已防，DB 层做兜底）
- `card_id` 不走 FK — `messages.content` 里的 card_id 只是 JSON 里的一个字符串，没有单独的 cards 表。
- 判分口径：`correct = user_answer["selected"].strip() == question.answer.strip()`；Slice 3 诊断已用同一口径，Slice 4 延续。
- `time_spent_ms` 由前端上传；Slice 4 后端不校验时长合理性（用户切 tab 会虚高，接受）。

### 3.4 `public.wrong_book_items` 复用

**不新建 `kaoyan_agent.wrong_book_items`。** 理由：

1. `public.wrong_book_items` 已存在（`apps/api/app/models/wrong_book_item.py`），字段 `user_id / exam_code / question_uid / year / question_id / count / last_triggered_at` 与 S4-C 定义的最小字段完全覆盖。
2. 新建 `kaoyan_agent.wrong_book_items` 会导致两个 schema 下同一个 user 的错题源头分裂；Web-first pivot 下 legacy apps/api 路径正在淘汰，Slice 4 写入 public 表可以和 legacy 数据天然合并。
3. 代价：Slice 4 handler 需要 `from apps.api.app.models.wrong_book_item import WrongBookItem` 或在 `apps/agent` 侧镜像一份 ORM（Slice 4 方案：**镜像 ORM**，放在 `apps/agent/app/models/wrong_book_item.py`，不引 apps/api 依赖；两份 ORM 指向同一张表，无 migration 冲突）。

**UPSERT 语义（A5 + P4 决策）：**

- 客观题答错 → `wrong_book_items (user_id, question_uid)` 存在则只更新 `count += 1, last_triggered_at = now(), updated_at = now()`；不存在则 INSERT（`count=1`，`exam_code / year / question_id` 从 `public.questions` 填充）。冲突分支不覆盖 legacy `exam_code / year / question_id`，避免静默改写历史错题元数据。
- **答对不 decrement、不删**：错题留档直到用户明示"移除"（Slice 4 无 UI 走这条路径，故错题本只增不减）。
- UPSERT 实现复用 Slice 3 `_upsert_mastery` 模式（`begin_nested + IntegrityError` fallback），SQLite / Postgres 通用。

### 3.5 `learning_activities` ALTER

Slice 3 end state：

- `type IN ('lecture','practice','review','concept_explained','diagnostic','self_assessment','plan_adoption')`
- `ref_type IN ('watch_session','practice_session','question_attempt','review_session','review_attempt','concept_explanation','diagnostic_test','self_assessment','plan_task')`

Slice 4 扩：

```sql
-- 扩 type：加 'practice_session'
ALTER TABLE kaoyan_agent.learning_activities DROP CONSTRAINT ck_learning_activities_type;
ALTER TABLE kaoyan_agent.learning_activities ADD CONSTRAINT ck_learning_activities_type
    CHECK (type IN ('lecture','practice','review','concept_explained','diagnostic',
                    'self_assessment','plan_adoption','practice_session'));

-- 扩 ref_type：加 'study_plan'
ALTER TABLE kaoyan_agent.learning_activities DROP CONSTRAINT ck_learning_activities_ref_type;
ALTER TABLE kaoyan_agent.learning_activities ADD CONSTRAINT ck_learning_activities_ref_type
    CHECK (ref_type IN ('watch_session','practice_session','question_attempt','review_session',
                        'review_attempt','concept_explanation','diagnostic_test',
                        'self_assessment','plan_task','study_plan'));
```

**新增语义：**

- **`type='practice_session'`** + `ref_type='plan_task'` + `ref_id=plan_task.id`：一次 practice session 完成时写 1 行。`duration_ms = practice_sessions.total_time_ms`。
- **`type='plan_adoption'`** + `ref_type='study_plan'` + `ref_id=study_plan.id`：Slice 3 此前写 `ref_type='plan_task'` 但 `ref_id` 塞 `study_plan.id`，Slice 4 修正。

### 3.6 Slice 3 数据修正（piggyback 到 0004）

Slice 3 `adopt_plan` 处写入 `LearningActivity(type='plan_adoption', ref_type='plan_task', ref_id=str(plan.id))`，`ref_id` 实际是 `study_plans.id` 但 `ref_type` 写成 `plan_task`。Slice 4 一并修：

```sql
-- 0004 migration 尾部执行
UPDATE kaoyan_agent.learning_activities
   SET ref_type = 'study_plan'
 WHERE type = 'plan_adoption'
   AND ref_type = 'plan_task';
```

**代码面修改**：[plan_service.adopt_plan](../../../apps/agent/app/services/plan_service.py) 里 `ref_type="plan_task"` 改为 `ref_type="study_plan"`；Slice 3 的 `test_diagnostic_flow` 若有断言一起改。

---

## 4. 协议扩展

### 4.1 SSE 事件复用

Slice 4 **不引入新事件名**。全部复用 Slice 3 通道：

| 事件 | Slice 4 使用场景 |
|------|-----------------|
| `message.start / content.delta / message.end` | 续推下一道 practice_question 卡、emit practice_summary 卡 |
| `card.update` | practice_question 卡 `active → submitted` 的 patch；home thread 的 plan_card 在 practice thread handler 里被 `follow_up_card_type_patches` 打勾时也走这个事件 |

前端需要做的：practice thread 页面订阅自己的 SSE 流（新 thread_id），home thread 页面并发订阅 home thread SSE 流（practice 完成时会有 `card.update` 打到 home）。store 分离（见 §8.6）。

### 4.2 2 张新卡片的包络

| 字段 | `practice_question` | `practice_summary` |
|------|---------------------|---------------------|
| `card_type` | `"practice_question"` | `"practice_summary"` |
| `card_version` | `"1.0"` | `"1.0"` |
| `state`（Slice 4 使用集） | `active` / `submitted` | `active` |
| `meta.source` | `"system"` | `"system"` |
| `meta.journey` | `"journey_5_practice"` | `"journey_5_practice"` |

### 4.3 state 迁移与 patch 语义

```
practice_question
    active ── (submit, study mode) ── card.update {state:'submitted', payload: {submitted:true, selected, correct, correct_answer, answer, analysis, time_spent_ms, submitted_at}}
                                    └─ 同时 emit 下一题 practice_question(active)，或 emit practice_summary 并 patch home plan_card

practice_summary
    active （只读终态；不退化；不再 patch）
```

**提交的双路径 (sequence_number < total vs == total)：**

1. `sequence_number < total_questions`：
   - 当前 card: `active → submitted` (patch)
   - `follow_up_messages`: emit 一条 assistant message 挂下一张 `practice_question` 卡（`sequence_number+1`）
2. `sequence_number == total_questions`（最后一题）：
   - 当前 card: `active → submitted` (patch)
   - `follow_up_messages`: emit 一条 assistant message 挂一张 `practice_summary` 卡
   - `follow_up_card_type_patches`: 在**同一个 user 的** `plan_card`（位于 home thread）上 patch — 标记该 task 已完成
   - 事务内写 `plan_tasks.completed_at` + `practice_sessions.status='finished'` + `learning_activities`

### 4.4 2 张新卡的 payload 结构

#### 4.4.1 `practice_question` payload（active 态）

```json
{
  "session_id": "019517...",
  "plan_task_id": "019517...",
  "sequence_number": 3,
  "total_questions": 10,
  "question_uid": "408-2023-5",
  "exam_code": "408",
  "section": "DS",
  "title": "数据结构",
  "stem": "下列关于单链表的叙述中，正确的是……",
  "options": [
    {"key": "A", "text": "……"},
    {"key": "B", "text": "……"},
    {"key": "C", "text": "……"},
    {"key": "D", "text": "……"}
  ],
  "point_ids": ["ds.linked_list.basic"]
}
```

**Slice 4 字段约定：**

- `section` 大写（UI 展示用；对齐 Slice 3 plan_card 口径）；后端选题 SQL 前 `.lower()`。
- `practice_question` payload 使用扁平结构；`question_uid / title / stem / options / point_ids` 直接挂在 payload 下。
- Slice 4 只会选择 `answer_type='single_choice'` 的题；因此 payload 不额外携带 `answer_type`。
- `options` 直接复用 `public.questions.options` JSONB（已规范化为 `[{key, text}]`）。
- `point_ids` 给 UI 展示"涉及知识点"徽章；来自 `public.questions.point_ids`。
- `submitted / selected / correct / answer / analysis / time_spent_ms` 不在 active 初始 payload 中占位；submit 后由 card patch 填充。

#### 4.4.2 `practice_question` payload（submitted 态 patch）

```json
{
  "state": "submitted",
  "payload": {
    "submitted": true,
    "selected": "B",
    "correct": false,
    "correct_answer": "A",
    "answer": "A",
    "analysis": "单链表仅支持单向遍历……",
    "time_spent_ms": 45000,
    "submitted_at": "2026-04-22T10:00:00+00:00"
  },
  "actions": []
}
```

**前端渲染要点：**

- `submitted===true` 时禁用 radio；显示 ✓/✗ 标记（`correct`）；展开 analysis 块；底部显示"下一题已加载"灰字（新卡 content.delta 由 SSE 紧随 card.update 推到）。

#### 4.4.3 `practice_summary` payload

```json
{
  "session_id": "019517...",
  "plan_task_id": "019517...",
  "section": "DS",
  "correct": 7,
  "total": 10,
  "accuracy": 0.70,
  "time_spent_ms": 480000,
  "wrong_question_uids": ["408-2022-3", "408-2023-7", "408-2021-9"],
  "wrong_book_added": 3,
  "next_suggestion": "本次错题已加入错题本。返回首页查看下一任务。",
  "plan_task_title": "DS 链表基础练习"
}
```

**字段语义：**

- `wrong_book_added`: 从本次 `question_attempts.correct=false` 统计；等价于本次触发 wrong book UPSERT 的题数。
- `next_suggestion` Slice 4 固定文案；Journey #5 的"Next Step 3 选项"留给 Slice 5 扩成 actions。
- `actions`: 仅一个 `{"action_id":"back_to_home","label":"返回首页","kind":"primary","handler":"client"}`（前端路由跳转，不走后端）。

---

## 5. Practice Thread 模型

### 5.1 约束

| 约束 | 说明 |
|------|------|
| `threads.kind='practice'` | Slice 4 新 kind 值；thread 表无 CHECK（应用层校验） |
| `parent_thread_id` 必填 | 指向同 user 的 `kind='home'` thread；应用层校验拥有 |
| 一个 plan_task 最多 1 个 in_progress session | 查 `practice_sessions WHERE plan_task_id=? AND status='in_progress'`；存在 → 200 返回已有 practice thread，让前端复用 |
| practice thread 不删 | 会话状态只流转不删；thread 保留历史（next/summary 的回放 Slice 4 完全依赖 messages） |

### 5.2 POST `/api/v1/threads` 扩展

Slice 3 现状：body `{kind: "home"}` 唯一；忽略 `parent_thread_id`。

Slice 4 扩为：

```json
{
  "kind": "practice",
  "parent_thread_id": "0195170a-...",
  "ref": {
    "plan_task_id": "0195170b-..."
  }
}
```

**路由逻辑（`services/thread_service.create_or_get_thread`）：**

```python
def create_or_get_thread(db, *, user_id, kind, parent_thread_id=None, ref=None, client=None):
    if kind == "home":
        # 保留 Slice 1 逻辑
        ...
    elif kind == "practice":
        return _create_practice_thread(db, user_id=user_id, parent_thread_id=parent_thread_id, ref=ref)
    raise _unsupported_kind()
```

`_create_practice_thread` 流程：

1. **校验 parent_thread_id**：必须是该 user 的 kind=home thread，否则 404 `thread_not_found`。
2. **校验 ref.plan_task_id**：
   - 存在且属于该 user 的 active plan（`study_plans.is_active=TRUE`） → 继续
   - 不属于 active plan 或已完成（`completed_at IS NOT NULL`）→ 409 `plan_task_invalid`
   - `answer_type` 对应的题库全是 `structured_text` → 422 `plan_task_not_practicable`（理论不触发，S4-B 前端已 disable）
3. **查已有 in_progress session**：`practice_sessions WHERE plan_task_id=? AND user_id=? AND status='in_progress'`。若存在 → 返回已有 `thread_id`（幂等行为；前端会直接跳进去）。
4. **新建 thread + session**：
   - `Thread(kind='practice', parent_thread_id=<home>, user_id=<uid>)`
   - `PracticeSession(thread_id=<new>, plan_task_id=<ref>, section=<plan_task.section.lower()>, total_questions=10, mode='study')`
   - 选题 `select_questions(plan_task) -> list[Question]`（见 §6）
   - Emit **第一张** `practice_question` 卡到新 thread（`sequence_number=1`）；题序列其余 9 题暂存内存 → 但这样如果进程重启会丢。
   - **正确的做法**：选好的 10 题在 session 创建时落一张 `question_sequence` — 但新建一张表过度。Slice 4 选择：把 10 个 question_uid 存在 `PracticeSession.strategy_json`（预留 JSONB 字段），每次 submit 时按 `sequence_number+1` 取下一个 uid。

**所以 `practice_sessions` 要多一个 `strategy_json` 字段：**

```python
strategy_json: Mapped[dict] = mapped_column(JSONB_TYPE, nullable=False, server_default="{}")
# 内容示例：{"question_uids": ["408-2023-5","408-2022-3",...10 个], "strategy": "plan_aligned"}
```

（§3.2 已遗漏；此处显式补：实际 ORM 中 `strategy_json` 字段作为 `total_questions=10` 的同行字段存在。）

5. Return `{"id": thread.id, "kind": "practice", "user_id": ..., "parent_thread_id": ..., "title": null, "created_at": ..., "practice_session_id": <uuid>, "first_card_id": <uuid>}`。前端拿到 thread.id 后跳转到 `/agent/practice/<id>`，再用 SSE 拉流，`ensure_initial_practice_thread_messages` 会把第一张卡重新 emit（幂等回放）。

### 5.3 `ensure_initial_practice_thread_messages`

`build_thread_stream` 对 home 调用 `ensure_initial_home_messages`。Slice 4 扩：

```python
def build_thread_stream(db, *, thread_id, user_id, last_event_id):
    thread = ...fetch...
    if last_event_id is None:
        if thread.kind == "home":
            ensure_initial_home_messages(db, thread=thread)
        elif thread.kind == "practice":
            ensure_initial_practice_thread_messages(db, thread=thread)
    events = collect_stream_events(db, thread=thread, last_event_id=last_event_id)
    ...
```

`ensure_initial_practice_thread_messages` 逻辑：

```python
def ensure_initial_practice_thread_messages(db, *, thread):
    # 已有事件 → 纯回放，不补卡
    if int(thread.last_event_seq or 0) > 0:
        return []

    session = db.scalar(select(PracticeSession).where(PracticeSession.thread_id == thread.id))
    if session is None:
        return []  # 防御：thread 建了但 session 未建（理论不存在）

    # 刚建好的 thread：emit 第一张题卡
    question_uid = session.strategy_json["question_uids"][0]
    question = db.scalar(select(Question).where(Question.question_uid == question_uid))
    card = build_practice_question_card(session=session, question=question, sequence_number=1)
    return _emit_assistant_message(db, thread=thread, content=[card])
```

**为什么不用 `ensure_initial_practice_thread_messages` 续推 n > 1 的题**：因为每次 submit 都走 `card_service`→handler→`follow_up_messages` 推下一题，已经有 `thread_events` 落库。F5 刷新走 `collect_stream_events` 回放就能看到全部历史卡片，不需要"幂等续推"。`last_event_seq > 0` 分支 return [] 就是为了避免二次 emit。

---

## 6. 选题算法（`services/practice_selection.py`）

```python
def select_practice_questions(
    db: Session,
    *,
    user_id: int,
    plan_task: PlanTask,
    total_questions: int = 10,
    recent_exclude_days: int = 7,
) -> PracticeSelection:
    section = str(plan_task.section or "").strip().lower()
    point_ids = _point_ids(plan_task.point_ids)
    recent_uids = _recent_uids(db, user_id=user_id, days=recent_exclude_days)

    # point pool 不强制限定 section：先尊重 plan_task.point_ids。
    point_pool = _point_pool(db, point_ids=point_ids)      # answer_type='single_choice' + JSON overlap
    section_pool = _section_pool(db, section=section)      # answer_type='single_choice' + lower(section)
    random.shuffle(point_pool)
    random.shuffle(section_pool)

    selected = []
    if point_pool:
        _append_unique(selected, _without_recent(point_pool, recent_uids), limit=total_questions)
        if len(selected) >= total_questions:
            return PracticeSelection(selected[:total_questions], "plan_aligned_by_points")

    _append_unique(selected, _without_recent(section_pool, recent_uids), limit=total_questions)
    if len(selected) >= total_questions:
        return PracticeSelection(selected[:total_questions], "plan_aligned_by_section")

    # 仍不够 10 题 → 放开 recent-exclude，但仍只从 point/section 对齐池补足。
    _append_unique(selected, point_pool, limit=total_questions)
    _append_unique(selected, section_pool, limit=total_questions)
    if len(selected) >= total_questions:
        return PracticeSelection(selected[:total_questions], "plan_aligned_relaxed")

    raise plan_task_not_practicable()
```

**要点：**

- `_point_overlap(Question.point_ids, point_ids)`：`Question.point_ids` 是 JSONB 数组，重叠判定 Postgres 用 `?|`，SQLite 用 `json_each` 子查询；未知 dialect 才回退 Python 侧过滤。
- `_recent_uids` 查 `question_attempts WHERE user_id=? AND submitted_at > now()-7d`。
- 题库 720 道 single_choice 分布：ds 197 / co 199 / os 180 / cn 144；单 section 单次 10 题固定可满足。
- 不做 difficulty 分桶（`public.questions` 无该字段）；point pool 与 section pool 都要随机洗牌，保证用户多次点同 task 不会稳定拿到同一组前 10 题。

**Slice 4 覆盖的策略值 `strategy`**：`"plan_aligned_by_points"`（point_ids 非空）/ `"plan_aligned_by_section"`（fallback）/ `"plan_aligned_relaxed"`（不得不放开 excluded）。记在 `strategy_json.strategy`，便于未来回溯"为什么这 10 题被选中"。

---

## 7. Handler 实现

### 7.1 `practice_question.submit`

**Pydantic payload（`app/cards/practice_question.py`）：**

```python
class PracticeQuestionSubmitPayload(BaseModel):
    selected: Literal["A", "B", "C", "D"]
    time_spent_ms: int = Field(default=0, ge=0)
```

**Handler 骨架（`app/services/handlers/practice_question.py`）：**

```python
class PracticeQuestionSubmitHandler(CardActionHandler):
    card_type = "practice_question"
    action_id = "submit"
    allowed_states = {"active"}

    def handle(self, db, *, context, payload):
        if settings.agent_force_action_error == "practice_question.submit":
            raise RuntimeError("forced practice_question.submit error")

        now = _now()
        parsed = PracticeQuestionSubmitPayload.model_validate(payload)
        card_payload = context.card.get("payload") or {}
        session_id = UUID(str(card_payload["session_id"]))
        sequence_number = int(card_payload["sequence_number"])
        question_uid = str(card_payload["question_uid"])

        session = db.scalar(
            select(PracticeSession)
            .where(PracticeSession.id == session_id, PracticeSession.user_id == context.user_id)
            .with_for_update()
        )
        if session is None:
            raise _error(404, "practice_session_not_found", "练习会话不存在")
        if session.status != "in_progress":
            raise _error(409, "card_state_invalid", "练习会话已结束")

        question = db.scalar(select(Question).where(Question.question_uid == question_uid))
        if question is None:
            raise _error(404, "practice_question_not_found", "题目不存在")

        selected = parsed.selected.strip().upper()
        correct_answer = str(question.answer or "").strip().upper()
        correct = selected == correct_answer

        attempt = QuestionAttempt(
            session_id=session.id,
            user_id=context.user_id,
            question_uid=question_uid,
            sequence_number=sequence_number,
            card_id=UUID(context.card_id),
            user_answer={"selected": selected},
            correct=correct,
            time_spent_ms=parsed.time_spent_ms,
        )
        db.add(attempt)
        try:
            db.flush()
        except IntegrityError as exc:
            raise _error(409, "card_state_invalid", "该题已提交") from exc

        session.correct_count += (1 if correct else 0)
        session.total_time_ms += parsed.time_spent_ms

        _apply_mastery_delta(db, user_id=context.user_id, question=question, correct=correct)
        if not correct:
            _upsert_wrong_book(db, user_id=context.user_id, question=question)

        card_patch = {
            "state": "submitted",
            "payload": {
                "submitted": True,
                "selected": selected,
                "correct": correct,
                "correct_answer": correct_answer,
                "answer": correct_answer,
                "analysis": str(question.analysis or ""),
                "time_spent_ms": parsed.time_spent_ms,
                "submitted_at": now.isoformat(),
            },
            "actions": [],
        }

        follow_up_messages: list[list[dict]] = []
        follow_up_card_type_patches: list[tuple[str, dict]] = []

        if sequence_number < session.total_questions:
            next_uid = session.strategy_json["question_uids"][sequence_number]  # 0-index 里下一张是当前 seq
            next_question = db.scalar(select(Question).where(Question.question_uid == next_uid))
            next_card = build_practice_question_card(
                session=session,
                question=next_question,
                sequence_number=sequence_number + 1,
            )
            follow_up_messages.append([next_card])
        else:
            session.status = "finished"
            session.finished_at = _now()
            _write_plan_task_completion(db, session=session)
            summary_card = build_practice_summary_card(db, session=session)
            follow_up_messages.append([summary_card])
            follow_up_card_type_patches.append((
                "plan_card",
                _plan_card_task_completion_patch(db, plan_task_id=session.plan_task_id),
            ))

        return HandlerResult(
            response_result={
                "session_id": str(session.id),
                "question_uid": question.question_uid,
                "selected": selected,
                "correct": correct,
                "finished": session.status == "finished",
            },
            card_patch=card_patch,
            idempotency_action="practice_question.submit",
            follow_up_messages=follow_up_messages,
            follow_up_card_type_patches=follow_up_card_type_patches,
        )
```

**错误码（Slice 3 之外新增）：**

| HTTP | code | 触发 |
|------|------|------|
| 404 | `practice_session_not_found` | 卡片里 session_id 在 DB 查不到 / 不属于当前 user |
| 404 | `practice_question_not_found` | question_uid 在 `public.questions` 查不到（理论不触发，防御性） |
| 409 | `card_state_invalid` | session.status 已 `finished`；或 `question_attempts` unique 冲突（重复 submit 同一卡） |

### 7.2 Finish 语义 + plan_task 打勾

`_write_plan_task_completion(db, session)`：

```python
def _write_plan_task_completion(db, *, session):
    if session.plan_task_id is None:
        return
    task = db.scalar(
        select(PlanTask).where(PlanTask.id == session.plan_task_id).with_for_update()
    )
    if task is None or task.completed_at is not None:
        return
    task.completed_at = _now()
    db.add(LearningActivity(
        user_id=session.user_id,
        type="practice_session",
        ref_type="plan_task",
        ref_id=str(task.id),
        duration_ms=int(session.total_time_ms),
        alignment="aligned",
        occurred_at=_now(),
    ))
    db.flush()
```

**口径：**

- `alignment="aligned"`（plan-driven entry，Journey #5 分类里的"推荐来自 plan"）。Slice 5 加 mastery-driven 入口时写 `"推荐"`。
- **幂等性**：`task.completed_at` 已有时 return — 防护 Slice 4 单测里多次 finish 同一 task。
- `LearningActivity.ref_id` 是 plan_task.id（UUID → str），`ref_type='plan_task'`。和 Slice 3 `plan_adoption` 的历史错位（§3.6 修）是两条独立语义。
- `session.plan_task_id is None` 时只完成 session 与 summary，不写 `plan_tasks.completed_at`、不写 `learning_activities`、不 patch home `plan_card`。

### 7.3 Mastery 更新（P8 公式）

`_apply_mastery_delta(db, user_id, question, correct)`：

```python
ALPHA = Decimal("0.100")
CONFIDENCE = Decimal("0.650")  # 沿 Slice 3 诊断口径（A8）

def _apply_mastery_delta(db, *, user_id, question, correct):
    delta_sign = Decimal("1") if correct else Decimal("-1")
    delta = ALPHA * delta_sign * CONFIDENCE  # = ±0.065

    for point_id in (question.point_ids or []):
        existing = db.scalar(
            select(UserKnowledgeState)
            .where(UserKnowledgeState.user_id == user_id, UserKnowledgeState.point_id == point_id)
            .with_for_update()
        )
        if existing is not None:
            new_score = _clamp(existing.mastery_score + delta)
            existing.mastery_score = new_score
            existing.confidence = max(existing.confidence, CONFIDENCE)
            existing.last_activity_at = _now()
            continue

        row = UserKnowledgeState(
            user_id=user_id, point_id=point_id,
            mastery_score=_clamp(Decimal("0.500") + delta),  # 未诊断过的 point 从 0.5 基线起步
            confidence=CONFIDENCE, last_activity_at=_now(),
        )
        try:
            with db.begin_nested():
                db.add(row); db.flush()
        except IntegrityError:
            again = db.scalar(
                select(UserKnowledgeState)
                .where(UserKnowledgeState.user_id == user_id, UserKnowledgeState.point_id == point_id)
                .with_for_update()
            )
            again.mastery_score = _clamp(again.mastery_score + delta)
            again.confidence = max(again.confidence, CONFIDENCE)
            again.last_activity_at = _now()
```

**要点：**

- `_clamp(x) = max(0, min(1, x))`；Slice 3 `ck_uks_mastery` CHECK 约束也是 [0,1]。
- 首次命中 point_id（之前没诊断过）从 0.5 基线出发；Slice 3 §7.3 未诊断 point 不入表，Slice 4 practice 命中则入表（S3-E 明确说"未覆盖 points 的初始化延后到首次 practice_session"）。
- 已有 point_id 的 `confidence` 使用 `max(existing.confidence, 0.650)`，practice 不下调未来更高置信度证据。
- 同题多个 point_id 都会被同步更新 — Journey #5 "涉及知识点" 口径。

### 7.4 错题本 UPSERT（P4）

```python
def _upsert_wrong_book(db, *, user_id, question):
    # 镜像 ORM apps/agent/app/models/wrong_book_item.py 指向 public.wrong_book_items
    now = _now()
    existing = db.scalar(
        select(WrongBookItem)
        .where(WrongBookItem.user_id == user_id, WrongBookItem.question_uid == question.question_uid)
        .with_for_update()
    )
    if existing is not None:
        existing.count = int(existing.count or 0) + 1
        existing.last_triggered_at = now
        existing.updated_at = now
        return

    row = WrongBookItem(
        user_id=user_id,
        exam_code=str(question.exam_code or "408"),
        question_uid=str(question.question_uid),
        year=int(question.year),
        question_id=int(question.question_id),
        count=1,
        last_triggered_at=now,
    )
    try:
        with db.begin_nested():
            db.add(row); db.flush()
    except IntegrityError:
        again = db.scalar(
            select(WrongBookItem)
            .where(WrongBookItem.user_id == user_id, WrongBookItem.question_uid == question.question_uid)
            .with_for_update()
        )
        again.count = int(again.count or 0) + 1
        again.last_triggered_at = now
        again.updated_at = now
```

冲突分支不改 `exam_code / year / question_id`，只更新次数与时间字段。

`wrong_book_added` 计数（practice_summary）从 DB 查询 `question_attempts WHERE session_id=? AND correct=false` 得出；它表示本次答错并触发 wrong book UPSERT 的题数，避免额外状态漂移。

---

## 8. 前端架构

### 8.1 目录扩展

```
apps/web/src/
├── components/agent/cards/
│   ├── PlanCard.vue                    ← 改：tasks 可点击、state 联动 disable
│   ├── PracticeQuestionCard.vue        ← 新
│   ├── PracticeSummaryCard.vue         ← 新
│   └── registry.js                     ← 改：注册 2 个新 renderer
├── views/
│   └── AgentPracticeView.vue           ← 新：practice thread 容器页
├── stores/
│   ├── useAgentHomeStore.js            ← 不改
│   └── useAgentPracticeStore.js        ← 新
├── composables/agent/
│   ├── useAgentHomePage.js             ← 不改
│   └── useAgentPracticePage.js         ← 新
├── services/
│   ├── agentSseClient.js               ← 不改（SSE 通用）
│   ├── cardActionClient.js             ← 不改
│   └── agentPracticeClient.js          ← 新（POST /threads kind=practice）
└── router/index.js                     ← 改：+ /agent/practice/:threadId
```

### 8.2 PlanCard.vue 改动

- 每个 task 变可点击 `<button>`：click 时由 `PlanCard.vue` 调用传入的 `startPracticeTask(task)`；父容器走 `createAgentPracticeThread({parentThreadId, planTaskId})` → 拿 thread_id → `router.push({name:'agent-practice', params:{threadId}})`。
- Disable 条件：
  - `card.state === 'pending'` → 全卡 disable（整张卡只显示 skeleton，点击整块 pointer-events:none）
  - `task.completed === true` 或 `task.completed_at != null` → 该条 disable + 显示已完成
  - `task.answer_type === 'structured_text'` → 该条 disable + tooltip "主观题评分开发中"（注：`plan_tasks.task_type` 是 practice/lecture/review，不是 answer_type；实际前端需要从 `task.task_type === 'practice' ? show button : hide button` 判定，structured_text 触发条件要 Slice 4 backend 在 plan_card payload 里额外 emit `task.practicable` 标记 — 但 Slice 4 S4-B 保证只走 single_choice，plan_card 的 tasks 暂不加 `practicable` 字段；plan_task 若 type=lecture 前端按钮 label 改"查看讲解"并 disable，Slice 4 暂保留)
- **简化口径**：Slice 4 只处理 `task_type='practice'` 为可点，其他 type 显示为"（暂不支持）"灰条。

### 8.3 PracticeQuestionCard.vue

渲染规则：

- `state==='active'`：题干 + options radio + 提交按钮
  - options 用 `@zhentiqiang/frontend-shared/markdown` 渲染 stem（沿用 legacy 项目的 markdown 组件；若未接好则用 `v-html` + DOMPurify 作为 fallback）
  - 计时：mount 时 `performance.now()` 基准；submit 时算差值 → `time_spent_ms`
  - 提交按钮 `@click="submit"` → 调 `cardActionClient.postAction({card_id, action_id:'submit', payload:{selected, time_spent_ms}, idempotency_key})`
- `state==='submitted'`：radio 全 disable；选中项 + 正确项分别标 ✓/✗；下方展开 analysis block

### 8.4 PracticeSummaryCard.vue

- 顶部：`plan_task_title`，无标题时显示"练习完成"
- 统计条：`correct/total`、`accuracy%`（大号）、`time_spent` 格式化为 mm:ss
- 错题段：`wrong_book_added` 数字 + "已加入错题本"文案；展开可查看 `wrong_question_uids` 列表（只显示 uid，Slice 4 不 link）
- `next_suggestion` 文案段
- actions 从 card envelope 读取；仅渲染 `{"action_id":"back_to_home","handler":"client"}`，点击后 `router.push('/agent')`

### 8.5 Router + View

```js
// router/index.js
{
  path: '/agent/practice/:threadId',
  name: 'agent-practice',
  component: () => import('@/views/AgentPracticeView.vue'),
  meta: { requiresAuth: true },
},
```

`AgentPracticeView.vue` 职责：

- 从 route 拿 `threadId`
- `onMounted` 启动 SSE（`useAgentPracticePage(threadId)`）
- 渲染 timeline（复用 home page 的 Message/Part 组件）
- 不承接 plan_card 的渲染（home page 职责）

### 8.6 Store 分离

Slice 3 `useAgentHomeStore` 硬编码处理 home thread 的 `ensure_initial_home_messages` 推送 + `applyCardPatch`。Slice 4 并不能硬复用 — 理由：

- 两个 SSE 流并行时 state 容易错位
- home store 里塞 practice message 会让 PlanCard 与 practice 卡渲染互相干扰

**方案**：抽公共 composable（`useAgentThread(threadId)`）或直接复制 store（`useAgentPracticeStore`）。Slice 4 选后者（复制 + 轻微调整），因为:

1. 两个 store 的事件 schema 完全一致（都是 `message.start / content.delta / message.end / card.update`）
2. 不做抽公共层是为了给 Slice 5 保留"home vs practice vs chat"三种 thread 需要分化 store 的空间
3. 代码重复 ~120 行，可接受（不是架构债）

---

## 9. 配置新增

`apps/agent/.env.example` 追加：

```bash
# Slice 4: practice 配置
PRACTICE_QUESTIONS_PER_SESSION=10
PRACTICE_DEFAULT_MODE=study
PRACTICE_RECENT_EXCLUDE_DAYS=7   # 选题时避开最近 N 天已做过的 uid

# Slice 4: 测试钩子
# AGENT_FORCE_ACTION_ERROR 新增可选值 'practice_question.submit'
```

`app/core/config.py` Slice 4 新增字段：

```python
practice_questions_per_session: int = 10
practice_default_mode: str = "study"
practice_recent_exclude_days: int = 7
```

---

## 10. 文件清单

### apps/agent（新增 / 改动）

| 文件 | 作用 | 新/改 |
|------|------|-------|
| `alembic/versions/0004_slice4_practice.py` | 2 新表 + learning_activities 两次 ALTER + 一条 UPDATE | 新 |
| `app/models/practice_session.py` | ORM `PracticeSession` | 新 |
| `app/models/question_attempt.py` | ORM `QuestionAttempt` | 新 |
| `app/models/wrong_book_item.py` | ORM `WrongBookItem`（镜像指向 `public.wrong_book_items`） | 新 |
| `app/models/__init__.py` | re-export 3 个新 | 改 |
| `app/cards/practice_question.py` | Pydantic schemas（submit payload + card envelope builder） | 新 |
| `app/cards/practice_summary.py` | Pydantic schema + card envelope builder | 新 |
| `app/services/practice_selection.py` | `select_questions(plan_task)` | 新 |
| `app/services/practice_service.py` | 会话创建 + 完成语义 + plan_card patch 辅助 | 新 |
| `app/services/handlers/practice_question.py` | `PracticeQuestionSubmitHandler` | 新 |
| `app/services/handlers/__init__.py` | 注册新 handler | 改（+1 行 import + 1 行 register） |
| `app/services/thread_service.py` | `create_or_get_thread` 扩 kind=practice；`ensure_initial_practice_thread_messages` | 改 |
| `app/services/plan_service.py` | 新增 `patch_plan_card_task_completed`；`adopt_plan` 的 `ref_type` 改 `study_plan` | 改 |
| `app/api/v1/threads.py` | POST 接受 `parent_thread_id` / `ref` 字段；按 kind 路由 | 改 |
| `app/core/config.py` | Slice 4 新增 3 字段 | 改 |
| `tests/test_schema_bootstrap.py` | Slice 4 表元数据 | 改 |
| `tests/test_practice_slice4.py` | practice thread 创建/复用、选题策略、submit/finish、rollback、wrong_book、mastery、错误码 | 新 |

合计以实际 diff 为准；当前测试按 `test_practice_slice4.py` 聚合，而非拆成多份小测试文件。

### apps/web（新增 / 改动）

| 文件 | 作用 | 新/改 |
|------|------|-------|
| `src/components/agent/cards/PlanCard.vue` | tasks 可点击、state/task 级 disable | 改 |
| `src/components/agent/cards/PracticeQuestionCard.vue` | 题卡 UI + 提交交互 | 新 |
| `src/components/agent/cards/PracticeSummaryCard.vue` | 汇总 UI | 新 |
| `src/components/agent/cards/registry.js` | +2 renderer | 改 |
| `src/views/AgentPracticeView.vue` | practice thread 容器页 | 新 |
| `src/stores/useAgentPracticeStore.js` | 复制 home store + 改 thread scope | 新 |
| `src/composables/agent/useAgentPracticePage.js` | SSE 接入 + 启动 practice（POST /threads） | 新 |
| `src/services/agentPracticeClient.js` | POST /threads 封装 | 新 |
| `src/router/index.js` | +1 路由 | 改 |
| `src/services/apiClient.js` | 不改 | — |
| `src/services/cardActionClient.js` | 不改 | — |
| `src/services/agentSseClient.js` | 不改 | — |
| `src/stores/useAgentHomeStore.js` | 不改 | — |
| `tests/slice4-agent-practice.temp.edge.spec.js` | 临时 Playwright 验收：home plan task → practice thread → submit → summary | 新（临时） |

合计以实际 diff 为准；临时 Playwright 用例在提交前需单独决定是否纳入正式测试集。

### 不动 / 明确 hands-off

- `apps/api/*` — 零改动（`public.wrong_book_items` ORM 在 apps/agent 镜像，不反向依赖）
- `apps/web/src/router` 其他路由
- SSE / idempotency / handler registry 基础设施

---

## 11. 提交序列

| 顺序 | commit message | 范围 |
|---:|---|---|
| 1 | `docs(kaoyan-agent): Slice 4 design` | 本文件 |
| 2 | `feat(agent): Slice 4 schema migration and ORM` | 0004 migration + 3 ORM + models/__init__ + config |
| 3 | `refactor(agent): fix plan_adoption ref_type semantics` | `plan_service.adopt_plan` 改写 + 0004 数据修正部分（拆分出来让 review 清楚）|
| 4 | `feat(agent): practice thread creation and SSE plumbing` | `create_or_get_thread` 扩 kind=practice；`ensure_initial_practice_thread_messages`；threads.py POST 扩参 + 单测 |
| 5 | `feat(agent): practice selection algorithm` | `practice_selection.py` + 单测 |
| 6 | `feat(agent): practice question submit handler` | `practice_service.py` + handler + Pydantic schemas + mastery delta + wrong_book upsert + 单测 |
| 7 | `feat(agent): practice finish and plan_task completion` | finish 分支：plan_task.completed_at + learning_activity + plan_card patch + summary 卡 + 单测 |
| 8 | `feat(web): practice thread view and cards` | PlanCard 改动 + PracticeQuestionCard + PracticeSummaryCard + registry + router + views + stores + composables |
| 9 | （可选）`fix(*): ...` | 手测验收发现的 bug 专项修 |

---

## 12. 验收脚本（PR merge gate）

| # | 操作 | 预期 |
|---|------|------|
| 0 | `cd apps/agent && alembic upgrade head` | revision `0004_slice4_practice` 在 `alembic_version_kaoyan_agent`；`practice_sessions` / `question_attempts` 表存在；`learning_activities` CHECK 含 `practice_session` & `study_plan`；Slice 3 期间写入的 `plan_adoption` 行 ref_type 已更新为 `study_plan` |
| 1 | 新用户走到 Slice 3 末端（adopt plan），在 home 看到 plan_card active | 每个 `task_type='practice'` 条目显示可点击按钮 "开始练习"；其他 type 灰显；pending 态下整卡灰 |
| 2 | 点某 practice task → POST `/api/v1/threads {kind:"practice", parent_thread_id, ref:{plan_task_id}}` 200 | response 带新 thread_id；DB `threads` 多 1 行 kind=practice、`parent_thread_id` 指向 home；`practice_sessions` 1 行 status=in_progress、`strategy_json.question_uids` 10 个 uid |
| 3 | 前端 router 跳转到 `/agent/practice/:threadId` → SSE 打通 | 第 1 题 practice_question 卡渲染；DB `messages` + `thread_events` 记录 message.start + content.delta + message.end |
| 4 | 选 A 提交 → 假设答错 | card state → submitted；radio disable；红 ✗；展开 analysis；同一条 SSE 流紧随推来第 2 题 active 卡；DB `question_attempts` 1 行 correct=false、`user_knowledge_states` 该 point 分数下降；`public.wrong_book_items (user_id, question_uid)` 新增或 count+=1 |
| 5 | 作答 10 题（5 对 5 错）→ 第 10 题提交 | 第 10 题 → submitted；SSE 紧随推 practice_summary 卡（correct=5, total=10, accuracy=0.5, wrong_book_added=5, wrong_question_uids 长度 5）；**home thread** 同时收到 plan_card 的 card.update 事件，对应 task 条目打勾；DB `practice_sessions.status=finished`、`finished_at` 非空；`plan_tasks.completed_at` 非空；`learning_activities(type=practice_session, ref_type=plan_task, ref_id=plan_task.id)` 1 行；`question_attempts` 10 行 |
| 6 | 同一已完成 plan_task 再点 | POST `/threads` 返回 **已有 in_progress session 的 thread_id** — 但该 session 已 finished，所以：409 `plan_task_invalid`（task.completed_at 已非空）|
| 7 | 同一 idempotency_key 再 POST `practice_question.submit`（对同一 card_id）| 200 + 缓存响应；DB 无重复 `question_attempts` |
| 8 | 用已 submitted 的 card_id 再 POST submit（新 idempotency_key） | 409 `card_state_invalid` |
| 9 | F5 刷新 practice thread 页 | 历史 cards 完整回放；无新 message；SSE 连接正常 |
| 10 | 练习中途 F5 刷新 home 页 | plan_card 维持最新状态；已 submit 的 task 若 session 未完成则**未打勾**（S4-D：finish 才打勾）|
| 11 | 其他 user 用 curl POST submit 到别人家的 practice card | 404 `thread_not_found`（owner 不匹配） |
| 12 | plan_card 在 pending 态下前端所有 task 按钮 disable | click 无响应；Slice 3 regenerate 路径不回归 |
| 13 | 非 `single_choice` 的 plan_task（task_type=lecture 等）按钮应为灰显 "暂不支持" | 可见但不可点 |
| 14 | `AGENT_FORCE_ACTION_ERROR=practice_question.submit` | POST submit 500；事务回滚；`question_attempts` 不增；卡 state 不变 |
| 15 | `cd apps/agent && py -m pytest tests -q` | 全绿；当前验收结果 `41 passed` |
| 16 | `cd apps/web && npm run test:unit` | 全绿；当前验收结果 `271 passed` |
| 17 | `npx playwright test apps/web/tests/slice4-agent-practice.temp.edge.spec.js --project=desktop-edge` | 临时浏览器验收通过；覆盖 plan_card 点击、practice thread 跳转、提交题卡、summary 渲染 |
| 18 | `cd apps/web && npm run build` | 打包成功；允许既有 chunk size warning |
| 19 | 访问 `/agent`（home）+ `/exam-select` + `/wrong-book` + `/mock-exam/*` | 同 Slice 3，无回归 |

---

## 13. 已知风险 & 决策

| 风险 | 缓解 |
|------|------|
| 两个 SSE 连接（home + practice）同时开给同一个 user | 浏览器对同 origin 的 HTTP/1.1 连接数有 6 的限制；Slice 4 实际并发只有 2，远不触顶；practice 页离开时 `onBeforeRouteLeave` close SSE |
| 后端进程重启时，practice session `in_progress` 的 `strategy_json.question_uids` 在内存与 DB 都有（DB 为准） | 重启无影响；`ensure_initial_practice_thread_messages` 和每次 submit 从 DB 读 `strategy_json` |
| regenerate plan 时，旧 plan_task 被级联删（Slice 3 `StudyPlan` ON DELETE CASCADE 到 `plan_tasks`），导致进行中的 `practice_sessions.plan_task_id` 变 NULL（ON DELETE SET NULL） | session 仍能跑完（question_uids 已落 DB）；finish 时 `plan_task_id is None` 分支 return 不写 learning_activity / plan_card patch；用户体验：10 题做完但 home plan_card 没打勾。**接受** — Slice 4 MVP 阶段先记录，不加 UI 提示 |
| `public.wrong_book_items` 两份 ORM（apps/api + apps/agent 镜像）字段若 drift | Slice 4 测试覆盖 schema 一致性；镜像文件头加注释 "Mirror of apps/api/app/models/wrong_book_item.py — keep in sync" |
| 题库 720 single_choice 分配不均（cn 最少 144）；多次对 CN 任务刷题可能触发 relaxed | 接受 — Slice 4 目的是打通链路，不是题量优化；运营面后续补题 |
| `useAgentPracticeStore` 是模块级单例 | 切换 thread 时 `connectPracticeThread` 会 reset；同 tab 并存多个 practice view 会共享状态。Slice 4 路由形态下接受，若未来支持多 practice 窗口，需要改为按 `threadId` 建 store 实例 |
| `question_attempts` 唯一约束 `(session_id, sequence_number)` 约束 submit 顺序必须严格 1→10 | 前端不允许跳题；handler 收到 seq < 当前最大 seq 的 submit → 409（实际走 `card_state_invalid` 因为老卡已 submitted） |
| 用户做到第 5 题关闭浏览器 → session 永远 in_progress | Slice 4 不做 orphan 清理；未来 Slice 5 引入"中止练习"action 或后台清理 n 小时未活跃 in_progress session |
| `LearningActivity.duration_ms = session.total_time_ms` 累加来自前端上报，可能虚高 | 加 `CHECK (duration_ms BETWEEN 0 AND 3600000 * 10)` — Slice 2 已有；后端上限封 10 小时 |
| Slice 3 数据修正（`plan_adoption.ref_type` 改 study_plan）可能在一次部署窗口里遇到旧代码读到新数据 | 代码改 + 数据改在同一 commit；migration 先于代码启动；可观测到不一致窗口 < 1s |
| `practice_sessions.strategy_json.question_uids` 存 10 个 uid — 若中途题库运营删题，uid 指向的 question 可能 404 | 选题时 JOIN `public.questions` 过滤；question 查询失败时在 `ensure_initial_practice_thread_messages` 抛 `practice_question_not_found` 422；**接受** — 运营删真题极少，Slice 4 不做自愈 |

---

## 14. Slice 4 明确不做

| 功能 | 延后 |
|------|-----|
| 题单混合策略（20% 薄弱 + 10% 随机） | Slice 5 |
| 主观题（structured_text）作答 / LLM grading | Slice 5 |
| 错题本独立页 / 卡片 / 自动复习节奏 | Journey #6 |
| "结束练习" 中途按钮 | Slice 5 |
| 分屏对话（practice 中 inline chat） | Journey #7 |
| 测试模式（提交后统一看答案） | Slice 5 |
| 题单长度用户选择（3/5/10/15/20） | Slice 5+ |
| Mastery 柱状图前后对比 | Slice 5+ |
| Difficulty 分桶（20/60/15/5） | Slice 5（先加 `questions.difficulty` 字段再分桶）|
| Practice session orphan 清理（ongoing > Nh → abandoned） | Slice 5+ |
| plan_card tasks 的 per-task `completed_at` 字段正式化（Slice 4 只用 `completed: true` 布尔） | Slice 5 |
| mastery-driven 入口（"刷最弱的 10 题"） | Slice 5 |
| 相似题推荐（Wrong-similar）| Journey #6 |
| Elo / IRT 替代简单加权公式 | v1.1 |
| plan_task 完成后的下一任务自动推荐 | Slice 5 |
| 多进程 / in-memory pub-sub（替代 DB 短轮询） | 部署时 |

---

## 15. PR 描述模板

```
## Summary

Walking Skeleton Slice 4 (Web-first): Plan-Driven Practice
— click a plan_task in home → spawn a practice thread → answer 10 single_choice questions in study mode → on finish, mark plan_task completed, patch plan_card, record learning_activity, UPSERT wrong_book for misses.

apps/agent:
- Alembic 0004: practice_sessions + question_attempts tables; learning_activities CHECK extended with 'practice_session' type + 'study_plan' ref_type; in-place fix of Slice 3 plan_adoption rows (ref_type plan_task → study_plan)
- Thread kind "practice" with parent_thread_id + ref.plan_task_id; `ensure_initial_practice_thread_messages` replays first question on F5
- Plan-aligned question selection (point_ids overlap → section fallback → excluded relaxed); random shuffle; 7-day recent-exclude
- PracticeQuestionSubmitHandler: auto-next, finish triggers plan_task.completed_at + LearningActivity(type=practice_session) + home plan_card patch
- Mastery delta α=0.1, practice evidence confidence=0.65, existing confidence is not downgraded; wrong_book UPSERT on public.wrong_book_items preserves legacy metadata on conflict
- mirror ORM for public.wrong_book_items to avoid apps/api dependency

apps/web:
- PlanCard.vue: tasks clickable; disabled when card.state=pending, task.completed/completed_at set, or task_type is non-practice
- PracticeQuestionCard + PracticeSummaryCard renderers; summary button is driven by card.actions back_to_home
- New /agent/practice/:threadId route + AgentPracticeView + useAgentPracticeStore (cloned from home store)
- New agentPracticeClient.js for POST /threads kind=practice

## Test plan
- [ ] alembic upgrade head → 0004 applied; Slice 3 plan_adoption rows migrated
- [ ] cd apps/agent && py -m pytest tests -q
- [ ] cd apps/web && npm run test:unit
- [ ] cd apps/web && npm run build
- [ ] npx playwright test apps/web/tests/slice4-agent-practice.temp.edge.spec.js --project=desktop-edge
- [ ] Click practice plan_task → navigate to practice thread, question 1 rendered
- [ ] Submit correct/wrong → immediate answer reveal; next question streamed in
- [ ] Finish 10 questions → summary card, plan_task.completed_at set, home plan_card patched to show ✓
- [ ] learning_activities row written (type=practice_session, ref_type=plan_task)
- [ ] Wrong answers → public.wrong_book_items rows upserted (count incremented on repeat)
- [ ] Mastery scores updated in user_knowledge_states per point_id
- [ ] F5 on practice thread → full history replays; no duplicate cards
- [ ] Same idempotency_key on submit replay → 200 same response
- [ ] Re-submit on submitted card → 409 card_state_invalid
- [ ] Click already-completed plan_task → 409 plan_task_invalid
- [ ] /agent home flow (Slice 3) + /exam-select / /wrong-book / /mock-exam unaffected

## Rollback

Migration rollback: `alembic downgrade 0003_slice3_onboarding_llm`. Frontend rollback = revert PR (Slice 3 PlanCard gracefully ignores unknown actions; registry returns null for unknown card_types).
```
