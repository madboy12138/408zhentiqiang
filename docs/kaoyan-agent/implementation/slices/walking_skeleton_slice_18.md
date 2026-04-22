# Walking Skeleton — Slice 18：Subject 执行计划裂解（v2.1 §4.7 三种计划分层 · L2 Subject 级）

**锚决策：** [kaoyan_agent_slice_plan.md](../kaoyan_agent_slice_plan.md)；[../../学习Agent产品设计文档_v2.2.docx](../../学习Agent产品设计文档_v2.2.docx) §4.7.1（上层约束下层）、§4.7.2（用户类型启用矩阵）、§4.7.3（scope 字段）；[./walking_skeleton_slice_17.md](./walking_skeleton_slice_17.md)（Goal 阶段计划已就位 + `get_current_phase_emphasis`）；Slice 3（14 天 plan 生成原链路）；Slice 7（明日计划生成）

**目标：** 把 v2.1 §4.7 三层计划的最后一层 **Subject 执行计划**（L2 Subject）正式接上 Goal 阶段计划。MVP 现有的 14 天 `study_plans`（Slice 3 生成 / Slice 7 明日扩展）在 Slice 13 被回填为 `scope='subject'`，Slice 18 让 Subject 执行计划的每日 plan_tasks **按当前 Goal 阶段的 emphasis_subjects 加权分配**：强化期重点科目（计组）多占时间、其他 Subject 少占；冲刺期集中做真题。最终产出是"按 Subject 分频道展示的每日任务"，用户在 Subject 视图只看本科任务。

**前置：** Slice 13（subject_id 列）+ Slice 17（Goal 阶段 + `get_current_phase_emphasis`）。若 Slice 17 未合入，本切片**不能启动**——Subject 执行计划的"约束"来源就是 Goal 阶段。

---

## 1. 产品口径（v2.1 §4.7.1 约束语义 + 本地 S18-A ~ S18-E）

v2.1 §4.7.1 约束语义：**上层约束下层，而不是反过来。**

| 约束流向 | Slice 18 实现 |
|---|---|
| Goal 阶段 `emphasis_subjects[ds]=1.5, emphasis_subjects[co]=2.0` → Subject 执行 | plan_task 生成时按 weight 决定各 Subject 任务数配比；强化期计组出现频率提升 |
| 用户 L0"今日只能学 3 小时" → Goal 阶段压缩 | **Post-MVP**（MVP 没有 L0 总调度，这条约束跳过）|
| L1 确定本周重点 → L2 配额倾斜 | ✓ Slice 18 |
| 冲突时 AI 提醒，由用户决定 | Slice 11 `replan_suggestion_card` 已覆盖"偏离"侧；Slice 18 侧仅在 `daily_retrospective` 次日计划生成时被动触发 "你今天计组任务多，是否接受？" |

Slice 18 本地决策（S18-A ~ S18-E）：

| # | 决策 | 含义 |
|---|---|---|
| **S18-A** | Subject 执行计划 = 既有 `study_plans(scope='subject')` 继续用 | 不建新表；原来的 14 天模板走 `scope='subject', subject_id=<用户 default>`；Slice 18 让计划生成按 Subject 并列写多条 `study_plans`（每 Subject 一条 14 天计划），聚合成"Subject 执行计划集"|
| **S18-B** | 一个用户同时有 N 条 active Subject 计划 | MVP 的 408 用户：4 条 active（数据结构 / 计组 / 操统 / 计网）；partial unique `UNIQUE (user_id, subject_id) WHERE is_active=TRUE AND scope='subject'` |
| **S18-C** | 每日 plan_tasks 的 Subject 配比 = 读 Goal 阶段 emphasis + 用户历史自评 | 生成算法：`weight[subject] = phase_emphasis[subject] × (1 + self_assessment_gap[subject])`；归一化后决定 plan_tasks 条数。代码位于新服务 `subject_plan_allocator.py` |
| **S18-D** | Slice 3 生成链路改造 = 单次 LLM 调用产出"多 Subject 计划集" | 原 `plan_generate.md` v1.0 prompt 要求 16 任务；升级为 v1.2：`{subjects_weights}` 占位 + 要求每科 plan_tasks 数接近权重比例；response schema 新增 `subject_code` 字段；后端按 `subject_code` 分组存入对应 `study_plans(scope='subject', subject_id=...)` |
| **S18-E** | Subject 视图 = 默认进入该 Subject 的 14 天计划 | 面包屑停在 Subject 时，右栏 plan_card 只显示该 Subject 的 plan_tasks；切 Subject → plan_card 切换；Goal 视图 `GoalPhaseTimeline` 下新增"本周任务分布" heatmap（周 × Subject × 任务数） |

