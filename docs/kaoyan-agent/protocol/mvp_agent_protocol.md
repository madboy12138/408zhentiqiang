# MVP Agent 对话协议 + 卡片协议 参考文档

**版本：** 1.0（2026-04-22 Web-first pivot 微调）
**确认日期：** 2026-04-21（最近形态调整：2026-04-22）
**状态：** MVP 冻结

> **2026-04-22 Web-first pivot 影响（[web_first_pivot.md](../decisions/web_first_pivot.md)）：**
>
> - 前端载体从 Tauri UI 调整为 `apps/web` 浏览器单页应用；下文 §1 架构图中的 "Tauri UI" 即指 `apps/web` Vue 3 前端
> - 代码路径从 `apps/desktop/src/*` 迁至 `apps/web/src/*`（见 §5.2）
> - "Chrome Extension 观看事件上报"对应 journey #3，**MVP 延后**，MVP 期间该箭头不激活
> - 卡片生命周期中计划补一个 `minimized` 态承载 mini dock 语义（见 [product_form.md](../decisions/product_form.md)）
> - SSE 传输从 EventSource 改为自建 fetch+ReadableStream；详见 [walking_skeleton_slice_1.md](../implementation/slices/walking_skeleton_slice_1.md)

整合 MVP #3 的 20 项协议决策。前端 / 后端 / Agent 三方以此为实现契约。

---

## 0. 术语

| 术语 | 定义 |
|------|------|
| Session | 用户一次打开应用的会话（close app 结束） |
| Thread | 主题性对话线（主线 / 内联子线 / Pinned 展开线） |
| Message | 单条消息，可含 text / card / tool_call / tool_result |
| Card | Agent 生成的结构化可交互片段，渲染在消息流中 |
| Action | 卡片上的按钮，触发 client / server / hybrid 副作用 |
| Pinned Card | 置顶区的高优先级卡片 |
| Suggestion Bubble | 对话输入框上方的建议按钮 |

---

## 1. 架构总览

```
┌──────────────┐    SSE      ┌─────────────┐   function    ┌──────────┐
│  apps/web    │◄────────────│ apps/agent  │──────────────►│ DeepSeek │
│  (Vue 3.5,   │  (fetch +   │  (FastAPI)  │   calling     │   LLM    │
│   浏览器 SPA)│  ReadStream)│             │◄──────────────│          │
│              │  REST/POST  │             │               └──────────┘
│              │────────────►│             │
└──────────────┘             │             │    SQL        ┌──────────┐
      │                      │             │──────────────►│ Postgres │
      │                      │             │◄──────────────│ (shared) │
      │ POST /auth/login     └─────────────┘               └──────────┘
      ▼
┌──────────────┐
│  apps/api    │（现有 FastAPI，JWT 签发 + refresh）
└──────────────┘
                                    ▲
                    Chrome Ext ✗MVP │ POST /events/watch（journey #3 延后）
```

| 组件 | 职责 |
|------|------|
| apps/web（Vue 3.5 浏览器 SPA）| 渲染消息流 / 卡片 / Pinned Cards / 推荐气泡；发起用户动作；登录跳 apps/api |
| apps/agent（FastAPI） | 对话编排、Tool 执行、卡片生成、证据写入、SSE 推送；**只验 JWT，不签发**|
| apps/api（现有 FastAPI） | `public.users` + `public.questions` 权威；`/auth/login` + `/auth/refresh` JWT 签发 |
| DeepSeek LLM | 回复生成 / 意图分类 / 结构化输出（structured JSON output） |
| Chrome Extension | B 站观看事件上报（Journey #3）— **MVP 延后**，随 `apps/extension` 一起复活 |

---

## 2. Phase 1：对话协议

### 2.1 消息包络（D1）

