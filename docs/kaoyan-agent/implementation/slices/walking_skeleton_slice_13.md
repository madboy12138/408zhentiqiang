# Walking Skeleton — Slice 13：User / Goal / Subject 三层数据模型地基（v2.1 §4.6 对齐 · 数据层）

**锚决策：** [kaoyan_agent_slice_plan.md](../kaoyan_agent_slice_plan.md)；[../../学习Agent产品设计文档_v2.2.docx](../../学习Agent产品设计文档_v2.2.docx) §4.6（三层固定模型 + `group_tag` 机制）、§4.6.5（渐进式暴露）、§12.1（数据表）；[mvp_scope.md](../../decisions/mvp_scope.md)（MVP 绑定 408 四科）

**目标：** 为 v2.1 的 User / Goal / Subject 三层组织模型落底，是后续 Slice 14-18（时间线导航、面包屑、钉住区三层归属、三种计划分层）的**唯一数据地基**。Slice 13 **零 UI 改动**：只建表、只回填默认行、只给现有表加 FK，前端保持现状（单 Goal 单 Subject 用户完全无感）。为避免大面积 breaking change，本切片所有新 FK 全部 nullable，现有逻辑在未查 Goal/Subject 时维持"默认 Goal + 默认 Subject"的隐式归属。

**前置：** Slice 1-9 已合入 `feature/kaoyan-agent`；Slice 10-12（ad-hoc 刷题 / 复盘融合 / switch_plan）是否已合入**不影响本切片**——Slice 13 以数据为主，改动面窄。

---

## 1. 产品口径（v2.1 §4.6 映射 + 本地 S13-A ~ S13-E）

v2.1 文档 §4.6 的关键约束：

| 决策点 | v2.1 文档 | Slice 13 落地 |
|---|---|---|
| 三层固定 | L0 User / L1 Goal / L2 Subject，不随 Plugin 扩展 | 仅建 `goals` / `subjects` 两张表；`users` 已存在作 L0，不再新建用户表 |
| 组合型 Goal（如 408）| 用 `group_tag` 标签，不升级为第 4 层 | `subjects.group_tag` varchar(32) nullable + `subjects.group_weight` numeric(4,2) nullable |
| 知识层级分离 | 章/节/知识点归 Subject Adapter，不出现在 UI 导航 | 本切片**不动** `syllabus_408.json` / knowledge_points 字段；章节层仍由知识点 JSON 承载 |
| 渐进式暴露 | 单 Goal 单 Subject 用户不看到抽象概念 | Slice 13 不触前端；后续 Slice 15 面包屑按 `COUNT(goals)` / `COUNT(subjects)` 条件渲染 |

Slice 13 本地决策（S13-A ~ S13-E）：

| # | 决策 | 含义 |
|---|---|---|
| **S13-A** | 新建 `kaoyan_agent.goals` / `kaoyan_agent.subjects`；沿用 `kaoyan_agent` schema | 两张表都是 Core 层抽象，不进入 `public` schema（避免污染考研题库原始表）|
| **S13-B** | Onboarding 成功后自动创建默认行 | 新用户完成 `self_assessment` → 同事务创建 `Goal(name='考研 408', code='kaoyan_408')` + 4 个 Subject（数据结构/计组/操统/计网），全部带 `group_tag='408'`、`group_weight` 按 408 真题分值比例（30/25/25/20）|
| **S13-C** | 现有表加 `goal_id` / `subject_id` nullable FK | 涉及 `study_plans` / `plan_tasks` / `learning_activities` / `practice_sessions` / `review_sessions` / `daily_retrospectives` / `ad_hoc_intents`；**不**加 `threads` 的 goal/subject 归属（thread.kind 已够用）|
| **S13-D** | 历史数据回填 = 全部挂到用户默认 Goal 的默认 Subject | 0008 迁移包含 data migration：为每个已有 user 创建默认 Goal+Subject 行，然后 UPDATE 历史表行；回填策略见 §3.2 |
| **S13-E** | 默认 Subject 的推断规则 | 历史行若有 `point_id`（如 `learning_activities.meta.point_ids[0]`）→ 查 `syllabus_408.json` 映射到具体 Subject；否则挂到"数据结构"（408 主科，按 group_weight 最高兜底）|

