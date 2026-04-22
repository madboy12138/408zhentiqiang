---
name: MVP 用户旅程 #6：错题复习
description: 错题本概览、复习推荐算法、错因标签、同类题推荐、掌握判定与 10 项 sub-decisions
type: project
originSessionId: 119638de-ebfc-49f8-b735-becd1e146a2f
---
**确认日期：** 2026-04-21

## 触发入口

| 入口 | 处理 |
|------|------|
| 点击错题本 Pinned Card | 打开错题本概览卡 |
| 对话框自然语言（"复习错题"、"复习 5 道 DS 错题"、"复习 B 树错题"） | LLM 解析为 `ReviewQuery`（数量、科目、章节、pointId） |
| 推荐气泡 P1 | 等同自然语言入口 |
| 主动刷题汇总卡"复习新增错题" | 以本次 PracticeSession 新增错题为集合 |
| 今日计划 review 任务条 | 按任务参数进入 |

## 错题本概览卡

- 头部：错题总数 / 今日到期数 / 最近新增
- 筛选：默认「到期复习」；可切换按科目 / 章节 / 错因 / 时间
- 列表：每条错题一行（题干前 30 字、科目、错因标签、上次错时间、下次复习时间）
- 行动：「开始今日复习」「随便挑 5 道」「清理已掌握」

## 复习推荐策略

| 策略 | 说明 | MVP |
|------|------|-----|
| 艾宾浩斯固定间隔 `1-2-4-7-15` 天 | 下次复习 = `last_wrong_at + next_interval_days` | ✅ |
| `manual_flag=true` 优先插队 | 用户主动标记的优先 | ✅ |
| 掌握度兜底 | 到期但 pointId `mastery_score ≥ 0.9` → 延后一个间隔 | ✅ |
| SM-2 自适应 | 后续升级 | 延后 |

## 作答流程

- 复用旅程 #5 的单题作答卡
- 差异：卡头部显示"上次错在这里"摘要（上次答案 + 错因标签 + 累计错次）
- 答对：`consecutive_correct++`；达 2 次 → `mastered=true`
- 答错：`consecutive_correct=0`，`review_count++`，间隔重置为 1 天；Agent 对比首末错答，生成错因演变

## 错因标签（MVP 枚举）

`concept_confused` / `step_error` / `calculation_error` / `misread` / `careless` / `unknown`

- 来源：LLM 自动推断（题干 + 用户答 + 正确答 + scoringPoints）
- 用户可在错题详情卡修改
- 一道错题可多标签

## 错题掌握判定

- 自动：**连续答对 2 次** → `mastered=true`
- 手动：用户点"已掌握" → `mastered=true`, `manual_mastered=true`
- 失效：掌握后再次遇到 pointId 答错 → Agent 询问是否取消掌握

## 主观题错题

- 入本条件：得分 < 60%
- 重做粒度：**整题重答**
- 掌握判定：单次 ≥ 80% 算正确，连续 2 次 → 掌握

## 同类题推荐

- `pointId` 相同 + `questionType` 相同
- 向量语义相似延后（MVP 不做 pgvector 索引）
- 触发：汇总卡"刷同类题"按钮，不自动弹卡

## 汇总卡

- 本次复习数 / 答对率 / 新增掌握数
- 各错因标签分布变化
- Next Step 三选项：「刷同类题」「继续复习」「结束」

## 数据对象

| 对象 | 关键字段 |
|------|---------|
| `WrongBookItem`（扩展） | `consecutive_correct`、`next_review_at`、`mastered`、`manual_mastered`、`error_tags[]`、`last_error_analysis_json` |
| `ReviewSession` | `id`、`user_id`、`strategy_json`、`started_at`、`completed_at`、`stats_json` |
| `ReviewAttempt` | `id`、`session_id`、`wrong_book_item_id`、`question_pk`、`user_answer`、`score`、`result`、`new_error_tags[]`、`submitted_at` |

## 已确认的 10 项 sub-decisions

| # | 项 | 决定 |
|---|----|------|
| W1 | 复习间隔算法 | 固定艾宾浩斯 `1-2-4-7-15` 天 |
| W2 | 错因标签生成 | LLM 自动 + 用户可改 |
| W3 | 掌握判定 | 连续答对 2 次自动掌握 |
| W4 | 错题本默认分组 | 按到期复习 |
| W5 | 会话 | 独立 `ReviewSession`，不共用 `PracticeSession` |
| W6 | 同类题推荐 | 同 pointId + 同题型；向量检索延后 |
| W7 | 显示历史错误 | 显示上次错误答案 + 错因 |
| W8 | 主观题重做粒度 | 整题重答 |
| W9 | 同类题触发 | 汇总卡按钮用户选 |
| W10 | 用户自定义标签 | MVP 不做 |

**How to apply:**
- 所有错题复习逻辑以本脚本为准。
- 错因标签的 LLM prompt 单独设计，输入是用户答案、正确答案、题目上下文，输出必须限制在枚举 6 个之内。
- `next_review_at` 在每次答题后重算。
