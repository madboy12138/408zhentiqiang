# Walking Skeleton — Slice 12：`switch_plan` 全链路（Journey #12 A5 / A6 + 闭合 Slice 11 replan_suggestion_card）

**锚决策：** [kaoyan_agent_slice_plan.md](../kaoyan_agent_slice_plan.md)；[journey_12_ad_hoc_learning.md](../../journeys/journey_12_ad_hoc_learning.md)（A5 加入今日计划插入位置 + A6 临时换科粒度 + "临时调整今日计划" 段落 + 数据对象 `StudyPlan.manual_override`）；[./walking_skeleton_slice_9.md](./walking_skeleton_slice_9.md)（classify_ad_hoc_intent `switch_plan` 分支已就位但 runtime 未接业务）；[./walking_skeleton_slice_11.md](./walking_skeleton_slice_11.md)（replan_suggestion_card.accept 占位待接 `propose_plan_regenerate`）；[./walking_skeleton_slice_3.md](./walking_skeleton_slice_3.md)（plan_card 主流程 + DeepSeek plan 生成）；[./walking_skeleton_slice_7.md](./walking_skeleton_slice_7.md)（明日单日 plan 生成链路 + rolled_*）

**目标：** 把 Journey #12 的 **`switch_plan`** 分支全链路打通——用户在 home-origin inline thread 说"今天数据结构先跳过，我想看计算机网络" → LLM 调 `classify_ad_hoc_intent` 拿到 `switch_plan` 分支 + 候选目标 Subject/章节 → LLM 决定是 **today-only swap**（A5 / A6 章节级）还是 **permanent regenerate**（重新规划长期计划）→ 调 `propose_plan_swap` / `propose_plan_regenerate` 两个**只读预览工具** emit `plan_swap_confirm_card` / `plan_regenerate_preview_card`（带 diff 视图）→ 用户确认 → 调 `apply_plan_swap` / `apply_plan_regenerate` 两个**副作用工具**真正落库（写 `study_plans.manual_override=TRUE` + INSERT `plan_revisions` 一行 before/after 快照）→ 24h 内可调 `undo_plan_revision` 回滚。同时**接通 Slice 11 占位的 `replan_suggestion_card.accept`** handler：accept 时不再弹 toast，而是走 `propose_plan_regenerate` 工具触发预览 → 用户在 home thread 看到 `plan_regenerate_preview_card` 直接确认。

**前置：** `feature/kaoyan-agent` 含 Slice 1–11。Slice 11 commit 已就绪 `replan_suggestion_card`（accept handler 仅写 decisions 表 + toast），Slice 12 改造为真正动作。Slice 7 的 `plan_card` 已知道如何渲染单日 plan，Slice 12 不动 plan_card 渲染本身，只新增 swap 与 regenerate 两张确认卡。

---

## 1. 产品口径（Journey #12 A5 / A6 + 本地 S12-A ~ S12-J）

Journey #12 已确认的 12 项 sub-decisions 中 Slice 12 做的：

| # | 决策 | Slice 12 落地 |
|---|---|---|
| **A5** | 加入今日计划插入位置 = 追加到末尾 | `propose_plan_swap` 在生成 today-only diff 时把新任务追加到当日 plan_tasks 末尾，order_index = max+1 |
| **A6** | 临时换科粒度 = 章节级 | swap 工具参数 `target: {subject_code, chapter_id?, point_ids[]?}`；MVP swap 强制提供 `chapter_id`（点级 swap 推到 v1.1）；执行时按章节聚合替换 |

Slice 12 本地决策（S12-A ~ S12-J）：