```json
{
  "id": "uuid-v7",
  "thread_id": "uuid-v7",
  "role": "user | assistant | system | tool",
  "created_at": "2026-04-21T10:00:00+08:00",
  "content": [
    { "type": "text", "text": "..." },
    { "type": "card", "card": { /* 见 §3.1 */ } },
    { "type": "tool_call", "tool_call": { "id": "...", "name": "...", "arguments": {} } },
    { "type": "tool_result", "tool_result": { "tool_call_id": "...", "result": {}, "error": null } }
  ],
  "meta": {
    "latency_ms": 1230,
    "model": "deepseek-chat",
    "tokens_in": 450,
    "tokens_out": 120
  }
}
```

规则：
- `content` 为数组，允许一条消息多 part。
- 卡片内嵌，关键证据另写 `learning_activities` / `question_attempts` 等。
- 消息持久化到 `kaoyan_agent.messages`，`content` 为 JSONB。

### 2.2 SSE 流式事件（D2）

主通道：SSE。WebSocket 延后 v1.1。

| event | data |
|-------|------|
| `message.start` | `{ message_id, thread_id }` |
| `content.delta` | `{ index, text_delta }` 或 `{ index, card_partial }` |
| `tool.call` | `{ tool_call_id, name, arguments_delta }` |
| `tool.result` | `{ tool_call_id, result, error }` |
| `message.end` | `{ message_id, meta }` |
| `error` | `{ code, message, retriable }` |

跨组件事件（见 §4.6）：`pinned.update` / `card.update` / `activity.created` / `mastery.changed` / `suggestion.refresh`。

### 2.3 Session / Thread 模型（D3）

| 项 | 决定 |
|---|------|
| 主线 Thread | 每用户恒存一条 `kind='home'` |
| 子 Thread | Journey #7 内联对话；`kind='inline'`；`parent_thread_id` 指主线 |
| Thread 标题 | LLM 首条消息后异步生成 |
| 跨 Session | 主线持续；子线不自动重开，可按上下文卡反查 |

### 2.4 Tool-calling（D4）

DeepSeek structured JSON output，OpenAI 兼容。

| 工具 | 作用 |
|------|------|
| `get_today_plan` | 取今日计划 |
| `get_wrong_book` | 取错题本 |
| `get_mastery_summary` | 取掌握度摘要 |
| `classify_ad_hoc_intent` | 意图分类 |
| `search_questions_by_point` | 按 pointId 查题 |
| `fetch_concept_explanation` | 取/生成概念讲解 |
| `commit_question_attempt` | 写答题记录 |
| `generate_next_day_plan` | 生成明日计划 |
| `write_learning_activity` | 写学习证据 |
| `pin_card` | 置顶卡片 |

规则：
- 单轮可并发 ≥ 1 个工具。
- 后端 MUST 用 JWT `sub` 覆写 `user_id`，忽略 LLM 输入。
- `render_card` 不走 tool，直接作为 `content.card` 返回。

### 2.5 上下文窗口（D5）

| 项 | 决定 |
|---|------|
| 主线历史 | 最近 20 条 + 活跃卡片上下文 |
| System prompt | 每次重拼：身份 + 画像 + 当前时间 + 56 pointIds |
| 模板管理 | `apps/agent/prompts/*.md` + frontmatter `version` |

### 2.6 错误处理（D6）

| 错误 | 策略 |
|------|------|
| LLM 超时 | 客户端 60s / 后端 30s；自动重试 1 次（不同温度）|
| 格式错 | force JSON 重问 ≤ 2 次，降级纯文本 |
| Tool 失败 | 返回 `tool_result.error`，LLM 自主决定 |
| 网络中断 | SSE 断线用 `thread_id + last_message_id` 续传 |

---

## 3. Phase 2：卡片协议

### 3.1 卡片包络（C1）

```json
{
  "card_id": "uuid-v7",
  "card_type": "question_sheet",
  "card_version": "1.0",
  "state": "pending | active | completed | archived | dismissed",
  "created_at": "2026-04-21T10:00:00+08:00",
  "updated_at": "2026-04-21T10:05:00+08:00",
  "payload": { /* 按 card_type 定义，见 card_schemas/ */ },
  "actions": [
    {
      "action_id": "submit_answers",
      "label": "交卷",
      "kind": "primary | secondary | ghost | danger",
      "disabled": false,
      "handler": "server | client | hybrid",
      "side_effect_hint": "commit_question_attempts"
    }
  ],
  "meta": {
    "source": "llm | system | user",
    "journey": "journey_5_practice",
    "thread_id": "uuid-v7",
    "ref_type": "question_sheet",
    "ref_id": "<biz_id>"
  }
}
```

