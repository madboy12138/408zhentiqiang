# Walking Skeleton — Slice 17：Goal 阶段计划（v2.1 §4.7 三种计划分层 · L1 Goal 级）

**锚决策：** [kaoyan_agent_slice_plan.md](../kaoyan_agent_slice_plan.md)；[../../学习Agent产品设计文档_v2.1.docx](../../学习Agent产品设计文档_v2.1.docx) §4.7（三种计划分层）、§4.7.1（上层约束下层）、§4.7.2（用户类型启用矩阵）、§4.7.3（计划卡 `scope` 字段）；[./walking_skeleton_slice_13.md](./walking_skeleton_slice_13.md)（study_plans 已加 goal_id / subject_id）；Slice 12（`switch_plan` 全链路）

**目标：** 落地 v2.1 §4.7 三种计划中的 **Goal 阶段计划**（L1 Goal 级）—— 回答"这个考试整个备考周期怎么安排"。MVP 用户进入 Goal 视图（Slice 15）时能看到：以考试日为终点的**分阶段时间轴**（基础期 / 强化期 / 冲刺期），每阶段显示覆盖的 Subject 重点与时长。Slice 17 **只生成 Goal 阶段计划结构**，不动 Subject 执行计划（即现有的 14 天 plan_tasks 流）—— 两者在 Slice 18 打通。

**前置：** Slice 13（`study_plans.goal_id / subject_id / scope` 列已存在，但未启用）；Slice 15（Goal 视图骨架可跳转）；Slice 12 `plan_revisions` 表（若已合入）可被 Slice 17 复用存阶段计划变更历史，若未合入则 Slice 17 直接用 `study_plans.scope='goal'` + `is_active` 切换。

---

## 1. 产品口径（v2.1 §4.7 + 本地 S17-A ~ S17-E）

v2.1 §4.7 的三种计划，本切片定位：

| 计划类型 | 绑定层级 | Slice 17 | 后续 |
|---|---|---|---|
| 📊 总调度计划 | L0 User | **不做**（MVP 单 Goal，无跨 Goal 调度需求）| Post-MVP（多 Goal 用户启用）|
| 🎯 Goal 阶段计划 | L1 Goal | ✓ 本切片 | — |
| 📘 Subject 执行计划 | L2 Subject | 现有 14 天 plan_tasks = 基础 | Slice 18 升级（绑 subject_id + 由 Goal 阶段约束）|

Slice 17 本地决策（S17-A ~ S17-E）：

| # | 决策 | 含义 |
|---|---|---|
| **S17-A** | Goal 阶段模板 = 规则引擎，不是 LLM 生成 | 408 阶段模板硬编码在 `app/data/goal_phase_templates.json`：基础期（考试日 -180 ~ -90 天）/ 强化期（-90 ~ -30 天）/ 冲刺期（-30 ~ 0 天）；每阶段字段 `{code, name, start_offset_days, end_offset_days, emphasis_subjects: [{subject_code, weight}]}`。用户 `Goal.exam_date` 决定阶段起止的日历日 |
| **S17-B** | 缺考试日的用户 = 阶段计划不可用 | 历史用户 / 未填 exam_date 的 Goal：Goal 视图的 "阶段计划" 区块显示 "请设置考试日期" + 链接到 `EditGoalModal`；不影响 Slice 18 继续跑 |
| **S17-C** | 计划卡的 scope 扩展 | 现有 `study_plans.scope`（Slice 13 已加列）启用，值域 `user / goal / subject`；Slice 17 只写 `goal`；现有 14 天计划行 data migration 回填 `scope='subject'` + `subject_id` 按 plan_tasks 多数派决定（或 NULL 视作 legacy）|
| **S17-D** | Goal 阶段计划的渲染位置 = Goal 视图内新增 `GoalPhaseTimeline` | 横向甘特式时间线；每阶段一段 bar；当前阶段高亮；点击阶段 → 跳到下方"阶段详情" |
| **S17-E** | AI 能看到阶段上下文 | LLM system prompt（`home_orchestrator.md` v1.3）补充 `{goal_phase_summary}` 占位，由 `build_home_context_snapshot` 注入当前所处阶段 + 本周剩余天数 + 本阶段重点 Subject；使得 tool-calling 对话时 AI 能说"你现在在强化期第 3 周，重点是计组，建议..." |

---

## 2. 数据模型

### 2.1 启用 Slice 13 预留列

`study_plans.scope` / `study_plans.goal_id` / `study_plans.subject_id` 正式进入业务逻辑。

### 2.2 新表：`kaoyan_agent.goal_phase_plans`（可选；也可用 `study_plans.scope='goal'` 复用）