---

## 2. 数据模型

**无新表、无新迁移；仅启用列：**

- `study_plans.scope='subject'` + `subject_id` 强制非空（新生成的行）
- `plan_tasks.subject_id` 从 NULL 升级为"生成时必填"（仍保留 NULL 兼容 legacy 行，但 CHECK 由 handler 保证）

---

## 3. 后端改动

### 3.1 新服务

- `apps/agent/app/services/subject_plan_allocator.py`：
  - `compute_subject_weights(db, user_id, goal_id, phase_code) → dict[subject_code, float]`（读阶段 emphasis + 自评 gap）
  - `split_plan_tasks_by_subject(tasks: list[LLMTaskJson], weights: dict) → dict[subject_code, list[Task]]`
- 改 `services/llm_plan.py`：调用 prompt 时注入 `{subjects_weights}`；解析时按 `subject_code` 分组落库

### 3.2 Prompt

- `prompts/plan_generate.md` v1.2：
  - 新增 variable `{subjects_weights}`（如 `{"ds":0.35, "co":0.30, "os":0.20, "net":0.15}`）
  - 要求 LLM 输出的每个 task 带 `subject_code`
  - 每科任务数 = round(total_tasks × weight)；总计 15-30
- JSON schema 校验加 `subject_code IN {ds, co, os, net}` 的枚举

### 3.3 Slice 7 明日计划改造

- `retrospective_service.generate_next_day_plan` 逐 Subject 生成 → 原"单日 5-8 任务"升级为"按 weight 均摊到 4 Subject 的每日 plan"
- 历史 `rolled_to_date / rolled_count` 机制保持不变

### 3.4 API

- 既有 `POST /cards/action plan_card.adopt` 不变；内部改为按 subject 分批写入
- 新增 `GET /api/v1/subjects/{subject_id}/plan` 返回该 Subject 的 active 14 天计划（Slice 15 面包屑切 Subject 后前端调用）

---

## 4. 前端改动

### 4.1 组件

- `apps/web/src/components/agent/plan/PlanCard.vue`（既有）：增 prop `subjectFilter`；只渲染 `plan_tasks.subject_id === subjectFilter` 的任务
- `apps/web/src/components/agent/plan/WeeklyTaskHeatmap.vue`（新）：Goal 视图阶段时间轴下方，周 × Subject 任务数热力图

### 4.2 Store

- `useTimelineStore.currentSubjectId` 变化 → 触发 `usePlanStore.fetchBySubject(subjectId)`
- `usePlanStore` 改造：从单 active plan 变成 `plansBySubject: Record<subjectId, PlanDTO>`

### 4.3 Onboarding 卡

- `DiagnosticTestCard` 提交后（Slice 3）→ LLM 生成 4 份 subject 计划 → `plan_card` 仍是 1 张"全景卡"展示总览；面包屑切到某 Subject 时只看该科

---

## 5. 验收

1. **新用户端到端：** 完成 onboarding → LLM 产出 4 份 active 计划（每 Subject 一份）；DB `study_plans` 4 行 `(scope='subject', subject_id, is_active=TRUE)`
2. **Subject 视图过滤：** 切到"计组" → plan_card 只显示计组 plan_tasks
3. **Goal 视图热力图：** `WeeklyTaskHeatmap` 渲染出"本周 计组 7 任务 / 数据结构 5 任务 / ..." 的格子
4. **阶段约束生效：** 把测试账号 Goal.exam_date 调到 -45 天（强化期）→ 重生成计划 → 计组任务占比显著高于基础期生成版
5. **回归：** Slice 3 / Slice 4 / Slice 5 / Slice 7 全部绿；Slice 11 的偏离预警仍可触发
6. **明日计划：** Slice 7 的日复盘后生成明日计划，4 Subject 均有任务，不集中到单科

---

## 6. 明确不做 / 延后

| 功能 | 延后到 |
|---|---|
| 用户手动调整 Subject 权重（"我想多学英语"）| Post-MVP；可通过 Slice 12 `switch_plan` 覆盖 |
| Subject 计划的 LLM 讲解段（为什么这周重点计组）| Post-MVP；走 L2 琥珀提示 |
| 跨 Subject 综合题任务 | Post-MVP |
| 多 Goal 用户的时间分配（L0 总调度）| Post-MVP |
| 冲突解决 UI（Subject 总时长 > 用户每日可用时间）| Post-MVP |
| 每日任务时长估算（15min / 30min）| Post-MVP；当前任务粒度按"完成/未完成"|