### 3.2 13 种卡片注册表（C2）

| # | card_type | Journey | payload schema |
|---|-----------|---------|---------------|
| 1 | `onboarding_welcome` | #1 | [schema](./card_schemas/onboarding_welcome.schema.json) |
| 2 | `self_assessment` | #1 | [schema](./card_schemas/self_assessment.schema.json) |
| 3 | `diagnostic_test` | #1 | [schema](./card_schemas/diagnostic_test.schema.json) |
| 4 | `plan_card` | #1/#8 | [schema](./card_schemas/plan_card.schema.json) |
| 5 | `greeting` | #2 | [schema](./card_schemas/greeting.schema.json) |
| 6 | `watch_receipt` | #3/#4 | [schema](./card_schemas/watch_receipt.schema.json) |
| 7 | `question_sheet` | #5 | [schema](./card_schemas/question_sheet.schema.json) |
| 8 | `answer_review` | #5/#6 | [schema](./card_schemas/answer_review.schema.json) |
| 9 | `wrong_review` | #6 | [schema](./card_schemas/wrong_review.schema.json) |
| 10 | `concept_explanation` | #12 | [schema](./card_schemas/concept_explanation.schema.json) |
| 11 | `inline_thread_trigger` | #7 | [schema](./card_schemas/inline_thread_trigger.schema.json) |
| 12 | `daily_retrospective` | #8 | [schema](./card_schemas/daily_retrospective.schema.json) |
| 13 | `plan_override` | #12 | [schema](./card_schemas/plan_override.schema.json) |

**扩展规则：** 新增卡片 PR 必含三处更新 —— 本注册表、`card_schemas/<type>.schema.json`、前端 renderer。

### 3.3 Action 模型（C3）

| handler | 说明 | 例 |
|---------|------|---|
| `client` | 纯前端 | `dismiss`, `expand_detail`, `navigate_to_lecture` |
| `server` | POST → 写库 + 触发 LLM | `submit_answers`, `mark_mastered`, `generate_next_day_plan` |
| `hybrid` | 乐观 UI + 异步落库 | `toggle_select_question`, `toggle_pin` |

统一接口：

```
POST /api/v1/cards/action
Authorization: Bearer <JWT>
Content-Type: application/json

{
  "card_id": "uuid-v7",
  "action_id": "submit_answers",
  "payload": {},
  "idempotency_key": "uuid-v7"
}

Response: 202 Accepted
{ "accepted_at": "2026-04-21T10:05:00+08:00", "server_seq": 42 }

后续通过 SSE 推 message + card.update
```

`idempotency_key` 5 分钟内同 key 返回缓存结果。

### 3.4 生命周期（C4）

```
pending ──stream complete──► active ──action success──► completed ──24h──► archived
   │                            │
   │                            └────user dismiss────► dismissed
   └────stream error────────────────────────────────► dismissed
```

状态转换由后端权威决定，前端乐观但以服务端为准。

### 3.5 更新机制（C5）

SSE `card.update`：

```json
{
  "card_id": "uuid-v7",
  "patch": { "state": "completed", "payload": {...}, "actions": [...] },
  "updated_at": "2026-04-21T10:05:30+08:00"
}
```

- 合并语义：顶层浅合并；`payload` 做一级浅合并；`payload` 内更深对象整体替换。
- 服务端 `updated_at` 优先；客户端较旧则丢弃本地乐观态。

### 3.6 版本兼容（C6）

| 项 | 规则 |
|---|------|
| 格式 | `MAJOR.MINOR` |
| 同 MAJOR | 向后兼容；MINOR 新增字段可忽略 |
| 跨 MAJOR | 注册新旧 renderer |
| 未知 type/MAJOR | 降级 `unknown_card` |

