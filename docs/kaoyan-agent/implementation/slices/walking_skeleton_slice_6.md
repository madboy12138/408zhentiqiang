# Walking Skeleton — Slice 6：Inline Concept Explainer（Journey #7 MVP）

**锚决策：** [web_first_pivot.md](../../decisions/web_first_pivot.md)（2026-04-22 pivot）；[kaoyan_agent_slice_plan.md](../kaoyan_agent_slice_plan.md)；[journey_7_inline_question.md](../../journeys/journey_7_inline_question.md)（Q1–Q12）；[agent_protocol_1_dialogue.md](../../protocol/agent_protocol_1_dialogue.md)；[agent_protocol_2_cards.md](../../protocol/agent_protocol_2_cards.md)；[./walking_skeleton_slice_5.md](./walking_skeleton_slice_5.md)

**目标：** 把 "被问" 能力真正接上。用户在 practice 或 review 题卡 submitted 态点 "问 Agent" → 创建/复用 inline thread → 打字 → DeepSeek 流式回答（真 `content.delta` 分片推）→ Markdown + KaTeX 渲染 → 最多 10 轮滚动；每轮落 `LearningActivity(type='concept_explained')` 留证据。

**前置：** `feature/kaoyan-agent` 合入 Slice 1–5。Slice 5 完成 wrong-book 复习主链路，home / practice / review 三种 thread kind 闭环；`threads.kind='inline'` 自 `0001_initial` 已在 CHECK allowlist，`learning_activities.type='concept_explained'` 与 `ref_type='concept_explanation'` 自 `0002_slice2_card_round_trip` 起在 allowlist —— Slice 6 无需扩 CHECK。

---

## 0. Slice 5 落地实况（Slice 6 的前置基线）

| 项 | 落地状态 | Slice 6 关系 |
|---|---|---|
| `threads.kind` allowlist | `home/inline/practice/review`（0001 以来） | Slice 6 只激活 `inline`；无需扩 CHECK |
| `learning_activities` allowlist | `type` 含 `concept_explained`、`ref_type` 含 `concept_explanation`（自 0002） | Slice 6 首次写这两条；无需改 CHECK |
| [services/handlers/base.py](../../../../apps/agent/app/services/handlers/base.py)::`CardActionContext` | 当前字段 = `user_id / card_id / card`，**无 `thread_id`** | Slice 6 补 `thread_id: UUID` 字段；[services/card_service.py](../../../../apps/agent/app/services/card_service.py) 在 `execute_card_action` 内把 `located.message.thread_id` 透传进来 |
| [deepseek.py](../../../../apps/agent/app/services/deepseek.py) | `request_plan_json`（非流式、`response_format=json_object`） | Slice 6 新增 `stream_chat_completion`（流式，`stream=true`、无 `response_format`） |
| [background_tasks.py](../../../../apps/agent/app/services/background_tasks.py) | `submit(coro_factory)` 已就绪（daemon thread + `asyncio.run`） | Slice 6 LLM 流式任务复用此入口 |
| [thread_service.py](../../../../apps/agent/app/services/thread_service.py) | `create_or_get_thread` kind 白名单 `{home, practice, review}`；`_emit_assistant_message` / `build_thread_stream` / `format_sse_event` 已就绪 | **不改**白名单（inline 不走 `POST /threads`，只能通过 `ask_agent` handler 创建）；`build_thread_stream` 对 `kind='inline'` 走 no-op initial 分支；assistant 流式写入走新函数（见 §5） |
| [stream_service.py](../../../../apps/agent/app/services/stream_service.py) | `iter_thread_stream` 轮询 `ThreadEvent` 按 `seq > last_seq` 推；`heartbeat_seconds / poll_interval_seconds` 从 settings 读 | Slice 6 无需改；流式回答由后台任务不断 insert `ThreadEvent`，客户端自然看到增量 |
| [cards/practice_question.py](../../../../apps/agent/app/cards/practice_question.py) / [cards/review_question.py](../../../../apps/agent/app/cards/review_question.py) | submitted 态 payload 含 `selected / correct / correct_answer / analysis` | Slice 6 `ask_agent` 入口挂在 submitted 态；pre-submit 不展示按钮 |
| [messages](../../../../apps/agent/app/models/message.py) | `content: JSONB`、`meta: JSONB` 已就绪 | Slice 6 用隐藏 `role='system'` Message 保存 `context_snapshot`；首轮 user Message 写完整 snapshot，第 2 轮起只写 `context_snapshot_ref`；assistant Message 写 `prompt_version / model / context_snapshot_ref / token_usage / latency_ms` |
| 前端 SSE 骨架 | `services/agentSseClient.js` / `components/agent/parts/CardPart.vue`（text 块渲染已支持） | Slice 6 新增 markdown+KaTeX 渲染能力；文本流式增量显示靠 `content.delta text_delta` 追加 |

---

## 1. 产品口径（Journey #7 Q1–Q12 + Slice 6 本地 S6-A ~ S6-G）

Journey #7 已确认的 12 项 sub-decisions 与 Slice 6 的关系：

| # | 决策 | Slice 6 落地 |
|---|------|-------------|
| Q1 | 卡片形态：刷题/复习题卡下方嵌入 | **仅接 `practice_question` / `review_question` submitted 态下方的 "问 Agent" 按钮**。Journey #3 网课分屏、Journey #12 首页 @ 提问延后 |
| Q2 | 上下文截断：固定字符，RAG 延后 | 题干/解析摘要上限 500 字符；超长截断加 `…` |
| Q3 | 命中缓存 | MVP 不做 |
| Q4 | 回答溯源 | MVP 不做 |
| Q5 | 追问窗口 | 近 10 轮滚动（`user + assistant` 合计 ≤ 20 条消息） |
| Q6 | 无关话题礼貌拒答 | 靠 system prompt 约束；后端不做关键词黑名单 |
| Q7 | 跨线程记忆 | MVP 不做；每条 inline thread 独立 |
| Q8 | Markdown + KaTeX | 前端接 `markdown-it` + `katex`；复用 `apps/web` 已有依赖（若无则新增） |
| Q9 | 字幕接入 | 本 slice 无网课入口，不涉及 |
| Q10 | 后续按钮 | 硬编码场景模板（practice 场景 3 个、review 场景 3 个），**按钮仅渲染不接真 handler**（§7.5）—— 把 "问 Agent" 做闭环的心智成本控制住，动作执行推迟到 Journey #7 补丁 slice |
| Q11 | 埋点粒度 | turn + 按钮点击；👍👎 延后 |
| Q12 | 首页 `@` | Slice 6 不做；延后 |

Slice 6 本地决策（S6-A ~ S6-G）：

| # | 决策 | 含义 |
|---|------|------|
| **S6-A** | 触发入口 = 仅题卡 submitted 态 | pre-submit 不暴露按钮，避免 "未作答就问答案"；`practice_question` / `review_question` 的 `actions` 数组在 submitted 态追加 `{"action_id":"ask_agent","label":"问 Agent"}` |
| **S6-B** | inline thread 每张题卡至多 1 条 | 应用层先查 `threads WHERE kind='inline' AND parent_thread_id=<题卡 thread_id> AND meta->>ref_card_id=<card_id>`；命中则复用，未命中则新建；不做 partial unique（需要 JSONB GIN 索引，收益不值）—— **改为在 `thread_service` 用 `with_for_update` 串行化创建** |
| **S6-C** | 真流式 SSE | 后端 `httpx.AsyncClient.stream()` 消费 DeepSeek `stream=true` 的 SSE；每 chunk 聚合 `max(100ms, 16 chars)` flush 一次，写 `ThreadEvent(event_name='content.delta', payload={index:0, type:'text', text_delta:'...'})`；首 chunk 前先写 `message.start`，end 阶段写 `message.end` 并用最终 `Message.content = [{type:'text', text:<全文>}]` 闭合 |
| **S6-D** | 上下文快照 | inline thread 创建时同事务写 1 条隐藏 `role='system'` Message 保存 `context_snapshot`（`question_uid / exam_code / section / point_ids / user_answer / correct_answer / analysis / source: 'practice'\|'review' / wrong_book_item_id? / review_count?`）。首轮 user Message 复制完整 snapshot 便于回放初始化；第 2 轮起 user Message 只写 `context_snapshot_ref:<system_message_id>`。assistant Message 先插入静态 `prompt_version / model / context_snapshot_ref:<user_message_id>`，结束时追加 `token_usage / latency_ms` |
| **S6-E** | 历史裁剪 | 组装 prompt 时取当前 inline thread 最近 10 轮（20 条 message），超窗口直接丢弃；不做摘要 |
| **S6-F** | 后续动作按钮 = 硬编码纯渲染 | 后端 `message.end` 后追加 1 条 `content.delta {type:'followup_actions', actions:[...]}`；前端渲染按钮但 Slice 6 只接 "关闭 inline" / "复制回答" 两个纯客户端动作；其他按钮灰显提示 "即将上线" |
| **S6-G** | 礼貌拒答 | system prompt 明确 "与 408 考研以下学科范围外的问题礼貌拒答：数据结构 / 计算机组成原理 / 操作系统 / 计算机网络"；模型自判，不在后端再加过滤 |

