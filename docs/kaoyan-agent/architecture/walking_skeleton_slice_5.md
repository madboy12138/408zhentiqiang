# Walking Skeleton — Slice 5：Wrong Book Review（Journey #6 MVP）

**锚决策：** [../decisions/web_first_pivot.md](../decisions/web_first_pivot.md)（2026-04-22 pivot）；[../decisions/kaoyan_agent_slice_plan.md](../decisions/kaoyan_agent_slice_plan.md)；[../decisions/journey_6_wrong_review.md](../decisions/journey_6_wrong_review.md)（W1–W10）；[../decisions/agent_protocol_2_cards.md](../decisions/agent_protocol_2_cards.md)；[./walking_skeleton_slice_4.md](./walking_skeleton_slice_4.md)

**目标：** 闭合主循环的最后一段 — 用户从 home `wrong_book_card` 入口 或 `plan_card` 的 `review` task → 创建/复用 review thread → 10 题学习模式错题复习 → 更新 `wrong_book_items` SRS 状态（固定艾宾浩斯 `1-2-4-7-15` days，连续答对 2 次→`mastered`）→ finish 时 patch `plan_card`（若带 task）与 home `wrong_book_card`。

**前置：** `feature/kaoyan-agent` 含 Slice 1–4 合入。Slice 4 以 commit `4675507` 完成（`fix: 对齐 Slice 4 练习协议与验收`），后端测试 `tests/test_practice_slice4.py` 覆盖练习端到端链路。

---

## 0. Slice 4 落地实况（Slice 5 的前置基线）

| 项 | 落地状态 | Slice 5 关系 |
|---|---|---|
| 迁移 0004 | `threads.kind` CHECK = `home/inline/practice`；`learning_activities.type` 含 `practice_session`、`ref_type` 含 `study_plan`；Slice 3 `plan_adoption` 已修正 | Slice 5 0005 在此基础上继续扩 `threads.kind` + `learning_activities.type` |
| `practice_sessions` / `question_attempts` | 建表完成；`practice_sessions` 含 `strategy_json` + partial unique `uq_ps_user_plan_task_in_progress (user_id, plan_task_id) WHERE status='in_progress'` | Slice 5 `review_sessions` / `review_attempts` 镜像此形态 |
| [public.wrong_book_items](../../../apps/agent/app/models/wrong_book_item.py) | 由 `practice_service._upsert_wrong_book` 写入；字段停留在 legacy shape（`user_id/exam_code/question_uid/year/question_id/count/last_triggered_at`），**无 SRS 字段** | Slice 5 扩列：`next_review_at / consecutive_correct / review_count / mastered / manual_mastered / manual_flag / removed_at` |
| [practice_service.py](../../../apps/agent/app/services/practice_service.py) | 提供可复用模板：`with_for_update` 锁会话；`_upsert_mastery` / `_upsert_wrong_book` 的 `begin_nested + IntegrityError`；`_finish_session` 的 `plan_task_id is None` 降级分支；`patch_plan_card_task_completed` 走 home 侧 card.update | Slice 5 `review_service.py` 镜像此结构；`_finish_session` 尾部加 1 行挂钩（唯一 Slice 4 代码触点） |
| [thread_service.py](../../../apps/agent/app/services/thread_service.py) | `create_or_get_thread` kind whitelist 硬编码 `{"home", "practice"}`；practice 分支含应用层 in-progress 复用 + IntegrityError 兜底；`ensure_initial_practice_thread_messages` 已实现 F5 续推 | Slice 5 放 `'review'` 进 whitelist；镜像 `_create_or_get_review_thread` + `ensure_initial_review_thread_messages` |
| Handler 注册表 | [handlers/__init__.py](../../../apps/agent/app/services/handlers/__init__.py) `_REGISTRY` 已装配 5 个 handler | Slice 5 新增 2 个 handler + 2 行 `register()` |
| 前端 practice 套件 | [AgentPracticeView.vue](../../../apps/web/src/views/AgentPracticeView.vue) / [useAgentPracticeStore.js](../../../apps/web/src/stores/useAgentPracticeStore.js) / [useAgentPracticePage.js](../../../apps/web/src/composables/agent/useAgentPracticePage.js) / [agentPracticeClient.js](../../../apps/web/src/services/agentPracticeClient.js) / [PracticeQuestionCard.vue](../../../apps/web/src/components/agent/cards/PracticeQuestionCard.vue) / [PracticeSummaryCard.vue](../../../apps/web/src/components/agent/cards/PracticeSummaryCard.vue) | Slice 5 镜像为 review 套件；`ReviewQuestionCard.vue` 复用 `PracticeQuestionCard.vue` 题干/选项/提交，仅加"上次错在这里"顶部 |
| 测试 harness | 集中在 [test_practice_slice4.py](../../../apps/agent/tests/test_practice_slice4.py)：`create_home_thread` / `read_thread_stream` / `post_card_action` / `_latest_card` | Slice 5 建 `tests/test_review_slice5.py` 沿用同一组 helper |

---

## 1. 产品口径（W1 / W3 / W5 / W7 + S5-A~D）

Journey #6 W1–W10 中与 Slice 5 直接相关：

| # | 决策 | 含义 |
|---|------|------|
| **W1** | 复习间隔固定艾宾浩斯 `1-2-4-7-15` 天 | `review_intervals_days=[1,2,4,7,15]`；`review_count` 作为间隔索引（≥5 clamp 到 15），只在答错时递增 |
| **W3** | 自动掌握 = 连续答对 2 次 | `review_mastered_threshold=2`；达标置 `mastered=TRUE, next_review_at=NULL` |
| **W5** | `ReviewSession` 与 `PracticeSession` 独立 | Slice 5 新建 `review_sessions / review_attempts`，不合表 |
| **W7** | 显示上次错答 + 错因 | Slice 5 只显示"上次错答 + 最近 `last_triggered_at` + `review_count`"；错因标签（W2）延后 |

Slice 5 本地决策（S5-A ~ S5-D）：

| # | 决策 | 含义 |
|---|------|------|
| **S5-A** | 选题策略 = 100% SRS 到期 | WHERE `mastered=FALSE AND removed_at IS NULL AND next_review_at <= today`；按 `manual_flag DESC, next_review_at ASC` 排序。不足 10 条 session 自适应短，**不** 回落到未到期条目（W9 的 scope=all 延后） |
| **S5-B** | Slice 5 只复习 `single_choice` 错题 | Slice 4 未引入主观题练习，`wrong_book_items` 里目前不存在主观题条目。review 提交 payload 与 practice 一致（`{selected, time_spent_ms}`） |
| **S5-C** | 掌握度兜底 | 候选条目中，若任一 `point_id` 在 `user_knowledge_states.mastery_score >= 0.9` → 原地更新 `next_review_at += 当前 interval` 并剔除本次候选；同 session 内最多一轮跳过（不递归） |
| **S5-D** | home 入口卡同步 | Slice 4 `practice_service._finish_session` 尾部挂钩 `maybe_sync_wrong_book_card_on_home`；首个 open 错题产生时 home 自动 emit `wrong_book_card`，后续通过 `follow_up_card_type_patches` 的 `card.update` 刷新 `due_today_count` |