### 3.7 卡-消息关系（C7）

| 场景 | 规则 |
|------|------|
| 首次声明 | 内嵌 `messages.content` |
| 后续更新 | 走 `card.update` 事件，不嵌消息 |
| 业务证据 | MUST 额外落结构化表（不依赖消息内嵌恢复） |

### 3.8 持久化恢复（C8）

| 场景 | 来源 |
|------|------|
| 重开 Thread | `messages` 还原 + 关联表补 server-authoritative state |
| Pinned Cards | `pinned_cards` 引用 + 冗余 `card_snapshot_json` |
| 历史检索 | `messages.content` JSONB GIN 索引 |

---

## 4. Phase 3：集成模式

### 4.1 Pinned Cards（I1）

| 项 | 决定 |
|---|------|
| 来源 | 规则引擎主导；LLM 可调 `pin_card` |
| 容量 | 3 张；满则淘汰最低 priority |
| 排序 | `priority DESC, created_at DESC` |
| 过期 | `expires_at` 自动 / 完成自动 unpin / 用户 dismiss 永久归档 |
| 刷新 | SSE `pinned.update`；> 5s 断开降级轮询 30s |

优先级：

| 级别 | 范围 | 场景 |
|------|------|------|
| P1 | 90-100 | 昨日未复盘有活动 / Onboarding 未完 |
| P2 | 70-89 | 今日计划 / 到期复习 |
| P3 | 50-69 | 待看网课 |
| P4 | 30-49 | 建议刷题 |
| P5 | 0-29 | 新功能 / 看板 |

### 4.2 推荐气泡（I2）

| 项 | 决定 |
|---|------|
| 位置 | 输入框上方横向滚动 |
| 数量 | 3 + "更多" ≤ 5 |
| 类型 | inquiry（注入输入框）/ action（直接触发） |
| 刷新 | 首页加载 + 主 Thread 新消息后 |
| 埋点 | `suggestion_bubble_interactions` 表 |

### 4.3 Journey #7 内联子对话（I3）

| 项 | 决定 |
|---|------|
| 展开 | 上下文卡片下方内联 |
| 上下文 | `inline_thread_trigger` → 子 Thread → 首条 system message 带 `context_snapshot` |
| 子 Thread | `kind='inline'` + `parent_thread_id` + `context_ref_type` + `context_ref_id` |
| 结束 | "回到主线" / 关闭 / 24h 无互动 → `archived_at` |
| 主线回显 | 折叠式"N 轮对话"卡 |
| 工具限制 | 子 Thread 内 `render_card` 限 3 类；禁止递归 `inline_thread_trigger` |

### 4.4 证据回写映射（I4）

| card_type | action | 业务表 | activity.type | 掌握度 |
|-----------|--------|-------|--------------|--------|
| `diagnostic_test` | `submit` | `diagnostic_tests` + `diagnostic_answers` | `diagnostic` | 初始化 |
| `question_sheet` | `submit_answers` | `question_attempts` | `practice` | 是 |
| `answer_review` | `add_to_wrong_book` | `wrong_book_items` insert/revive | — | — |
| `wrong_review` | `submit_review` | `review_attempts` | `review` | 是 |
| `wrong_review` | `mark_mastered` | `wrong_book_items.removed_at` + `knowledge_states` | — | 是 |
| `watch_receipt` | `commit` | `watch_sessions` | `lecture` | 弱权重 |
| `concept_explanation` | `generate` | `concept_explanations` | `concept_explained` | 弱权重 |
| `plan_card` | `adopt` | `study_plans` + `plan_tasks` | — | — |
| `plan_card` | `adjust` | 更新 `plan_tasks` | — | — |
| `plan_override` | `confirm_today` | `study_plans.manual_override=TRUE` | — | — |
| `plan_override` | `confirm_permanent` | 触发重新规划 | — | — |
| `daily_retrospective` | `generate_next_day_plan` | `daily_retrospectives` + 调 `generate_next_day_plan` | — | — |
| `self_assessment` | `save` | `self_assessments` | — | subject 初始化 |
| `inline_thread_trigger` | `expand` | 创建子 `threads` | — | — |

