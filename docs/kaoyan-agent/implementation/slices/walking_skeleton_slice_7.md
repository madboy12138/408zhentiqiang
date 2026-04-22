# Walking Skeleton — Slice 7：Daily Retrospective + Streak 面板（Journey #8 MVP）

**锚决策：** [web_first_pivot.md](../../decisions/web_first_pivot.md)（2026-04-22 pivot）；[kaoyan_agent_slice_plan.md](../kaoyan_agent_slice_plan.md)；[journey_8_daily_retrospective.md](../../journeys/journey_8_daily_retrospective.md)（R1–R12）；[journey_2_daily_first_open.md](../../journeys/journey_2_daily_first_open.md)；[agent_protocol_2_cards.md](../../protocol/agent_protocol_2_cards.md)；[./walking_skeleton_slice_6.md](./walking_skeleton_slice_6.md)

**目标：** 把前 6 个 slice 产出的 `LearningActivity / QuestionAttempt / ReviewAttempt / concept_explained` 真正"用掉"—— 用户在 D+1 首开首页时自动看到前一日的复盘卡，含计划完成度、证据概览、掌握度变化、新增错题、streak 显示与 Agent 流式结构化评价（肯定/问题/建议），可一键生成明日计划（滚入未完成任务 + 新错题到期注入 + 最薄弱 pointIds 注入）。

**前置：** `feature/kaoyan-agent` 含 Slice 1–6。Slice 6 commit `466c759` 完成 inline + DeepSeek 流式（`stream_chat_completion`）与 `background_tasks.submit`—— Slice 7 复用这两条基础设施做 Agent 评价流式输出与后台写入。`plan_tasks.completed_at / skipped_at / manual_completed_at / rolled_to_date / rolled_from_task_id / rolled_count` 字段自 0003 已建好，Slice 7 **不扩列**，只首次真正写入。

---

## 0. Slice 6 落地实况（Slice 7 的前置基线）

| 项 | 落地状态 | Slice 7 关系 |
|---|---|---|
| `learning_activities` allowlist | `type` 含 `practice_session / review_session / concept_explained / diagnostic / self_assessment / plan_adoption` 等 9 条；`ref_type` 含 `plan_task / concept_explanation / diagnostic_test` 等 10 条 | Slice 7 只**读**这张表做证据聚合；**不**扩 `type`（复盘本身不落 `LearningActivity`）|
| [plan_tasks](../../../../apps/agent/app/models/plan_task.py) | `completed_at / skipped_at / manual_completed_at / rolled_to_date / rolled_from_task_id / rolled_count` + CHECK `rolled_count BETWEEN 0 AND 3` 与 `ck_tasks_not_both_states` 已建好 | Slice 7 首次真正使用 `manual_completed_at`（用户手动勾选 partial task）与 `rolled_to_date/rolled_from_task_id/rolled_count`（滚入） |
| [UserActivityStreak](../../../../apps/agent/app/models/user_activity_streak.py) | Slice 3 greeting 首次 `_upsert_streak` 写入 `current_streak_days / longest_streak_days / last_active_date` | Slice 7 复盘卡直读这三列做 streak 面板；**不**再做 streak 递进逻辑（greeting 已在 home 首访时推进）|
| [greeting_service.maybe_build_daily_greeting_card](../../../../apps/agent/app/services/greeting_service.py) | home 首开时同事务推进 streak + emit greeting card | Slice 7 在 `ensure_initial_home_messages` 的 `stage.completed` 分支 greeting **之前**插入 retrospective 判定（R11：前日未复盘优先于问候） |
| [inline_service.stream_chat_completion](../../../../apps/agent/app/services/deepseek.py) + [background_tasks.submit](../../../../apps/agent/app/services/background_tasks.py) | 流式 LLM 调用与后台写 DB 已就绪 | Slice 7 agent_summary 走同一通道（**结构化 JSON** + `response_format=json_object` 非流式优先；如要逐字呈现则走流式） |
| [plan_service.regenerate_plan / submit_plan_generation](../../../../apps/agent/app/services/plan_service.py) | 已有 14 天计划 LLM 生成链路；`PlanGeneration` 记录状态 | Slice 7 **不直接复用** 14 天 prompt；新增 1 日 plan 生成链路 `regenerate_next_day_plan` + `prompts/next_day_plan.md` |
| [card_service.execute_card_action / handlers 注册表](../../../../apps/agent/app/services/handlers/__init__.py) | Slice 6 后含 13 个 handler | Slice 7 新增 3 个：`daily_retrospective.generate_next_day_plan` / `daily_retrospective.skip_next_plan` / `daily_retrospective.add_reflection` |
| 前端 card registry | [registry.js](../../../../apps/web/src/components/agent/cards/registry.js) 含 10 种 renderer | Slice 7 新增 `daily_retrospective:1` renderer |

---

## 1. 产品口径（R1 / R3 / R4 / R5 / R6 / R7 / R9 / R11 + 本地 S7-A ~ S7-H）

Journey #8 已确认的 12 项 sub-decisions 中 **Slice 7 做** 的（对应 MVP 主链路）：

| # | 决策 | Slice 7 落地 |
|---|------|-------------|
| **R1** | 主触发 = 关闭时询问 + 次晨首开兜底 | Slice 7 **只做次晨兜底**。关闭时询问依赖 "应用关闭 hook"（Web 无此事件，浏览器关闭不保证 `beforeunload` 到达后端），延后至 v1.1 |
| **R3** | Agent 评价风格 = LLM + 结构化字段约束（`affirmation / issue / suggestion`）| 复用 Slice 6 `stream_chat_completion` + DeepSeek `response_format=json_object`；`prompts/retrospective_summary.md` `version:1.0` |
| **R4** | 明日计划生成时机 = 用户点按钮触发 | `daily_retrospective` 卡 active 态 primary action `generate_next_day_plan` |
| **R5** | 反思文本用途 = 喂次日 prompt | 卡 active 态附 textarea；提交走 `daily_retrospective.add_reflection`（server，更新 `user_reflection_text`） |
| **R6** | 偏离分析展示 = 百分比 + 具体 pointIds | `alignment_breakdown_json` 字段：`{aligned_pct, ad_hoc_pct, deviation_point_ids}`（Slice 7 只算 aligned / ad_hoc 二分；R6 的"具体偏离 pointIds"靠 `learning_activities.alignment='unaligned'` 的 ref 反查） |
| **R7** | 未完成滚入上限 = 3 次 | `generate_next_day_plan` 里判 `rolled_count >= 3` → 不滚；卡片在 `plan_completion.tasks[]` 对这些任务 status 置 `skipped` 并附 `rolled_to_date=null` |
| **R9** | 掌握度展示粒度 = Top 3 提升 + Top 3 下降 | `mastery_delta_json = {top_improved:[{point_id, delta}]≤3, top_dropped:[...]≤3}` |
| **R11** | 次日提示优先级 = 前置于问候 | `ensure_initial_home_messages` stage=completed 分支先判 retrospective，再 greeting |

