---
name: MVP 用户旅程 #2：日常首次打开（Web-first 版）
description: 每日首次访问 apps/web 的触发、界面、Pinned Cards、问候生成、退出动作与 8 项 sub-decisions
type: project
originSessionId: 119638de-ebfc-49f8-b735-becd1e146a2f
---

> 2026-04-22 Web-first pivot 后，载体从"启动桌面应用"改为"打开 `apps/web` 标签页"，其余逻辑不变。Journey #4 入口已删除（本地课程包移除），Journey #3 入口已延后（随 extension）。

## 触发条件

| 条件 | 说明 |
|------|------|
| 基本触发 | 用户当日第一次访问 `apps/web`（浏览器标签页激活并登录态有效）且 `OnboardingState.stage = "completed"` |
| "当日"定义 | 以用户本地 **4:00 AM** 为日界点（D1） |
| 当日再次打开 | 复用已生成的今日计划，不重新生成问候；Pinned Cards 状态实时刷新 |
| 昨日有未完成复盘 | Agent 推迟今日问候，优先呈现"昨日复盘卡"（接入旅程 #8） |

## 首页构成

- **顶部 Pinned Cards**（默认三张：今日计划 / 错题本 / 当前科目，用户可配）
- **Agent 问候**（LLM 动态生成，每日首次打开一次，D3）
- **推荐气泡**（3-5 条动态裁剪，D5）
- **对话输入框**

## Agent 问候 LLM 模板

"距离 408 考试还有 {days_remaining} 天；昨天完成了 {yesterday_completion}；今天主要学 {today_main_section}，有 {wrong_count} 题错题建议复习。要从哪一项开始？"

若连续断档 ≥3 天，问候前加一句情感连接（D4）。

## 推荐气泡优先级

| P | 模板 | 触发 |
|---|------|------|
| P0 | 「从今日计划第一项开始：{task_label}」 | 今日计划存在 |
| P1 | 「先复习 {n} 道到期错题」 | 错题本非空 |
| P2 | 「问个问题：{suggested_concept} 是什么？」 | 今日主科目随机挑一个未掌握知识点 |
| P3 | 「我要刷 {n} 题 {section}」 | 题库入口 |
| P4 | 「查看昨日学习证据」 | 昨日有 LearningActivity |

## 今日计划懒生成

- 当日计划不存在时才生成
- 输入：`UserKnowledgeState` + `StudyBaseline` + 昨日完成情况
- 规则生成任务项 → LLM 包装叙述
- 昨日未完成任务由 Agent 卡片询问"滚入/跳过/重排"（D2）

## 数据对象新增

| 对象 | 关键字段 |
|------|---------|
| `DailyOpenEvent` | `user_id`、`local_date`、`opened_at`、`idle_days_prior` |
| `AgentGreeting` | `id`、`user_id`、`generated_at`、`context_snapshot_json`、`message_text` |
| `UserActivityStreak` | `user_id`、`current_streak_days`、`longest_streak_days`、`last_active_date` |

## 退出旅程动作

| 用户动作 | 进入旅程 |
|---------|---------|
| 点击今日计划某条任务 | #5 / #6（按 task_type）；#3 / #4 延后或删除 |
| 点击错题本卡 | #6 |
| 在对话框提问 | #7 |
| 说"我想学 {point}" | #12 |
| 关闭应用 | `DailyOpenEvent` 已记录，无其他副作用 |

## 已确认的 8 项 sub-decisions

| # | 项 | 决定 |
|---|----|------|
| D1 | 日界点 | 本地 **4:00 AM** |
| D2 | 昨日未完成任务处理 | Agent 卡片询问：滚入/跳过/重排 |
| D3 | Agent 问候生成 | 每次首次打开都 LLM 生成（DeepSeek） |
| D4 | 连续断档处理 | 问候中提及"X 天没见"，不打断主流程 |
| D5 | 推荐气泡数量 | 动态 3-5 |
| D6 | 计划完成状态可视化 | 自动 LearningActivity 证据判定 + 用户可手动勾选 |
| D7 | 首页布局 | Pinned Cards 在**左侧纵排** |
| D8 | 问候与气泡排布 | 问候在上，气泡跟在下方 |

**How to apply:**
- 所有 daily first-open 逻辑以本脚本为准。
- `AgentGreeting.context_snapshot_json` 保留完整生成上下文，便于 prompt 调优和回归测试。
- D7 决定首页左侧纵排布局，`apps/web` 的首页组件设计以此为前提。