固定参数（不单列决策，代码里是常量 / settings）：

- `inline_max_turns_window = 10`
- `inline_stream_flush_interval_ms = 100`
- `inline_stream_flush_min_chars = 16`
- `inline_llm_timeout_seconds = 60`（流式连接超时）
- `inline_llm_stream_idle_seconds = 30`（两 chunk 间最长间隔；超时中止并 emit `error`）
- `inline_context_stem_max_chars = 500`
- `inline_context_analysis_max_chars = 500`
- Prompt 版本 `prompts/concept_explain.md` frontmatter `version: 1.0`

---

## 2. 范围

**做：**

- 数据库：**不新建 alembic revision、不改 CHECK、不加列**；alembic head 保持 `0005_slice5_review`
- 后端：
  - `services/handlers/base.py::CardActionContext` 新增 `thread_id: UUID` 字段；`services/card_service.py::execute_card_action` 调用点把 `located.message.thread_id` 透传（所有既有 handler 不受影响）
  - `services/deepseek.py` 新增 `stream_chat_completion(messages, timeout, idle_timeout)` 异步生成器
  - `services/inline_service.py`：`create_or_get_inline_thread`、`build_prompt_messages`、`run_inline_streaming_turn`、`append_followup_actions`、`write_concept_explained_activity`
  - `prompts/concept_explain.md`（frontmatter `version: 1.0`）
  - `services/handlers/practice_question.py::PracticeQuestionAskAgentHandler`（新 action `ask_agent`）
  - `services/handlers/review_question.py::ReviewQuestionAskAgentHandler`（新 action `ask_agent`）
  - `services/handlers/__init__.py` 注册 2 个新 handler
  - `cards/practice_question.py` / `cards/review_question.py` 在 submitted 态 `actions` 追加 `ask_agent`
  - `api/v1/threads.py` 新增 `POST /threads/{thread_id}/messages`（仅 `kind='inline'` 允许；写入 user message + `ThreadEvent(message.start/content.delta/message.end)` + 后台任务 kick 流式 assistant）；**`ThreadCreateRequest.kind` 白名单不动**（inline 不走此端点）
  - `services/thread_service.py::build_thread_stream` 对 `kind='inline'` no-op initial messages；**`create_or_get_thread` 不放开 `inline`**（inline 只由 handler 的 `create_or_get_inline_thread` 建立，杜绝空 inline thread 泄漏）
  - `services/stream_service.py` **不动**（继续轮询模式）
- 前端：
  - `/agent/inline/:threadId` 路由 + `AgentInlineView.vue`
  - `stores/useAgentInlineStore.js` / `composables/agent/useAgentInlinePage.js` / `services/agentInlineClient.js`（POST 用户消息 + SSE 订阅）
  - `components/agent/cards/PracticeQuestionCard.vue` / `ReviewQuestionCard.vue` 在 submitted 态挂 "问 Agent" 按钮
  - `components/agent/parts/MarkdownPart.vue`（markdown-it + KaTeX；`content.delta text_delta` 追加后重新渲染）
  - `components/agent/parts/FollowupActionsBar.vue`（纯渲染，硬编码按钮表）
  - 路由返回：inline view 顶部 "← 返回题目"，走 `router.back()`
- 验收：§12 共 14 条 merge gate

**不做（明确推迟）：**

- 首页 `@` 提问 / 首页空白提问（Journey #12 + Journey #7 Q12）
- 网课分屏 inline（Journey #3）
- 讲义/PDF 阅读器右侧提问（v1.1）
- `@` 提及其它卡片 / 多 inline thread 并行
- 跨 thread 记忆 / pgvector / RAG
- Tool-calling（`get_today_plan` 等）—— Slice 6 不接工具，只做纯对话
- 👍👎 反馈埋点 / `view_answer / next_question / add_to_wrong_book / mark_mastered` 真 handler —— 按钮仅渲染
- 图片/音频输入
- inline thread 标题 LLM 异步生成（沿用 `parent_question_title` 截断为 title）
- inline 内启动 practice / review（会造成嵌套会话）
- 回答溯源 / 命中缓存
- `messages.role` CHECK 正式化（与 Slice 1–5 保持一致的无 CHECK 状态）
- 错误重试（LLM 超时直接 emit `error` 事件；用户自行重问）

---

## 3. 数据模型

### 3.1 数据库迁移

Slice 6 **不新建 alembic revision**。`alembic_version_kaoyan_agent` 保持在 `0005_slice5_review`：

- `threads.kind='inline'` 自 `0001_initial` 已在 allowlist
- `learning_activities.type='concept_explained'`、`ref_type='concept_explanation'` 自 `0002_slice2_card_round_trip` 已在 allowlist
- 无新增表、列、索引、约束

> 设计取舍：空 revision 只为让 `alembic_version` 号前进是 anti-pattern —— 它既让审阅者误以为有 schema 变更，又在 `alembic downgrade` 时多一次无意义 IO，还掩盖 "本 slice 纯 ORM / service" 的真实体量。若后续需要 `inline_turn_metrics / concept_explanation_cache / feedback_vote` 等结构，走独立补丁 slice。

### 3.2 `messages.meta` 约定

对 `kind='inline'` 线程的 Message：

| 字段 | 角色 | 含义 |
|------|------|------|
| `meta.context_snapshot` | system / 首轮 user | system Message 保存权威快照；首轮 user Message 复制一份，用于 SSE 首次回放时初始化前端题目上下文 |
| `meta.context_snapshot_ref` | 第 2 轮起 user | 指向本 inline thread 的 system Message id，避免每轮重复写入大块 snapshot |
| `meta.token_usage` | assistant | `{prompt:int, completion:int}` |
| `meta.latency_ms` | assistant | 从首 chunk 到 `message.end` 的时长 |
| `meta.prompt_version` | assistant | `"1.0"` |
| `meta.model` | assistant | `"deepseek-chat"` |
| `meta.context_snapshot_ref` | assistant | 对应 user message id |

对 `kind='home'/'practice'/'review'` 的 Message：`meta` 保持 Slice 1–5 现状，不动。

### 3.3 `threads` 用法约定（不改 schema）

inline thread 的字段语义：

| 字段 | Slice 6 用法 |
|------|------------|
| `kind` | `'inline'` |
| `parent_thread_id` | 某 `kind='practice'` 或 `kind='review'` thread 的 id（不指 home） |
| `title` | 题干首 40 字符（UTF-8 代码点；超长截断加 `…`） |
| `last_event_seq` | 由 `_emit_assistant_message` / 流式 `append_stream_event` 共同维护 |
| `meta` | `Thread` 目前无 meta 列 —— **复用 `title` + 父关系 + ref_card_id 从隐藏 system Message 的 `meta.context_snapshot.card_id` 取**，避免加列 |

> 取舍：给 `Thread` 加 JSONB `meta` 需要 migration 与模型同改，仅为存 `ref_card_id` 不值。每卡至多 1 个 inline thread 的约束通过应用层 `with_for_update` 锁 parent thread + 查 "该 parent 下隐藏 system Message 的 context_snapshot.card_id" 实现（S6-B）。

### 3.4 ThreadEvent 形态（流式增量）

