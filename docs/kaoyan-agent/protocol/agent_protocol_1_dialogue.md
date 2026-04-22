---
name: MVP Agent 对话协议（Phase 1）
description: 消息包络、SSE 流式事件、Session-Thread 模型、Tool-calling、上下文窗口、错误处理的 6 项决策
type: project
originSessionId: 119638de-ebfc-49f8-b735-becd1e146a2f
---
**确认日期：** 2026-04-21

## 决策范围

对话协议核心：UI ↔ Agent ↔ LLM 的消息流转规范。MVP #3 Phase 1 产出。

## D1. 消息包络

统一结构，OpenAI 兼容：

```json
{
  "id": "uuid-v7",
  "thread_id": "uuid-v7",
  "role": "user | assistant | system | tool",
  "created_at": "2026-04-21T10:00:00+08:00",
  "content": [
    { "type": "text", "text": "..." },
    { "type": "card", "card": { /* 卡片包络 */ } },
    { "type": "tool_call", "tool_call": { "id": "...", "name": "...", "arguments": {} } },
    { "type": "tool_result", "tool_result": { "tool_call_id": "...", "result": {}, "error": null } }
  ],
  "meta": { "latency_ms": 1230, "model": "deepseek-chat", "tokens_in": 450, "tokens_out": 120 }
}
```

| 规则 | 说明 |
|------|------|
| `content` 为数组 | 一条消息可含文本 + 卡片 + 工具调用 |
| 卡片 | 内嵌于 `content`；关键证据冗余到 `marks`/`learning_activities` 等结构化表 |
| 持久化 | 每条 message 入 `kaoyan_agent.messages`，`content` 字段 JSONB |

## D2. SSE 流式传输

主通道：SSE（Server-Sent Events）。WebSocket 延后 v1.1。

| event | data 示例 |
|-------|----------|
| `message.start` | `{message_id, thread_id}` |
| `content.delta` | `{index, text_delta}` 或 `{index, card_partial}` |
| `tool.call` | `{tool_call_id, name, arguments_delta}` |
| `tool.result` | `{tool_call_id, result, error}` |
| `message.end` | `{message_id, meta}` |
| `error` | `{code, message, retriable}` |

Pinned Cards / 推荐气泡刷新走独立 SSE 事件（见集成模式 memory）。

## D3. Session / Thread 模型

| 概念 | 定义 | 表 |
|------|------|---|
| `Session` | 用户一次打开应用；close app 关闭 | `kaoyan_agent.sessions` |
| `Thread` | 主题性对话线；主线 / Journey #7 子线 / Pinned 展开线 | `kaoyan_agent.threads` |
| `Message` | 单条消息 | `kaoyan_agent.messages` |

关系：`Session 1:N Thread 1:N Message`。

| 项 | 决定 |
|---|------|
| 主线 Thread | 每用户恒存一条 `kind='home'` |
| Journey #7 子 Thread | `kind='inline'`；`parent_thread_id` 指主线；`archived_at` 结束 |
| Thread 标题 | LLM 首条消息后异步生成 |
| 跨 Session | 主线持续；子线不自动重开，历史可检索 |

## D4. Tool-calling

DeepSeek OpenAI-兼容 `tools` + `tool_choice` 参数（自 Slice 8 起正式启用，不再走 `response_format=json_object` 伪工具形态）。

| 工具 | 作用 | 实现状态 |
|------|------|---------|
| `get_today_plan` | 取今日计划 | **Slice 8 上线**（只读烟雾工具） |
| `get_mastery_summary` | 取掌握度摘要 | **Slice 8 上线**（只读烟雾工具） |
| `get_wrong_book` | 取错题本 | 延后（Slice 9+） |
| `classify_ad_hoc_intent` | 意图分类 | 延后（Slice 9，Journey #12 主链路） |
| `search_questions_by_point` | 按 pointId 查题 | 延后（Slice 9+） |
| `fetch_concept_explanation` | 取/生成概念讲解 | 延后（Slice 9+） |
| `commit_question_attempt` | 写入答题记录 | 延后（副作用工具） |
| `generate_next_day_plan` | 生成明日计划 | 延后（目前作为 `daily_retrospective` handler 内部链路调用，非 LLM 工具） |
| `write_learning_activity` | 写学习证据 | 延后（副作用工具） |
| `render_card` | 走 content 非 tool（减少一次 round-trip）| 延后 |

| 规则 | 说明 |
|------|------|
| 并发调用 | 单轮可调 ≥ 1 个工具；Slice 8 MVP 顺序执行，不做 asyncio.gather |
| 鉴权 | 后端强制用 JWT `sub` 覆写 `user_id`，忽略 LLM 传入值；Slice 8 runtime 在 `arguments` 进 executor 前 pop 掉 `user_id` |
| 失败兜底 | 返回 `tool_result.error`，LLM 自主决定重试/降级；runtime 不自动重试 |
| 循环上限 | `tool_calling_max_rounds=3`；第 4 轮自动 `tool_choice='none'` 强制文本兜底；`message.end.stop_reason='tool_rounds_exceeded'` |
| `render_card` 例外 | 卡片作为 content 类型直接发，不走 tool round-trip |
| SSE 事件 | `tool.call {message_id, round, tool_call_id, name, arguments}` / `tool.result {message_id, tool_call_id, result, error, duration_ms}`（Slice 8 首次实现） |

## D5. 上下文窗口

| 项 | 决定 |
|---|------|
| 主线历史裁剪 | 最近 20 条 + 当前活跃卡片上下文 |
| 裁剪策略 | 滑动窗口；摘要延后 v1.1 |
| System prompt | 每次重拼：身份 + 用户画像（locale/exam_code/streak）+ 当前时间 + syllabus.json 骨架（56 pointIds）|
| Prompt 模板 | `apps/agent/prompts/*.md`，frontmatter `version` 版本化 |

## D6. 错误处理

| 错误类型 | 策略 |
|---------|------|
| LLM 超时 | 客户端 60s / 后端 30s；自动重试 1 次（不同温度）|
| 格式错 | force JSON 重问最多 2 次，失败降级纯文本 |
| Tool 失败 | `tool_result.error` 返回，LLM 自主处理 |
| 网络中断 | 客户端保留草稿；SSE 断线用 `thread_id + last_message_id` 续传 |

## 6 项 sub-decisions 汇总

| # | 项 | 决定 |
|---|---|------|
| D1 | 消息包络 | `content` 数组；卡片内嵌 + 关键证据冗余结构化表 |
| D2 | 流式 | SSE 主通道，6 个事件；Pinned/Bubbles 独立事件 |
| D3 | Session/Thread | 主线恒存；子线随上下文；标题异步生成 |
| D4 | Tool-calling | DeepSeek structured JSON output；`render_card` 走 content；后端强制覆写 user_id |
| D5 | 上下文窗口 | 近 20 条 + 活跃卡片 + 动态 system prompt |
| D6 | 错误处理 | LLM 超时重试 1 次；格式错强制 JSON 2 次；SSE 断线用 last_message_id 续传 |

**How to apply:**
- 所有后端 SSE handler 以 D2 6 事件为准。
- `apps/agent/prompts/*.md` 模板需带 `version` frontmatter。
- 任何工具调用，后端 MUST 从 JWT 取 `user_id`，拒绝信任 LLM 输入。
- 消息持久化前 strip 掉 `tool_call.arguments` 中的敏感字段（如 password、token）。