B 档默认（不单列决策，在代码里是常量）：

- `review_questions_per_session = 10`（不足 10 条自适应；上限不超）
- `review_default_mode = "study"`（学习模式；测试模式延后）
- 选题单函数承载：`services/review_selection.py::select_review_items(user_id) -> ReviewSelection`
- 汇总卡固定 7 字段：`correct / total / accuracy / time_spent_ms / mastered_added / wrong_question_uids / new_next_review_summary`
- 幂等：review thread 创建走应用层 in-progress 复用（`review_sessions WHERE user_id AND status='in_progress'`，每用户至多 1 个）+ Idempotency-Key header；卡 action 复用 Slice 3/4 的 `"<card_type>.<action_id>"` + caller idempotency_key

---

## 2. 范围

**做：**

- 0005 迁移：扩 `public.wrong_book_items` 7 列；新增 `review_sessions / review_attempts`；扩 `threads.kind` 与 `learning_activities.type` CHECK；数据回填 `next_review_at = last_triggered_at + 1 day`
- 后端：
  - `thread_service.create_or_get_thread` 放开 `kind="review"`（`parent_thread_id` 必填，`ref.plan_task_id` 可选）
  - `services/review_selection.py`：S5-A + S5-C 逻辑
  - `services/review_service.py`：会话创建、submit handler 核心、finish + `LearningActivity` + `patch_plan_card_task_completed`（复用） + `maybe_sync_wrong_book_card_on_home`
  - `services/handlers/review_question.py::ReviewQuestionSubmitHandler`
  - `services/handlers/wrong_book_card.py::WrongBookCardStartReviewHandler`
  - `app/cards/review_question.py` / `review_summary.py` / `wrong_book_card.py`
  - `practice_service._finish_session` 末尾追加 1 行 `maybe_sync_wrong_book_card_on_home` 调用（唯一 Slice 4 触点）
  - `ensure_initial_home_messages` 尾部追加：`stage.name == 'completed'` 且有 open 错题 → emit `wrong_book_card`
  - `apps/api/app/models/wrong_book_item.py` 同步加 7 字段（镜像 ORM 要求）
- 前端：
  - `/agent/review/:threadId` 路由 + `AgentReviewView.vue`
  - `stores/useAgentReviewStore.js` / `composables/agent/useAgentReviewPage.js` / `services/agentReviewClient.js`
  - `components/agent/cards/WrongBookCard.vue` / `ReviewQuestionCard.vue` / `ReviewSummaryCard.vue`
  - `components/agent/cards/registry.js` 注册 3 个新 renderer
  - `components/agent/cards/PlanCard.vue` 放开 `task_type='review'` 可点击（分派到 `agentReviewClient`）
- 验收：§12 共 15 条 merge gate

**不做（明确推迟）：**

- 错因 LLM 标签（W2）→ Slice 6 或独立 issue
- 同类题推荐（W9 的"刷同类题"按钮）→ Journey #6 收尾
- 主观题错题（`structured_text`）复习 → Slice 4 未引入主观题，Slice 5 不碰
- 掌握后 "再次错 pointId 询问取消" 流程（W3 延伸）
- scope=all 主动刷非到期错题（W9 延伸）
- 错题本独立列表页 / 筛选器（Journey #6 独立 slice）
- 用户自定义错因标签（W10 已明确 MVP 不做）
- SM-2 自适应算法（Journey #6 明确延后）
- Review orphan 清理（与 Slice 4 practice 对齐，延后）
- per-task `completed_at` 字段正式化（延续 Slice 4 的 `completed:true` 布尔口径）

---

## 3. 数据模型

### 3.1 迁移文件 `0005_slice5_review.py`

| 项 | 值 |
|---|---|
| revision | `0005_slice5_review` |
| down_revision | `'0004_slice4_practice'` |
| 范围 | `public.wrong_book_items` 加 7 列 + 数据回填；`kaoyan_agent.*` 新增 2 张表；`threads` 与 `learning_activities` 两处 CHECK 替换 |
| SQLite 兼容 | 沿 Slice 4 `_replace_check` 对 SQLite 跳过 CHECK 替换；SQLite 原生支持 `ADD COLUMN`（default 字面值必须，避免表重建） |

### 3.2 `public.wrong_book_items` 扩列

```python
# apps/agent/app/models/wrong_book_item.py 与 apps/api/app/models/wrong_book_item.py 同步加字段
next_review_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
consecutive_correct: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
review_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
mastered: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=sa.false())
manual_mastered: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=sa.false())
manual_flag: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=sa.false())
removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
```

**字段语义：**

- `next_review_at`：下次复习日期；`mastered=TRUE` 时为 `NULL`
- `consecutive_correct`：连续答对次数；答错 / 新建重置为 0
- `review_count`：**SRS 间隔索引**；答对未 mastered 时保持不变，答错时 `+1`；独立于 legacy `count`（后者是 practice 错次）
- `mastered` vs `manual_mastered`：前者 SRS 自动判定，后者用户手动（Slice 5 只加列不接 UI）
- `manual_flag`：用户主动标记 "优先复习"；Slice 5 加列不接 UI，选题时已按此字段 DESC 排序
- `removed_at`：用户主动移除；Slice 5 选题 `WHERE removed_at IS NULL`，不接 UI

**数据回填：**

```sql
UPDATE public.wrong_book_items
   SET next_review_at = COALESCE(last_triggered_at, now()) + INTERVAL '1 day'
 WHERE next_review_at IS NULL;
```

### 3.3 `kaoyan_agent.review_sessions`