沿用现有 `thread_events(thread_id, seq, message_id, event_name, payload JSONB)`。`ThreadEvent.message_id` 是 FK → `messages.id`（`ON DELETE SET NULL`），**非 NULL 时必须引用已存在的 message 行**。因此流式 assistant 的写入顺序要严格对齐 §5.4：**先 INSERT 占位 assistant Message（`content=[]`）→ 再按事件 seq 推 `message.start / content.delta × N / followup_actions / message.end` → 最后 UPDATE assistant Message 的 `content` 与 `meta`**。Slice 6 的事件序列：

| 顺序 | event_name | payload |
|-----:|-----------|---------|
| 1 | `message.start` | `{message_id, role:'assistant'}` |
| 2..N | `content.delta` | `{index:0, type:'text', text_delta:'...'}` |
| N+1 | `content.delta` | `{index:1, type:'followup_actions', actions:[...]}` |
| N+2 | `message.end` | `{message_id, stop_reason:'complete' \| 'llm_error' \| 'idle_timeout', token_usage?, latency_ms?}` |

错误路径：在任意 `content.delta` 之后，可 emit `error` event（`{code, message, retriable}`）并紧随 `message.end(stop_reason='llm_error')`，**不回滚已写的 partial text**；UPDATE assistant Message 把已 flush 的 partial text 落进 `content`，前端 F5 仍能看到部分文本 + 错误提示。

---

## 4. 协议扩展

### 4.1 SSE 事件

Slice 6 **不新增事件名**，全部复用 Slice 1 D2 定义的 6 事件。关键区别是 `content.delta` 的两种 payload 形态首次真正使用：

| payload 形态 | 触发 |
|-------------|------|
| `{index, type:'text', text_delta:'...'}` | LLM 流式 chunk |
| `{index, type:'followup_actions', actions:[...]}` | 回答结束前的硬编码按钮 |
| `{index, type:'card', card:{...}}` | （Slice 1–5 的卡片推送路径，Slice 6 不走） |

### 4.2 入口卡 `actions` 扩展

`practice_question` submitted 态：

```json
"actions": [
  {"action_id":"ask_agent","label":"问 Agent","kind":"secondary","handler":"server"}
]
```

`review_question` submitted 态同上。pre-submit / active 态**不**出现 `ask_agent`。

### 4.3 新端点 `POST /api/v1/threads/{thread_id}/messages`

request body（`application/json`）：

```json
{
  "role": "user",
  "content": [{"type": "text", "text": "为什么单链表插入要 O(n)？"}],
  "idempotency_key": "uuid-v4"
}
```

headers：`Authorization: Bearer ...`；`Idempotency-Key` 可选（与 body 二选一，以 header 优先）。

response：

```json
{
  "message_id": "019517...",
  "thread_id": "019517..."
}
```

副作用（同步）：

1. 校验 thread 存在、属当前 user、`kind='inline'`
2. 写入 `messages` 1 行（role=user, content=text；首轮 `meta.context_snapshot=<system snapshot>`，第 2 轮起 `meta.context_snapshot_ref=<system_message_id>`）
3. 写入 `thread_events` 3 行：`message.start / content.delta text / message.end`
4. 读取近 10 轮 inline history + context_snapshot → 组装 prompt → `background_tasks.submit(run_inline_streaming_turn)`
5. 返回 200

流式 assistant message 通过 `GET /threads/{id}/stream` 的既有 SSE 通道自然推出去。

**错误码：**

| HTTP | code | 触发 |
|------|------|------|
| 404 | `thread_not_found` | thread 不属当前 user |
| 409 | `thread_kind_invalid` | 非 inline thread |
| 409 | `inline_turn_in_progress` | 该 thread 存在未完成 turn（后端以最新非 system Message 判定：最新为 user，或最新 assistant 缺少对应 `message.end`） |
| 422 | `empty_content` | `text.strip() == ''` |
| 422 | `content_too_long` | 用户输入 > 2000 字符 |
| 400 | `invalid_request` | content 形态不合规 |

幂等：基于 `idempotency_keys` 表（Slice 1 建表）+ `(user_id, key, action)` 约束；`action` 固定 `"inline_thread.post_user_message"`；同 key 重复 POST 返缓存 body、不重复 kick 流式任务。

### 4.4 `cards/action` 新 action

| card_type | action_id | handler | 效果 |
|-----------|-----------|---------|------|
| `practice_question` | `ask_agent` | server | 创建/复用 inline thread，返回 `{thread_id}` |
| `review_question` | `ask_agent` | server | 同上 |

response_result：

```json
{"thread_id": "019517-..."}
```

前端拿到后 `router.push('/agent/inline/'+thread_id)`。

---

## 5. Inline Thread 生命周期

### 5.1 约束

| 约束 | 说明 |
|------|------|
| `threads.kind='inline'` | Slice 1 建表时已在 allowlist |
| `parent_thread_id` 必填 | 指向同 user 的 `kind='practice'` 或 `kind='review'` thread |
| 每 card 至多 1 条 inline thread | 应用层 `with_for_update` 锁 parent + 遍历 parent 下 `kind='inline'` 子 thread 的隐藏 system Message，按 `meta.context_snapshot.card_id` 归类 |
| 关闭不删 | 用户重新点击 "问 Agent" 回到同一 inline thread，历史可见（SSE 续播） |

### 5.2 `create_or_get_inline_thread` 流程

1. 从 handler `context` 拿 `parent_thread_id`（= 题卡所在 practice/review thread）与 `card_id`、`card`。
2. `with_for_update` 锁 parent thread。
3. 查 parent 的子 thread：`SELECT id FROM threads WHERE parent_thread_id=<parent> AND kind='inline'`；对每条子 thread 查其隐藏 system Message 的 `meta.context_snapshot.card_id`——命中则返回。
4. 未命中 → 新建 `Thread(kind='inline', parent_thread_id=parent.id, title=<question.title[:40]>)`；同事务写入 1 条 `Message(role='system', content=[], meta.context_snapshot=<snapshot>)`。
5. 返回 thread。

**备注：** system Message 只持久化 snapshot，不写 `ThreadEvent`；inline thread 首次打开时 SSE `build_thread_stream` 走 `kind='inline'` 分支——**直接轮询已有事件**（此时为空），客户端显示空对话框等待用户输入。

### 5.3 `build_thread_stream` 分派扩展

```python
if last_event_id is None:
    if thread.kind == "home":
        ensure_initial_home_messages(db, thread=thread)
    elif thread.kind == "practice":
        ensure_initial_practice_thread_messages(db, thread=thread)
    elif thread.kind == "review":
        ensure_initial_review_thread_messages(db, thread=thread)
    # inline: 无 initial messages；等用户 POST /messages
```

### 5.4 流式 turn 生命周期

一轮 "用户问 → LLM 回" 的完整序列（单位：async 任务 + 同步写 DB）：

```
[T0] HTTP sync  : POST /threads/{id}/messages
                  → INSERT user Message(role='user', content=[{text}],
                                        meta=<首轮 context_snapshot；第 2 轮起 context_snapshot_ref>)
                  → INSERT 3 ThreadEvents with message_id=user_msg.id:
                        message.start / content.delta(type='text',text_delta=<全文>) / message.end
                  → background_tasks.submit(run_inline_streaming_turn)
                  → 200 {message_id, thread_id}

[T1] async task : run_inline_streaming_turn:
                  → 查 context + 近 10 轮 history → build_prompt_messages
                  → INSERT assistant Message(role='assistant', content=[],
                                              meta={prompt_version:'1.0', model:'deepseek-chat',
                                                    context_snapshot_ref:<user_msg.id>})
                        ← 先占位；content 在末尾 UPDATE。此步骤保证后续 ThreadEvent.message_id FK 成立
                  → INSERT ThreadEvent(message.start, message_id=assistant_msg.id)
                  → httpx.AsyncClient.stream("POST", /v1/chat/completions, json={..., stream:true})
                  → 循环读 DeepSeek 的 SSE chunks
                  → 每 flush_interval/flush_min_chars 合并为 1 条 INSERT ThreadEvent(content.delta text_delta)
                  → LLM 发 finish_reason=stop 后:
                        INSERT ThreadEvent(content.delta followup_actions)
                        UPDATE assistant Message SET
                               content = [{type:'text', text: full_text}],
                               meta = meta || {token_usage, latency_ms}
                        INSERT ThreadEvent(message.end stop_reason='complete')
                        INSERT LearningActivity(type='concept_explained', ref_type='concept_explanation',
                                                ref_id=str(assistant_msg.id), duration_ms=latency_ms,
                                                alignment='unaligned')  # 与 UPDATE/message.end 同事务 commit
                  → 错误路径: INSERT ThreadEvent(error) + INSERT ThreadEvent(message.end stop_reason='llm_error')
                              UPDATE assistant Message SET content = [{type:'text', text: partial_text}]
                              （保留已流式片段，不写 LearningActivity）
```

