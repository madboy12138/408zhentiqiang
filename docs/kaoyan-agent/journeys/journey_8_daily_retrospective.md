---
name: MVP 用户旅程 #8：一日复盘
description: 复盘触发、卡片构成、Agent 评价、明日计划生成、未完成任务处理与 12 项 sub-decisions
type: project
originSessionId: 119638de-ebfc-49f8-b735-becd1e146a2f
---
**确认日期：** 2026-04-21
**Slice 7 实现范围：** 2026-04-22 起以 [walking_skeleton_slice_7.md](../implementation/slices/walking_skeleton_slice_7.md) 为准；本文档保留产品口径原样。下表及下文中各处标注 "Slice 7 做 / 延后" 仅指 MVP 首发范围；产品决策不变。

## 触发时机

| 触发 | 说明 | Slice 7 |
|------|------|---------|
| 用户关闭应用 | 当日有 ≥ 1 条 `LearningActivity` → 询问"现在复盘还是明早" | **延后 v1.1**（Web `beforeunload` 不可靠） |
| 用户点"今日复盘"卡 | Pinned Cards / 推荐气泡 P4 | 延后（Pinned Cards 规则引擎延后） |
| 次日首次打开且前日未复盘 | 优先于今日问候（Journey #2 已规则）| **Slice 7 做**（唯一触发器）|
| 固定时间推送 | MVP 不做 | — |

## 复盘卡构成

| 段 | 内容 |
|----|------|
| 头部 | 日期 + 总时长 + 活动数 |
| 计划完成度 | 任务列表（✅/⏳/❌）|
| 证据概览 | 按 type 分组：practice / review / concept_explained / diagnostic / self_assessment / plan_adoption |
| 偏离分析 | 计划内 vs 计划外比例 + 具体偏离的 pointIds |
| 掌握度变化 | Top 3 提升 + Top 3 下降 |
| 新增错题 | 数量 + 错因标签分布 |
| streak | 当前 + 最长连续；若刷新最长记录则提示 |
| Agent 评价 | LLM 结构化：肯定 / 问题 / 聚焦建议（≤200 字）|
| 次日建议 | 3 条 actionable |
| 用户反思输入 | 自由文本（可选）|
| Next Step | 「生成明日计划」「自己调」「稍后再说」|

## 计划完成度判定

| 任务类型 | 证据 | Slice 7 |
|---------|------|---------|
| `lecture` | `WatchSession.progress_ratio ≥ 0.9` | **延后**（随 Journey #3 track）；Slice 7 默认判 `missed`，用户可手动勾 `manual_completed_at` 转 `done` |
| `practice` | `QuestionAttempt` 数 ≥ 任务量 | **Slice 7 做**（复用 Slice 4 `practice_session` 证据） |
| `review` | `ReviewAttempt` 数 ≥ 任务量 | **Slice 7 做**（复用 Slice 5 `review_session` 证据） |
| `diagnostic` | `DiagnosticTest.completed_at` 非空 | **Slice 7 做**（极少触发，onboarding 后基本不再有 diagnostic 任务） |
| 用户手动勾选 | `PlanTask.manual_completed_at` 非空 | **Slice 7 做**（判 `done`；UI 入口延后，直到错题本/计划管理扩展 slice） |

满足任一 ✅；部分满足 ⏳。