```python
class ReviewSession(Base):
    __tablename__ = "review_sessions"
    __table_args__ = (
        CheckConstraint("status IN ('in_progress','finished','abandoned')", name="ck_rs_status"),
        CheckConstraint("mode IN ('study','test')", name="ck_rs_mode"),
        CheckConstraint("total_questions BETWEEN 1 AND 50", name="ck_rs_total"),
        CheckConstraint("correct_count BETWEEN 0 AND total_questions", name="ck_rs_correct"),
        UniqueConstraint("thread_id", name="uq_rs_thread"),
        Index("idx_rs_user_started", "user_id", "started_at"),
        Index("idx_rs_plan_task", "plan_task_id"),
        Index(
            "uq_rs_user_in_progress",
            "user_id",
            unique=True,
            postgresql_where=text("status = 'in_progress'"),
            sqlite_where=text("status = 'in_progress'"),
        ),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False)
    thread_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("kaoyan_agent.threads.id", ondelete="CASCADE"), nullable=False
    )
    plan_task_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("kaoyan_agent.plan_tasks.id", ondelete="SET NULL"), nullable=True
    )
    mode: Mapped[str] = mapped_column(String(16), nullable=False, server_default="study")
    total_questions: Mapped[int] = mapped_column(Integer, nullable=False, server_default="10")
    correct_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    total_time_ms: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    strategy_json: Mapped[dict] = mapped_column(JSONB_TYPE, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(16), nullable=False, server_default="in_progress")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
```

**设计要点：**

- Partial unique `uq_rs_user_in_progress ON (user_id) WHERE status='in_progress'`：每用户至多 1 个 in-progress review session（对比 Slice 4 practice 的 `(user_id, plan_task_id)` 双键）。
- 无 `section` 字段 — review 跨 section（错题本本身就是用户所有 section 的集合）。
- `strategy_json` 形态：`{"strategy": "srs_due_today", "item_ids": [1, 2, ...], "question_uids": ["408-2022-3", ...], "mastered_item_ids_before": [...]}`；`mastered_item_ids_before` 便于 finish 时计算 `mastered_added`。
- `plan_task_id` 可空：从 `wrong_book_card` 入口进入时为 `NULL`；从 `plan_card` 的 review task 进入时填入。

### 3.4 `kaoyan_agent.review_attempts`

```python
class ReviewAttempt(Base):
    __tablename__ = "review_attempts"
    __table_args__ = (
        UniqueConstraint("session_id", "wrong_book_item_id", name="uq_ra_session_item"),
        UniqueConstraint("session_id", "sequence_number", name="uq_ra_session_sequence"),
        UniqueConstraint("card_id", name="uq_ra_card"),
        Index("idx_ra_user_submitted", "user_id", "submitted_at"),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    session_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("kaoyan_agent.review_sessions.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False)
    wrong_book_item_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("public.wrong_book_items.id", ondelete="CASCADE"), nullable=False
    )
    question_uid: Mapped[str] = mapped_column(
        String(64), ForeignKey("public.questions.question_uid"), nullable=False
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    card_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    user_answer: Mapped[dict] = mapped_column(JSONB_TYPE, nullable=False)
    previous_answer_snapshot: Mapped[dict | None] = mapped_column(JSONB_TYPE, nullable=True)
    correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    mastered_after: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sa.false())
    time_spent_ms: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
```

**设计要点：**

- `wrong_book_item_id` 是 `Integer` FK（对齐 `public.wrong_book_items.id` 的 legacy Integer PK），不是 UUID。
- `previous_answer_snapshot`：卡片构造时查该用户该 `question_uid` 最近一次 `question_attempts.user_answer`，查不到则 `NULL`。渲染 "上次错在这里" 用。
- `mastered_after`：本次 attempt 是否让该条目进入 mastered — finish 时聚合 `mastered_added`。

### 3.5 `threads` 与 `learning_activities` CHECK 扩展

```python
OLD_THREADS_KIND = "kind IN ('home','inline','practice')"
NEW_THREADS_KIND = "kind IN ('home','inline','practice','review')"

OLD_LA_TYPE = (
    "type IN ('lecture','practice','review','concept_explained','diagnostic','self_assessment',"
    "'plan_adoption','practice_session')"
)
NEW_LA_TYPE = (
    "type IN ('lecture','practice','review','concept_explained','diagnostic','self_assessment',"
    "'plan_adoption','practice_session','review_session')"
)
# ref_type CHECK 不动：'review_session' 已在 0004 allowlist 内；Slice 5 不扩
```

### 3.6 新 ORM 注册

- `apps/agent/app/models/review_session.py`、`review_attempt.py`
- `apps/agent/app/models/__init__.py` re-export

---

## 4. 协议扩展

### 4.1 SSE 事件复用

Slice 5 **不引入新事件名**。全部复用：

| 事件 | Slice 5 使用场景 |
|------|-----------------|
| `message.start / content.delta / message.end` | emit `wrong_book_card` 到 home；emit `review_question` 到 review thread；emit `review_summary` |
| `card.update` | review_question `active → submitted`；home `plan_card` / `wrong_book_card` patch |

### 4.2 卡片包络

| 字段 | `wrong_book_card` | `review_question` | `review_summary` |
|------|-------------------|-------------------|------------------|
| `card_type` | `"wrong_book_card"` | `"review_question"` | `"review_summary"` |
| `card_version` | `"1.0"` | `"1.0"` | `"1.0"` |
| `state` | `active` / `dismissed`（全掌握时） | `active` / `submitted` | `active` |
| `meta.source` | `"system"` | `"system"` | `"system"` |
| `meta.journey` | `"journey_6_wrong_review"` | `"journey_6_wrong_review"` | `"journey_6_wrong_review"` |

### 4.3 `wrong_book_card` payload

```json
{
  "due_today_count": 7,
  "total_open_count": 23
}
```

- `due_today_count`：`mastered=FALSE AND removed_at IS NULL AND next_review_at <= today` 的条数
- `total_open_count`：`mastered=FALSE AND removed_at IS NULL` 的条数
- actions：`[{"action_id":"start_review","label":"开始复习","kind":"primary","handler":"server"}]`；`due_today_count=0` 时前端灰显但不阻塞点击（点后端返 409 `no_due_items`）

### 4.4 `review_question` payload（active 态）

```json
{
  "session_id": "019517...",
  "plan_task_id": null,
  "sequence_number": 3,
  "total_questions": 10,
  "question_uid": "408-2022-3",
  "exam_code": "408",
  "section": "DS",
  "title": "数据结构",
  "stem": "下列关于单链表的叙述中……",
  "options": [{"key":"A","text":"…"},{"key":"B","text":"…"},{"key":"C","text":"…"},{"key":"D","text":"…"}],
  "point_ids": ["ds.linked_list.basic"],
  "previous_attempt": {
    "selected": "B",
    "submitted_at": "2026-04-18T10:31:00+00:00",
    "review_count": 2
  },
  "submitted": false,
  "selected": null,
  "correct": null,
  "answer": null,
  "correct_answer": null,
  "analysis": null,
  "time_spent_ms": null,
  "mastered": null
}
```

**Slice 5 约定：**

- `previous_attempt` 可为 `null`（查不到历史 `question_attempts`）
- submit 后的 patch 追加 `submitted/selected/correct/correct_answer/answer/analysis/time_spent_ms/submitted_at/mastered`，`mastered` 表示本次答对是否让该条目进入 mastered