每个 ThreadEvent 写入后立即 `db.commit()`，以便 `iter_thread_stream` 的下一轮 poll 读到。

### 5.5 并发与 inline_turn_in_progress 判定

客户端理论上在流式过程中不能再 POST 新 user message（前端 composer 会 disable）。服务端再加一道应用层兜底：

```python
def _has_in_progress_turn(db, *, thread_id) -> bool:
    # 以最新非 system Message 为准：
    # - 最新是 user：说明 assistant 尚未开始或尚未完成，阻止下一轮
    # - 最新是 assistant：没有对应 message.end 时阻止下一轮
    latest = db.scalar(
        select(Message).where(
            Message.thread_id == thread_id,
            Message.role.in_(("user", "assistant")),
        ).order_by(Message.created_at.desc(), Message.id.desc()).limit(1)
    )
    if latest is None:
        return False
    if latest.role == "user":
        return True
    end_event = db.scalar(
        select(ThreadEvent).where(
            ThreadEvent.thread_id == thread_id,
            ThreadEvent.message_id == latest.id,
            ThreadEvent.event_name == "message.end",
        ).limit(1)
    )
    return end_event is None
```

---

## 6. Prompt 组装

### 6.1 `prompts/concept_explain.md`

frontmatter：

```yaml
---
version: 1.0
description: Inline Q&A over a specific 408 practice/review question context
---
```

system prompt 模板（body，精简）：

```
你是一名 408 考研科目（数据结构 / 计算机组成原理 / 操作系统 / 计算机网络）的学习 Agent。
紧扣下方提供的题目上下文回答用户追问。

规则：
1. 只回答 408 考研四门核心课程相关的问题，遇到其他话题礼貌回复 "这个我暂时不帮看，回到 408 的问题我更靠谱"。
2. 不知道就直说不知道，不要编造。
3. 回答使用 Markdown；公式用 LaTeX（行内 $…$，独立 $$…$$）；代码用围栏代码块。
4. 默认中文回答；用户用英文提问时使用英文。
5. 回答时可以引用题目原文，但不要整段复制解析；结合用户的作答情况解释。

[当前题目上下文]
- 题 ID: {question_uid}
- 科目: {section}
- 题干: {stem_truncated}
- 选项: {options_compact}
- 正确答案: {correct_answer}
- 用户已选: {user_answer}（{correct_text}）
- 涉及知识点: {point_ids}
- 解析摘要: {analysis_truncated}
{review_block?}

[会话说明]
接下来的消息是用户对这道题的追问，请聚焦在这道题与相关知识点上。
```

`{review_block?}` 仅当 `source='review'` 时注入：

```
- 这道题在错题本中：累计复习 {review_count} 次，连续答对 {consecutive_correct} 次。
- 上次错在：{previous_answer_snapshot.selected} 于 {previous_answer_snapshot.submitted_at}。
```

### 6.2 `ContextSnapshot` 结构（`messages.meta.context_snapshot`）

```python
class ContextSnapshot(BaseModel):
    source: Literal["practice", "review"]
    card_id: str                           # 题卡 card_id（去重键）
    parent_thread_id: str                  # practice / review thread id
    question_uid: str
    exam_code: str
    section: str
    stem: str                              # ≤ 500 字符
    options: list[dict]                    # [{key, text}]
    correct_answer: str
    user_answer: str
    is_correct: bool
    point_ids: list[str]
    analysis: str | None                   # ≤ 500 字符
    # review 专属
    wrong_book_item_id: int | None = None
    review_count: int | None = None
    consecutive_correct: int | None = None
    previous_answer_snapshot: dict | None = None
```

### 6.3 Prompt 消息序列

组装时：

```
[
  {"role":"system", "content": render(prompt_body, context_snapshot)},
  # 近 10 轮 inline history:
  {"role":"user", "content": "..."},
  {"role":"assistant", "content": "..."},
  ...
  # 本轮用户新消息:
  {"role":"user", "content": "..."},
]
```

窗口溢出时从旧到新逐条丢弃，直到 `<= 10 轮 user+assistant`（即 ≤ 20 条非 system 消息）。

---

## 7. Handler / Service 实现

### 7.1 `practice_question.ask_agent` / `review_question.ask_agent`

```python
class PracticeQuestionAskAgentHandler(CardActionHandler):
    card_type = "practice_question"
    action_id = "ask_agent"
    allowed_states = {"submitted"}

    def handle(self, db, *, context, payload):
        if settings.agent_force_action_error == "practice_question.ask_agent":
            raise RuntimeError("forced practice_question.ask_agent error")
        thread = create_or_get_inline_thread(
            db,
            user_id=context.user_id,
            parent_thread_id=context.thread_id,   # 新增字段，见 §0 + §2
            card_id=context.card_id,
            card=context.card,
            source="practice",
        )
        return HandlerResult(
            response_result={"thread_id": str(thread.id)},
            card_patch=None,
            idempotency_action="practice_question.ask_agent",
        )
```

Review 版同理，`source="review"` 并额外从 `wrong_book_items` 补 review_count / consecutive_correct / previous_answer_snapshot。

两 handler 的 `allowed_states={"submitted"}`：pre-submit 卡不允许问 —— 保障用户先思考后求助。

### 7.2 `inline_service.create_or_get_inline_thread`

```python
def create_or_get_inline_thread(db, *, user_id, parent_thread_id, card_id, card, source):
    parent = db.scalar(
        select(Thread).where(
            Thread.id == parent_thread_id,
            Thread.user_id == user_id,
            Thread.kind.in_(("practice", "review")),
        ).with_for_update()
    )
    if parent is None:
        raise _error(404, "parent_thread_not_found", "父会话不存在")

    existing = _find_inline_thread_for_card(db, parent_thread_id=parent.id, card_id=card_id)
    if existing is not None:
        return existing

    snapshot = build_context_snapshot(db, user_id=user_id, card=card, source=source,
                                      parent_thread_id=parent.id)
    title = _truncate(snapshot.stem, 40)
    thread = Thread(user_id=user_id, kind="inline", parent_thread_id=parent.id, title=title)
    db.add(thread)
    db.flush()

    # 快照以 role='system' Message 持久化（无需改 schema、重启可恢复；前端按 role 过滤不渲染给用户）
    db.add(Message(
        thread_id=thread.id,
        role="system",
        content=[],
        meta={"context_snapshot": snapshot.model_dump(mode="json")},
    ))
    db.commit()
    return thread
```

**快照持久化取舍：** snapshot 在创建 inline thread 的同一事务里写成 1 条 `role='system'` Message（`content=[]`、`meta.context_snapshot=...`）。这样重启也不丢、不用改 schema、也不需要额外的 `pending_snapshot` 缓存表。Slice 1–5 的 `messages.role` 无 CHECK，可直接使用 `system`；D1 协议枚举本就允许 `system`。**此 system message 是后续 `_find_inline_thread_for_card`（§7.3）的唯一查 card_id 路径，属于 load-bearing —— 若未来给 `messages.role` 加 CHECK，必须把 `system` 放入 allowlist，否则 Slice 6 断路**（§13 R-system-role）。

### 7.3 `_find_inline_thread_for_card`

```python
def _find_inline_thread_for_card(db, *, parent_thread_id, card_id):
    # 近似：对 parent 的每个 inline 子 thread，读其 role='system' 首 message 的 meta.context_snapshot.card_id
    candidates = db.scalars(
        select(Thread).where(
            Thread.parent_thread_id == parent_thread_id,
            Thread.kind == "inline",
        )
    ).all()
    for thread in candidates:
        row = db.scalar(
            select(Message).where(
                Message.thread_id == thread.id,
                Message.role == "system",
            ).order_by(Message.created_at.asc()).limit(1)
        )
        if row and (row.meta or {}).get("context_snapshot", {}).get("card_id") == str(card_id):
            return thread
    return None
```

