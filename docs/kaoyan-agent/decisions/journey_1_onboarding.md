---
name: MVP 用户旅程 #1：首次启动 Onboarding
description: 首次启动桌面应用的完整脚本（7 步）、数据对象、与 8 项 sub-decisions
type: project
originSessionId: 119638de-ebfc-49f8-b735-becd1e146a2f
---
**确认日期：** 2026-04-21

## 步骤总览

| # | 步骤 | 预估耗时 |
|---|------|---------|
| 0 | 应用首次启动（问候） | 即时 |
| 1 | 账户选择（本地/云） | 30s |
| 2 | 考试目标配置（408 + 年份） | 20s |
| 3 | 学习基线（时长 + 复习阶段） | 30s |
| 4 | 自评薄弱章节（25 章） | 1-2 min |
| 5 | 摸底测（分级 8+7） | 10-20 min |
| 6 | 初始计划生成（规则 + LLM 包装） | 1 min |
| 7 | 进入日常首页（Pinned Cards） | 即时 |

## 数据对象草稿

| 对象 | 关键字段 |
|------|---------|
| `User` | `id`、`auth_mode ∈ {cloud,local}`、`email?`、`local_uuid?` |
| `UserSession` | `id`、`user_id`、`device_id` |
| `StudyGoal` | `user_id`、`exam_code="408"`、`target_exam_date`、`days_remaining` |
| `StudyBaseline` | `user_id`、`daily_minutes_weekday`、`daily_minutes_weekend`、`phase ∈ {not_started, first_pass, second_pass, sprint}` |
| `SelfAssessment` | `user_id`、`chapter_id`、`self_level ∈ {weak, not_started, default}` |
| `DiagnosticTest` | `session_id`、`user_id`、`started_at`、`completed_at`、`score` |
| `DiagnosticAnswer` | `session_id`、`question_pk`、`user_answer`、`correct`、`time_spent_ms` |
| `UserKnowledgeState`（初版） | `user_id`、`point_id`、`mastery_score ∈ [0,1]`、`updated_at` |
| `StudyPlan` | `plan_id`、`user_id`、`generated_at`、`valid_from`、`valid_to` |
| `PlanTask` | `plan_id`、`date`、`section`、`point_ids[]`、`estimated_minutes`、`task_type ∈ {lecture, practice, review, diagnostic}` |
| `PinnedCardConfig` | `user_id`、`card_type`、`card_ref`、`position` |
| `OnboardingState` | `user_id`、`stage ∈ {started, auth_set, goal_set, baseline_set, self_assessed, diagnostic_done, plan_confirmed, completed}` |

## 已确认的 8 项 sub-decisions

| # | 项 | 决定 |
|---|----|------|
| O1 | 本地模式 | **允许** 无账号本地模式（后续可升级为云同步） |
| O2 | 鉴权一致性 | **共用** `apps/api` 的 user 表和 JWT 密钥；同一 PostgreSQL 实例 |
| O3 | 摸底测题量 | **分级**：基础 8 题 + 深度 7 题可跳 |
| O4 | 摸底测抽题来源 | **仅从现有 846 题库抽**，不引入 LLM 生成 |
| O5 | 初始计划生成方式 | **规则生成任务项 + LLM 自然语言包装** |
| O6 | 目标年份 | **允许任意未来年份**（支持大二开始备考） |
| O7 | 中断续做 | **每一步均可中断并下次续进** |
| O8 | "先看看演示"路径 | **MVP 不做**，保持单一正路径 |

## 涉及卡片类型

启动问候卡 / 登录注册卡 / 本地模式确认卡 / 考试目标卡 / 学习基线卡 / 自评薄弱卡 / 题目作答卡 / 摸底测结果卡 / 初始计划卡 / 首页推荐气泡

## 抽题策略细节

- 四科均覆盖：DS/CO/OS/CN 各 3-4 题
- 60% 从用户自评薄弱章节抽、40% 从未自评章节抽（验证盲点）
- 优先抽 `answerType=single_choice`
- 难度分布：简单 40% / 中等 40% / 困难 20%（依赖题目是否有 difficulty 字段，需进一步确认）

**How to apply:**
- 任何 onboarding 相关的代码或文档都以本脚本为准。
- 新增 onboarding 逻辑时，先读这个脚本而不是问用户重复设计。
- `UserKnowledgeState` 初始化算法需融合 `SelfAssessment` 与 `DiagnosticAnswer` 两个信号，具体融合公式待设计。
