---
name: MVP 用户旅程 #8：一日复盘
description: 复盘触发、卡片构成、Agent 评价、明日计划生成、未完成任务处理与 12 项 sub-decisions
type: project
originSessionId: 119638de-ebfc-49f8-b735-becd1e146a2f
---
**确认日期：** 2026-04-21

## 触发时机

| 触发 | 说明 |
|------|------|
| 用户关闭应用 | 当日有 ≥ 1 条 `LearningActivity` → 询问"现在复盘还是明早" |
| 用户点"今日复盘"卡 | Pinned Cards / 推荐气泡 P4 |
| 次日首次打开且前日未复盘 | 优先于今日问候（Journey #2 已规则）|
| 固定时间推送 | MVP 不做 |

## 复盘卡构成

| 段 | 内容 |
|----|------|
| 头部 | 日期 + 总时长 + 活动数 |
| 计划完成度 | 任务列表（✅/⏳/❌）|
| 证据概览 | 按 type 分组：网课 / 刷题 / 复习 / 概念学习 |
| 偏离分析 | 计划内 vs 计划外比例 + 具体偏离的 pointIds |
| 掌握度变化 | Top 3 提升 + Top 3 下降 |
| 新增错题 | 数量 + 错因标签分布 |
| streak | 当前 + 最长连续 |
| Agent 评价 | LLM 结构化：肯定 / 问题 / 聚焦建议（≤200 字）|
| 次日建议 | 3 条 actionable |
| 用户反思输入 | 自由文本（可选）|
| Next Step | 「生成明日计划」「自己调」「稍后再说」|

## 计划完成度判定

| 任务类型 | 证据 |
|---------|------|
| `lecture` | `WatchSession.progress_ratio ≥ 0.9` |
| `practice` | `QuestionAttempt` 数 ≥ 任务量 |
| `review` | `ReviewAttempt` 数 ≥ 任务量 |
| `diagnostic` | `DiagnosticTest.completed_at` 非空 |
| 用户手动勾选 | `PlanTask.manual_completed_at` 非空 |

满足任一 ✅；部分满足 ⏳。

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
| `DailyRetrospective` | `id`、`user_id`、`local_date`、`created_at`、`total_minutes`、`plan_completion_rate`、`alignment_breakdown_json`、`agent_summary_text`、`user_reflection_text?`、`next_day_suggestions_json` |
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

| # | 项 | 决定 |
|---|---|------|
| R1 | 主触发 | 关闭时询问 + 次晨首开兜底 |
| R2 | 零活动日 | 不强制弹 |
| R3 | Agent 评价风格 | LLM + 结构化字段约束（肯定/问题/建议）|
| R4 | 明日计划生成时机 | 用户点按钮触发 |
| R5 | 反思文本用途 | 喂次日 prompt |
| R6 | 偏离分析展示 | 百分比 + 具体 pointIds |
| R7 | 未完成滚入上限 | 最多滚 3 次后询问 |
| R8 | 复盘回看 | 历史列表 + 日期筛选 |
| R9 | 掌握度展示粒度 | Top 3 提升 + Top 3 下降 |
| R10 | 情感支持 | 默认肯定 + 鼓励；低谷日切换情感连接 |
| R11 | 次日提示优先级 | 前置于问候 |
| R12 | 周/月复盘 | MVP 仅日，周月延后 v1.1 |

**How to apply:**
- 所有日终复盘逻辑以本脚本为准。
- Agent 评价 prompt 结构化约束单独文档。
- `DailyRetrospective` 是次日计划生成的重要输入。
- MVP 不做周/月复盘 UI，但 `DailyRetrospective` 表已为未来聚合查询预留字段。