Journey #8 **Slice 7 不做** 的（延后 / scope-cut）：

| # | 决策 | 原因 |
|---|------|------|
| R2 | 零活动日不强制弹复盘 | 实际已符合；Slice 7 判定 `COUNT(LearningActivity on D) == 0` 时直接不生成 retrospective |
| R8 | 复盘回看（历史列表 + 日期筛选）| Slice 7 不做独立列表页；`daily_retrospectives` 行可通过 home 滚动的历史卡 `card.update` 回溯 |
| R10 | 情感支持 / 低谷日情感连接 | 单独 prompt 分支；MVP 先做统一 prompt，情感连接借 LLM 自然输出兜底（不再加规则） |
| R12 | 周/月复盘 | v1.1 |

Slice 7 本地决策（S7-A ~ S7-H）：

| # | 决策 | 含义 |
|---|------|------|
| **S7-A** | 证据聚合范围 = practice/review/concept_explained/diagnostic/self_assessment/plan_adoption；**不含 lecture** | Journey #3（B 站看课）延后，`LearningActivity(type='lecture')` 在 Slice 7 时刻不会出现；`plan_completion.tasks[]` 遇到 `task_type='lecture'` 直接判 `missed`（用户可手动勾选 manual_completed_at 转 `done`） |
| **S7-B** | 触发器 = 次晨首开兜底 only；零活动日不生成 | `home_open_at` 取 `ensure_initial_home_messages` 入口时刻；判"前一自然日 D"有 ≥1 `LearningActivity` 且 `daily_retrospectives WHERE user_id AND local_date=D` 不存在时创建。Slice 7 实现按 UTC 自然日 `[D 00:00 UTC, D+1 00:00 UTC)` 切分 |
| **S7-C** | 卡状态 = `pending → active → completed`；失败 = `active + error` | `pending` 仅在 agent_summary 后台流式中短暂存在（首推卡时 `summary=null`，LLM 返回后 `card.update` 补 summary 切 `active`）；无 LLM 响应（timeout / error）→ `active + summary_error` + 模板兜底文案（见 §6.4） |
| **S7-D** | Agent 评价 = DeepSeek 非流式 `response_format=json_object`（不逐字滚动）| 卡内容是结构化的 3 段文字（≤200 字/段），流式的体感收益小；非流式一次返回降低前端 patch 复杂度。若后续想要逐字体验再切到流式（Slice 6 已备好 `stream_chat_completion`） |
| **S7-E** | 明日计划生成 = 新 prompt `next_day_plan.md`，输入不同于 Slice 3 14 天初生成 | 输入：今日未完成任务（按 R7 滚入 ≤3 次）+ 今日新增错题（`wrong_book_items WHERE last_triggered_at::date = D`）+ 最薄弱 3 pointIds + user_reflection_text；输出：**1 天（明日）** 的任务列表；后端同 adopt 方式写 `StudyPlan(is_active=TRUE)` 的"补丁" —— 不生成独立 plan 行，直接 INSERT `plan_tasks` 到 active plan 下，`task_source='rollover' | 'auto'` |
| **S7-F** | 滚入粒度 = 自动按 task 粒度，不暴露 per-task 滚/跳选项 | 用户只点 "生成明日计划" / "跳过" / "改天再说"；MVP 用 `rolled_count < 3` 自动滚；到达 3 次的任务标 skipped 并在 "Agent 评价" 中提及 |
| **S7-G** | Streak 面板 = 内嵌复盘卡，不做独立路由 | `segments.streak = {current, longest, previous_best_hit_today:bool}`；不新开 `/agent/streak` |
| **S7-H** | 历史回看 = 不做列表页；若用户手动滚动 home thread 可见历史 retrospective card（依赖 `_emit_assistant_message` 持久化） | 独立 `/agent/retros` 页延后；避免 scope creep |

固定参数（代码里是常量 / settings）：

- `retrospective_mastery_top_k = 3`
- `retrospective_wrong_book_added_window_hours = 24`（按 UTC 自然日窗口统计）
- `retrospective_llm_timeout_seconds = 60`
- `retrospective_rolled_count_max = 3`
- `retrospective_summary_max_chars_per_field = 200`
- `retrospective_max_suggestions = 3`
- `next_day_plan_task_count_min = 3`
- `next_day_plan_task_count_max = 8`
- Prompt 版本：`prompts/retrospective_summary.md` `version: 1.0`；`prompts/next_day_plan.md` `version: 1.0`

---

## 2. 范围

**做：**

- 0006 迁移：建 `daily_retrospectives` 一张表（8 字段核心 + JSONB 若干 + UNIQUE(user_id,local_date)）；**不扩 CHECK**
- 后端：
  - `services/retrospective_service.py`：
    - `try_build_daily_retrospective(db, *, user_id, today) -> dict | None`（`ensure_initial_home_messages` 调用）
    - `aggregate_previous_day_evidence(db, *, user_id, local_date) -> RetrospectiveEvidence`（7 段聚合）
    - `build_daily_retrospective_card(row) -> dict`（纯数据映射）
    - `run_retrospective_summary_generation(retrospective_id)`（后台任务：调 LLM → `UPDATE daily_retrospectives` → emit `card.update`）
    - `regenerate_next_day_plan(db, *, user_id, retrospective_id)`（滚入 + 新 plan_tasks + 刷新既有 `plan_card` tasks）
  - `prompts/retrospective_summary.md`（frontmatter `version: 1.0`）
  - `prompts/next_day_plan.md`（frontmatter `version: 1.0`）
  - `app/cards/daily_retrospective.py`（`DAILY_RETROSPECTIVE_CARD_TYPE='daily_retrospective' / VERSION='1.0'`）
  - `services/handlers/daily_retrospective.py`：3 个 handler
    - `DailyRetrospectiveGenerateNextDayPlanHandler`（allowed_states={'active'}）
    - `DailyRetrospectiveSkipNextPlanHandler`（allowed_states={'active'}）
    - `DailyRetrospectiveAddReflectionHandler`（allowed_states={'active'}）
  - `services/handlers/__init__.py` 注册 3 行
  - `services/thread_service.ensure_initial_home_messages` stage=completed 分支前置 retrospective 判定（greeting 之前）
  - `apps/agent/app/data/seed_*`：无
- 前端：
  - `components/agent/cards/DailyRetrospectiveCard.vue`（纯展示 + 3 actions + textarea）
  - `components/agent/cards/registry.js` 注册 `daily_retrospective:1`
  - 复用 `CardPart.submitAction`，不新增专用 action client
- 协议：
  - `docs/kaoyan-agent/protocol/card_schemas/daily_retrospective.schema.json` 已有，**按 Slice 7 实际实现收敛一版**（删除 lecture 段、补 streak 字段完整、补 `status / summary_error`；见 §4.3）