候选集通常 ≤ 10（一个练习 thread 最多 10 道题），全扫可接受；未来若 inline 开放到其它卡再加索引。

### 7.4 `POST /threads/{id}/messages` 后端

```python
class InlineMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    role: Literal["user"] = "user"
    content: list[dict]                    # 形如 [{"type":"text","text":"..."}]
    idempotency_key: UUID | None = None

@router.post("/threads/{thread_id}/messages")
def post_inline_message(thread_id: UUID, payload: InlineMessageRequest = Body(),
                        idempotency_header: str | None = Header(default=None, alias="Idempotency-Key"),
                        current_user=Depends(get_current_user), db=Depends(get_db)):
    key = idempotency_header or (str(payload.idempotency_key) if payload.idempotency_key else None)
    cached = maybe_return_idempotent(db, user_id=current_user.user_id, key=key,
                                     action="inline_thread.post_user_message")
    if cached is not None:
        return cached

    thread = db.scalar(select(Thread).where(Thread.id == thread_id,
                                            Thread.user_id == current_user.user_id).with_for_update())
    if thread is None:
        raise _error(404, "thread_not_found", "会话不存在")
    if thread.kind != "inline":
        raise _error(409, "thread_kind_invalid", "当前会话不支持自由追问")
    if _has_in_progress_turn(db, thread_id=thread.id):
        raise _error(409, "inline_turn_in_progress", "上一轮回复尚未结束")

    text = _extract_text(payload.content)  # 422 empty_content / content_too_long 校验

    context_snapshot = load_context_snapshot(db, thread_id=thread.id)
    user_msg = _write_user_message(db, thread=thread, text=text, context_snapshot=context_snapshot)
    cache_idempotent(db, user_id=current_user.user_id, key=key,
                     action="inline_thread.post_user_message",
                     response={"message_id": str(user_msg.id), "thread_id": str(thread.id)})
    db.commit()

    background_tasks.submit(lambda: run_inline_streaming_turn(thread_id=thread.id,
                                                              user_id=current_user.user_id,
                                                              user_message_id=user_msg.id))
    return {"message_id": str(user_msg.id), "thread_id": str(thread.id)}
```

### 7.5 `run_inline_streaming_turn`

```python
async def run_inline_streaming_turn(*, thread_id, user_id, user_message_id):
    with SessionLocal() as db:
        context_snapshot, history = _load_prompt_inputs(db, thread_id=thread_id, user_id=user_id)
        messages = build_prompt_messages(context_snapshot, history)

    assistant_msg_id = _create_assistant_placeholder(
        thread_id=thread_id,
        user_id=user_id,
        user_message_id=user_message_id,
    )

    accumulator = _TextAccumulator(min_chars=settings.inline_stream_flush_min_chars,
                                   max_ms=settings.inline_stream_flush_interval_ms)
    started_at = perf_counter()
    usage = {"prompt": 0, "completion": 0}
    try:
        async for chunk in stream_chat_completion(messages=messages,
                                                  timeout=settings.inline_llm_timeout_seconds,
                                                  idle_timeout=settings.inline_llm_stream_idle_seconds):
            if chunk.text_delta:
                to_flush = accumulator.feed(chunk.text_delta)
                if to_flush:
                    _flush_text_delta(thread_id, to_flush)
            if chunk.usage:
                usage = chunk.usage
        tail = accumulator.drain()
        if tail:
            _flush_text_delta(thread_id, tail)

        full_text = accumulator.total_text()
        followup_actions = _build_followup_actions(context_snapshot.source)
        _emit_followup_actions(thread_id, followup_actions)
        _finalize_assistant_message(thread_id, user_id, assistant_msg_id,
                                    full_text, usage, latency_ms=_ms(started_at))
    except DeepSeekError as exc:
        _finalize_assistant_error(thread_id, assistant_msg_id, accumulator.total_text(),
                                  code=exc.code, message_text=exc.message,
                                  stop_reason="llm_error", retriable=False)
    except asyncio.TimeoutError:
        _finalize_assistant_error(thread_id, assistant_msg_id, accumulator.total_text(),
                                  code="idle_timeout", message_text="LLM 响应中断",
                                  stop_reason="idle_timeout", retriable=True)
```

每次 `_flush_text_delta` / `_emit_*` 都独立开 `SessionLocal()`、写事件、`commit()`、close。

### 7.6 `services/deepseek.py` 新增 `stream_chat_completion`

```python
@dataclass
class StreamChunk:
    text_delta: str = ""
    usage: dict | None = None
    finish_reason: str | None = None

async def stream_chat_completion(*, messages, timeout, idle_timeout):
    api_key = settings.deepseek_api_key.strip()
    if not api_key:
        raise DeepSeekError("missing_api_key", "DEEPSEEK_API_KEY 为空")
    url = f"{settings.deepseek_base_url.rstrip('/')}/v1/chat/completions"
    body = {"model": settings.deepseek_model, "messages": messages,
            "temperature": 0.3, "stream": True}
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}

    async with httpx.AsyncClient(timeout=httpx.Timeout(timeout, read=idle_timeout)) as client:
        async with client.stream("POST", url, json=body, headers=headers) as resp:
            if resp.status_code != 200:
                await resp.aread()
                raise DeepSeekError(f"http_{resp.status_code}", f"DeepSeek 请求失败 {resp.status_code}")
            async for raw_line in resp.aiter_lines():
                if not raw_line or not raw_line.startswith("data:"):
                    continue
                data = raw_line[5:].strip()
                if data == "[DONE]":
                    return
                try:
                    obj = json.loads(data)
                except json.JSONDecodeError:
                    continue
                delta = obj.get("choices", [{}])[0].get("delta", {}).get("content") or ""
                usage = obj.get("usage")
                finish_reason = obj.get("choices", [{}])[0].get("finish_reason")
                if delta or usage or finish_reason:
                    yield StreamChunk(text_delta=delta, usage=usage, finish_reason=finish_reason)
```

### 7.7 Followup actions 模板（S6-F 渲染用硬编码）

```python
FOLLOWUP_ACTIONS = {
    "practice": [
        {"action_id":"view_analysis","label":"看详细解析","enabled":False,"reason":"即将上线"},
        {"action_id":"similar_practice","label":"就这个知识点刷 3 题","enabled":False,"reason":"即将上线"},
        {"action_id":"add_to_wrong_book","label":"加入错题本","enabled":False,"reason":"即将上线"},
        {"action_id":"copy_answer","label":"复制回答","enabled":True,"handler":"client"},
        {"action_id":"close_inline","label":"返回题目","enabled":True,"handler":"client"},
    ],
    "review": [
        {"action_id":"retry_question","label":"再试一次","enabled":False,"reason":"即将上线"},
        {"action_id":"mark_mastered","label":"标记已掌握","enabled":False,"reason":"即将上线"},
        {"action_id":"view_analysis","label":"看详细解析","enabled":False,"reason":"即将上线"},
        {"action_id":"copy_answer","label":"复制回答","enabled":True,"handler":"client"},
        {"action_id":"close_inline","label":"返回题目","enabled":True,"handler":"client"},
    ],
}
```

### 7.8 `write_concept_explained_activity`

```python
def _write_concept_explained_activity(*, user_id, assistant_msg_id, latency_ms):
    with SessionLocal() as db:
        db.add(LearningActivity(
            user_id=user_id,
            type="concept_explained",
            ref_type="concept_explanation",
            ref_id=str(assistant_msg_id),
            duration_ms=int(latency_ms),
            alignment="unaligned",
            occurred_at=datetime.now(UTC),
        ))
        db.commit()
```

---

## 8. 前端架构

### 8.1 目录扩展