**推荐：复用 `study_plans`**，避免再建表：
- Goal 阶段计划 = `study_plans(scope='goal', goal_id=X, subject_id=NULL, start_date=goal.exam_date - 180d, end_date=goal.exam_date, days=[...阶段数组...])`
- 单 Goal 同时只能有 1 个 active 阶段计划 → 复用现有 `is_active` + 增 partial unique `UNIQUE (user_id, goal_id) WHERE is_active=TRUE AND scope='goal'`

### 2.3 data migration

- 所有历史 `study_plans.scope IS NULL` 行 → 回填 `scope='subject'`（legacy）
- `study_plans.goal_id IS NULL` 行 → 按 user 的 default goal 回填

**迁移：** `0010_slice17_goal_phase_plan.py`

---

## 3. 后端改动

### 3.1 新服务

- `apps/agent/app/services/goal_phase_service.py`：
  - `load_phase_template(exam_code='kaoyan_408') → list[PhaseSpec]`（读 `app/data/goal_phase_templates.json`）
  - `generate_goal_phase_plan(db, user_id, goal_id) → StudyPlan`（按 exam_date 展开成具体 start/end 日期；写 `study_plans(scope='goal')`）
  - `get_current_phase(db, user_id, goal_id) → PhaseDTO | None`
  - `summarize_for_llm(db, user_id, goal_id) → str`（给 home_orchestrator 注入的一行摘要）

### 3.2 API

- `POST /api/v1/goals/{goal_id}/phase_plan:generate`：幂等生成（已存在 active 则返现有）
- `GET /api/v1/goals/{goal_id}/phase_plan`：返回当前阶段计划 + 所有阶段 + 今日所处阶段标记
- `PATCH /api/v1/goals/{goal_id}`：支持编辑 `exam_date`（Slice 15 未做，此处补）

### 3.3 Prompt

- `home_orchestrator.md` v1.3：template 新增段落 "当前备考阶段"，变量 `{goal_phase_summary}`
- `inline_service.build_home_context_snapshot` 注入时调 `goal_phase_service.summarize_for_llm`

### 3.4 与 Slice 18 对接点

- 预留 `goal_phase_service.get_current_phase_emphasis(db, user_id, goal_id) → list[SubjectCode]`
- Slice 18 的 Subject 执行计划生成将读此函数，按当前阶段的 `emphasis_subjects` 加权分配 plan_tasks

---

## 4. 前端改动

### 4.1 组件

- `apps/web/src/components/agent/plan/GoalPhaseTimeline.vue`：横向 3 段 bar；当前阶段高亮；每段 hover 显示"起止日期 · 重点科目 · 剩余 N 天"
- `apps/web/src/components/agent/plan/GoalPhaseDetailCard.vue`：选中某阶段的详情卡（stat + 本阶段建议）
- `apps/web/src/components/agent/plan/EditGoalDialog.vue`：编辑 exam_date（首次生成阶段计划前必填）

### 4.2 View 改动

- `GoalOverviewView.vue`（Slice 15 的 Goal 视图）：
  - 顶部插入 `<GoalPhaseTimeline />`
  - 阶段 bar 下方 `<GoalPhaseDetailCard />`
  - 既有 Subject 进度卡区块保持

### 4.3 Store

- `apps/web/src/stores/agent/useGoalPhaseStore.js`：fetch phase plan、currentPhase getter、`editExamDate(date)` action

---

## 5. 验收

1. **新用户流程：** 完成 onboarding 后，Goal 视图提示"请设置考试日期" → 填 2025-12-22 → 自动生成 3 段阶段计划 → 时间线正确渲染
2. **当前阶段识别：** 今日日期在 [exam_date - 90, exam_date - 30) 范围时，强化期高亮
3. **AI 上下文：** 进入 home-origin inline 提问任意问题 → 后端 system prompt 包含 "当前处于强化期" 字样（snapshot 里能抓到）
4. **历史计划兼容：** 迁移后既有 14 天 plan_tasks 仍能跑 Slice 4-5 主链路；Slice 17 只是 Goal 视图多一个新区块
5. **幂等：** 重复 POST `phase_plan:generate` 不会产生多条 active 行
6. **边界：** `exam_date < today` 的 Goal → 阶段计划显示"考试已过，请归档"；`exam_date - today > 365` 的 Goal → 基础期延长到 > 180 天，按模板 `start_offset_days` 计算但下限取实际起始日

---

## 6. 明确不做 / 延后

| 功能 | 延后到 |
|---|---|
| L0 User 总调度计划 | Post-MVP（单 Goal 无需） |
| LLM 生成阶段计划（非模板） | Post-MVP；先硬模板跑出用户反馈 |
| 阶段计划内"里程碑"（模考、报名）提醒 | Post-MVP |
| 多 Goal 场景的阶段时间冲突检测（v2.1 附录 C.3）| Post-MVP |
| 阶段计划手动编辑（拖动改日期）| Post-MVP；MVP 只支持编辑 exam_date 后整体重算 |
| Subject 执行计划与阶段计划的约束写入 | Slice 18 |