### 4.5 `review_summary` payload

```json
{
  "session_id": "019517...",
  "plan_task_id": null,
  "plan_task_title": null,
  "correct": 7,
  "total": 10,
  "accuracy": 0.70,
  "time_spent_ms": 420000,
  "mastered_added": 2,
  "wrong_question_uids": ["408-2022-3","408-2023-7","408-2021-9"],
  "new_next_review_summary": "已处理 10 条，下次复习最早 2026-04-24",
  "next_suggestion": "返回首页查看下一项计划任务。"
}
```

- `mastered_added`：本次 session 新进入 mastered 的条目数
- `new_next_review_summary`：聚合文案；"最早" 取本次涉及条目中仍未 mastered 的最小 `next_review_at`
- actions：`[{"action_id":"back_to_home","label":"返回首页","kind":"primary","handler":"client"}]`

---

## 5. Review Thread 模型

### 5.1 约束

| 约束 | 说明 |
|------|------|
| `threads.kind='review'` | Slice 5 新 kind；0005 CHECK 扩容 |
| `parent_thread_id` 必填 | 指向同 user 的 `kind='home'` thread |
| 每用户至多 1 个 in-progress review | DB 层 partial unique `uq_rs_user_in_progress`；应用层优先命中则返回已有 thread_id |
| review thread 不删 | 会话只流转不删 |

### 5.2 POST `/api/v1/threads` 扩展

body 形态：

```json
{
  "kind": "review",
  "parent_thread_id": "0195170a-...",
  "ref": {
    "plan_task_id": "0195170b-..."
  }
}
```

`ref.plan_task_id` 可选。

**`_create_or_get_review_thread` 流程：**

1. 校验 `parent_thread_id` 属于当前 user 的 `kind='home'` thread，否则 404。
2. 若带 `ref.plan_task_id`：校验属当前 user、未完成、`task_type='review'`，否则 409 `plan_task_invalid`。
3. 查已有 in-progress review（`review_sessions WHERE user_id AND status='in_progress'`）：存在则 return 已有 thread_id（幂等）。
4. 选题 `select_review_items(db, user_id=...)`：
   - 若返回空集且错题本无任何 open 条目 → 409 `wrong_book_empty`
   - 若错题本有 open 条目但无到期 → 409 `no_due_items`
5. 新建 `Thread(kind='review', parent_thread_id=home)` + `ReviewSession(strategy_json={...})`。
6. Return `{"id": thread.id, "kind": "review", ...}`；前端跳转 `/agent/review/<id>`，SSE 首次拉流触发 `ensure_initial_review_thread_messages` 推第一张题卡。

### 5.3 `ensure_initial_review_thread_messages`

镜像 practice 版本：

```python
def ensure_initial_review_thread_messages(db, *, thread):
    if thread.kind != "review":
        return []
    if int(thread.last_event_seq or 0) > 0:
        return []
    session = get_review_session_for_thread(db, thread_id=thread.id, user_id=int(thread.user_id))
    card = build_next_review_question_card(db, session=session)
    if card is None:
        return []
    return _emit_assistant_message(db, thread=thread, content=[card])
```

### 5.4 `build_thread_stream` 分派

```python
if last_event_id is None:
    if thread.kind == "home":
        ensure_initial_home_messages(db, thread=thread)
    elif thread.kind == "practice":
        ensure_initial_practice_thread_messages(db, thread=thread)
    elif thread.kind == "review":
        ensure_initial_review_thread_messages(db, thread=thread)
```

---

## 6. 选题算法（`services/review_selection.py`）

```python
MASTERY_SKIP_THRESHOLD = Decimal("0.9")


@dataclass(frozen=True)
class ReviewSelection:
    items: list[WrongBookItem]
    questions: list[Question]  # 对齐 items 顺序
    strategy: str  # 固定 "srs_due_today"
    mastered_item_ids_before: list[int]


def select_review_items(db, *, user_id, count=10):
    today = date.today()
    candidates = db.scalars(
        select(WrongBookItem)
        .where(
            WrongBookItem.user_id == user_id,
            WrongBookItem.mastered.is_(False),
            WrongBookItem.removed_at.is_(None),
            WrongBookItem.next_review_at <= today,
        )
        .order_by(
            WrongBookItem.manual_flag.desc(),
            WrongBookItem.next_review_at.asc(),
            WrongBookItem.last_triggered_at.asc(),
        )
    ).all()

    if not candidates:
        # 区分空错题本 vs 无到期
        open_any = db.scalar(
            select(func.count()).select_from(WrongBookItem)
            .where(WrongBookItem.user_id == user_id,
                   WrongBookItem.mastered.is_(False),
                   WrongBookItem.removed_at.is_(None))
        ) or 0
        if open_any == 0:
            raise _error(409, "wrong_book_empty", "错题本为空")
        raise _error(409, "no_due_items", "暂无到期错题")

    # W3 兜底：mastery_score >= 0.9 覆盖的条目推迟并剔除（最多一轮，不递归）
    skipped_ids = _defer_mastered_points(db, user_id=user_id, candidates=candidates)
    remaining = [item for item in candidates if item.id not in skipped_ids]

    selected = remaining[:count]
    questions = _load_questions(db, [item.question_uid for item in selected])
    return ReviewSelection(
        items=selected,
        questions=questions,
        strategy="srs_due_today",
        mastered_item_ids_before=[item.id for item in selected if item.mastered],
    )
```

**`_defer_mastered_points`：**

1. 查 `user_knowledge_states WHERE user_id = ? AND mastery_score >= 0.9` 的 `point_id` 集合。
2. 遍历候选：若 `question.point_ids` 与集合有交集 → `next_review_at += interval[min(review_count, 4)]`（即该条下次复习距离）。
3. 返回被推迟的 `wrong_book_item.id` 集合。
4. 直接 `db.flush()` 持久化（调用方外层事务负责 commit）。

**Slice 5 strategy 只有 `"srs_due_today"`**；未来 Slice 6 扩 `scope=all` 时加 `"srs_all"` / `"random_sample"`。

---

## 7. Handler 实现

### 7.1 `review_question.submit`

**Pydantic payload（`app/cards/review_question.py`）：**

```python
class ReviewQuestionSubmitPayload(BaseModel):
    model_config = ConfigDict(extra="ignore")
    selected: Literal["A", "B", "C", "D"]
    time_spent_ms: int = Field(default=0, ge=0)
```

**Handler 骨架（`services/handlers/review_question.py`）：**