```
apps/web/src/
├── components/agent/
│   ├── cards/
│   │   ├── PracticeQuestionCard.vue    ← 改：submitted 态添加 "问 Agent" 按钮
│   │   └── ReviewQuestionCard.vue      ← 改：同上
│   └── parts/
│       ├── MarkdownPart.vue            ← 新：markdown-it + KaTeX
│       └── FollowupActionsBar.vue      ← 新：纯渲染按钮
├── views/
│   └── AgentInlineView.vue             ← 新
├── stores/
│   └── useAgentInlineStore.js          ← 新
├── composables/agent/
│   └── useAgentInlinePage.js           ← 新（SSE 订阅 + 文本增量拼接）
├── services/
│   └── agentInlineClient.js            ← 新（POST /threads/{id}/messages）
└── router/index.js                     ← 改：+ /agent/inline/:threadId
```

### 8.2 PracticeQuestionCard / ReviewQuestionCard 改动

submitted 态底部追加：

```
[问 Agent]   ← 点击：postAction({card_id, action_id:'ask_agent', payload:{}, idempotency_key})
              → 读 response_result.thread_id
              → router.push('/agent/inline/'+thread_id)
```

pre-submit / active 态不出现按钮。

### 8.3 `AgentInlineView.vue` 骨架

- 顶部：父题干摘要 bar（从 SSE 首条 `system` message 的 context_snapshot 读取）+ "← 返回题目" 按钮
- 中部：消息列表
  - user message：右对齐纯文本
  - assistant message：左对齐，`MarkdownPart` 渲染；流式过程中持续 `text += text_delta` 并 throttled 触发 markdown 重编译（`requestAnimationFrame` 合并）
  - `followup_actions` payload：渲染为按钮条（`FollowupActionsBar`）
  - `error` payload：红色提示 + 重试按钮（点击 `router.go(0)` 刷新上次用户输入；MVP 不做后端重试）
- 底部：textarea composer + 发送按钮
  - 发送条件：文本非空、无 in-progress turn
  - in-progress 期间 composer 禁用，按钮显示 "等待回复…"

### 8.4 `useAgentInlineStore.js`

- 形态复制 `useAgentPracticeStore.js`，核心差异：
  - `messages: Map<message_id, {role, parts: [{type, text|actions}]}>`（保序）
  - `appendTextDelta(messageId, delta)` 累加并触发 reactive
  - `appendFollowupActions(messageId, actions)` 追到 parts
  - `finalize(messageId, stopReason)`
  - `hasInProgressTurn` computed

### 8.5 `useAgentInlinePage.js`

- `onMounted` 建 SSE（复用 `agentSseClient`）
- 消息事件路由：
  - `message.start role=user` → 建 user message entry
  - `message.start role=assistant` → 建 assistant entry + `hasInProgressTurn=true`
  - `content.delta type=text` → `appendTextDelta`
  - `content.delta type=followup_actions` → `appendFollowupActions`
  - `message.end` → `finalize(stopReason)` → `hasInProgressTurn=false`
  - `error` → 附加 error part
- `send(text)`：`agentInlineClient.postMessage({thread_id, text, idempotency_key})`；乐观在本地先渲染 user message，等 SSE 回推覆盖（以 server 为准，按 message_id 合并）

### 8.6 Markdown + KaTeX

依赖（全部已在 [apps/web/package.json](../../../../apps/web/package.json) 中，Slice 6 **不新增 npm 依赖**）：`markdown-it@^14.1.1`、`markdown-it-texmath@^1.0.0`、`katex@^0.16.33`、`dompurify@^3.3.1`。`MarkdownPart.vue` 组合方式：`markdown-it` 启用 `html:false / linkify:true`，挂 `markdown-it-texmath` 并喂 `katex`，输出前再过 `dompurify.sanitize`。

渲染策略：

- `MarkdownPart.vue` 接 `text` prop，内部用 `markdown-it` + KaTeX 扩展，`v-html` 输出（HTML sanitize 由 markdown-it 默认开启）
- 流式期间每次 `text` 变化 throttle 重新渲染（16ms window），避免每字符重新 parse 导致卡顿

### 8.7 Router

```js
{
  path: '/agent/inline/:threadId',
  name: 'AgentInline',
  component: () => import('@/views/AgentInlineView.vue'),
  meta: { requiresAuth: true },
}
```

### 8.8 `agentInlineClient.js`

```js
export async function postInlineMessage({ threadId, text, idempotencyKey }) {
  return apiClient.post(`/api/agent/v1/threads/${threadId}/messages`, {
    role: 'user',
    content: [{ type: 'text', text }],
    idempotency_key: idempotencyKey,
  }, { headers: { 'Idempotency-Key': idempotencyKey } })
}
```

---

## 9. 配置新增

`apps/agent/.env.example`：

```bash
# Slice 6: inline 配置
INLINE_MAX_TURNS_WINDOW=10
INLINE_STREAM_FLUSH_INTERVAL_MS=100
INLINE_STREAM_FLUSH_MIN_CHARS=16
INLINE_LLM_TIMEOUT_SECONDS=60
INLINE_LLM_STREAM_IDLE_SECONDS=30
INLINE_CONTEXT_STEM_MAX_CHARS=500
INLINE_CONTEXT_ANALYSIS_MAX_CHARS=500

# AGENT_FORCE_ACTION_ERROR 新增可选值（沿用 <card_type>.<action_id> 约定，仅覆盖 handler 同步路径）：
#   - practice_question.ask_agent
#   - review_question.ask_agent

# 独立开关：强制 inline 流式后台任务 emit error（路径不经过 handler，故不合并进 AGENT_FORCE_ACTION_ERROR）
AGENT_FORCE_INLINE_STREAM_ERROR=
```

`app/core/config.py` 新增字段：

```python
inline_max_turns_window: int = 10
inline_stream_flush_interval_ms: int = 100
inline_stream_flush_min_chars: int = 16
inline_llm_timeout_seconds: int = 60
inline_llm_stream_idle_seconds: int = 30
inline_context_stem_max_chars: int = 500
inline_context_analysis_max_chars: int = 500
agent_force_inline_stream_error: bool = False
```

---

## 10. 文件清单

### apps/agent

| 文件 | 作用 | 新/改 |
|------|------|-------|
| `app/prompts/concept_explain.md` | System prompt 模板（version 1.0） | 新 |
| `app/services/deepseek.py` | `stream_chat_completion` + `StreamChunk` | 改 |
| `app/services/inline_service.py` | 创建 inline thread、prompt 组装、流式 turn、followup、concept_explained activity | 新 |
| `app/services/handlers/base.py` | `CardActionContext` 补 `thread_id: UUID` 字段 | 改 |
| `app/services/card_service.py` | `execute_card_action` 把 `located.message.thread_id` 传入 `CardActionContext` | 改 |
| `app/services/handlers/practice_question.py` | 增 `PracticeQuestionAskAgentHandler` | 改 |
| `app/services/handlers/review_question.py` | 增 `ReviewQuestionAskAgentHandler` | 改 |
| `app/services/handlers/__init__.py` | 注册 2 个新 handler | 改 |
| `app/cards/practice_question.py` | submitted 态 `actions` 追加 `ask_agent` | 改 |
| `app/cards/review_question.py` | 同上 | 改 |
| `app/services/thread_service.py` | `build_thread_stream` 对 `kind='inline'` no-op initial messages；**`create_or_get_thread` 白名单不动** | 改 |
| `app/api/v1/threads.py` | 新增 `POST /threads/{thread_id}/messages`；**`ThreadCreateRequest.kind` 白名单不动** | 改 |
| `app/core/config.py` | +8 字段（7 × inline_* + `agent_force_inline_stream_error`） | 改 |
| `tests/test_inline_slice6.py` | 入口 / inline 创建复用 / POST messages / 流式 chunk 聚合 / 超长裁剪 / followup / concept_explained 落库 / timeout 分支 / idempotency / in-progress 冲突 | 新 |
| `tests/test_schema_bootstrap.py` | 断言 alembic head 仍 = `0005_slice5_review`（Slice 6 不新增迁移） | 改 |

### apps/web