| # | 决策 | 含义 |
|---|---|---|
| **S12-A** | swap vs regenerate 由 LLM 决定 | LLM 根据用户表达自决：含"今天/暂时/这次"→ swap；含"以后/永远/总是"→ regenerate；含混 → LLM 反问。runtime 不二次校验，仅工具入参 `mode` 字段记录 |
| **S12-B** | propose 工具 = 只读预览 | `propose_plan_swap` / `propose_plan_regenerate` 不写 `study_plans` / `plan_tasks`；只生成 diff（before / after 任务对照）+ emit confirm/preview 卡，把 diff 摘要塞 card.payload。**所有真正的写库都走 apply 工具** |
| **S12-C** | apply 工具 = 副作用 + 写 plan_revisions 审计行 | `apply_plan_swap` / `apply_plan_regenerate` 在事务内：① 读取 active study_plan + 任务现状作为 `before_snapshot`；② 应用 diff（更新或插入 plan_tasks）；③ 写 `plan_revisions(revision_type, before_snapshot, after_snapshot, source: 'tool:apply_*', source_card_id, applied_at)`；④ swap 模式额外置 `study_plans.manual_override=TRUE` + `override_until_date=tomorrow`；⑤ regenerate 模式置 `study_plans.is_active=FALSE` + INSERT 新 plan 行（同 Slice 3 流程）|
| **S12-D** | 24h 撤销窗口 = `undo_plan_revision` | 单工具 `undo_plan_revision(revision_id)`；查 `applied_at < now() - interval '24h'` → 拒绝；否则反向应用 before_snapshot；写 `plan_revisions.undone_at`；revision 不删，方便审计 |
| **S12-E** | 次日 swap 自动恢复 | swap 模式落 `override_until_date=tomorrow`；Slice 7 `retrospective_service.generate_next_day_plan` 已生成明日单日 plan，Slice 12 在该函数开头检查 `study_plans.override_until_date < today`，若是则把 `manual_override` 自动置回 FALSE 不带入次日 |
| **S12-F** | confirm/preview 卡 = 带 diff 高亮的简化版 plan_card | 两张新卡复用 PlanCard 的内部 PlanTaskList 组件渲染 before/after 双列；before 列灰底、删除项划线；after 列彩色、新增项绿色；底部按钮 "确认替换" / "取消" |
| **S12-G** | replan_suggestion_card.accept 接通 | Slice 11 占位 handler 改写：① 读用户最近 7 天 `learning_activities` 的 alignment 分布；② 调 `propose_plan_regenerate(reason='replan_suggestion_accept', evidence={...})` → emit `plan_regenerate_preview_card` 到 home thread；③ 写 `replan_suggestion_decisions(decision='accepted', resulted_in_revision_id=NULL)`，等用户确认 preview 卡后由 apply_plan_regenerate handler 回填 revision_id |
| **S12-H** | regenerate 复用 Slice 3 LLM plan 生成 | `apply_plan_regenerate` 内部调 `services/llm_plan.generate_plan(...)`（Slice 3 函数），传入新增上下文 `{recent_alignment_distribution, replan_reason, user_explicit_intent}`；prompt template 用 Slice 3 现版（v1.0）+ 增 `{regenerate_context}` 占位 |
| **S12-I** | swap 不调 LLM | `propose_plan_swap` 仅按章节聚合 + plan_tasks 模板生成 diff；不让 LLM 决定具体题数 / 时长，避免引入新失败面（用户决定章节，模板决定任务数）|
| **S12-J** | 撤销卡片 UI = inline 不做 | Slice 12 不在每张 plan_revision 旁边挂 "撤销" 按钮；用户撤销路径仅通过对话 "撤销刚才的换计划" → LLM 调 `undo_plan_revision`。Post-MVP 再做 plan_revisions 列表页 |

固定参数：

- `plan_revision_undo_window_hours = 24`
- `plan_swap_max_chapters_per_swap = 3`（一次 swap 不允许换超过 3 个章节）
- `plan_regenerate_min_days_remaining = 14`（剩余 < 14 天不允许 regenerate；改为 swap）
- `propose_plan_swap_tool_timeout_seconds = 8`
- `apply_plan_swap_tool_timeout_seconds = 12`
- `propose_plan_regenerate_tool_timeout_seconds = 35`（含 LLM 调用）
- `apply_plan_regenerate_tool_timeout_seconds = 35`
- `undo_plan_revision_tool_timeout_seconds = 8`

---

## 2. 数据模型

### 2.1 迁移 `0010_slice12_plan_override_and_revisions.py`（以 alembic head 为准命名）

- `study_plans` 加：
  - `manual_override BOOLEAN NOT NULL DEFAULT FALSE`
  - `override_reason TEXT NULL`
  - `override_until_date DATE NULL`
