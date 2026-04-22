---
name: MVP 用户旅程 #12：计划外学习
description: 偏离今日计划的主动学习、意图识别、知识点学习卡、偏离判定、日终融合与 12 项 sub-decisions
type: project
originSessionId: 119638de-ebfc-49f8-b735-becd1e146a2f
---
**确认日期：** 2026-04-21

**实施状态：** 未开工。**前置依赖 Slice 8**（[walking_skeleton_slice_8.md](../implementation/slices/walking_skeleton_slice_8.md)）完成 Tool-Calling 编排地基 —— registry + DeepSeek `tools` 适配 + JWT user_id 覆写 + 3 轮循环 runtime + home-origin inline thread。Journey #12 主链路（意图分类 `classify_ad_hoc_intent` / 知识点学习卡 / 临时调整今日计划 / 偏离判定）作为 Slice 9 在地基上扩业务工具。

## 场景定位

用户偏离今日计划发起学习行为。Agent 不阻拦，但记录证据、更新掌握度、日终复盘融合。

## 典型场景

| 场景 | 用户意图 |
|------|---------|
| 兴趣驱动 | "我想学一下 B+ 树" |
| 考点追问 | "红黑树会考吗？" |
| 补漏 | "操作系统信号量我还没弄懂"（跨科）|
| 临时换科 | "今天数据结构先跳过，我想看计算机网络" |
| 外部触发 | 看网课期间触发新知识点探索 |

## 触发入口

| 入口 | 处理 |
|------|------|
| 对话框自然语言（"我想学 X"、"讲讲 X"）| LLM 意图分类 → 分流 |
| 中途提问后续按钮「就这个概念刷 3 题」| Journey #7 桥接到此 |
| 推荐气泡 P2「问个问题：X 是什么？」 | 等同自然语言 |

## 意图识别与分流

DeepSeek structured JSON output 输出分类：

| 分类 | 动作 |
|------|------|
| `learn_concept` | 走"知识点学习卡" |
| `practice_topic` | 走 Journey #5（Query-aligned 策略）|
| `watch_lecture` | 走 Journey #3/#4 |
| `switch_plan` | 弹「临时调整今日计划」确认卡 |
| `clarify_question` | 走 Journey #7 首页独立线程 |
| `off_topic` | 礼貌拒答 |

置信度 < 0.7 → 反问用户。

## 知识点学习卡

| 段 | 内容 |
|----|------|
| 头部 | `pointId` + 章节 + 是否今日计划内 |
| 讲解段 | LLM 生成 3-5 段 Markdown + KaTeX |
| 证据链接 | 「看网课片段」「看相关真题」 |
| 练一练 | 「刷 3 题巩固」按钮（可选，题库抽题）|
| 保存 | 「加入今日计划」「加入待学队列」 |

## 临时调整今日计划

| 选项 | 行为 |
|------|------|
| 就今天换 | 替换当日计划；`StudyPlan.manual_override=true`；次日恢复 |
| 永久换 | 触发重新规划 |
| 取消 | 不改 |

粒度：章节级。

## 偏离识别规则

| 判定 | 条件 |
|------|------|
| `aligned` | 涉及 pointIds 与 `PlanTask.point_ids` 交集非空 |
| `ad_hoc_nearby` | 同科目不同章节 |
| `ad_hoc_far` | 跨科目 |

## 证据写入

`LearningActivity` 字段：

| 字段 | 取值 |
|------|------|
| `type` | `lecture` / `practice` / `concept_explained` / `review` |
| `alignment` | `aligned` / `ad_hoc_nearby` / `ad_hoc_far` |
| `plan_task_id?` | aligned 时指向任务 |
| `point_ids[]` | 命中的知识点 |

`ad_hoc_far` 也更新 `UserKnowledgeState`（算法同 Journey #5）。

连续 5 次 `ad_hoc_far` → Agent 主动询问"是否重新规划"。

## 日终复盘融合（对接 Journey #8）

- 复盘卡分两段：计划内 / 计划外
- 偏离 ≤ 20% → 鼓励 + 合并次日计划
- 偏离 > 50% → 询问是否调整长期计划

## 数据对象

| 对象 | 关键字段 |
|------|---------|
| `AdHocIntent` | `id`、`user_id`、`raw_text`、`classified_type`、`classified_confidence`、`pointIds_detected[]`、`created_at` |
| `ConceptExplanation` | `id`、`user_id`、`point_id`、`explanation_md`、`generated_at`、`liked ∈ bool?` |
| `LearningActivity`（扩展） | 增加 `alignment`、`ad_hoc_intent_id?` |
| `StudyPlan`（扩展） | 增加 `manual_override ∈ bool`、`override_reason?` |

## 非预期场景

| 情况 | 处理 |
|------|------|
| 意图置信度低（< 0.7）| 反问"想学概念、刷题还是看视频？" |
| pointId 不在 408 范围 | "这个超出 408 范围，简单解释一下？不记入学习活动" |
| 连续 5 次 ad_hoc_far | 主动询问"兴趣偏离计划，重新规划？" |

## 已确认的 12 项 sub-decisions

| # | 项 | 决定 |
|---|---|------|
| A1 | 意图识别 | DeepSeek structured JSON output |
| A2 | 知识点识别 | LLM 直接给 pointId（56 个列表塞 prompt）|
| A3 | 讲解段长度 | 3-5 段 |
| A4 | 讲解缓存 | 按 pointId 缓存通用版；"再讲一遍"重生成 |
| A5 | 加入今日计划插入位置 | 追加到末尾 |
| A6 | 临时换科粒度 | 章节级 |
| A7 | 跨科偏离阈值 | 连续 5 次 `ad_hoc_far` 触发重新规划提示 |
| A8 | 练一练题单来源 | 纯题库按 pointId 抽；LLM 生成延后 |
| A9 | 首页呈现 | 计划外独立分组显示 |
| A10 | 超范围内容 | 简单回答 + 标注"不计学习活动" |
| A11 | 学概念后测验 | 可选，用户点按钮触发 |
| A12 | 意图置信度阈值 | 0.7 |

**How to apply:**
- 所有计划外学习逻辑以本脚本为准。
- 意图分类 prompt + function schema 单独文档。
- `LearningActivity.alignment` 字段为日终复盘的关键输入。
- 56 个 pointId 列表在 prompt 编译时从 `syllabus.json` 注入。