| 文件 | 作用 | 新/改 |
|------|------|-------|
| `src/components/agent/cards/PracticeQuestionCard.vue` | submitted 态挂 "问 Agent" 按钮 | 改 |
| `src/components/agent/cards/ReviewQuestionCard.vue` | 同上 | 改 |
| `src/components/agent/parts/MarkdownPart.vue` | markdown-it + KaTeX 渲染 | 新 |
| `src/components/agent/parts/FollowupActionsBar.vue` | 按钮条纯渲染 | 新 |
| `src/views/AgentInlineView.vue` | 容器页 | 新 |
| `src/stores/useAgentInlineStore.js` | 消息状态 | 新 |
| `src/composables/agent/useAgentInlinePage.js` | SSE 接入 + text_delta 累加 | 新 |
| `src/services/agentInlineClient.js` | POST `/threads/{id}/messages` | 新 |
| `src/router/index.js` | +1 路由 | 改 |

### apps/api

无改动。

合计：后端约 2 新文件 + 11 改文件；前端约 6 新文件 + 3 改文件；npm 依赖无增减；alembic revision 无新增。

### 不动

- Slice 1–5 其余所有文件（除上表列明的）
- `apps/agent/app/services/stream_service.py`（轮询模式能自然承载流式 ThreadEvent 增量）
- `apps/agent/app/services/practice_service.py` / `review_service.py`（inline 不反向影响 practice/review）

---

## 11. 提交序列

| 顺序 | commit message | 范围 |
|---:|---|---|
| 1 | `docs(kaoyan-agent): Slice 6 design` | 本文件；更新 `kaoyan_agent_slice_plan.md` 索引行 |
| 2 | `feat(agent): CardActionContext.thread_id + inline config knobs` | `CardActionContext.thread_id` + `card_service` 透传 + `config.py` +8 字段 + `.env.example` |
| 3 | `feat(agent): DeepSeek streaming client and prompt template` | `stream_chat_completion` + `concept_explain.md` + 单测（mock DeepSeek SSE） |
| 4 | `feat(agent): inline thread service and ask_agent handlers` | `inline_service.py`（含 `create_or_get_inline_thread` 写 system snapshot message）+ 2 个 handler + `thread_service.build_thread_stream` 对 inline no-op initial + card `actions` 追加 |
| 5 | `feat(agent): inline streaming turn endpoint` | `POST /threads/{id}/messages` + `run_inline_streaming_turn`（先占位 assistant Message 再推事件，末尾 UPDATE content）+ `LearningActivity` 落库 + 覆盖性测试 |
| 6 | `feat(web): inline view with markdown streaming` | 路由 / view / store / composable / client + MarkdownPart + FollowupActionsBar + 2 张题卡按钮改动 |
| 7 | （可选）`fix(*)` | 手测 bug 专项修 |

---

## 12. 验收脚本（PR merge gate）

| # | 操作 | 预期 |
|---|------|------|
| 0 | `cd apps/agent && alembic current` | head 仍为 `0005_slice5_review`；Slice 6 无 schema / alembic 变更 |
| 1 | Slice 5 已完成一次 practice，某题已 submitted；`/agent/practice/:id` F5 | submitted 卡底部出现 "问 Agent" 按钮；pre-submit 卡无此按钮 |
| 2 | 点 "问 Agent" | POST `/cards/action {action_id:'ask_agent'}` 返 `{thread_id}`；前端跳 `/agent/inline/<id>`；顶部 bar 显示原题前 40 字；消息区空 |
| 3 | 打字 "为什么选 A 是对的" → 发送 | POST `/threads/{id}/messages` 返 `{message_id, thread_id}`；SSE 立即推 user message 3 事件；<=1s 内推 assistant `message.start`；随后若干 `content.delta text_delta` 陆续到达，前端逐字追加；结束前收到 1 条 `content.delta followup_actions`（5 个按钮）；最后 `message.end stop_reason=complete` |
| 4 | 打开 DB 检查 | `messages` 多 3 行（system 快照 + user + assistant）；`thread_events` 含 `message.start/content.delta×N/message.end`；`learning_activities` 多 1 行（`type='concept_explained', ref_type='concept_explanation', ref_id=assistant_msg_id`） |
| 5 | 继续追问第 2 轮 | SSE 继续推；第 2 轮 user Message 只写 `context_snapshot_ref`，不重复写完整 snapshot；prompt 组装包含前轮 user+assistant；10 轮内全部保留 |
| 6 | F5 `/agent/inline/<id>` 页，或带 `Last-Event-ID` 断点重连 | 历史消息完整回放（user / assistant markdown / followup_actions）；断点后仅重放新事件；无重复 |
| 7 | 从同一题卡再次点 "问 Agent" | POST `ask_agent` 返同一 `thread_id`（复用）；跳回同一 inline view，历史保留 |
| 8 | 从**不同题卡**点 "问 Agent" | POST `ask_agent` 返新 `thread_id`；新 inline view 为空 |
| 9 | 流式过程中再次 POST `/messages` | 409 `inline_turn_in_progress`；前端 composer 本应禁用，额外防护成立 |
| 10 | 同 `Idempotency-Key` 重复 POST `/messages` | 200 + 缓存响应；assistant 不重新跑 |
| 11 | `AGENT_FORCE_INLINE_STREAM_ERROR=true` | 后台任务 emit `error` + `message.end stop_reason=llm_error`；assistant Message `content` UPDATE 为 partial text；前端显示红条；历史 partial text 保留；`learning_activities` **不写入**本轮 |
| 12 | 其他 user curl POST `/threads/{other_user_inline_id}/messages` | 404 `thread_not_found` |
| 13 | review 场景：从某错题复习题卡 submitted 点 "问 Agent" | inline thread 的 system message `context_snapshot.source='review'`、带 `wrong_book_item_id / review_count / consecutive_correct / previous_answer_snapshot`；prompt 含 review_block；followup_actions 使用 review 模板 |
| 14 | `pytest apps/agent/tests -q` + `cd apps/web && npm run test:unit && npm run build` | 全绿；Slice 1–5 无回归；前端 inline store / followup actions / 题卡入口 / idempotency key 有单测 |

---

## 13. 已知风险 & 决策

| 风险 | 缓解 |
|------|------|
| `ThreadEvent` 数量在长回答下暴涨（如 800 字 / 16 字 flush = 50 rows）× 上万用户 | 接受：MVP 单 inline thread 上限 ~10 轮 × 50 rows = 500 rows；`thread_events` 有 `(thread_id, seq)` 索引，查询性能可控；清理策略延后（与 orphan 清理一起） |
| DeepSeek SSE 格式与 OpenAI 不完全一致（`usage` 通常只在最末 chunk 给） | `stream_chat_completion` 对 `usage=None` 容忍；最终若未拿到 usage 则写入 `{prompt:0, completion:0}`，埋点以 latency 为准 |
| 后台线程无法访问 FastAPI Depends | `run_inline_streaming_turn` 自己 `SessionLocal()`，不依赖 request scope；每次写事件单独 commit |
| 用户第二轮追问时，第一轮 assistant 尚未 `message.end`（极端并发）| §5.5 应用层 `_has_in_progress_turn` 返 409；前端 composer 期间禁用 |
| Markdown `v-html` 注入风险 | `markdown-it` 默认开启 html escape；`html:false`；`linkify:true`；禁用 iframe/script；KaTeX 默认 safe mode |
| KaTeX 流式 re-render 性能 | 用 `requestAnimationFrame` throttle；独立 `v-memo` 在按 message_id 组件化时会自动缓存；MVP 按简单 watch 处理 |
| DeepSeek 流式 API 鉴权失败（`401`）| `stream_chat_completion` 检测到 status!=200 立即 raise `DeepSeekError("http_401", ...)` → `error` 事件；不泄漏 API key |
| 用户关闭浏览器，流式任务仍在后台烧 token | 后台任务到 `message.end` 自然结束；无提前中止通道（MVP 可接受；后续加 cancel 表或 Redis PubSub） |
| `system` role 的 `context_snapshot` message 被 `messages.role` 潜在 CHECK 拒绝 | 当前表无 CHECK（Slice 1 未加），且 D1 协议 role 枚举包含 `system`；若未来加 CHECK 必须把 `system` 放入 allowlist |
| 前端 `composer` 在 SSE 断线时卡在 "等待回复" | 连接重连后以 server `message.end` 为真；本地 watchdog 超时 90s 自动解锁并提示 "回复未完成，可能已中断" |
| `prompts/concept_explain.md` 文案与 408 范围表述需回归 | 首个 commit 单独评审 prompt；frontmatter 版本已带，修改必升版本号 |
| DeepSeek 成本（inline 无限追问） | MVP 无限流；埋点 `token_usage` 进 `messages.meta`；后续做 per-user daily quota |