- 验收：§12 共 13 条 merge gate
- 测试：`apps/agent/tests/test_retrospective_slice7.py` 覆盖空数据、pending 生成、LLM 成功 / 降级、F5 与 existing row 幂等、反思、skip、滚入与上限；Playwright 覆盖 home 首访到生成明日计划

**不做（明确推迟）：**

- 关闭时询问 / `beforeunload` 钩子（R1 前半段）—— v1.1
- 复盘历史列表页 `/agent/retros` / 日期筛选（R8）
- 情感连接专用 prompt 分支（R10）—— 靠 LLM 自然输出
- 周 / 月复盘（R12）
- lecture 任务类型证据判定（Journey #3 延后；Slice 7 默认 missed）
- retrospective 生成失败时的重试 UI（模板兜底文案即可）
- retrospective **反向**操作（用户 "我不同意评价，重新生成"）—— MVP 不提供
- `daily_retrospective` 写入 `LearningActivity`（Slice 7 复盘本身不算一次学习事件）
- 同一自然日内多次生成 retrospective（UNIQUE 约束保证仅一条）
- plan_adoption 的日均时长估算、焦点切换次数等指标 —— v1.1
- 明日计划的"用户自己调"手动编辑器（R4 的 "自己调" 按钮只作为 `skip_next_plan` 的别名）
- `minimized` 态 / mini dock（v1.1）

---

## 3. 数据模型

### 3.1 迁移文件 `0006_slice7_retrospective.py`

| 项 | 值 |
|---|---|
| revision | `0006_slice7_retrospective` |
| down_revision | `0005_slice5_review` |
| schema | `kaoyan_agent` |

**新表 `daily_retrospectives`：**

| 列 | 类型 | 约束 |
|---|---|---|
| `id` | `UUID` | PK, default `uuid4()` |
| `user_id` | `BIGINT` | FK `public.users.id` ON DELETE CASCADE；NOT NULL |
| `local_date` | `DATE` | NOT NULL（Slice 7 按 UTC 自然日切分） |
| `status` | `VARCHAR(16)` | NOT NULL；CHECK `status IN ('pending','active','completed','failed')`；default `'pending'` |
| `total_minutes` | `INTEGER` | NOT NULL；default 0 |
| `activity_count` | `INTEGER` | NOT NULL；default 0 |
| `plan_completion_rate` | `REAL` | NOT NULL；default 0；CHECK `0 <= plan_completion_rate <= 1` |
| `evidence_json` | `JSONB` | NOT NULL；default `'{}'::jsonb`（见 §4.3 结构） |
| `alignment_breakdown_json` | `JSONB` | NOT NULL；default `'{}'::jsonb` |
| `mastery_delta_json` | `JSONB` | NOT NULL；default `'{}'::jsonb` |
| `wrong_book_delta_json` | `JSONB` | NOT NULL；default `'{}'::jsonb` |
| `streak_snapshot_json` | `JSONB` | NOT NULL；default `'{}'::jsonb` |
| `plan_tasks_snapshot_json` | `JSONB` | NOT NULL；default `'[]'::jsonb`（当日 plan_tasks 的 `task_id / title / status / rolled_to_date` 数组） |
| `agent_summary_json` | `JSONB` | NULLABLE（LLM 返回前为 NULL；失败时写 `{error:"..."}` 并 status='active' with fallback template in 聚合段） |
| `next_day_suggestions_json` | `JSONB` | NULLABLE；数组，≤3 条字符串 |
| `user_reflection_text` | `TEXT` | NULLABLE |
| `next_plan_generated_at` | `TIMESTAMPTZ` | NULLABLE（用户点 `generate_next_day_plan` 后写）|
| `next_plan_tasks_added` | `INTEGER` | NOT NULL；default 0（用户生成的明日 plan_tasks 数，便于 card summary 回显）|
| `generated_at` | `TIMESTAMPTZ` | NOT NULL；server_default `NOW()` |
| `completed_at` | `TIMESTAMPTZ` | NULLABLE |

**约束：**

- `UNIQUE(user_id, local_date)` 名 `uq_retros_user_date`
- Index `idx_retros_user_date` on `(user_id, local_date DESC)`

**CHECK 扩展：** 无。`threads.kind` / `learning_activities.type|ref_type` 不动。

**回填：** 无（新表无历史数据）。

### 3.2 ORM 模型 `app/models/daily_retrospective.py`

```python
class DailyRetrospective(Base):
    __tablename__ = "daily_retrospectives"
    __table_args__ = (
        CheckConstraint("status IN ('pending','active','completed','failed')", name="ck_retros_status"),
        CheckConstraint("0 <= plan_completion_rate AND plan_completion_rate <= 1", name="ck_retros_rate"),
        UniqueConstraint("user_id", "local_date", name="uq_retros_user_date"),
        Index("idx_retros_user_date", "user_id", "local_date"),
        {"schema": "kaoyan_agent"},
    )
    id: Mapped[UUID] = mapped_column(..., primary_key=True, default=uuid4)
    user_id: Mapped[int] = ...
    local_date: Mapped[date] = ...
    status: Mapped[str] = mapped_column(String(16), default="pending")
    # ... 其余列按 3.1 对应
```

### 3.3 `plan_tasks` 字段复用（**不扩列**）

| 字段 | Slice 7 首次真正写 | 语义 |
|------|-----------------|------|
| `completed_at` | Slice 4/5 finish_session 已写 done；Slice 7 不改 | 判 `done` |
| `skipped_at` | Slice 7 首次写 | 用户点 "跳过" 或 `rolled_count >= 3` 自动标 |
| `manual_completed_at` | Slice 7 首次写 | lecture 类任务用户手动勾"已完成"；判 `done` |
| `rolled_to_date` / `rolled_from_task_id` / `rolled_count` | Slice 7 首次写 | 生成明日 plan 时复制未完成任务，new_task.`rolled_from_task_id=old.id`、`rolled_count=old.rolled_count+1`、old.`rolled_to_date=new.date` |

**语义归一：**

```
done     := completed_at IS NOT NULL OR manual_completed_at IS NOT NULL
skipped  := skipped_at IS NOT NULL
partial  := done=false AND skipped=false AND <部分证据命中>   # 证据命中数 < 任务量
missed   := done=false AND skipped=false AND <无证据>
```

部分/未完成判定细则（§4.1 聚合算法）。

### 3.4 `user_activity_streaks` 复用

Slice 7 只**读**。当前值 = greeting 在 home 首访时已经推进过的最新状态。取值时刻点：retrospective 写入 `streak_snapshot_json` 的瞬间，即 **D+1 日 greeting 推进前**。

> 取舍：retrospective 针对的是 D 日，但 D 日的 streak 变化已在 D 日 greeting 推进过；D+1 生成 retrospective 的瞬间 streak 尚未因 D+1 登录再推进（`ensure_initial_home_messages` 的 retrospective 分支在 greeting 之前执行，见 §5.1）。所以 `current_streak_days` 正好反映"到 D 日末的连续天数"，语义与 R11 一致。