```python
class ReviewQuestionSubmitHandler(CardActionHandler):
    card_type = "review_question"
    action_id = "submit"
    allowed_states = {"active"}

    def handle(self, db, *, context, payload):
        if settings.agent_force_action_error == "review_question.submit":
            raise RuntimeError("forced review_question.submit error")
        parsed = ReviewQuestionSubmitPayload.model_validate(payload)
        result = handle_review_question_submit(
            db,
            user_id=context.user_id,
            card_id=context.card_id,
            card=context.card,
            payload=parsed,
        )
        return HandlerResult(
            response_result=result.response_result,
            card_patch=result.card_patch,
            idempotency_action="review_question.submit",
            follow_up_messages=result.follow_up_messages,
            follow_up_card_type_patches=result.follow_up_card_type_patches,
        )
```

### 7.2 `handle_review_question_submit`（`services/review_service.py`）

```python
def handle_review_question_submit(db, *, user_id, card_id, card, payload):
    now = _now()
    card_payload = card.get("payload") or {}
    session_id = UUID(str(card_payload["session_id"]))
    wrong_book_item_id = int(card_payload["wrong_book_item_id"])
    question_uid = str(card_payload["question_uid"])
    sequence_number = int(card_payload["sequence_number"])

    session = db.scalar(
        select(ReviewSession)
        .where(ReviewSession.id == session_id, ReviewSession.user_id == user_id)
        .with_for_update()
    )
    if session is None:
        raise _error(404, "review_session_not_found", "复习会话不存在")
    if session.status != "in_progress":
        raise _error(409, "card_state_invalid", "当前卡片状态不允许提交")

    item = db.scalar(
        select(WrongBookItem)
        .where(WrongBookItem.id == wrong_book_item_id, WrongBookItem.user_id == user_id)
        .with_for_update()
    )
    if item is None:
        raise _error(404, "review_question_not_found", "错题记录不存在")

    question = _load_question(db, question_uid=question_uid)
    selected = _normalize_selected(payload.selected)
    correct = selected == _normalize_selected(question.answer)

    _insert_review_attempt(db, session=session, user_id=user_id, item=item, question=question,
                           sequence_number=sequence_number, card_id=card_id,
                           selected=selected, correct=correct,
                           time_spent_ms=payload.time_spent_ms, now=now)

    mastered_after = _advance_srs(item, correct=correct, now=now)
    _upsert_mastery(db, user_id=user_id, question=question, correct=correct, now=now)

    session.correct_count += (1 if correct else 0)
    session.total_time_ms += int(payload.time_spent_ms or 0)

    # card_patch 省略，结构对齐 practice_question submit

    next_card = build_next_review_question_card(db, session=session)
    follow_up_messages = []
    follow_up_patches = []
    finished = False
    if next_card is not None:
        follow_up_messages.append([next_card])
    else:
        summary_card, patches = _finish_review_session(db, user_id=user_id, session=session, now=now)
        follow_up_messages.append([summary_card])
        follow_up_patches.extend(patches)
        finished = True

    return ReviewSubmitResult(
        response_result={"session_id": str(session.id), "question_uid": question.question_uid,
                         "selected": selected, "correct": correct,
                         "mastered": mastered_after, "finished": finished},
        card_patch=card_patch,
        follow_up_messages=follow_up_messages,
        follow_up_card_type_patches=follow_up_patches,
    )
```

**`_advance_srs(item, correct, now)`：**

```python
INTERVALS = [1, 2, 4, 7, 15]
MASTERED_THRESHOLD = 2

def _advance_srs(item, *, correct, now) -> bool:
    if correct:
        item.consecutive_correct = int(item.consecutive_correct or 0) + 1
        if item.consecutive_correct >= MASTERED_THRESHOLD:
            item.mastered = True
            item.next_review_at = None
            return True
        interval_days = INTERVALS[min(int(item.review_count or 0), len(INTERVALS) - 1)]
        item.next_review_at = now + timedelta(days=interval_days)
    else:
        item.consecutive_correct = 0
        item.review_count = int(item.review_count or 0) + 1
        item.next_review_at = now + timedelta(days=1)
    item.updated_at = now
    return False
```

**错误码：**

| HTTP | code | 触发 |
|------|------|------|
| 404 | `review_session_not_found` | session 不存在 / 不属当前 user |
| 404 | `review_question_not_found` | `wrong_book_item` / `question` 查不到 |
| 409 | `card_state_invalid` | session.status 非 `in_progress`；或 `review_attempts` unique 冲突 |

### 7.3 Finish 语义（`_finish_review_session`）

```python
def _finish_review_session(db, *, user_id, session, now):
    session.status = "finished"
    session.finished_at = now

    attempts = db.scalars(
        select(ReviewAttempt)
        .where(ReviewAttempt.session_id == session.id)
        .order_by(ReviewAttempt.sequence_number.asc())
    ).all()
    wrong_uids = [a.question_uid for a in attempts if not a.correct]
    mastered_added = sum(1 for a in attempts if a.mastered_after)

    plan_task_title = None
    plan_card_patch = None
    if session.plan_task_id is not None:
        plan_task = db.scalar(
            select(PlanTask)
            .where(PlanTask.id == session.plan_task_id, PlanTask.user_id == user_id)
            .with_for_update()
        )
        if plan_task is not None:
            plan_task_title = plan_task.title
            plan_task.completed_at = plan_task.completed_at or now
            db.add(LearningActivity(
                user_id=user_id, type="review_session", ref_type="plan_task",
                ref_id=str(plan_task.id), duration_ms=int(session.total_time_ms or 0),
                alignment="aligned", occurred_at=now,
            ))
            plan_card_patch = patch_plan_card_task_completed(db, user_id=user_id, plan_task_id=plan_task.id)
    else:
        db.add(LearningActivity(
            user_id=user_id, type="review_session", ref_type="review_session",
            ref_id=str(session.id), duration_ms=int(session.total_time_ms or 0),
            alignment="unaligned", occurred_at=now,
        ))

    wrong_book_patch = maybe_sync_wrong_book_card_on_home(db, user_id=user_id)

    summary_card = build_review_summary_card(
        session_id=str(session.id),
        plan_task_id=str(session.plan_task_id) if session.plan_task_id else None,
        plan_task_title=plan_task_title,
        correct=int(session.correct_count or 0),
        total=int(session.total_questions),
        time_spent_ms=int(session.total_time_ms or 0),
        mastered_added=mastered_added,
        wrong_question_uids=wrong_uids,
        new_next_review_summary=_format_next_review_summary(attempts, now=now),
    )
    patches = []
    if plan_card_patch:
        patches.append(("plan_card", plan_card_patch))
    if wrong_book_patch:
        patches.append(("wrong_book_card", wrong_book_patch))
    return summary_card, patches
```

