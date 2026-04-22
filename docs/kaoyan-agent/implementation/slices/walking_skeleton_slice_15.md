# Walking Skeleton — Slice 15：面包屑导航 + Goal/Subject 切换（v2.1 §2.2.2 / §4.6.5 对齐）

**锚决策：** [kaoyan_agent_slice_plan.md](../kaoyan_agent_slice_plan.md)；[../../学习Agent产品设计文档_v2.2.docx](../../学习Agent产品设计文档_v2.2.docx) §2.2.2（面包屑导航）、§4.6.5（渐进式暴露）、§2.2.4（v2.0 Track 过渡）；[./walking_skeleton_slice_13.md](./walking_skeleton_slice_13.md)（Goal/Subject 数据）；[./walking_skeleton_slice_14.md](./walking_skeleton_slice_14.md)（时间线骨架）

**目标：** 在 Slice 14 左栏骨架上补齐 v2.1 §2.2.2 的 **面包屑 + 当前层级指示卡 + Subject 切换**，并严格执行 §4.6.5 的渐进式暴露原则：单 Goal 单 Subject 用户（MVP 默认 408 唯一 Goal）**完全看不到任何层级 UI**；只有当用户真的有多 Goal / 多 Subject（未来）时，才渲染出面包屑。MVP 典型用户（考研 408 四科）看到 2 级面包屑 `考研 / 数二`。

**前置：** Slice 13（数据）+ Slice 14（左栏骨架）均合入。Slice 14 时间线已可用但无层级过滤；Slice 15 在时间线 store 加 `currentSubjectId`，默认取用户 `default_subject_id`。

---

## 1. 产品口径（v2.1 §2.2.2 + 本地 S15-A ~ S15-F）

v2.1 §2.2.2 面包屑状态矩阵，本切片落地：

| 用户状态 | 面包屑显示 | 左栏内容 | MVP 场景 |
|---|---|---|---|
| 单 Goal 单 Subject | 隐藏 | 直接显示该 Subject 时间线 | 新用户刚完成 onboarding（只有 1 个 Subject，显示哪科？）|
| 单 Goal 多 Subject | `考研 / 数二` | 数二时间线 + 切换其他科目 | **MVP 主流场景**：408 四科全启用后的用户 |
| 多 Goal 多 Subject | `小明 / 考研 / 数二` | 数二时间线 + 切换 Goal 和 Subject | Post-MVP |
| Goal 层 | `小明 / 考研` | 所有 Subject 进度列表 | Post-MVP |
| User 层 | `小明的学习` | 所有 Goal 并列卡片 + 总调度 | Post-MVP（需 L0 计划，Slice 17 之后） |

Slice 15 本地决策（S15-A ~ S15-F）：

| # | 决策 | 含义 |
|---|---|---|
| **S15-A** | MVP 的 "单 Goal 四 Subject" 是主目标场景 | 面包屑显示 2 级（`考研 / 数二`）；Goal 层与 User 层视图仅占位（路由存在但组件是 stub），完整实现延后 |
| **S15-B** | Subject 选择 = 下拉切换，不是 tab | 面包屑末级 Subject 名后紧跟 ▾，点击弹 `SubjectSwitcherPopover`（复用 headlessui popover 风格）；列 4 个 Subject 并加"查看全部（Goal 视图）"行 |
| **S15-C** | 切 Subject = 改 URL query `?subject=ds` | 便于分享链接、F5 保持上下文；store 订阅 route query 变化 → fetch timeline |
| **S15-D** | 默认 Subject 推断规则 | ① URL query `?subject=` 存在 → 用；② `localStorage.kaoyan_agent_last_subject_id` 存在且属当前用户 → 用；③ 用户今天已有 learning_activity 的 Subject → 用；④ 兜底选 group_weight 最大的 Subject（408 数据结构）|
| **S15-E** | Goal 视图最小实现 = 4 张 Subject 进度卡 | 纯聚合：每科显示名称 / 完成 plan_task 数 / 今日 LA 数 / 平均 mastery（需要新增 `GET /api/v1/goals/{id}/subjects_summary` 只读端点）；点卡 → 跳到该 Subject 的时间线 |
| **S15-F** | 保留"新建"按钮语义 = 仅 "开启 inline 自由提问" 一种 | 暂不提供"新建 Goal / 新建 Subject"入口（MVP 只有 408）；点"新建"走 Slice 8 的 `home_ask_agent_card` 路径打开 inline thread |

---

## 2. 数据模型

**无新表、无新字段。** 完全复用 Slice 13 的 `goals` / `subjects`。