---

## 4. 协议扩展

### 4.1 SSE 事件

Slice 7 **不新增事件名**，全部复用既有 6 事件：

- 首次推卡：`_emit_assistant_message` 写 1 条 `message.start + content.delta card + message.end`，card `state='pending'`（`agent_summary=null`）
- LLM 完成后：`card.update` patch `state='active'` + `payload.agent_summary / payload.next_day_suggestions`
- 用户点 `generate_next_day_plan`：`card.update` patch `state='completed'` + `payload.next_plan_summary`；若 home 中已有 `plan_card`，通过 `follow_up_card_type_patches` 刷新其 tasks
- 用户点 `skip_next_plan` / `add_reflection`：`card.update` 常规

### 4.2 新卡 `daily_retrospective:1`

注册到 [agent_protocol_2_cards.md §C2](../../protocol/agent_protocol_2_cards.md) 的 13 卡表第 12 项（已占位）。Slice 7 首次真正实现。

**payload（按 §4.3 schema）：**

```json
{
  "retrospective_id": "uuid",
  "local_date": "2026-04-21",
  "status": "pending | active | completed | failed",
  "summary_error": null,
  "segments": {
    "header": {"total_minutes": 92, "activity_count": 17},
    "plan_completion": {"rate": 0.6, "tasks": [{"task_id":"...","title":"...","status":"done|partial|missed|skipped","rolled_to_date":null}]},
    "evidence": {
      "practice": {"session_count":1,"correct":7,"total":10,"duration_ms":1234567},
      "review": {"session_count":1,"correct":9,"total":10,"mastered_added":2,"duration_ms":...},
      "concept_explained": {"turn_count":4,"duration_ms":...},
      "diagnostic": {"completed":false},
      "self_assessment": {"submitted":false},
      "plan_adoption": {"count":0}
    },
    "deviation": {"aligned_pct": 0.82, "ad_hoc_pct": 0.18, "deviation_point_ids": ["OS.process.2.1"]},
    "mastery": {"top_improved":[{"point_id":"...","delta":0.15}], "top_dropped":[]},
    "wrong_book": {"added_count": 3},
    "streak": {"current_streak_days": 4, "longest_streak_days": 7, "previous_best_hit_today": false}
  },
  "agent_summary": {"affirmation":"...", "issue":"...", "suggestion":"..."},
  "next_day_suggestions": ["...", "...", "..."],
  "next_plan_summary": {"tasks_added": 5, "rolled_from_yesterday": 2},
  "user_reflection_text": null
}
```

**actions（active 态）：**

```json
[
  {"action_id":"generate_next_day_plan","label":"生成明日计划","kind":"primary","handler":"server"},
  {"action_id":"skip_next_plan","label":"自己调","kind":"secondary","handler":"server"},
  {"action_id":"add_reflection","label":"补一段反思","kind":"ghost","handler":"server"}
]
```

`pending` 态：actions 空。`completed` 态：actions 空；若由 `generate_next_day_plan` 完成，显示 `next_plan_summary`；若用户提交过反思，完成态仍只读展示"昨日反思"；若 `segments.streak.previous_best_hit_today=true`，Streak 区显示"今日刷新最长记录"。

### 4.3 更新 `card_schemas/daily_retrospective.schema.json`

现有 schema 保留大部分结构，Slice 7 必须的微调：

- 顶层加 `status`（enum 4 值）、`summary_error`（nullable string）、`agent_summary`、`next_day_suggestions`、`next_plan_summary`、`user_reflection_text`
- `segments` 只保留一次性聚合数据：`header / plan_completion / evidence / deviation / mastery / wrong_book / streak`
- `segments.streak` 补 `previous_best_hit_today:bool`
- `segments.plan_completion.tasks[].status` 已含 `done/partial/missed/skipped`，无需改
- `segments.evidence` 删 `lecture`（Slice 7 不落，保留空预留会误导生产判定）；加 `diagnostic / self_assessment / plan_adoption`
- `segments.deviation` 简化：只保留 `aligned_pct / ad_hoc_pct / deviation_point_ids`，删 `ad_hoc_nearby_pct / ad_hoc_far_pct`（S7-A 不分远近档）
- `segments.wrong_book` 只保留 `added_count`，不放 `error_tag_distribution`

### 4.4 `cards/action` 新增

| card_type | action_id | handler | 效果 |
|-----------|-----------|---------|------|
| `daily_retrospective` | `generate_next_day_plan` | server | 滚入未完成 + 新 LLM 生成 1 天 plan_tasks + patch 既有 `plan_card` tasks；patch retros.status=completed |
| `daily_retrospective` | `skip_next_plan` | server | 仅 patch retros.status=completed；不生成 plan |
| `daily_retrospective` | `add_reflection` | server | 写 `user_reflection_text`；不变状态 |

---

## 5. 触发 / 流程

### 5.1 `ensure_initial_home_messages` stage=completed 分支扩展

```python
if stage.name == "completed":
    events: list[StreamEvent] = []
    retrospective = try_build_daily_retrospective(db, user_id=user_id, today=today)
    if retrospective is not None:
        events.extend(_emit_assistant_message(db, thread=thread, content=[retrospective.card]))
        post_commit_callbacks.append(retrospective.post_commit)
    greeting_card = maybe_build_daily_greeting_card(db, user_id=user_id)
    if greeting_card is not None:
        events.extend(_emit_assistant_message(db, thread=thread, content=[greeting_card]))
    maybe_sync_wrong_book_card_on_home(db, user_id=user_id, apply_existing_patch=True)
    return events
```

**注意顺序：**

1. `try_build_daily_retrospective` 先于 `maybe_build_daily_greeting_card`（R11 优先级）
2. `try_build_daily_retrospective` 在 greeting 推进 streak **之前**读 streak 快照（故 `current_streak_days` 反映到 D 日末）
3. F5 续推时，`ensure_initial_home_messages` 的幂等性靠 `last_event_seq > 0` 判断（既有逻辑保留）；同时 retrospective 有 `UNIQUE(user_id, local_date)` 兜底 —— 即便被重复调用，`try_build_daily_retrospective` 应 `with_for_update` 锁 upsert，重复调用返回 None（已有 retros 行且 status != 'pending'）

### 5.2 `try_build_daily_retrospective` 伪代码