事务边界：

| 项 | 决定 |
|---|------|
| 同事务 | 业务表 + `learning_activities` + `knowledge_states` |
| 事务外 | LLM 调用 / SSE 推送 / 埋点 |
| 失败 | 整个 action 5xx；乐观 UI 回滚 |
| `alignment` | 服务端计算：与 `PlanTask.point_ids` 交集→`aligned`；同科不同章→`ad_hoc_nearby`；跨科→`ad_hoc_far` |
| 幂等 | `idempotency_key` 5 分钟缓存 |

### 4.5 乐观 UI（I5）

| 动作类 | 策略 |
|--------|------|
| 纯视觉 | 全乐观 |
| 轻副作用 | 乐观 + 异步落库 |
| 重副作用 | 阻塞 + loading |
| 离线 | IndexedDB 队列 → 恢复重放（同 `idempotency_key`） |

失败反馈：

| 类型 | 处理 |
|------|------|
| 4xx | Toast `error.message`；状态不变 |
| 5xx | Toast "网络抖动，已保存草稿"；加重试队列 |
| LLM 超时 | 卡片展示"点此重试" |
| 已 completed 冲突 | 展示当前服务端状态，保留输入草稿 |

### 4.6 通知通道（I6）

MVP 不做 Web Push / 系统通知 / 邮件。

| SSE 事件 | 触发 | 接收组件 |
|---------|------|--------|
| `pinned.update` | `pinned_cards` 变更 | Pinned 区 |
| `card.update` | 卡片 state/payload 变更 | 具体卡 |
| `activity.created` | 新学习活动 | 首页统计 / streak |
| `mastery.changed` | `knowledge_states` 变更 | 复盘 / 计划卡 |
| `suggestion.refresh` | 规则引擎重算 | 推荐气泡区 |

降级：SSE > 5s 断开 → `/api/v1/notifications?since=<ts>` 30s 轮询。
多设备：单设备单 SSE；`Last-Event-ID` 续传；最终一致。

---

## 5. 实现清单

### 5.1 后端（apps/agent）

| 模块 | 路径 |
|------|------|
| SSE handler | `apps/agent/app/api/v1/sse.py` |
| Card action | `apps/agent/app/api/v1/cards.py` |
| Tool 注册表 | `apps/agent/app/tools/` |
| Prompt 模板 | `apps/agent/prompts/*.md`（frontmatter version）|
| Card schema 校验 | `apps/agent/app/cards/validators.py`（按 `card_schemas/*.json`）|

### 5.2 前端（apps/web，2026-04-22 Web-first pivot 后从 apps/desktop 迁移）

| 模块 | 路径 |
|------|------|
| SSE client | `apps/web/src/services/sseClient.ts`（fetch+ReadableStream，见 [walking_skeleton_slice_1.md §6](../implementation/slices/walking_skeleton_slice_1.md)）|
| Card registry | `apps/web/src/components/cards/registry.ts` |
| Card renderers | `apps/web/src/components/cards/<type>/*.vue` |
| Action dispatcher | `apps/web/src/services/actions.ts` |
| Offline queue | `apps/web/src/services/offline-queue.ts`（IndexedDB）|

### 5.3 共享契约

| 路径 | 作用 |
|------|------|
| `docs/kaoyan-agent/protocol/card_schemas/*.schema.json` | 13 份 JSON Schema |
| `docs/kaoyan-agent/architecture/mvp_data_model_reference.md` | 数据模型 |
| `docs/kaoyan-agent/architecture/mvp_schema.sql` | PostgreSQL DDL |
| `docs/kaoyan-agent/protocol/mvp_agent_protocol.md` | 本文档 |

---

## 6. 未覆盖（v1.1 再做）

- 摘要式上下文压缩（> 20 条历史）
- WebSocket 双向通道
- Web Push / 系统通知
- 多设备强同步
- 卡片 Editor 模式（用户侧编辑）
- 富媒体卡片（图片 / 音频 / 视频嵌入）