---

## 14. Slice 6 明确不做

| 功能 | 延后 |
|------|-----|
| 首页 `@` 提问 / `/` 指令 | Journey #12 MVP |
| 网课分屏 inline（Journey #3）| 浏览器插件 track 起来后 |
| 讲义/PDF 右侧提问（v1.1） | v1.1 |
| Tool-calling（`get_today_plan / search_questions_by_point / fetch_concept_explanation / commit_question_attempt / …`）| Journey #12 或独立 tool-calling slice |
| 👍👎 反馈埋点 | Journey #7 补丁 slice |
| `view_analysis / add_to_wrong_book / mark_mastered / retry_question / similar_practice` 真 handler | Journey #7 补丁 slice / 独立 issue |
| inline 内启动 practice / review | 延后（会造成嵌套会话状态机） |
| inline 跨 thread 记忆 / 长记忆 / pgvector | v1.1 |
| 回答溯源（LLM 自述依据）| v1.1 |
| 多 inline thread 并行（同 user 多题同时问）| 延后 |
| inline thread 标题 LLM 异步生成 | 延后（沿用题干前 40 字） |
| 图片 / 音频输入 | 延后 |
| `markdown-it` 自定义插件（题干高亮、公式编号） | v1.1 |
| 语音朗读 / TTS | v1.1 |
| DeepSeek quota / rate limit 可视化 | Observability slice |

---

## 15. PR 描述模板

```
## Summary

Walking Skeleton Slice 6 (Web-first): Inline Concept Explainer (Journey #7 MVP)
— from a submitted practice_question or review_question card, open an inline thread,
free-chat with DeepSeek over the anchored question context (真流式 content.delta),
Markdown + KaTeX rendered, up to 10-turn rolling window, each answer persisted
with a LearningActivity(type='concept_explained').

apps/agent:
- No new Alembic revision; schema no-op (threads.kind='inline' in allowlist since 0001_initial;
  learning_activities.type='concept_explained' + ref_type='concept_explanation' in allowlist
  since 0002_slice2_card_round_trip). alembic_version stays at 0005_slice5_review.
- CardActionContext gains thread_id: UUID; card_service.execute_card_action threads through
  located.message.thread_id (needed so ask_agent handlers can reach the parent practice/review thread)
- deepseek.py: new async stream_chat_completion consuming DeepSeek OpenAI-compatible SSE
- prompts/concept_explain.md: system prompt (version 1.0) with practice/review branches
- inline_service.py: create_or_get_inline_thread (with_for_update on parent, one-per-card),
  context snapshot persisted as a role='system' Message on thread init,
  run_inline_streaming_turn: INSERT placeholder assistant Message first, then emit
  message.start / content.delta×N / followup_actions / message.end (FK-safe order),
  UPDATE assistant Message.content at end, write LearningActivity(type='concept_explained')
- Two new handlers: practice_question.ask_agent / review_question.ask_agent (submitted-only)
- Two cards updated: submitted-state actions gains "问 Agent"
- thread_service.build_thread_stream no-ops initial messages for kind='inline';
  create_or_get_thread stays closed to 'inline' (inline thread is only created via handler path)
- api/v1/threads.py: new POST /threads/{id}/messages with Idempotency-Key, 409 inline_turn_in_progress guard;
  ThreadCreateRequest.kind allowlist unchanged

apps/web:
- New /agent/inline/:threadId route + AgentInlineView + useAgentInlineStore + useAgentInlinePage + agentInlineClient
- MarkdownPart.vue (markdown-it + KaTeX; throttled re-render during streaming)
- FollowupActionsBar.vue (hardcoded button templates; copy_answer + close_inline are live, rest render as "即将上线")
- PracticeQuestionCard / ReviewQuestionCard: ask_agent button in submitted state

## Test plan
- [ ] alembic current → still 0005_slice5_review; no schema diff
- [ ] pytest apps/agent/tests -q green (new test_inline_slice6.py + existing slice 1–5 regressions)
- [ ] From submitted practice card, click "问 Agent" → inline view opens, empty
- [ ] Send a question → assistant streams in; content.delta text_delta chunks visible; followup_actions render at end
- [ ] messages has 3 rows (system snapshot + user + assistant); learning_activities gains 1 row
- [ ] Refresh inline view → full replay, no duplicates
- [ ] Second question in same inline → 10-turn window maintained; prompt includes previous turns
- [ ] Re-click "问 Agent" on same card → returns same thread; on different card → new thread
- [ ] Idempotency-Key replay on /messages → cached response, no new assistant turn
- [ ] AGENT_FORCE_INLINE_STREAM_ERROR=true → error event + message.end(stop_reason=llm_error); partial text preserved in assistant Message.content; no LearningActivity
- [ ] Other user's thread_id on /messages → 404
- [ ] Review card path: context_snapshot.source='review' with review_count/consecutive_correct/previous_answer_snapshot; review followup template used
- [ ] /agent home flow (Slice 1–5) unaffected

## Rollback

No migration to roll back (schema no-op). Revert this PR = full rollback:
existing cards simply stop exposing "问 Agent" button; registry gracefully ignores markdown parts;
CardActionContext.thread_id field vanishes with no in-flight consumer except the two new handlers.
```

---

## 16. 当前实现同步记录（2026-04-22）

### 16.1 已同步到代码的评审修正

| 项 | 当前状态 |
|---|---|
| S1 context_snapshot 冗余 | 已修：hidden system Message 保存权威 snapshot；首轮 user 复制完整 snapshot；第 2 轮起 user Message 与 `message.start.payload.meta` 只写 `context_snapshot_ref:<system_message_id>` |
| S2 前端零单测 | 已补：`useAgentInlineStore.spec.js`、`FollowupActionsBar.spec.js`、`PracticeQuestionCard.slice6.spec.js`、`agentInlineClient.spec.js` |
| S3 后端测试覆盖 | 已补：完整事件序列、10 轮滚动窗口裁剪、`Last-Event-ID` 断点重放、不同题卡生成不同 inline thread、snapshot 去冗余 |
| M1 截断符号 | 已修：超长文本截断使用 `…` |
| M2 prompt practice 空行 | 已修：`review_block` 前置换行并在渲染后 `.strip()` |
| M3 forced error 文本 | 已修：部分回答文本常量化为 `FORCED_INLINE_ERROR_PARTIAL_TEXT` |
| M5 idempotency key | 已修：无 `crypto.randomUUID()` 时退化生成 UUID-shaped key |

### 16.2 已确认但本 slice 暂不改

| 项 | 当前口径 |
|---|---|
| S4 空 inline thread 首屏上下文 | 保留现状：创建 thread 时写 system Message，但不写 seed ThreadEvent；首次进入若未发问，前端仍显示空态。后续可加 inline detail API 或 seed event |
| S5 进程崩溃后 stale turn | 保留现状：服务端仍按未完成 turn 返回 409。后续可加 `inline_turn_stale_seconds` 或清理任务 |
| S6 老 submitted 卡 actions=[] | 保留现状：clean-env 无历史兼容要求；生产迁移时另做数据修复或动态补 action |
| M4 header 作答信息 | 保留现状：当前 header 展示 source / section / question_uid；用户答案与正确答案后续可提高信息密度 |

### 16.3 最新验证结果

| 命令 / 场景 | 结果 |
|---|---|
| `py -m pytest apps/agent/tests/test_inline_slice6.py -q` | 9 passed |
| `py -m pytest apps/agent/tests -q` | 56 passed |
| `cd apps/web && npm run test:unit` | 81 files / 285 tests passed |
| `cd apps/web && npm run build` | passed |
| `cd apps/agent && py -m alembic current` | `0005_slice5_review (head)` |
| Playwright Edge 手测 | submitted 题卡显示“问 Agent”；pre_submit 不显示；点击跳 `/agent/inline/:threadId`；发送后 Markdown + KaTeX + followup actions 正常；F5 后历史完整回放；同一卡复用同 `thread_id`；DB 中有 system / user / assistant 与 `LearningActivity(type='concept_explained')` |