```python
def try_build_daily_retrospective(db, *, user_id, today) -> dict | None:
    target_date = today - timedelta(days=1)  # D = 前一 UTC 自然日
    # 已有复盘 → 本次不重复 emit，直接返回 None
    existing = db.scalar(
        select(DailyRetrospective)
        .where(DailyRetrospective.user_id == user_id, DailyRetrospective.local_date == target_date)
        .with_for_update()
    )
    if existing is not None:
        return None

    evidence = aggregate_previous_day_evidence(db, user_id=user_id, local_date=target_date)
    if evidence.activity_count == 0:
        return None  # R2 零活动日不生成

    # 写 pending 行（agent_summary=NULL；status='pending'）
    row = DailyRetrospective(
        user_id=user_id, local_date=target_date, status="pending",
        total_minutes=evidence.total_minutes,
        activity_count=evidence.activity_count,
        plan_completion_rate=evidence.plan_completion_rate,
        evidence_json=evidence.evidence,
        alignment_breakdown_json=evidence.alignment,
        mastery_delta_json=evidence.mastery,
        wrong_book_delta_json=evidence.wrong_book,
        streak_snapshot_json=evidence.streak,
        plan_tasks_snapshot_json=evidence.plan_tasks,
    )
    try:
        with db.begin_nested():
            db.add(row); db.flush()
    except IntegrityError:
        # 并发下别的请求已建；本次不再补发卡
        return None
    return RetrospectiveBuildResult(card=build_daily_retrospective_card(row), post_commit=...)
```

**对 "LLM 成功后" 的 SSE 更新：** `run_retrospective_summary_generation` 后台任务完成时，通过既有 `ThreadEvent` poll 机制（Slice 1 管道）emit `card.update`。具体路径是：后台任务 `UPDATE daily_retrospectives SET status='active', agent_summary_json=..., next_day_suggestions_json=...`，然后 `ThreadEvent.event_name='card.update'` + `payload={card_id, patch:{state:'active', payload:{status, agent_summary, next_day_suggestions, summary_error}}}`。`agent_summary / next_day_suggestions` 保持在 payload 顶层，不 patch `payload.segments`，避免一级浅合并下整块替换聚合段。

> home card_id 取行首次 emit 时生成的 uuid（存入 `evidence_json._card_id`）。

### 5.3 `aggregate_previous_day_evidence` 算法

输入：`user_id`、`local_date`。**时间窗口**：UTC 自然日 `[local_date 00:00, local_date+1 00:00)`；理由见 §8.1。

**7 段聚合来源：**

| 段 | 查询 |
|----|------|
| `header.total_minutes / activity_count` | `SUM(duration_ms) / COUNT(*)` FROM `learning_activities WHERE user_id AND occurred_at ∈ 窗口` |
| `plan_completion` | `plan_tasks WHERE user_id AND date = local_date` → 每条判 done/skipped/partial/missed；rate = done / len |
| `evidence.practice` | `practice_sessions WHERE user_id AND finished_at ∈ 窗口` + 其 `question_attempts` 聚合 |
| `evidence.review` | `review_sessions WHERE user_id AND finished_at ∈ 窗口` + `review_attempts` 聚合；`mastered_added = COUNT(wrong_book_items.mastered=TRUE 且其最近 review_attempts.submitted_at ∈ 窗口)` |
| `evidence.concept_explained` | `COUNT(*) / SUM(duration_ms)` FROM `learning_activities WHERE type='concept_explained' AND occurred_at ∈ 窗口` |
| `evidence.diagnostic` | `diagnostic_tests.completed_at ∈ 窗口`（有则 completed=true） |
| `evidence.self_assessment` | `self_assessments.submitted_at ∈ 窗口`（有则 submitted=true） |
| `evidence.plan_adoption` | `COUNT(*)` FROM `learning_activities WHERE type='plan_adoption' AND occurred_at ∈ 窗口` |
| `alignment.aligned_pct` | `learning_activities.alignment='aligned'` 时长 / 总时长；`ad_hoc_pct = 1 - aligned_pct` |
| `alignment.deviation_point_ids` | 对 `alignment='unaligned'` 的 activity 反查其 `ref_type/ref_id` 对应 question 的 `point_ids`，去重 union |
| `mastery.top_improved / top_dropped` | 对窗口内每条 `question_attempts/review_attempts` 影响的 `user_knowledge_states` 读"当前 mastery_score" 与"D 日起点 mastery_score"（后者目前没有历史表 → **MVP 简化**：用"当日新增正确率 - 当日新增错误率" 估算 delta，按 point_id 聚合，|delta| 排序取 top 3） |
| `wrong_book.added_count` | `COUNT(*)` FROM `wrong_book_items WHERE user_id AND last_triggered_at ∈ 窗口 AND removed_at IS NULL`（新增，不含已有条目被重复触发） |
| `streak` | `UserActivityStreak` 读 `current / longest / (previous_best_hit_today := current == longest AND prev_longest < current)`—— 具体 previous_best_hit_today 判断放在 greeting 推进之前，故可直接 `current == longest AND current > 0` 作为近似 |

> mastery delta 简化：真正的"前后对比"需要 mastery 历史。Slice 7 先不建新表，用"当日命中题的对错"近似 delta；practice attempt 按 ±0.05 估算，review attempt 按 ±0.04 估算，按 point_id 聚合排序。如果后续要做周/月复盘，再建 `user_knowledge_state_snapshots` 表。

### 5.4 `run_retrospective_summary_generation`（后台任务）

```python
async def run_retrospective_summary_generation(retrospective_id: UUID) -> None:
    # 1. 读 retrospective 全量字段
    # 2. 按 prompts/retrospective_summary.md 组 system + user prompt
    # 3. DeepSeek request_plan_json (沿用 Slice 3 非流式 JSON mode)
    #    response_format = json_object, schema = {affirmation, issue, suggestion, next_day_suggestions:[]}
    # 4. 成功 → UPDATE daily_retrospectives SET status='active', agent_summary_json=..., next_day_suggestions_json=...
    # 5. 失败 (timeout/schema_invalid/empty) → UPDATE status='active' + agent_summary_json={error:'...'}
    #    + 渲染 fallback: affirmation="今天完成了{N}项任务" / issue="有{M}道错题" / suggestion="先做明日 3 条建议"
    # 6. INSERT ThreadEvent(event_name='card.update', payload={card_id, patch:{state:'active', payload:{...}}})
```

幂等：通过 `status='pending'` 门闸；重复 kick 见到 `status != 'pending'` 直接返回。

### 5.5 `regenerate_next_day_plan`（在 `generate_next_day_plan` handler 同步调用）