### 7.4 `wrong_book_card.start_review` Handler

```python
class WrongBookCardStartReviewHandler(CardActionHandler):
    card_type = "wrong_book_card"
    action_id = "start_review"
    allowed_states = {"active"}

    def handle(self, db, *, context, payload):
        if settings.agent_force_action_error == "wrong_book_card.start_review":
            raise RuntimeError("forced wrong_book_card.start_review error")
        home = db.scalar(select(Thread).where(Thread.user_id == context.user_id, Thread.kind == "home"))
        thread = _create_or_get_review_thread(db, user_id=context.user_id,
                                              parent_thread_id=home.id, ref=None)
        session = db.scalar(select(ReviewSession).where(ReviewSession.thread_id == thread.id))
        return HandlerResult(
            response_result={"thread_id": str(thread.id), "review_session_id": str(session.id)},
            card_patch=None,
            idempotency_action="wrong_book_card.start_review",
        )
```

前端拿到 `response_result.thread_id` 后 `router.push('/agent/review/'+thread_id)`。

### 7.5 `maybe_sync_wrong_book_card_on_home`

```python
def maybe_sync_wrong_book_card_on_home(db, *, user_id):
    home = db.scalar(select(Thread).where(Thread.user_id == user_id, Thread.kind == "home"))
    if home is None:
        return None

    due = _count_due(db, user_id=user_id)
    open_total = _count_open(db, user_id=user_id)

    existing = find_latest_card_by_type(db, user_id=user_id, card_type="wrong_book_card")
    if existing is not None:
        return {"payload": {"due_today_count": due, "total_open_count": open_total}}

    if open_total == 0:
        return None  # 无错题不 emit

    card = build_wrong_book_card(due_today_count=due, total_open_count=open_total)
    _emit_assistant_message(db, thread=home, content=[card])
    return None  # 已经通过 message 推送，不需要额外 card_type_patch
```

**被调用时机：**

- `practice_service._finish_session` 尾部（Slice 4 唯一触点）
- `_finish_review_session` 内部
- `ensure_initial_home_messages`：`stage.name == 'completed'` 分支尾部追加调用

---

## 8. 前端架构

### 8.1 目录扩展

```
apps/web/src/
├── components/agent/cards/
│   ├── PlanCard.vue              ← 改：task_type='review' 可点击分派
│   ├── WrongBookCard.vue         ← 新
│   ├── ReviewQuestionCard.vue    ← 新
│   ├── ReviewSummaryCard.vue     ← 新
│   └── registry.js               ← 改：+3 renderer
├── views/
│   └── AgentReviewView.vue       ← 新
├── stores/
│   └── useAgentReviewStore.js    ← 新（复制 useAgentPracticeStore.js 同构）
├── composables/agent/
│   └── useAgentReviewPage.js     ← 新
├── services/
│   └── agentReviewClient.js      ← 新（POST /threads kind=review）
└── router/index.js               ← 改：+ /agent/review/:threadId
```

### 8.2 `WrongBookCard.vue`

- 显示 `due_today_count / total_open_count`；due=0 时按钮文案 "暂无到期"、灰显
- 点击 "开始复习" → `cardActionClient.postAction({card_id, action_id:'start_review', payload:{}, idempotency_key})` → 读 `response_result.thread_id` → `router.push('/agent/review/'+thread_id)`
- 错误处理：409 `no_due_items` / `wrong_book_empty` → 显示 toast "暂无需复习的错题"；不阻塞 home

### 8.3 `ReviewQuestionCard.vue`

- 顶部 "上次错在这里" 摘要块（`previous_attempt` 非 null 时渲染）：
  - "上次选：B（错）"、"最近错于 04-18"、"已复习 2 次"
- 下方复用 `PracticeQuestionCard.vue` 的题干/选项/提交逻辑
- submitted 态额外显示 "本次答对" / "本次答错"，若 `mastered===true` 显示 "🎉 已掌握"

### 8.4 `ReviewSummaryCard.vue`

- 顶部：`plan_task_title`（若有）+ "复习完成！"大字
- 统计条：`correct/total`、`accuracy%`、`time_spent` mm:ss、`mastered_added` 高亮
- 文案段：`new_next_review_summary`
- action 按钮 "返回首页" → `router.push('/agent')`

### 8.5 Router + View

```js
{
  path: '/agent/review/:threadId',
  name: 'AgentReview',
  component: () => import('@/views/AgentReviewView.vue'),
  meta: { requiresAuth: true },
}
```

`AgentReviewView.vue` 骨架复用 `AgentPracticeView.vue`：`onMounted` 启动 SSE、timeline 渲染。

### 8.6 Store 分离

沿 Slice 4 决策：复制 `useAgentPracticeStore.js` 为 `useAgentReviewStore.js`；两 store 不共享状态；合公共层延后。

### 8.7 `PlanCard.vue` 改动

- `task_type='review'` 按钮文案 "开始复习"；点击走 `agentReviewClient.createReviewThread({parent_thread_id, plan_task_id})`
- `task_type='practice'` 不变（Slice 4 已实现）
- 其他 type 保持灰显

---

## 9. 配置新增

`apps/agent/.env.example` 追加：

```bash
# Slice 5: review 配置
REVIEW_QUESTIONS_PER_SESSION=10
REVIEW_INTERVALS_DAYS=1,2,4,7,15
REVIEW_MASTERED_THRESHOLD=2
REVIEW_MASTERY_SKIP_THRESHOLD=0.9

# AGENT_FORCE_ACTION_ERROR 新增可选值：
#   - review_question.submit
#   - wrong_book_card.start_review
```

`app/core/config.py` 新增字段：

```python
review_questions_per_session: int = 10
review_intervals_days: list[int] = [1, 2, 4, 7, 15]  # 用 @field_validator 支持逗号串解析
review_mastered_threshold: int = 2
review_mastery_skip_threshold: float = 0.9
```

---

## 10. 文件清单

### apps/agent