---

## 2. 数据模型

### 2.1 新表（schema: `kaoyan_agent`）

**`goals`**
- `id BIGSERIAL PK`、`user_id BIGINT FK public.users NOT NULL`、`code VARCHAR(32) NOT NULL`（如 `kaoyan_408`）、`name VARCHAR(64) NOT NULL`、`exam_date DATE NULL`、`status VARCHAR(16) NOT NULL DEFAULT 'active'`（`active / archived / completed`）、`priority SMALLINT DEFAULT 100`、`created_at / updated_at`
- `UNIQUE (user_id, code)`

**`subjects`**
- `id BIGSERIAL PK`、`goal_id BIGINT FK goals NOT NULL`、`code VARCHAR(32) NOT NULL`、`name VARCHAR(64) NOT NULL`、`group_tag VARCHAR(32) NULL`、`group_weight NUMERIC(4,2) NULL`（0-100，表示在 group_tag 内的占比）、`display_order SMALLINT DEFAULT 100`、`created_at / updated_at`
- `UNIQUE (goal_id, code)`
- 索引 `idx_subjects_goal_group (goal_id, group_tag)`

### 2.2 现有表加字段（全部 nullable，不改既有 CHECK）

| 表 | 新字段 | 说明 |
|---|---|---|
| `study_plans` | `goal_id BIGINT FK goals NULL` + `subject_id BIGINT FK subjects NULL` | Slice 16-17 启用；Slice 13 仅加列 |
| `plan_tasks` | `subject_id BIGINT FK subjects NULL` | 每个 plan_task 绑定到某 Subject；Slice 18 启用 |
| `learning_activities` | `subject_id BIGINT FK subjects NULL` | alignment 判定将从 `point_ids ∩ plan_tasks.point_ids` 升级为同时考虑 `subject_id` 交集；Slice 13 仅加列回填 |
| `practice_sessions` / `review_sessions` | `subject_id BIGINT FK subjects NULL` | 后续用于 Goal 视图聚合 |
| `daily_retrospectives` | `goal_id BIGINT FK goals NULL` | 多 Goal 场景下每个 Goal 一张复盘卡（Slice 13 不展开，仅占位） |
| `ad_hoc_intents` | `suggested_subject_id BIGINT FK subjects NULL` | Slice 9 的 suggested_point_ids → subject 反查结果 |

**迁移文件：** `apps/agent/alembic_kaoyan_agent/versions/0008_slice13_goal_subject_foundation.py`（假设 Slice 10-12 依次占用 0007、0008、0009，则本切片排 0010；以实际 head 为准命名）

### 2.3 历史数据回填（0008 data migration 内）

1. 读取全部 `users.id`
2. 逐 user：INSERT `Goal(code='kaoyan_408', name='考研 408', status='active')` → 返回 goal_id
3. 按 (code, name, group_tag='408', group_weight) 批量 INSERT 4 个 Subject：
   - `(ds, '数据结构', '408', 30.00)`
   - `(co, '计算机组成原理', '408', 25.00)`
   - `(os, '操作系统', '408', 25.00)`
   - `(net, '计算机网络', '408', 20.00)`
4. 历史 `learning_activities` 行按 `meta->'point_ids'->0` + 新建函数 `syllabus_point_to_subject_code(point_id)` 反查；查不到兜底 'ds'
5. 历史 `plan_tasks` / `study_plans` / `practice_sessions` / `review_sessions` 按 `plan_task.knowledge_points[0]` 同法反查