```python
def regenerate_next_day_plan(db, *, user_id, retrospective_id) -> dict:
    # 1. 锁 retrospective 行；检查 status='active'；否则 409
    # 2. target_date = max(retrospective.local_date + 1 day, today_utc + 1 day)
    #    NOTE: Slice 7 当前只做 D+1 首开兜底，此时等价于 D+2；
    #          这个公式也兼容未来 D 日当晚手动复盘场景。
    # 3. 查 active StudyPlan；若 tomorrow 已有 plan_tasks → 409 "计划已存在"
    # 4. 滚入未完成：遍历 plan_tasks WHERE user_id AND date=retrospective.local_date 且 status in (partial, missed)
    #    - rolled_count < 3 → INSERT new plan_task(date=tomorrow, rolled_from_task_id, rolled_count+=1, task_source='rollover')；UPDATE old.rolled_to_date=tomorrow
    #    - rolled_count >= 3 → UPDATE old.skipped_at=now (若未设)
    # 5. 新增 plan_tasks：按 prompts/next_day_plan.md 调 LLM 生成 3-8 个任务（输入：滚入任务摘要 + 新错题 pointIds + 最薄弱 3 pointIds + user_reflection_text）
    #    - response_format=json_object；Pydantic 校验；失败 → 不生成 LLM 任务，仅保留滚入任务
    # 6. UPDATE retrospective.status='completed', next_plan_generated_at=now, next_plan_tasks_added=<count>
    # 7. 返回 next_plan_summary={tasks_added, rolled_from_yesterday}；handler 侧通过 follow_up_card_type_patches 刷新既有 plan_card
```

---

## 6. Prompt 组装

### 6.1 `prompts/retrospective_summary.md`

frontmatter `version: 1.0`；body 精简模板：

```
你是一名 408 考研学习 Agent，负责评价用户的昨日学习表现。

输入（JSON）：
- local_date: {local_date}
- header: {total_minutes, activity_count}
- plan_completion: {rate, tasks_status_breakdown}
- evidence: {practice, review, concept_explained, diagnostic, self_assessment, plan_adoption}
- mastery: {top_improved, top_dropped}
- wrong_book: {added_count}
- alignment: {aligned_pct, deviation_point_ids}
- streak: {current_streak_days, longest_streak_days, previous_best_hit_today}
- user_reflection_text?: {user_reflection_text}

产出 JSON（严格 schema）：
{
  "affirmation": "≤200 字，肯定成绩；避免空洞；引用具体数据",
  "issue":      "≤200 字，指出问题；不要负面堆砌，聚焦 1-2 个关键偏差",
  "suggestion": "≤200 字，聚焦建议；1-2 条可执行动作；不要大而全",
  "next_day_suggestions": ["≤3 条，每条 ≤40 字，首字符为动词"]
}

规则：
1. 只输出 JSON，不要 markdown 包裹。
2. 字段缺失 → 该段写 null 或空数组。
3. 连续断档（streak 从 >1 跌至 1 或零活动前置）时，affirmation 首句加情感连接。
4. 中文回答。
```

### 6.2 `prompts/next_day_plan.md`

```
你是一名 408 考研学习规划 Agent，负责为用户生成明日单日计划。

输入（JSON）：
- target_date: {target_date}
- rolled_tasks: [{task_id, title, task_type, point_ids, rolled_count, ...}]
- new_wrong_book_point_ids: [string]   // 昨日新增错题涉及的知识点
- weakest_point_ids: [string]          // 最薄弱 3 个 pointId（按 mastery_score asc）
- user_reflection_text?: string
- exam_days_remaining: int

产出 JSON（严格 schema）：
{
  "tasks": [
    {
      "title": "≤40 字",
      "section": "ds|co|os|net",
      "task_type": "practice|review|diagnostic",   // lecture 暂不生成
      "task_source": "auto",
      "point_ids": [string],
      "estimated_minutes": 15|30|45|60,
      "narrative": "≤60 字，说明为什么安排"
    }
  ]
}

规则：
1. 生成 3-8 个任务；优先安排 review（错题到期）与 practice（薄弱点）。
2. 不生成 lecture 类任务。
3. 不生成 diagnostic（诊断只在 onboarding 用）。
4. 中文；严格 JSON。
```

### 6.3 组装消息序列

```
[
  {"role":"system", "content": render(retrospective_summary.md, retrospective_row)}
]
```

无需 history（复盘是无状态评价）。

### 6.4 Fallback 模板（LLM 失败时）

```python
def build_fallback_summary(evidence) -> dict:
    return {
        "affirmation": f"今天完成了 {evidence.plan_completion.rate*100:.0f}% 的计划，共 {evidence.header.activity_count} 项活动。",
        "issue": "Agent 暂时无法生成个性化评价；请查看下方数据卡片继续学习。" if evidence.wrong_book.added_count == 0
                 else f"今天新增 {evidence.wrong_book.added_count} 道错题，明天优先复习。",
        "suggestion": "点击"生成明日计划"让 Agent 根据今日进度继续。",
        "next_day_suggestions": []
    }
```

---

## 7. Handler / Service 实现

### 7.1 `daily_retrospective.generate_next_day_plan`

```python
class DailyRetrospectiveGenerateNextPlanHandler(CardActionHandler):
    card_type = DAILY_RETROSPECTIVE_CARD_TYPE
    action_id = "generate_next_day_plan"
    allowed_states = {"active"}

    def handle(self, db, *, context, payload):
        if settings.agent_force_action_error == "daily_retrospective.generate_next_day_plan":
            raise RuntimeError("forced")
        retrospective_id = _card_payload_value(context.card, "retrospective_id")
        result = regenerate_next_day_plan(db, user_id=context.user_id, retrospective_id=UUID(retrospective_id))
        return HandlerResult(
            response_result={"next_plan_tasks_added": result["next_plan_tasks_added"]},
            card_patch={
                "state": "completed",
                "actions": [],
                "payload": {
                    "status": "completed",
                    "next_plan_summary": {
                        "tasks_added": result["next_plan_tasks_added"],
                        "rolled_from_yesterday": result["rolled_count"],
                    }
                }
            },
            idempotency_action="daily_retrospective.generate_next_day_plan",
            follow_up_card_type_patches=[("plan_card", plan_card_patch)] if plan_card_patch else [],
        )
```

### 7.2 `daily_retrospective.skip_next_plan`

```python
class DailyRetrospectiveSkipNextPlanHandler(CardActionHandler):
    card_type = DAILY_RETROSPECTIVE_CARD_TYPE
    action_id = "skip_next_plan"
    allowed_states = {"active"}

    def handle(self, db, *, context, payload):
        retrospective_id = _card_payload_value(context.card, "retrospective_id")
        row = db.scalar(select(DailyRetrospective).where(
            DailyRetrospective.id == UUID(retrospective_id),
            DailyRetrospective.user_id == context.user_id,
        ).with_for_update())
        if row is None:
            raise HTTPException(404, {"code":"retrospective_not_found","message":"..."})
        row.status = "completed"
        row.completed_at = _now()
        return HandlerResult(
            response_result={},
            card_patch={"state":"completed","actions":[],"payload":{"status":"completed"}},
            idempotency_action="daily_retrospective.skip_next_plan",
        )
```

### 7.3 `daily_retrospective.add_reflection`

payload schema: `{"text": "≤2000 字符"}`