**Slice 7 状态归一：** `done / partial / missed / skipped` 四态；归一算法见 [walking_skeleton_slice_7.md §3.3](../implementation/slices/walking_skeleton_slice_7.md#33-plan_tasks-字段复用不扩列)。

## 未完成任务处理

| 选项 | 行为 |
|------|------|
| 滚入明日 | 复制到次日 `PlanTask`（MVP 最多滚 3 次，第 4 次询问"是否跳过"）|
| 跳过 | 标 `skipped_at` |

## 明日计划生成

用户点按钮触发（不自动）。输入：

| 输入 | 说明 |
|------|------|
| 今日未完成任务 | 按用户选择滚入 |
| 今日新增错题 | 艾宾浩斯到期注入 review 任务 |
| 掌握度变化 | 最薄弱 3 个 pointIds 注入 practice 任务 |
| 用户反思文本 | 填写则加入 prompt |

## Agent 评价 prompt

结构化约束字段：`肯定成绩` / `指出问题` / `聚焦建议`；避免空洞赞美；连续断档或完成率骤降时加情感连接（复用 Journey #2 D4 逻辑）。

## 数据对象

| 对象 | 关键字段 |
|------|---------|
| `DailyRetrospective` | `id`、`user_id`、`local_date`、`status`、`total_minutes`、`activity_count`、`plan_completion_rate`、`evidence_json`、`alignment_breakdown_json`、`mastery_delta_json`、`wrong_book_delta_json`、`streak_snapshot_json`、`plan_tasks_snapshot_json`、`agent_summary_json?`、`next_day_suggestions_json?`、`user_reflection_text?`、`next_plan_generated_at?`、`next_plan_tasks_added`、`completed_at?` |
| `PlanTask`（扩展） | 增加 `completed_at?`、`skipped_at?`、`rolled_to_date?`、`rolled_count`、`manual_completed_at?` |
| `UserActivityStreak` | 在此更新 `current_streak_days` |

## 非预期场景

| 情况 | 处理 |
|------|------|
| 零活动日 | 不弹复盘；streak 断；次日问候体现 |
| 连续 N 日未复盘 | 次日首开仅对最近一日复盘；更早的标"已归档" |
| 冷启动掌握度缺失 | 跳过掌握度段 |
| 用户拒绝生成明日计划 | 次日首开按 Journey #2 懒生成 |

## 已确认的 12 项 sub-decisions

| # | 项 | 决定 | Slice 7 |
|---|---|------|---------|
| R1 | 主触发 | 关闭时询问 + 次晨首开兜底 | **只做次晨兜底**；关闭时询问延后 v1.1（Web `beforeunload` 不可靠） |
| R2 | 零活动日 | 不强制弹 | 做 |
| R3 | Agent 评价风格 | LLM + 结构化字段约束（肯定/问题/建议）| 做（DeepSeek `response_format=json_object`） |
| R4 | 明日计划生成时机 | 用户点按钮触发 | 做；"自己调"按钮作 `skip_next_plan` 别名，**不提供手动编辑器**（延后） |
| R5 | 反思文本用途 | 喂次日 prompt | 做 |
| R6 | 偏离分析展示 | 百分比 + 具体 pointIds | 做；Slice 7 只出 `aligned / ad_hoc` 二分（不分远近档）|
| R7 | 未完成滚入上限 | 最多滚 3 次后询问 | 做；`rolled_count >= 3` 时 **自动 `skipped_at=now`**，不弹询问卡（简化） |
| R8 | 复盘回看 | 历史列表 + 日期筛选 | **延后 Slice 8 候选**；Slice 7 只保留 home thread 滚动回看 |
| R9 | 掌握度展示粒度 | Top 3 提升 + Top 3 下降 | 做；delta 用"当日命中题对错"近似估算（mastery 历史快照延后） |
| R10 | 情感支持 | 默认肯定 + 鼓励；低谷日切换情感连接 | 做"默认肯定 + 鼓励"；"低谷日情感连接"专用 prompt 分支延后，由 LLM 自然输出兜底 |
| R11 | 次日提示优先级 | 前置于问候 | 做 |
| R12 | 周/月复盘 | MVP 仅日，周月延后 v1.1 | 延后 v1.1 |

**How to apply:**
- 所有日终复盘逻辑以本脚本为准。
- Agent 评价 prompt 结构化约束单独文档。
- `DailyRetrospective` 是次日计划生成的重要输入。
- MVP 不做周/月复盘 UI，但 `DailyRetrospective` 表已为未来聚合查询预留字段。
- **Slice 7 时区简化：** 首发用 UTC `[D 00:00, D+1 00:00)` 做窗口，不按用户本地 4:00 AM 切日。若用户跨时区可能错过 / 重复看到复盘卡；v1.1 再补 `users.timezone` 列后再评估本地切分口径。详见 [walking_skeleton_slice_7.md §8.1](../implementation/slices/walking_skeleton_slice_7.md#81-时区)。
