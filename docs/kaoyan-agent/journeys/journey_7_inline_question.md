---
name: MVP 用户旅程 #7：中途提问
description: 带上下文的 Agent 对话、context 打包、prompt 组装、后续动作按钮与 12 项 sub-decisions
type: project
originSessionId: 119638de-ebfc-49f8-b735-becd1e146a2f
---
**确认日期：** 2026-04-21

## 场景定位

用户在旅程进行中（看网课 / 刷题 / 复习）携带**隐式上下文**向 Agent 提问。与首页空白提问区分。

## 触发入口

| 入口 | 上下文来源 |
|------|-----------|
| 看网课分屏对话（Journey #3/#4）| `video_id` + `position_seconds` + 最近 30s 字幕 |
| 刷题卡"问 Agent"按钮（Journey #5）| `question_pk` + 用户已选答案 + `pointIds` |
| 错题复习卡"问 Agent"按钮（Journey #6）| `wrong_book_item_id` + 历史错因 + `pointIds` |
| 讲义/PDF 阅读器右侧（v1.1）| 当前页 + 选中文本 |
| **首页 `home_ask_agent_card`"问 Agent"按钮**（Slice 8 过渡形态）| 无具体卡片 ref；快照注入 `user_profile / today_plan_summary / mastery_top3_weak`；工具 `get_today_plan` / `get_mastery_summary` |
| 首页 `@` 提及卡片（最终形态，v1.1）| 被 `@` 的卡片 `ref_type + ref_id` |

## 核心链路

1. 前端打包 `QuestionContext`
2. 对话流插入用户消息（灰底标注"基于 XXX 提问"）
3. Agent 后端组装 prompt → DeepSeek 流式返回
4. 回答末尾挂硬编码的"后续动作"按钮
5. 写入 `AgentConversationTurn`

## `QuestionContext` 结构

| 字段 | 说明 |
|------|------|
| `source_type` | `lecture_watching` / `question_answering` / `wrong_review` / `pinned_card_mention` |
| `primary_ref` | `{ref_type, ref_id}` |
| `secondary_refs[]` | `pointIds[]` / `question_pk` / 文本摘录 |
| `user_state_snapshot` | `current_position` / `user_answer` / `error_tags[]` |
| `inline_quote` | 用户选中的文本（可选）|

## Prompt 组装

| 部分 | 内容 |
|------|------|
| 系统指令 | "你是 408 学科学习 Agent；紧扣当前上下文；不确定时说明" |
| 上下文摘要 | 按 `source_type` 模板填充 |
| 历史消息 | 当前 thread 最近 10 轮 |
| 用户问题 | 原文 |

## 上下文摘要模板

| `source_type` | 摘要内容 |
|--------------|---------|
| `lecture_watching` | 视频标题 / 章节 / pointIds / 当前位置 / 最近 30s 字幕（有则用） |
| `question_answering` | 题干（≤500 字）/ 题型 / 用户答案 / 正确答案（学习模式已公开时）/ pointIds |
| `wrong_review` | 题干摘要 / 历次答案 / 历次错因标签 / 累计错次 |
| `pinned_card_mention` | 卡片摘要 |

## 后续动作按钮（硬编码）

| 场景 | 按钮 |
|------|------|
| 看网课中 | 「标记没懂」「标记稍后考我」「继续播放」 |
| 刷题中 | 「看答案」「下一题」「把这题加入错题本」 |
| 错题复习中 | 「再试一次」「标记已掌握」「看解析」 |
| 通用 | 「就这个概念刷 3 题」「看这个知识点的网课片段」 |

## 多轮追问

- 同触发源的连续追问共享 `thread_id`
- 关闭卡片/切换视频 → 线程结束
- 首页对话区追问走独立 thread，不绑定旅程上下文

## 数据对象

| 对象 | 关键字段 |
|------|---------|
| `AgentConversationThread` | `id`、`user_id`、`source_type`、`primary_ref_json`、`started_at`、`ended_at?`、`turn_count` |
| `AgentConversationTurn` | `id`、`thread_id`、`role`、`content`、`context_json`、`tokens_prompt`、`tokens_completion`、`llm_latency_ms`、`created_at` |
| `AgentFollowupAction` | `id`、`turn_id`、`action_type`、`action_params_json`、`clicked_at?` |

## 质量与成本控制

| 项 | 策略 |
|----|------|
| 上下文截断 | 题干/字幕超 500 字做摘要；历史消息超 10 轮滚动丢弃 |
| 命中缓存 | MVP 不做 |
| 超时 | 流式 30s 无响应 → 重试按钮 |
| 离线降级 | Agent 不可达时提示；不做本地兜底 |

## 非预期场景

| 情况 | 处理 |
|------|------|
| 问题与上下文无关 | "我专注于 408 学习相关问题，暂不回答这个" |
| 上下文过期（ref 被删除）| 提示"原题已不可用"，允许用户继续自由提问 |

## 已确认的 12 项 sub-decisions

| # | 项 | 决定 |
|---|---|------|
| Q1 | 卡片形态 | 看网课/讲义 分屏；刷题/复习 题卡下方嵌入 |
| Q2 | 上下文截断 | 固定字符；RAG 延后 |
| Q3 | 命中缓存 | MVP 不做 |
| Q4 | 回答溯源 | MVP 不做；v1.1 做 LLM 自述依据 |
| Q5 | 追问上下文窗口 | 10 轮 |
| Q6 | 无关话题 | 礼貌拒答 |
| Q7 | 跨线程记忆 | MVP 不做；每线程独立 |
| Q8 | 代码/公式渲染 | Markdown + KaTeX（复用 frontend-shared）|
| Q9 | 字幕接入 | 有字幕就用，无则仅 video 元数据 + 位置 |
| Q10 | 后续按钮生成 | 硬编码场景模板 |
| Q11 | 埋点粒度 | turn + 按钮点击 + 👍👎 满意度 |
| Q12 | 首页指令语法 | 最终形态：`@` 提及卡片；`/` 延后。**Slice 8 过渡形态：** 首页挂 pinned `home_ask_agent_card`（单按钮"问 Agent"）→ 打开 home-origin inline thread（无具体题卡 context），用户在 inline 里自由提问，Agent 携带 `user_profile / today_plan_summary / mastery_top3_weak` 快照 + `get_today_plan` / `get_mastery_summary` 只读工具。完整的常驻 composer / `@` 提及仍延后到 v1.1 |

**How to apply:**
- 所有 Agent 对话交互以本脚本为准。
- `apps/agent` 新增 `/api/agent/v1/conversation/*` 接口，支持流式 SSE。
- Prompt 模板单独文档管理，便于调优。
- `AgentConversationTurn.context_json` 保留完整 context 快照，用于 prompt 回归测试。