---

## 3. 后端改动

### 3.1 API

- `GET /api/v1/goals`：返回当前用户的 Goal 列表（`[{id, code, name, exam_date, status, subjects_count}]`）
- `GET /api/v1/goals/{goal_id}/subjects`：返回某 Goal 下的 Subject 列表（`[{id, code, name, group_tag, group_weight, display_order}]`）
- `GET /api/v1/goals/{goal_id}/subjects_summary`：4 张 Subject 聚合卡片数据（名称 / plan 进度 / 今日 LA / 平均 mastery）—— Goal 视图用
- `GET /api/v1/timeline`（Slice 14 已存在）接受 `subject_id` query 参数；Slice 15 启用前端传参

### 3.2 services

- `goal_service.list_user_goals` / `subject_service.list_subjects_by_goal` 已在 Slice 13 实装；Slice 15 仅暴露到 API 层
- 新增 `subject_service.compute_summary(db, goal_id) → list[SubjectSummaryDTO]`（查 plan_tasks 完成率 + 今日 learning_activities 计数 + `user_knowledge_state` 平均 mastery）

---

## 4. 前端改动

### 4.1 组件

- `apps/web/src/components/agent/timeline/BreadcrumbBar.vue`：根据 `goalsCount / subjectsCount` 条件渲染（0/1 级隐藏、2 级显示 `Goal / Subject ▾`、3 级显示 `User / Goal / Subject ▾`）
- `apps/web/src/components/agent/timeline/CurrentLevelCard.vue`：蓝色高亮卡，显示当前聚焦的 Subject 名 + 进度条 + 掌握度摘要
- `apps/web/src/components/agent/timeline/SubjectSwitcherPopover.vue`：popover，列 Subject + "查看全部"
- `apps/web/src/views/GoalOverviewView.vue`：Goal 视图 stub（4 张 Subject 卡 + 408 组合分组预留，具体样式 Slice 16 补 group_tag 聚合）

### 4.2 Store 扩展

- `useTimelineStore` 新增 state：`currentGoalId`、`currentSubjectId`、`availableGoals`、`availableSubjects`
- actions：`initFromRoute(route) → void`（读 query + localStorage 推断默认）、`switchSubject(subjectId)`（改 URL query + 触发 fetch + 写 localStorage）

### 4.3 路由

- 新增：
  - `/agent/goal/:goalId` → `GoalOverviewView`
  - `/agent/user` → UserOverviewView（stub，单 Goal 用户跳回 `/agent`，多 Goal 用户看并列卡）
- 既有 `/agent` 保持，默认挂 Subject 时间线

### 4.4 渐进式暴露逻辑

`BreadcrumbBar.vue` 的渲染规则（伪代码）：

```
if (goalsCount === 1 && subjectsCount <= 1) return null
if (goalsCount === 1 && subjectsCount > 1) render "Goal / Subject ▾"
if (goalsCount > 1)                        render "User / Goal / Subject ▾"
```

---

## 5. 验收

1. **MVP 默认用户（1 Goal 4 Subject）：** 面包屑显示 `考研 / 数据结构 ▾`；点击 ▾ 弹出 4 科列表 + "查看全部"
2. **切 Subject：** 点"计组" → URL 变 `/agent?subject=co` → 时间线只剩 Subject=co 的卡片；F5 保持
3. **Goal 视图：** 点 "查看全部" → 跳 `/agent/goal/:id` → 看到 4 张 Subject 聚合卡
4. **极简场景（单 Subject 伪造数据）：** 删除 3 个 Subject 只留数据结构后刷新，面包屑消失，UI 等同 Slice 14 单层体验
5. **渐进暴露原则：** 开发者工具里 `goalsCount === 1 && subjectsCount === 1` 不渲染任何层级 UI
6. **回归：** Slice 14 时间线 / 搜索 / 筛选 / 跳转对话全部通过

---

## 6. 明确不做 / 延后

| 功能 | 延后到 |
|---|---|
| 钉住区三层归属 tab | Slice 16 |
| 408 的 group_tag 聚合视觉（紫色竖线）| Slice 16 |
| 多 Goal 用户完整场景（小明考研+雅思）| Post-MVP；UI 已就位，等雅思 Plugin |
| User 顶层视图（并列 Goal 卡 + 总调度）| Post-MVP；依赖 L0 总调度计划（本文档范围外）|
| 新建 Goal / 新建 Subject 表单 | Post-MVP |
| Subject 进度热力图 | Post-MVP |
| 知识图谱视图切换 | Post-MVP |