```python
class DailyRetrospectiveAddReflectionHandler(CardActionHandler):
    card_type = DAILY_RETROSPECTIVE_CARD_TYPE
    action_id = "add_reflection"
    allowed_states = {"active"}

    def handle(self, db, *, context, payload):
        text = (payload.get("text") or "").strip()
        if len(text) > 2000:
            raise HTTPException(422, {"code":"reflection_too_long","message":"反思文本超长"})
        if not text:
            raise HTTPException(422, {"code":"empty_reflection","message":"反思不能为空"})
        retrospective_id = _card_payload_value(context.card, "retrospective_id")
        row = db.scalar(select(DailyRetrospective).where(...).with_for_update())
        row.user_reflection_text = text
        return HandlerResult(
            response_result={},
            card_patch={"payload": {"user_reflection_text": text}},
            idempotency_action="daily_retrospective.add_reflection",
        )
```

**注意：** 复盘卡保持 `active` 态，允许用户先补反思再点 generate（反思文本会被滚入 `regenerate_next_day_plan` 的 prompt）。

---

## 8. 边界 & 取舍

### 8.1 时区

Slice 7 用 UTC 自然日窗口 `[D 00:00 UTC, D+1 00:00 UTC)` 作为复盘切分口径。理由：

- Slice 7 服务端没有 `user.timezone` 列；引入本地时区切分会额外牵出配置、迁移和前端展示
- 这次只做 D+1 首开复盘的最小闭环，先把口径固定到 UTC 自然日，避免同一实现里同时出现两套切日规则

**How to apply：** 若用户跨时区旅行，可能错过或重复看到复盘卡；这版先接受该限制，后续独立 slice 再补时区化。

### 8.2 未完成任务的"滚到上限" UI

R7 规定 MVP 最多滚 3 次，第 4 次询问"是否跳过"。Slice 7 选择**自动跳过**（`skipped_at=now`），不再弹询问卡 —— 因为询问卡要新 card_type + 又多一个 handler，当前 scope 不值。Agent 评价的 `issue` 段会被自动带上 "X 个任务滚动已达上限，建议下周重排"。

### 8.3 并发：同一 D+1 两次 home 访问

- 第一次访问触发 retrospective 创建（status='pending'）+ 提交后台任务 → 后台跑中
- 第二次访问（F5 或多标签页）在 `try_build_daily_retrospective` 中 `with_for_update` 锁后，查到已有行直接返回 `None`，不重复 emit 卡
- 后台任务在 `status!='pending'` 判断下幂等 —— 所以第二次不会重复 kick

### 8.4 LLM 调用失败如何不阻塞用户

- 卡初次 emit 时 `agent_summary=null`（pending 态），前端渲染"正在生成 Agent 评价..."骨架
- LLM 完成 / 失败都走同一 `card.update` 路径，把 status 切到 active；失败时渲染 fallback 文案
- pending 态 actions 为空；LLM 完成或 fallback 后切到 active，用户再执行 `generate_next_day_plan` / `skip_next_plan` / `add_reflection`

### 8.5 `generate_next_day_plan` 失败回滚

`regenerate_next_day_plan` 核心事务内：

1. 滚入任务 INSERT 失败 → 抛 → handler 外层 `card_service` 的 db.rollback() 负责回滚
2. LLM 失败 → **保留滚入任务**，但 next_plan_tasks_added 只计滚入数；card_patch 显示 "根据昨日未完成任务生成了 X 条；新增任务 AI 暂时生成失败，可稍后重试"。不回滚滚入部分（用户已消费价值）
3. retrospective.status UPDATE 成 completed 的动作总是与 LLM 路径分离 —— 只要滚入成功就标 completed

### 8.6 明日 plan_card 如何刷新

`regenerate_next_day_plan` 返回后，handler 需要把明日结果同步到既有 `plan_card`，而不是引入新的 preview card type。方案：

- 当前 home 上若已有 `plan_card`，通过 `follow_up_card_type_patches` 刷新其 `payload.tasks`
- 当前 home 上若没有 `plan_card`，不额外新推卡；用户下次刷新 home 时会读到 active plan 的最新任务
- **不新增独立 preview card type**；保持现有 `plan_card` renderer 和 handler 不扩散

### 8.7 Slice 4/5 finish_session 已写 `plan_task.completed_at` —— Slice 7 不重复写

- `plan_completion.tasks[].status=done` 的判定基于 `completed_at OR manual_completed_at`
- 用户在卡片上手动勾选 partial 任务的 `manual_completed_at` 靠 `add_reflection` 同类的小 handler **延后**（不是 Slice 7 MVP）—— S7-A 规定 lecture 类任务默认 missed，其他类型靠自动证据

---

## 9. 前端

### 9.1 路由 / Store

- **无新增路由**。复盘卡显示在 `/agent`（home） thread 内，由既有 `CardPart.vue` + `registry.js` 渲染
- 无新增 Pinia store（卡状态全部落在 thread store 的 `cards[retrospective_id]` 里，通过 `card.update` SSE 自然刷新）
- 不新增 `agentRetrospectiveClient.js`；直接复用 `CardPart.vue` 传入的 `submitAction`

### 9.2 `DailyRetrospectiveCard.vue`

- 头部：`{local_date} · {total_minutes}分钟 · {activity_count}项活动`
- 计划完成度条（绿/黄/红）+ tasks 列表（完成 ✓ / 部分 ~ / 未做 ✗ / 跳过 —）
- 证据 4 格（practice / review / concept / 其他）
- 偏离分析条（aligned_pct / ad_hoc_pct）+ 点 "查看偏离点" 展开 pointIds 列表
- 掌握度 Top 3 ↑ / Top 3 ↓
- 错题新增数
- Streak：连续 X 天 · 最长 Y 天；刷新最长记录时显示"今日刷新最长记录"
- Agent 评价 3 段（pending 态整卡 skeleton；active + `summary_error` 显示 fallback 与错误提示）
- 次日建议 ≤3 个 bullet
- 反思 textarea（active 态直接提交 `add_reflection`；completed 态只读展示已提交文本）
- 底部 2 按钮：`生成明日计划`（primary）/ `自己调`（secondary）

Completed 态：按钮消失；若存在 `next_plan_summary`，显示已生成明日计划任务数；若已有 `user_reflection_text`，显示"昨日反思"只读段。

### 9.3 `card.update` 流式行为

- pending → active：`agent_summary / next_day_suggestions` 填入，骨架消失，3 段文字 fadein
- active → completed：按钮区消失，next_plan_summary 显示

---

## 10. 模块边界 / 改动清单