- 新表 `kaoyan_agent.plan_revisions`：
  - `id BIGSERIAL PK`
  - `user_id BIGINT FK NOT NULL`
  - `study_plan_id BIGINT FK study_plans NOT NULL`
  - `revision_type VARCHAR(16) NOT NULL CHECK (revision_type IN ('swap','regenerate'))`
  - `mode VARCHAR(16) NOT NULL CHECK (mode IN ('today_only','permanent'))`
  - `before_snapshot JSONB NOT NULL`（plan_tasks 列表 + study_plans 关键字段）
  - `after_snapshot JSONB NOT NULL`
  - `source VARCHAR(64) NOT NULL`（如 `tool:apply_plan_swap` / `tool:apply_plan_regenerate`）
  - `source_card_id VARCHAR(64) NULL`（confirm/preview 卡 id，用于追溯）
  - `applied_at TIMESTAMPTZ NOT NULL DEFAULT now()`
  - `undone_at TIMESTAMPTZ NULL`
  - `undo_within_window_at TIMESTAMPTZ NOT NULL`（applied_at + 24h，便于查询）
- `replan_suggestion_decisions` 加 `resulted_in_revision_id BIGINT FK plan_revisions NULL`（Slice 11 表的扩展，用于追溯 accept 后真正发生的 revision）

### 2.2 卡 schema

- `protocol/card_schemas/plan_swap_confirm_card.schema.json`
- `protocol/card_schemas/plan_regenerate_preview_card.schema.json`
- 两张卡 payload 字段：`mode`、`reason`、`before_summary`、`after_summary`、`diff_segments`、`expires_at`（卡 24h 不操作自动 expired）

---

## 3. 后端改动

### 3.1 5 个新工具

| 工具 | 副作用 | 关键参数 | 关键返回 |
|---|---|---|---|
| `propose_plan_swap` | × | `target: {subject_code, chapter_id, point_ids[]?}`、`reason: str` | `{plan_swap_confirm_card_id, before_summary, after_summary}` |
| `apply_plan_swap` | ✓ | `confirm_card_id` | `{revision_id, applied_at, undo_until}` |
| `propose_plan_regenerate` | × | `reason: str`、`evidence: dict?` | `{plan_regenerate_preview_card_id, before_summary, after_summary}` |
| `apply_plan_regenerate` | ✓ | `preview_card_id` | `{revision_id, new_plan_id, applied_at, undo_until}` |
| `undo_plan_revision` | ✓ | `revision_id` | `{undone_at}` |

全部走 Slice 8 [tool registry](../../../../apps/agent/app/services/tools/registry.py) 注册；apply 与 undo 工具走 `is_side_effect=True`。

### 3.2 新服务

- `apps/agent/app/services/plan_revision_service.py`：
  - `snapshot_active_plan(db, user_id, study_plan_id) → dict`（取 plan + tasks）
  - `apply_swap(db, user_id, study_plan_id, diff) → PlanRevision`
  - `apply_regenerate(db, user_id, current_plan_id, new_plan_payload) → PlanRevision`
  - `undo(db, user_id, revision_id) → PlanRevision`（24h 校验 + 反向应用 before）
- `apps/agent/app/services/plan_swap_planner.py`：纯函数，给 propose_plan_swap 内部用，按 target chapter 生成 plan_tasks 增删 diff（不调 LLM）

### 3.3 改造 handler

- `ReplanSuggestionCardAcceptHandler`（Slice 11 占位）改写：
  - 不再弹 toast
  - 调 `propose_plan_regenerate(reason='replan_suggestion_accept', evidence={alignment_distribution, recent_streak})` 触发预览卡 emit
  - 写 `replan_suggestion_decisions(resulted_in_revision_id=NULL)` 占位（apply 后回填）
- 新增 `PlanSwapConfirmCardConfirmHandler` / `PlanSwapConfirmCardCancelHandler`
- 新增 `PlanRegeneratePreviewCardConfirmHandler` / `PlanRegeneratePreviewCardCancelHandler`
- 新增 `UndoPlanRevisionHandler`（用户在卡片旁直接点撤销也走，但 MVP 卡片不带按钮 S12-J，仅 LLM 主动调）

### 3.4 Slice 7 `generate_next_day_plan` 改造

- 函数开头：检查 active plan 的 `override_until_date < today` → 自动置 `manual_override=FALSE` + clear `override_until_date`；不写 plan_revision（系统级清理，不算用户行为）

### 3.5 Prompt

- `home_orchestrator.md` v1.4：增"用户提'今天/暂时换 X'→ propose_plan_swap；'以后/永久换'→ propose_plan_regenerate；用户对预览卡说'确认/对/好'→ apply_*；说'撤销刚才的换计划'→ undo_plan_revision"
- `prompts/plan_generate.md` 增 `{regenerate_context}` 占位

### 3.6 expires_at 清理

- preview/confirm 卡 24h 未操作 → 后台任务（MVP 放 retrospective_service 内顺便扫描）置 card state='expired'，不影响主路径