| 文件 | 作用 | 新/改 |
|------|------|-------|
| `alembic/versions/0005_slice5_review.py` | 加 7 列 + 2 表 + 2 CHECK + 回填 | 新 |
| `app/models/wrong_book_item.py` | 加 7 字段（镜像需与 `apps/api` 同步） | 改 |
| `app/models/review_session.py` | ORM | 新 |
| `app/models/review_attempt.py` | ORM | 新 |
| `app/models/__init__.py` | re-export | 改 |
| `app/cards/wrong_book_card.py` | schema + builder | 新 |
| `app/cards/review_question.py` | schema + builder | 新 |
| `app/cards/review_summary.py` | schema + builder | 新 |
| `app/services/review_selection.py` | SRS 选题 + W3 兜底 | 新 |
| `app/services/review_service.py` | 会话创建 + submit + finish + `maybe_sync_wrong_book_card_on_home` | 新 |
| `app/services/handlers/review_question.py` | `ReviewQuestionSubmitHandler` | 新 |
| `app/services/handlers/wrong_book_card.py` | `WrongBookCardStartReviewHandler` | 新 |
| `app/services/handlers/__init__.py` | 注册 2 新 handler | 改 |
| `app/services/thread_service.py` | kind whitelist 加 `review`；`_create_or_get_review_thread`；`ensure_initial_review_thread_messages`；`ensure_initial_home_messages` 尾部挂钩；`build_thread_stream` 分派 | 改 |
| `app/services/practice_service.py` | `_finish_session` 尾部 1 行 `maybe_sync_wrong_book_card_on_home` | 改 |
| `app/api/v1/threads.py` | kind whitelist 同步放开 review（若 API 层做了白名单） | 改 |
| `app/core/config.py` | +4 字段 | 改 |
| `tests/test_review_slice5.py` | 入口 / 选题 / 提交 / finish / 回放 / 回滚 | 新 |
| `tests/test_schema_bootstrap.py` | Slice 5 表元数据 | 改 |
| `tests/test_practice_slice4.py` | 回归：practice finish 后 home 出现 `wrong_book_card` | 改 |

### apps/api

| 文件 | 作用 | 新/改 |
|------|------|-------|
| `app/models/wrong_book_item.py` | 加 7 字段（与 agent 镜像同步） | 改 |

### apps/web

| 文件 | 作用 | 新/改 |
|------|------|-------|
| `src/components/agent/cards/WrongBookCard.vue` | home 入口卡 | 新 |
| `src/components/agent/cards/ReviewQuestionCard.vue` | 题卡 | 新 |
| `src/components/agent/cards/ReviewSummaryCard.vue` | 汇总卡 | 新 |
| `src/components/agent/cards/registry.js` | +3 renderer | 改 |
| `src/components/agent/cards/PlanCard.vue` | review task 可点击分派 | 改 |
| `src/views/AgentReviewView.vue` | 容器页 | 新 |
| `src/stores/useAgentReviewStore.js` | 复制 practice store | 新 |
| `src/composables/agent/useAgentReviewPage.js` | SSE 接入 | 新 |
| `src/services/agentReviewClient.js` | POST /threads kind=review | 新 |
| `src/router/index.js` | +1 路由 | 改 |

合计：后端约 13 新文件 + 7 改文件；前端约 7 新文件 + 3 改文件；`apps/api` 1 改。

### 不动

- `apps/agent/app/services/card_service.py`（复用 Slice 3 infra）
- `apps/agent/app/services/practice_selection.py`
- `apps/web/src/services/agentSseClient.js` / `cardActionClient.js` / `useAgentPracticePage.js`
- Slice 1–4 其他所有文件（除上表列明的）

---

## 11. 提交序列

| 顺序 | commit message | 范围 |
|---:|---|---|
| 1 | `docs(kaoyan-agent): Slice 5 design` | 本文件 |
| 2 | `feat(agent): Slice 5 schema migration and ORM` | 0005 + `wrong_book_items` 双镜像扩字段 + `ReviewSession/ReviewAttempt` ORM + config |
| 3 | `feat(agent): review selection with SRS and mastery skip` | `review_selection.py` + 单测 |
| 4 | `feat(agent): review thread and submit handler` | `thread_service` 扩 review + `review_service.py` + `ReviewQuestionSubmitHandler` + 错误码 |
| 5 | `feat(agent): wrong book entry card and home sync` | `wrong_book_card.py` + `start_review` handler + `ensure_initial_home_messages` 尾部追加 + `maybe_sync_wrong_book_card_on_home` + `practice_service._finish_session` 挂钩 |
| 6 | `feat(web): review thread view and cards` | 路由/view/store/composable/client + 3 张新卡 + PlanCard review task 放开 |
| 7 | （可选）`fix(*)` | 手测 bug 专项修 |

---

## 12. 验收脚本（PR merge gate）

| # | 操作 | 预期 |
|---|------|------|
| 0 | `cd apps/agent && alembic upgrade head` | revision `0005_slice5_review` 落入；`public.wrong_book_items` 新增 7 列；`review_sessions / review_attempts` 表存在；`threads.kind` 允许 `review`；`learning_activities.type` 含 `review_session`；legacy 行的 `next_review_at` 已回填 |
| 1 | 新用户初始进入 `/agent` — 错题本为空 | home 不出现 `wrong_book_card` |
| 2 | 完成 Slice 4 一次 practice，错 5 题 finish | `public.wrong_book_items` 新增 5 行；home 同时 emit `wrong_book_card`（`due_today_count=0 / total_open_count=5`，因为 `next_review_at=now+1d`）|
| 3 | 手动把某 2 条 `next_review_at` 置为 `today` → F5 home | `wrong_book_card` patch `due_today_count=2` |
| 4 | 点击 "开始复习" | POST `/cards/action {action_id:'start_review'}` 返 `{thread_id, review_session_id}`；前端跳 `/agent/review/<id>`；第 1 题 `review_question` 卡渲染，顶部显示 "上次错在这里" |
| 5 | 答对第 1 题 | card `submitted`；`wrong_book_items.consecutive_correct=1`；SSE 推下一题；`review_attempts` 1 行 correct=true、`mastered_after=false` |
| 6 | 答对第 2 题（同一条错题对应行）→ 假设是连续答对 | `mastered=True, next_review_at=NULL`；本次 `mastered_after=true` |
| 7 | 答错第 3 题 | `consecutive_correct=0, review_count += 1, next_review_at=today+1` |
| 8 | 2 题到期全部作答完 finish | `review_summary` emit；`session.status=finished`；`LearningActivity(type='review_session', ref_type='review_session' or 'plan_task')` 写入；home `wrong_book_card` patch `due_today_count=0`；若从 `plan_card` review task 进入则 plan_card 对应 task 打勾 |
| 9 | F5 review thread 页 | 历史 cards 完整回放；无重复 |
| 10 | 同一 idempotency_key 再 POST `review_question.submit`（同 card_id） | 200 + 缓存响应；DB 无重复 `review_attempts` |
| 11 | 已 submitted 的 card 用新 idempotency_key 再提交 | 409 `card_state_invalid` |
| 12 | 错题本完全空时点击 start_review（理论不可达，手测需拦截 emit） | 409 `wrong_book_empty` |
| 13 | 其他 user curl POST submit 到别人家的 review card | 404 |
| 14 | `AGENT_FORCE_ACTION_ERROR=review_question.submit` | 500；事务回滚；`review_attempts` 不增；`wrong_book_items` 状态不变 |
| 15 | `pytest apps/agent/tests -q` + `cd apps/web && npm run build` | 全绿；无回归 |