回填耗时预估：单用户 < 200 行，全量扫描即可。测试库先跑 dry-run 打印 UPDATE 计数。

---

## 3. 后端改动

### 3.1 新增服务

- `apps/agent/app/services/goal_service.py`：`create_default_goal_for_user(db, user_id) → Goal`、`list_user_goals(db, user_id) → list[Goal]`、`get_active_goal(db, user_id) → Goal | None`
- `apps/agent/app/services/subject_service.py`：`create_default_subjects_for_408(db, goal_id) → list[Subject]`、`list_subjects_by_goal(db, goal_id)`、`resolve_subject_by_point_id(db, user_id, point_id) → Subject | None`

### 3.2 onboarding 钩子

- `self_assessment` handler 成功后、`diagnostic_test` 生成前，**同事务**调用 `goal_service.create_default_goal_for_user` + `subject_service.create_default_subjects_for_408`
- 已存在 Goal 的用户跳过（幂等）

### 3.3 alignment 服务升级（不破坏 Slice 9 契约）

- `_compute_alignment(db, user_id, point_ids)` 内部：
  - 先 `resolve_subject_by_point_id` 把 `point_ids` → `target_subject_id`
  - ① 与今日 plan_task.point_ids 有交集 → `aligned`
  - ② `target_subject_id` 属于**今日任一 plan_task.subject_id** 但 point 无交集 → `ad_hoc_nearby`
  - ③ `target_subject_id` 跨 Subject → `ad_hoc_far`
- 对 Slice 9 既有测试**不变**输入输出（本 slice 目的是让判定更鲁棒，不改口径）

### 3.4 API 变化

- **无新端点**；现有 `/threads` / `/cards/action` 一律不动
- 可选：`GET /me` 返回值扩展 `default_goal_id` / `default_subject_id` 方便前端后续 Slice 读取（亦可推到 Slice 14 一起做）

---

## 4. 前端改动

**原则：零 UI 可见变化。** Slice 13 只让后端数据就位。

- 无新视图、无新组件、无 store 改动
- 可选：`useAuthStore` / `useAgentHomeStore` 在首次 fetch 时读 `default_goal_id` 缓存备用（若 3.4 落了就做）

---

## 5. 验收

1. **新用户端到端：** 完成 self_assessment 后，`goals` 1 行、`subjects` 4 行都落库；`subjects.group_tag='408'` / `group_weight` 合计 100
2. **历史用户迁移：** 迁移前 snapshot 所有 `learning_activities` 计数 → 迁移后全部有 `subject_id` 且分布合理（粗略校验：跨 4 个 subject 都有非零行）
3. **alignment 不回归：** Slice 9 `test_tool_calling_slice8.py` / `test_inline_slice6.py` 全绿；`aligned / ad_hoc_nearby / ad_hoc_far` 三档在新判定下与旧判定差异 ≤ 5%（如果 >5% 需讨论是否改 Slice 9 的口径）
4. **幂等：** 重复跑 onboarding handler 不会产生重复 Goal / Subject
5. **前端回归：** `/agent` / `/agent/practice/*` / `/agent/review/*` / `/agent/inline/*` 均无可见变化，Playwright 现有用例全绿

---

## 6. 明确不做 / 延后

| 功能 | 延后到 |
|---|---|
| Goal / Subject 切换 UI（面包屑、层级指示卡）| Slice 15 |
| 钉住区三层归属 | Slice 16 |
| Goal 阶段计划 / Subject 执行计划 | Slice 17 / Slice 18 |
| 多 Goal 用户（同时备考雅思 + 考研）| Post-MVP；Slice 13 表结构已支持，但入口延后 |
| Goal 视图 / User 顶层视图 | Slice 15 条件渲染（只有多 Goal 才暴露） |
| 知识层级（章 / 节）的 UI 导航 | 永久不做（由 §4.6.3 约束，知识图谱视图 v1.1+ 承载） |
| 移动端适配 | ADR 已明示不做 |