---

## 4. 前端改动

### 4.1 组件

- `apps/web/src/components/agent/cards/PlanSwapConfirmCard.vue`：双列 diff（before 灰 / after 彩）+ 章节级 diff_segments 高亮 + 两按钮 "确认替换" / "取消"
- `apps/web/src/components/agent/cards/PlanRegeneratePreviewCard.vue`：同结构但 diff 维度是"整周 plan_tasks 总览 → 新版总览"，不展开到 task 级（节省可视空间）
- 注册到 [registry.js](../../../../apps/web/src/components/agent/cards/registry.js)

### 4.2 PlanCard 改造

- `PlanCard.vue` 顶栏增 badge：`override_active` 时显示 "今日已临时调整 · 明日恢复"（弱视觉，琥珀色）；点击 badge 显示对应 plan_revision_id 的简单 tooltip（"X 月 X 日 X 时换出 数据结构 Ch5"）

### 4.3 Store

- `useAgentHomeStore` SSE reducer 处理两张新卡 `card.update`（已通用，无需新增）
- `useAgentPracticeStore` / `useAgentReviewStore` 不动（plan_tasks 内容变化由 plan_card 重新拉取触发）

---

## 5. 验收

1. **today swap：** home inline 输入"今天数据结构先跳过，我想看计算机网络第三章" → tool.call `classify_ad_hoc_intent`（switch_plan 分支）→ tool.call `propose_plan_swap` → home thread 出现 `plan_swap_confirm_card` 双列 diff → 点"确认替换" → tool.call `apply_plan_swap` → DB `plan_revisions` 1 行 + `study_plans.manual_override=TRUE` + `override_until_date=tomorrow`；当日 plan_card badge 显示"今日已临时调整"；明日（手动调系统时间）retrospective 触发后 manual_override 自动 FALSE
2. **permanent regenerate：** home inline 输入"以后把英二永久换成英一" → switch_plan 分支 + mode=permanent → propose_plan_regenerate（含 LLM 生成）→ home thread 出现 `plan_regenerate_preview_card` 总览对比 → 点"确认替换" → tool.call `apply_plan_regenerate` → 旧 plan is_active=FALSE，新 plan is_active=TRUE；plan_revisions 1 行 revision_type='regenerate'
3. **replan_suggestion_card 接通：** 模拟 Slice 11 触发 replan_suggestion_card → 点"重新规划" → 不再弹 toast，而是 home thread 出现 plan_regenerate_preview_card；用户确认后 replan_suggestion_decisions.resulted_in_revision_id 回填
4. **24h undo：** apply 后 1 小时内 home inline 说"撤销刚才的换计划" → tool.call `undo_plan_revision` → DB plan_revisions.undone_at 写入；plan_tasks 恢复 before 状态
5. **超 24h undo：** 调时间到 25 小时后再撤销 → tool_result.error={code:'undo_window_expired'}；LLM 自然语言告知
6. **不允许 regenerate 限制：** 距考试 < 14 天的 Goal 触发 regenerate → propose 工具直接返 error {code:'too_close_to_exam', suggested_mode:'swap'}；LLM 告知用户改为 swap
7. **取消路径：** 任意 confirm/preview 卡点"取消" → handler 写卡 state='cancelled'；不创建 revision；3 天内同样的 propose 不去重（用户可能换了主意）
8. **回归：** Slice 1-11 主链路全绿；新增 `tests/test_switch_plan_slice12.py` 覆盖以上 7 项

---

## 6. 明确不做 / 延后

| 功能 | 延后到 |
|---|---|
| swap 粒度从章节级降到知识点级 | v1.1 |
| `watch_lecture` switch_plan 分支（看视频代替今日学习）| Journey #3 track |
| plan_revisions 历史列表页 / 卡旁撤销按钮 | Post-MVP（S12-J）|
| 多 swap / 多 revision 的合并撤销 | Post-MVP |
| swap 后 LLM 自动生成"为你换上的章节是因为..."解释段 | Post-MVP |
| undo 后再 redo | 永不做（24h 后过期即可）|
| regenerate 时 deepseek 失败的降级（保留旧 plan + 提示）| Slice 3 既有 degrade 路径已覆盖；Slice 12 不重复 |
| 多 Goal 用户的 swap 隔离（A goal 的 swap 不影响 B goal 的 plan）| Post-MVP（MVP 单 Goal）|