---

## 13. 已知风险 & 决策

| 风险 | 缓解 |
|------|------|
| `apps/api` legacy 读路径若 SELECT 列名 hardcoded，Slice 5 加列后字段不显示 | 加列只做加法、不改 legacy 读路径；commit 前 grep `wrong_book_item` 的 SELECT；新字段在 pydantic 响应模型加 `Optional` 且默认 None，避免序列化错 |
| `next_review_at` 回填使用 `last_triggered_at + 1d`，可能与实际生产数据偏差 | 接受 — Slice 5 目标是启动 SRS 循环，首批回填是"最坏情况"，后续自然演进；回填文档化写入 migration 注释 |
| `wrong_book_items.id` 是 Integer（legacy schema），与 Slice 4 `question_attempts.card_id UUID` 不同类型 | `review_attempts.wrong_book_item_id` 用 Integer FK；卡片 payload 里 `wrong_book_item_id` 用 int；前端 int 处理无异常 |
| 单用户同时多个并发 review POST（同一卡 submit 两次）| DB 层 `uq_ra_session_sequence / uq_ra_card` + 应用层 `with_for_update` 双重兜底；测试覆盖 |
| mastery 兜底（S5-C）推迟 `next_review_at` 可能让用户感觉"我明明掌握了但还要看"或"我掌握了但没给我练"| 接受；MVP 不暴露该行为；可观测性：mastery skip 次数写 `ReviewSelection` 日志（未来加） |
| Slice 4 `practice_service._finish_session` 挂钩的 Slice 5 函数引入循环 import 风险 | `review_service.maybe_sync_wrong_book_card_on_home` 内部不依赖 `practice_service`；practice 侧用惰性 import 或 late binding（`from app.services.review_service import maybe_sync_wrong_book_card_on_home` 放在函数内）|
| 首次 practice finish 后 home 自动 emit `wrong_book_card` — 会打破 Slice 4 home 回放序列的既有断言 | 更新 `tests/test_practice_slice4.py` 增强断言，明确 "finish 后 home 多一条 `wrong_book_card` 消息"为期望行为 |
| 用户在 review 中途关闭浏览器 | session 停在 `in_progress`；再次进入 home 点 `start_review` → 应用层复用该 thread（partial unique 兜底）；继续答剩余题 |
| `review_intervals_days` 通过环境变量覆盖时解析错误 | `@field_validator` 校验 list[int]，非法值启动时 fail-fast |

---

## 14. Slice 5 明确不做

| 功能 | 延后 |
|------|-----|
| 错因 LLM 标签（W2）| Slice 6 或独立 issue |
| 同类题推荐（W9 "刷同类题" 按钮）| Journey #6 收尾 |
| 主观题错题复习（W8 整题重答） | 随主观题练习（延后的 practice 增强 slice）一起 |
| 掌握后 "再次错 pointId 询问取消"（W3 延伸） | Slice 6+ |
| scope=all 主动刷非到期 | W9 延伸 / Slice 6 |
| 错题本独立列表页 / 筛选器 | 独立 slice |
| 用户自定义错因标签（W10） | MVP 明确不做 |
| SM-2 自适应 | Journey #6 已明确延后 |
| `wrong_book_items.removed_at / manual_flag / manual_mastered` 的 UI 路径 | 加列不接 UI；Slice 6+ |
| Review orphan 清理 | 与 Slice 4 practice 对齐，延后 |
| Mastery 柱状图前后对比 | 延续 Slice 4 的延后口径 |
| Review 测试模式 | 延续 Slice 4 的延后口径 |
| 混合选题策略（SRS + mastery-driven + exploratory） | Journey #6 扩展 |

---

## 15. PR 描述模板

```
## Summary

Walking Skeleton Slice 5 (Web-first): Wrong Book Review (Journey #6 MVP)
— click wrong_book_card on home or review task in plan_card → spawn a review thread → answer up to 10 SRS-due wrong items in study mode → on finish, advance SRS state (mastered when consecutive_correct >= 2; otherwise correct answers use the current [1,2,4,7,15] day interval without incrementing review_count, wrong answers increment review_count and return to a 1-day interval), patch plan_card (if task) and home wrong_book_card.

apps/agent:
- Alembic 0005: wrong_book_items gains SRS columns (next_review_at / consecutive_correct / review_count / mastered / manual_mastered / manual_flag / removed_at); review_sessions + review_attempts tables; threads.kind and learning_activities.type CHECKs extended; next_review_at backfill
- Thread kind "review" with parent_thread_id + optional ref.plan_task_id; ensure_initial_review_thread_messages replays first question on F5
- SRS selection (due_today + mastered-point deferral, non-recursive)
- ReviewQuestionSubmitHandler: auto-next, finish triggers plan_task.completed_at (if any) + LearningActivity(type=review_session) + home plan_card + wrong_book_card patches
- Mirror ORM for wrong_book_items on apps/agent and apps/api kept in sync
- practice_service._finish_session hooks maybe_sync_wrong_book_card_on_home (only Slice 4 touch)

apps/web:
- WrongBookCard on home; ReviewQuestionCard (reuses practice card renderer + "last wrong" header); ReviewSummaryCard
- New /agent/review/:threadId route + AgentReviewView + useAgentReviewStore (cloned from practice store)
- agentReviewClient.js for POST /threads kind=review
- PlanCard.vue: task_type='review' now clickable and dispatches to review client

## Test plan
- [x] alembic upgrade head → 0005 applied; backfill reasonable
- [x] pytest apps/agent/tests -q green (new test_review_slice5.py + existing slice 4 regressions)
- [x] First practice finish → home wrong_book_card appears; subsequent due items → card.update patch
- [x] Start review → first question rendered with "last wrong" summary
- [x] Submit correct × 2 on same item → mastered=True, next_review_at=NULL
- [x] Submit wrong → consecutive_correct reset, review_count++, next_review_at=today+1
- [x] Finish session (partial or full 10) → summary, plan_task.completed_at (if applicable), plan_card + wrong_book_card patches
- [x] F5 on review thread → full replay; no duplicate cards
- [x] Same idempotency_key on submit replay → 200 same response
- [x] Re-submit on submitted card → 409 card_state_invalid
- [x] Click start_review when no due items → 409 no_due_items
- [x] /agent home flow (Slice 1–4) + /exam-select / /wrong-book (legacy) unaffected

## Rollback

Migration rollback: `alembic downgrade 0004_slice4_practice`. Frontend rollback = revert PR (existing PlanCard gracefully ignores unknown actions; registry returns null for unknown card_types).
```