```
apps/agent/
├── alembic/versions/0006_slice7_retrospective.py          [新]
├── app/models/daily_retrospective.py                       [新]
├── app/models/__init__.py                                  [改：export]
├── app/cards/daily_retrospective.py                        [新]
├── app/services/retrospective_service.py                   [新]
├── app/services/thread_service.py                          [改：stage=completed 分支前置 try_build + background_tasks.submit]
├── app/services/handlers/daily_retrospective.py            [新：3 handler]
├── app/services/handlers/__init__.py                       [改：register × 3]
├── app/services/plan_service.py                            [改：新增 regenerate_next_day_plan（可放 retrospective_service 内，看耦合度）]
├── app/prompts/retrospective_summary.md                    [新]
├── app/prompts/next_day_plan.md                            [新]
├── app/core/config.py                                       [改：8 常量]
└── tests/test_retrospective_slice7.py                      [新]

apps/web/src/
├── components/agent/cards/DailyRetrospectiveCard.vue       [新]
└── components/agent/cards/registry.js                      [改：+1 行]

docs/kaoyan-agent/
├── implementation/slices/walking_skeleton_slice_7.md       [本文件]
├── implementation/kaoyan_agent_slice_plan.md               [改：Slice 7 行 + 延后项表]
├── journeys/journey_8_daily_retrospective.md               [改：Slice 7 范围注释 + 延后项]
└── protocol/card_schemas/daily_retrospective.schema.json   [改：按 §4.3 收敛]
```

**不动：** `apps/api`（无 ORM 变更外溢到 legacy）、`apps/agent/app/services/review_service.py` / `practice_service.py`、`apps/web/src/stores/useAgentReviewStore.js` / `useAgentPracticeStore.js`。

---

## 11. 实施步骤

1. 0006 迁移 + ORM 模型 + tests/test_retrospective_slice7.py 空壳（确保 alembic upgrade/downgrade 正常）
2. `retrospective_service.aggregate_previous_day_evidence` + 单测（mock DB 喂入 fixture 数据验 7 段聚合）
3. `try_build_daily_retrospective` + `ensure_initial_home_messages` 接入 + home 触发单测（end-to-end 从 `POST /threads` → SSE 看到 `daily_retrospective` 卡 pending）
4. `prompts/retrospective_summary.md` + `run_retrospective_summary_generation` 后台任务 + DeepSeek 降级兜底 + 单测（LLM 成功 / timeout / schema_invalid 三路径）
5. `DailyRetrospectiveCard.vue` pending/active/completed/error 四态 + unit test
6. `daily_retrospective.add_reflection` + `skip_next_plan` 两个小 handler + 单测
7. `prompts/next_day_plan.md` + `regenerate_next_day_plan` + `daily_retrospective.generate_next_day_plan` handler + 单测（滚入 rolled_count 边界 0/1/2/3、LLM 失败保留滚入）
8. 前端复用 `CardPart.submitAction` 完成 3 action 接线 + Playwright 走 D+1 首开 → 复盘卡 → generate → plan_tasks 命中
9. 文档 sweep：[kaoyan_agent_slice_plan.md](../kaoyan_agent_slice_plan.md) Slice 7 行、[journey_8 文档](../../journeys/journey_8_daily_retrospective.md) 在各决策后补 "Slice 7 范围 / 延后" 注释、[card_schemas/daily_retrospective.schema.json](../../protocol/card_schemas/daily_retrospective.schema.json) 按 §4.3 更新
10. PR 自测走一遍 §12 验收清单

---

## 12. 验收脚本（13 条 merge gate）

| # | 项 | 通过标准 |
|---|---|---|
| A1 | alembic upgrade/downgrade | `alembic upgrade head` → `daily_retrospectives` 表 + `uq_retros_user_date` + `ck_retros_status` + `ck_retros_rate` 全部存在；`alembic downgrade -1` 后表消失；`alembic upgrade head` 幂等 |
| A2 | 零活动日不生成 | D 日无 `LearningActivity` → D+1 首开 home 只看到 greeting，无 retrospective 卡；`daily_retrospectives` 表无 D 行 |
| A3 | 有活动日生成 pending | D 日有 ≥1 activity → D+1 首开 home 先看到 `daily_retrospective` 卡 pending 态（agent_summary 区显骨架），再看到 greeting（顺序严格）；表行 status='pending' |
| A4 | 后台 LLM 成功 patch | 后台任务跑完后，SSE 收到 `card.update state='active'` + agent_summary 3 段完整；表行 status='active'；`agent_summary_json` 非 null |
| A5 | LLM 失败 fallback | 强制 LLM timeout → 卡 status='active'，agent_summary 展示 fallback 模板（`"Agent 暂时无法生成..."`），表 `agent_summary_json={error:...}` |
| A6 | 聚合 7 段正确 | Fixture：D 日 1 practice(7/10) + 1 review(9/10 含 2 mastered) + 4 concept + 1 self_assessment + 2 新错题 → `evidence / wrong_book.added_count=2 / mastery.top_improved 非空` 全部符合 |
| A7 | F5 幂等 | D+1 首开看到卡，F5 重加载后卡内容一致（pending 不回退，active 不降级）；DB 仍然 1 行 |
| A8 | 并发幂等 | 同 user D+1 两标签页同时打开 → DB 只 1 行；无 UNIQUE 冲突异常 |
| A9 | add_reflection | 输入 500 字反思 → 200；DB `user_reflection_text` 命中；空文本 → 422；2001 字 → 422 |
| A10 | generate_next_day_plan：滚入 | D 日 1 missed + 1 partial task（均 rolled_count=0）→ 点按钮 → D+2 plan_tasks 新 2 条 rolled_from、rolled_count=1；old.rolled_to_date=D+2 |
| A11 | generate_next_day_plan：滚入上限 | D 日 1 task rolled_count=3 + missed → 点按钮 → 该 task skipped_at=now、不产生新 D+2 条目；其他 task 正常滚 |
| A12 | generate_next_day_plan：LLM 失败保留滚入 | 强制 next_day_plan LLM 失败 → 滚入 tasks 仍落库；retrospective.status='completed'；next_plan_tasks_added 为滚入数 |
| A13 | skip_next_plan | 卡 active → 点 "自己调" → card completed、按钮消失；DB status='completed'；无新 plan_tasks |

当前后端测试覆盖 A2-A5、A7、A9-A13 的核心路径，并补充 existing pending row 防重复用例；`test_schema_bootstrap.py` 覆盖 metadata 与 Alembic head。Playwright Edge 单用例覆盖 A3 + A4 + A10 端到端。

---

## 13. 给出 Slice 8 的种子

Slice 7 完成后的候选：

- **关闭时询问 + `beforeunload` 上报**（R1 前半段）：需要浏览器事件 + 后端 `/events/close` 端点；小体量独立 slice
- **复盘历史页 `/agent/retros`**（R8）：单独列表页 + 日期筛选；数据已在 `daily_retrospectives`，前端活
- **mastery 历史快照**：建 `user_knowledge_state_snapshots`，让 delta 不再靠当日对错估算；支持周/月复盘
- **情感连接专用 prompt 分支**（R10）：扩 retrospective_summary prompt 的 emotional_connection 字段
- **错题本独立筛选页**：Slice 5 剩下的 `manual_mastered / manual_flag / removed_at` UI
- **Journey #3（B 站课）track**：完全独立，合入 main 后另起

任选其一推进，不在 Slice 7 范围。
