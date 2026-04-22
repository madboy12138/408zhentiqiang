---
name: MVP 用户旅程 #5：主动刷题
description: 题库入口、题单生成、作答、判分、错题入本、汇总、数据回写与 10 项 sub-decisions
type: project
originSessionId: 119638de-ebfc-49f8-b735-becd1e146a2f
---
**确认日期：** 2026-04-21

## 触发入口

| 入口 | 处理 |
|------|------|
| 对话框自然语言（"刷 10 道数据结构"、"刷树的题"、"刷 2026 年真题"） | LLM 解析为 `PracticeQuery`（数量、章节、年份、题型、难度），缺参由 Agent 追问或用默认值 |
| 点击今日计划卡的 practice 任务条 | 直接以任务参数打开 `PracticeSession` |
| 推荐气泡 P3 | 等同于自然语言入口 |
| 错题本联动（"刷 5 道和昨天错的类似题"） | LLM 解析 → 走相似题推荐 |

## 题单生成策略（默认混合）

| 模式 | 比例 | 说明 |
|------|------|------|
| Plan-aligned | 70% | 匹配今日计划 pointIds |
| Mastery-driven | 20% | 最薄弱 pointIds |
| Exploratory | 10% | 未涉及过的 pointId 抽样 |

用户明示参数时按用户指定；错题联动时走 Wrong-similar 策略。

## 单题作答流程要点

- Markdown + SVG 渲染（复用 `@zhentiqiang/frontend-shared/markdown`）
- 客观题即时判分；主观题按 `gradingRubric` + LLM 批改
- 学习模式（默认）即时显示答案+解析；测试模式完成后显示
- 客观题提交后未看答案前可改，看答案后锁定（P7）

## 主观题批改

1. 加载 `gradingRubric.subQuestions[].scoringPoints[]`
2. 用户答案 + `scoringPoint.description` + `acceptableAliases` 喂 DeepSeek LLM，按 `maxScore` 给分并输出扣分理由
3. 按 `subQuestions` 加权、按 `scoringPoint` 汇总
4. 批改卡展示每个 scoringPoint 得分/满分/扣分说明
5. MVP 不做申诉机制

## 错题入本

| 触发 | 行为 |
|------|------|
| 客观题答错 | 自动插入 `WrongBookItem` |
| 主观题得分 < 60% | 自动插入 |
| 用户主动"加入复习" | `manual_flag=true` 即使答对也入本 |
| 用户要求移除 | `removed_at` 记录，不物理删除 |

## 掌握度回写

- `LearningActivity` 每题一条（`type="practice"`、`question_pk`、`result`、`duration_ms`、`point_ids[]`）
- `UserKnowledgeState` 更新：简单加权 `new = old + α × (correct ? +1 : -1) × confidence`，`α=0.1`
- `mastery_score ∈ [0, 1]` 截断

## 数据对象新增

| 对象 | 关键字段 |
|------|---------|
| `PracticeSession` | `id`、`user_id`、`mode ∈ {study, test}`、`strategy_json`、`started_at`、`completed_at`、`stats_json` |
| `QuestionAttempt` | `id`、`session_id`、`question_pk`、`user_answer`、`score`、`max_score`、`per_point_score_json`、`started_at`、`submitted_at`、`duration_ms` |
| `WrongBookItem` | `id`、`user_id`、`question_pk`、`first_wrong_at`、`last_reviewed_at`、`review_count`、`mastered ∈ bool`、`manual_flag`、`removed_at?` |
| `LearningActivity` | `id`、`user_id`、`type`、`ref_id`、`point_ids[]`、`duration_ms`、`occurred_at` |

## 汇总卡内容

- 本次数 / 正确率 / 总用时
- 涉及知识点掌握度前后对比（柱状图）
- 新增错题数（链到错题本卡）
- Next Step 三选项（复习错题 / 继续刷题 / 结束）

## 已确认的 10 项 sub-decisions

| # | 项 | 决定 |
|---|----|------|
| P1 | 默认作答模式 | 学习模式（即时看答案） |
| P2 | 单题一卡 vs 多题一表 | 单题一卡；分屏下连续作答 |
| P3 | 主观题 LLM 批改 | 每次都 LLM；成本可接受 |
| P4 | 错题入本 | 自动入本 |
| P5 | 汇总 Next Step | 3 个选项让用户选 |
| P6 | 中途问问题 | 分屏右侧对话，原题卡保留 |
| P7 | 客观题提交后修改 | 未看答案前可改，看后锁定 |
| P8 | 掌握度更新算法 | 简单加权；MVP 够用，后续升级 Elo/IRT |
| P9 | 主观题输入 | 富文本 + 公式（mathlive） |
| P10 | 题单长度 | 3-20 题 |

**How to apply:**
- 所有刷题相关逻辑以本脚本为准。
- 主观题批改 LLM prompt 设计需单独文档，输入是 rubric + 用户答案，输出是 per-scoringPoint 分数和扣分理由。
- `LearningActivity` 粒度为每题一条，session 级统计通过聚合查询生成。
