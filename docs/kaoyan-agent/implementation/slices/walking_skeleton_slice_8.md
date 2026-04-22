# Walking Skeleton — Slice 8：LLM Tool-Calling 编排地基（Journey #7 首页延伸 + Journey #12 前置）

**锚决策：** [web_first_pivot.md](../../decisions/web_first_pivot.md)（2026-04-22 pivot）；[kaoyan_agent_slice_plan.md](../kaoyan_agent_slice_plan.md)；[agent_protocol_1_dialogue.md](../../protocol/agent_protocol_1_dialogue.md)（D4 tool-calling）；[journey_7_inline_question.md](../../journeys/journey_7_inline_question.md)（Q12 首页 `@` 提问）；[journey_12_ad_hoc_learning.md](../../journeys/journey_12_ad_hoc_learning.md)（意图分流总图，**Slice 8 不做**）；[./walking_skeleton_slice_6.md](./walking_skeleton_slice_6.md)；[./walking_skeleton_slice_7.md](./walking_skeleton_slice_7.md)

**目标：** 把"LLM 自己决定调什么工具"的能力真正接上。从 `/agent` 首页点"问 Agent"按钮 → 创建/复用 **home-origin inline thread** → 用户打字 → 后端组装 prompt + 注册工具表 → DeepSeek 发起 tool-call → 后端执行工具并回灌 tool_result → LLM 继续回答（最多 3 轮循环，超限降级纯文本）→ Markdown 渲染回前端。Slice 8 是**基础设施 slice**，业务工具只上 2 个只读烟雾测试：`get_today_plan` / `get_mastery_summary`。所有有副作用的工具（`search_questions_by_point` / `commit_question_attempt` / `classify_ad_hoc_intent` / `render_card` 等）延后到 Slice 9（Journey #12 主链路）。

**前置：** `feature/kaoyan-agent` 合入 Slice 1–7。Slice 6 commit `466c759` 已就绪 `stream_chat_completion / background_tasks.submit / create_or_get_inline_thread / run_inline_streaming_turn / `role='system'` context_snapshot message`；Slice 7 上了 `daily_retrospective` 与 streak 面板。Slice 8 **复用** Slice 6 的 inline 通道（route / view / store / composable / markdown part / followup actions bar 全不改），只把 inline thread 的"父线"从 practice/review 扩到 home，并在 `run_inline_streaming_turn` 外再套一层 tool-calling 编排循环。

---

## 0. Slice 7 落地实况（Slice 8 的前置基线）

| 项 | 落地状态 | Slice 8 关系 |
|---|---|---|
| [threads.kind](../../../../apps/agent/alembic_kaoyan_agent/versions/0001_initial.py) allowlist | `home / inline / practice / review`（0001 以来） | **不改 CHECK**；Slice 8 只扩 `inline_service.create_or_get_inline_thread` 的父线类型 |
| [inline_service.py](../../../../apps/agent/app/services/inline_service.py)::`create_or_get_inline_thread` | 父线 kind 限定 `{"practice","review"}` | Slice 8 扩为 `{"home","practice","review"}`；home-origin inline 的 `context_snapshot.source='home'` |
| [inline_service.py](../../../../apps/agent/app/services/inline_service.py)::`_build_context_snapshot` | 强制要求 `card.payload` 含 `question_uid / stem` | Slice 8 新增 home 分支：不走 `_extract_payload`，直接构造 `{source:'home', user_profile, today_plan_summary, mastery_top3_weak}` 快照 |
| [inline_service.py](../../../../apps/agent/app/services/inline_service.py)::`run_inline_streaming_turn` | 单次 DeepSeek 流式调用，无工具 | Slice 8 **包一层**：新函数 `run_orchestrated_turn` 接管 home-origin inline；practice/review inline 仍走原 `run_inline_streaming_turn`（两条路径共存） |
| [deepseek.py](../../../../apps/agent/app/services/deepseek.py)::`stream_chat_completion` | 无 `tools` 参数 | Slice 8 新增参数 `tools: list[dict] \| None`、`tool_choice: str \| None`；返回的 `StreamChunk` 补 `tool_call_delta` 字段 |
| [handlers 注册表](../../../../apps/agent/app/services/handlers/__init__.py) | 16 个 handler（Slice 7 后） | Slice 8 +1：`home_ask_agent_card.ask_agent`（首页 "问 Agent" pinned 卡入口） |
| 前端 [inline 通道](../../../../apps/web/src/views/AgentInlineView.vue) | Markdown + KaTeX + FollowupActionsBar 完备 | Slice 8 **不改 view / store / route**；只在 `useAgentInlinePage.js` 增 2 个事件分支：`tool.call` / `tool.result`（转成时间线上的可折叠条目） |
| [AgentHomeView.vue](../../../../apps/web/src/views/AgentHomeView.vue) | 卡片流式渲染；**无 composer** | Slice 8 只加 1 张 pinned `home_ask_agent_card`（registry 新 renderer），点按钮 → POST `/cards/action {action_id:'ask_agent'}` → 跳 `/agent/inline/<id>` |
| SSE 事件名已占用 | `message.start / message.end / content.delta / error / card.update` | Slice 8 新增 `tool.call / tool.result`（D4 协议已定义但历史未实现），无命名冲突 |

---

## 1. 产品口径（Journey #7 Q12 + 本地 S8-A ~ S8-H）

Journey #7 Q12（首页 `@` 提问）与 Journey #12 sub-decisions 的 Slice 8 关系：

| # | 决策 | Slice 8 落地 |
|---|------|-------------|
| Q12 | 首页自由提问入口 | **部分做**：首页加 pinned "问 Agent" 卡（不是 composer 常驻，不是 `@` mention），点按钮开 home-origin inline thread；真正的首页常驻 composer 延后 |
| 协议 D4 | Tool-calling via DeepSeek structured JSON output | **启用**：改走真 `tools` + `tool_choice` 参数（比 JSON output 更贴近 agent 形态）；`tool_result` 走 message history 回灌 |
| 协议 D4 | 后端强制从 JWT 覆写 `user_id` | **强制**：所有 tool 执行器的入口签名 `execute(db, *, caller_user_id: int, arguments: dict)`；`arguments` 中若含 `user_id` 一律忽略 |
| Journey #12 | `classify_ad_hoc_intent` 意图分流 | **不做**（延后 Slice 9） |
| Journey #12 | 知识点学习卡 / 临时调整今日计划 / 偏离判定 | **不做**（延后 Slice 9） |

Slice 8 本地决策（S8-A ~ S8-H）：

| # | 决策 | 含义 |
|---|------|------|
| **S8-A** | inline thread 支持 home-origin | `create_or_get_inline_thread` 的父线 kind allowlist 扩为 `{"home","practice","review"}`；home 下每 user 至多 1 条 home-origin inline thread（等价于 "home thread 下只挂 1 条子 inline"）—— 判定方式：`SELECT ... WHERE parent_thread_id=<home.id> AND kind='inline'` 唯一即复用；不做 partial unique（与 Slice 6 决策一致，应用层 `with_for_update` 锁 home thread 串行化）。**不**按 `context_snapshot.card_id` 区分；实现保留 `card_id` 仅作 provenance，复用判定只看 `source='home'` |
| **S8-B** | Tool Registry = 显式装饰器注册 + Pydantic schema | 新模块 `services/tools/__init__.py` 提供 `@register_tool(name, schema, description)`；每个工具一个 `.py` 文件，导出 `execute(db, *, caller_user_id, arguments)` 函数；`__init__.py` import 即注册，不做自动扫描。Tool schema 是 Pydantic BaseModel，自动转 JSONSchema 喂给 DeepSeek `tools` 参数 |
| **S8-C** | JWT 强制覆写 `user_id` | 编排 runtime `run_orchestrated_turn` 调工具时，一律 `arguments_sanitized = {k:v for k,v in arguments.items() if k != 'user_id'}`，然后以 `caller_user_id=thread.user_id` 调 executor。LLM 即便在 JSON 里写 `user_id=1`，也不会影响（服务端忽略） |
| **S8-D** | `max_tool_rounds = 3`，超限降级 | 每一"user turn"可触发 ≤ 3 轮 `LLM → tool_call → tool_result → LLM`；第 4 轮仍要求调工具时，改以 `tool_choice='none'` 再发一次强制让 LLM 出文本；若 LLM 仍不出文本则写一条兜底文本 "我调用了多次工具仍未得出明确答案，你可以换个问法再试一次"；`message.end.stop_reason='tool_rounds_exceeded'` |
| **S8-E** | Slice 8 只上 2 个只读工具 | `get_today_plan` / `get_mastery_summary`；两个工具都不写 DB、不产生 `LearningActivity`（只读查询）。副作用工具（`search_questions_by_point` / `commit_question_attempt` / `classify_ad_hoc_intent` / `fetch_concept_explanation` / `render_card` / `generate_next_day_plan` / `write_learning_activity`）**一概延后** |
| **S8-F** | home-origin context snapshot = 用户画像 + 今日计划摘要 + Top3 弱点 | 创建 home-origin inline thread 时同事务写的 system message，`meta.context_snapshot` 结构：`{source:'home', user_profile:{exam_code, streak_current, streak_longest}, today_plan_summary:{plan_id, tasks_count, completed_count, pending_titles[≤3]}, mastery_top3_weak:[{point_id, mastery_score}]}`。**工具仍可二次查询** —— snapshot 是"起点画像"（省 1 次工具调用），不是"工具替代品"；LLM 决定是否要更新的实时数据 |
| **S8-G** | 首页入口 = 1 张 pinned `home_ask_agent_card` | 常驻首页顶部（`ensure_initial_home_messages` 会在 retrospective / greeting / wrong_book_card 之后推）；卡上只 1 个按钮 "问 Agent"；点按钮 → `ask_agent` handler → 复用/新建 home-origin inline thread → 跳转 `/agent/inline/<id>`。**不**在首页做常驻 composer / `@` 提问 / bubble，UI 改动最小化 |
| **S8-H** | SSE 新增 2 事件 `tool.call` / `tool.result` | 与 D4 协议一致（protocol 已定义）；payload：`tool.call = {message_id, tool_call_id, name, arguments, round}` / `tool.result = {message_id, tool_call_id, result, error, duration_ms}`。前端渲染为**可折叠条目**（默认折叠，显示 "🔧 调用了 `get_today_plan`"，展开看入参/出参）；不混入 `content.delta` |

固定参数（不单列决策，代码里是常量 / settings）：

- `tool_calling_max_rounds = 3`
- `tool_execution_timeout_seconds = 8`（单工具执行硬上限；超时返回 `tool_result.error = {code:'tool_timeout'}`）
- `tool_arguments_max_chars = 4000`（`arguments` JSON 序列化后字符上限；防 LLM 写出巨型 payload 卡死 DB）
- `tool_result_max_chars = 8000`（序列化后截断；截断时附 `truncated:true` 标记）
- Prompt 版本 `prompts/home_orchestrator.md` frontmatter `version: 1.0`

---

## 2. 范围

**做：**

- 数据库：**不新建 alembic revision、不改 CHECK、不加列**；alembic head 保持 `0006_slice7_retrospective`（Slice 7 的）
- 后端：
  - `services/tools/__init__.py` / `services/tools/registry.py` / `services/tools/base.py`：装饰器 + Pydantic schema 转 JSONSchema + 执行入口
  - `services/tools/get_today_plan.py`：烟雾工具 1，读 `load_latest_plan_card`
  - `services/tools/get_mastery_summary.py`：烟雾工具 2，读 `UserKnowledgeState` 聚合 Top 弱点
  - `services/deepseek.py::stream_chat_completion` 签名扩展：+`tools: list[dict] | None = None`、`tool_choice: str | dict | None = None`；`StreamChunk` 补 `tool_call_delta: dict | None = None`（DeepSeek SSE 的 `choices[0].delta.tool_calls[]`）
  - `services/inline_service.py`：
    - `create_or_get_inline_thread` 父线 allowlist 扩 `home`；`_build_context_snapshot` 分 source 分支（practice / review / **home**）
    - `run_orchestrated_turn`（新函数；home-origin inline 走此路径，practice/review inline 继续走现 `run_inline_streaming_turn`）
    - `_execute_tool_call`：校验 name / schema / timeout；捕获异常；写 `tool.call` / `tool.result` SSE 事件
  - `services/handlers/home_ask_agent_card.py`：`HomeAskAgentCardAskAgentHandler`（新 card_type `home_ask_agent_card`，action `ask_agent`）
  - `services/handlers/__init__.py` 注册新 handler
  - `cards/home_ask_agent_card.py`：卡片 builder（pinned, 单按钮, action_id=ask_agent）
  - `services/thread_service.py::ensure_initial_home_messages`：在 retrospective → greeting → wrong_book_card 之后追加 `home_ask_agent_card`（每用户至多 1 张，已存在则不重推 —— 判定方式同 `ensure_greeting`：查 home thread 是否已有 `card_type='home_ask_agent_card'` 的 card.update 事件）
  - `prompts/home_orchestrator.md`（frontmatter `version: 1.0`）：home-origin 的 system prompt 模板（含 `user_profile / today_plan_summary / mastery_top3_weak` 占位符）
  - `services/home_context_service.py`（新）：`build_home_context_snapshot(db, user_id)` 聚合 `user_profile + today_plan_summary + mastery_top3_weak`
- 前端：
  - `components/agent/cards/HomeAskAgentCard.vue`（新 renderer）+ `registry.js` 注册
  - `composables/agent/useAgentInlinePage.js`：增 `tool.call` / `tool.result` 事件分支；store 里把这些事件作为 message 的独立 part 存
  - `components/agent/parts/ToolCallPart.vue`（新）：可折叠展示工具调用（头部显示 name + 折叠/展开切换；展开后 `<pre>` 显示 arguments / result / duration）
  - 不新增路由、不新建 view、不改 MarkdownPart / FollowupActionsBar
- 验收：§12 共 14 条 merge gate

**不做（明确推迟）：**

- 首页常驻 composer / `@` mention / 指令（Journey #7 Q12 完整版 → v1.1）
- 意图分类 `classify_ad_hoc_intent`（Journey #12 主链路 → Slice 9）
- 知识点学习卡 / 临时调整今日计划 / 偏离判定（Journey #12 → Slice 9）
- 有副作用的工具：`search_questions_by_point / commit_question_attempt / fetch_concept_explanation / render_card / generate_next_day_plan / write_learning_activity / get_wrong_book`（Slice 9+）
- Tool rounds > 3 的自适应（如摘要历史重启）
- Tool-call 结果缓存 / 跨 turn 记忆
- 多 tool 并行调度（DeepSeek 一轮可能返回 `tool_calls[]` 多项，Slice 8 **支持** 并行执行但顺序回灌，不做真正的 asyncio.gather —— 避免跨 tool 数据竞争；后续有需要再升）
- 用户对工具调用的手动审批 / 跳过按钮
- Tool 侧错误重试（tool 失败 → LLM 自主决定是否重试，runtime 不自动重放）
- 埋点 `tool_round_count / tool_latency_p95 / tool_error_rate`（Observability slice）
- `messages.role='tool'` 角色（MVP 把 tool_result 作为 `role='assistant'` message 的 content part 回写到历史，不单独造 role；与 Slice 6 `role` 集合一致）
- 工具鉴权分层（即工具自己要不要再校验用户权限）—— MVP 只信任 `caller_user_id`，工具内部不做二次鉴权；副作用工具接入 Slice 9 再补

---

## 3. 数据模型

### 3.1 数据库迁移

Slice 8 **不新建 alembic revision**。`alembic_version_kaoyan_agent` 保持在 `0006_slice7_retrospective`：

- 无新增表、列、索引、约束
- `threads.kind='inline'` 自 `0001_initial` 已在 allowlist
- `messages` / `thread_events` 形态全复用

> 设计取舍：Slice 8 是纯 ORM / service / 协议层，不引入 schema 变更。Tool 调用日志**不落独立表**（MVP）—— 所有 `tool.call` / `tool.result` 写入 `thread_events`，assistant message 的 `meta.tool_rounds[]` 追加精简摘要用于回放。未来有 observability 需求再独立表（`tool_invocations(id, user_id, thread_id, message_id, name, arguments, result, duration_ms, error_code, occurred_at)`）走独立补丁 slice。

### 3.2 `messages.meta` 扩展

对 home-origin inline 的 assistant message：

| 字段 | 含义 |
|------|------|
| `meta.prompt_version` | `"1.0"`（home_orchestrator.md） |
| `meta.model` | `"deepseek-chat"` |
| `meta.context_snapshot_ref` | 对应本轮 user message id |
| `meta.tool_rounds` | `list[{round:int, tool_call_id:str, name:str, duration_ms:int, status:'ok'\|'error', error_code?:str}]`（精简，便于排查时直接看 message 而非滚事件） |
| `meta.token_usage` | 汇总每一轮的 `{prompt, completion}` 累加（若 DeepSeek 不返回则 0） |
| `meta.latency_ms` | 从首轮 `message.start` 到 `message.end` 的端到端时长 |

对 home-origin inline 的 system message：

| 字段 | 含义 |
|------|------|
| `meta.context_snapshot.source` | `"home"` |
| `meta.context_snapshot.user_profile` | `{exam_code, streak_current, streak_longest}` |
| `meta.context_snapshot.today_plan_summary` | `{plan_id:str\|null, tasks_count:int, completed_count:int, pending_titles:list[str] ≤ 3}` |
| `meta.context_snapshot.mastery_top3_weak` | `list[{point_id:str, mastery_score:float}]`（≤3，按 `mastery_score ASC`） |

### 3.3 `thread_events` 形态（新增 2 事件）

| event_name | payload | 触发 |
|---|---|---|
| `tool.call` | `{message_id, round, tool_call_id, name, arguments}` | LLM 一轮 tool_calls 解析完成后，在执行前 emit（让前端立刻看到"正在调用…"） |
| `tool.result` | `{message_id, tool_call_id, result, error, duration_ms}` | 工具执行完 emit；`error` 非 null 时 `result=null` |

事件序列示意（一轮 user turn，含 1 次工具调用）：

| seq | event_name | payload 摘要 |
|-----:|-----------|---------|
| 1 | `message.start` | role=user |
| 2 | `content.delta` | type=text, text_delta=`<用户问句>` |
| 3 | `message.end` | stop_reason=complete |
| 4 | `message.start` | role=assistant |
| 5 | `tool.call` | round=1, name=`get_today_plan` |
| 6 | `tool.result` | duration_ms=42 |
| 7..N | `content.delta` | type=text, text_delta=`...` |
| N+1 | `content.delta` | type=followup_actions |
| N+2 | `message.end` | stop_reason=complete |

> 事件写入顺序必须严格保证：`message.start(assistant)` → `tool.call` → 工具执行 → `tool.result` → 下一轮 LLM 调用 → ... → `content.delta text` × N → `content.delta followup_actions` → `message.end`。所有 ThreadEvent 的 `message_id` 指向同一条 assistant message（FK 已在 placeholder 阶段建好）。

---

## 4. 协议扩展

### 4.1 SSE 事件

Slice 8 新增 2 事件名 `tool.call` / `tool.result`（D4 协议已定义，此处首次实现）。复用 Slice 1 的 `iter_thread_stream` 轮询模式 —— 不需改 `stream_service.py`，事件自然随 seq 递增推出。

### 4.2 DeepSeek `tools` 参数

发给 DeepSeek 的 `/v1/chat/completions`：

```json
{
  "model": "deepseek-chat",
  "messages": [...],
  "temperature": 0.3,
  "stream": true,
  "tools": [
    {
      "type": "function",
      "function": {
        "name": "get_today_plan",
        "description": "Get the user's plan tasks scheduled for today with completion status",
        "parameters": { "type":"object", "properties":{}, "required":[] }
      }
    },
    {
      "type": "function",
      "function": {
        "name": "get_mastery_summary",
        "description": "Get the user's weakest 3 knowledge points by mastery score",
        "parameters": { "type":"object", "properties":{"limit":{"type":"integer","default":3,"minimum":1,"maximum":10}}, "required":[] }
      }
    }
  ]
}
```

第 `tool_calling_max_rounds+1` 轮兜底调用时传 `"tool_choice": "none"`，强制让 LLM 出文本。

### 4.3 Tool 调用在 DeepSeek SSE 流中的形态

DeepSeek 流式 tool_calls 按 OpenAI 约定分片到 `choices[0].delta.tool_calls[i]`，`i` 是 tool_call 的 index，`id / function.name` 通常只在首 chunk 给，后续 chunk 的 `function.arguments` 是字符串片段需拼接。`stream_chat_completion` 需聚合：

```python
class ToolCallAssembler:
    def __init__(self): self.items: dict[int, dict] = {}
    def feed(self, tool_call_deltas: list[dict]) -> None:
        for item in tool_call_deltas:
            idx = int(item["index"])
            slot = self.items.setdefault(idx, {"id": None, "name": None, "arguments": ""})
            if item.get("id"): slot["id"] = item["id"]
            fn = item.get("function") or {}
            if fn.get("name"): slot["name"] = fn["name"]
            if fn.get("arguments"): slot["arguments"] += fn["arguments"]
    def finalize(self) -> list[dict]:
        return [v for _, v in sorted(self.items.items())]
```

`StreamChunk` 补一个字段让编排层能识别"本 chunk 是在拼 tool_calls 还是在给 text_delta"：

```python
@dataclass(frozen=True)
class StreamChunk:
    text_delta: str = ""
    tool_call_delta: list[dict] | None = None   # 新增：DeepSeek SSE 的 choices[0].delta.tool_calls 原始分片
    usage: dict | None = None
    finish_reason: str | None = None
```

`run_orchestrated_turn` 本轮循环在收到 `finish_reason='tool_calls'` 后跳出 stream 消费，执行工具，再开下一轮 stream。

### 4.4 新 card type `home_ask_agent_card`

```json
{
  "card_type": "home_ask_agent_card",
  "card_id": "home_ask_agent_<user_id>",
  "state": "active",
  "payload": {
    "title": "向 Agent 自由提问",
    "hint": "问计划、问掌握度、问考纲，都可以。"
  },
  "actions": [
    {"action_id":"ask_agent","label":"问 Agent","kind":"primary","handler":"server"}
  ],
  "pinned": true
}
```

`card_id` 按 `home_ask_agent_<user_id>` 固定（单例 pinned 卡）。

### 4.5 `cards/action` 新 action

| card_type | action_id | handler | 效果 |
|-----------|-----------|---------|------|
| `home_ask_agent_card` | `ask_agent` | server | 创建/复用 home-origin inline thread，返回 `{thread_id}` |

response_result：

```json
{"thread_id": "019517-...", "origin": "home"}
```

前端拿到后 `router.push('/agent/inline/'+thread_id)`；复用 Slice 6 的 `AgentInlineView.vue`。

---

## 5. Tool Registry 架构

### 5.1 目录

```
apps/agent/app/services/tools/
├── __init__.py          # import 所有工具；导出 registry
├── base.py              # ToolSpec / ToolContext / ToolResult / ToolError
├── registry.py          # _REGISTRY / register_tool / lookup / list_specs / to_deepseek_tools
├── get_today_plan.py
└── get_mastery_summary.py
```

### 5.2 `base.py`

```python
from dataclasses import dataclass
from typing import Callable, Awaitable
from pydantic import BaseModel

@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    arguments_model: type[BaseModel]          # Pydantic BaseModel 类
    executor: Callable[..., Awaitable[dict]]   # async def execute(db, *, caller_user_id, arguments) -> dict

class ToolError(RuntimeError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message
```

### 5.3 `registry.py`

```python
_REGISTRY: dict[str, ToolSpec] = {}

def register_tool(spec: ToolSpec) -> ToolSpec:
    if spec.name in _REGISTRY:
        raise RuntimeError(f"tool {spec.name!r} already registered")
    _REGISTRY[spec.name] = spec
    return spec

def lookup(name: str) -> ToolSpec | None:
    return _REGISTRY.get(name)

def list_specs() -> list[ToolSpec]:
    return list(_REGISTRY.values())

def to_deepseek_tools() -> list[dict]:
    return [
        {
            "type": "function",
            "function": {
                "name": spec.name,
                "description": spec.description,
                "parameters": spec.arguments_model.model_json_schema(),
            },
        }
        for spec in _REGISTRY.values()
    ]
```

### 5.4 单工具定义（`get_today_plan.py` 示例）

```python
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.services.plan_service import load_latest_plan_card
from app.services.tools.base import ToolSpec
from app.services.tools.registry import register_tool

class GetTodayPlanArgs(BaseModel):
    pass  # 无入参

async def _execute(db: Session, *, caller_user_id: int, arguments: dict) -> dict:
    GetTodayPlanArgs.model_validate(arguments or {})  # 抛 ValidationError → runtime 转 tool_result.error
    card = load_latest_plan_card(db, user_id=caller_user_id)
    if card is None:
        return {"plan_id": None, "tasks": [], "note": "用户尚无 active 学习计划"}
    # 精简输出：只挑今天的任务字段
    payload = card.get("payload") or {}
    tasks_today = [
        {"id": t.get("id"), "title": t.get("title"), "status": t.get("status"), "subject": t.get("subject")}
        for t in (payload.get("tasks") or [])
        if t.get("scheduled_date") == payload.get("today")
    ]
    return {"plan_id": payload.get("plan_id"), "today": payload.get("today"), "tasks": tasks_today}

SPEC = register_tool(ToolSpec(
    name="get_today_plan",
    description="Get the user's plan tasks scheduled for today with completion status",
    arguments_model=GetTodayPlanArgs,
    executor=_execute,
))
```

### 5.5 `get_mastery_summary.py`

```python
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models import UserKnowledgeState
from app.services.tools.base import ToolSpec
from app.services.tools.registry import register_tool

class GetMasterySummaryArgs(BaseModel):
    limit: int = Field(default=3, ge=1, le=10)

async def _execute(db: Session, *, caller_user_id: int, arguments: dict) -> dict:
    args = GetMasterySummaryArgs.model_validate(arguments or {})
    rows = db.scalars(
        select(UserKnowledgeState)
        .where(UserKnowledgeState.user_id == caller_user_id)
        .order_by(UserKnowledgeState.mastery_score.asc())
        .limit(args.limit)
    ).all()
    return {
        "weakest": [
            {"point_id": str(r.point_id), "mastery_score": float(r.mastery_score or 0)}
            for r in rows
        ]
    }

SPEC = register_tool(ToolSpec(
    name="get_mastery_summary",
    description="Get the user's weakest knowledge points by mastery score (ascending).",
    arguments_model=GetMasterySummaryArgs,
    executor=_execute,
))
```

### 5.6 `__init__.py`

```python
from app.services.tools import get_today_plan, get_mastery_summary  # noqa: F401  触发注册
from app.services.tools.registry import list_specs, lookup, to_deepseek_tools  # noqa: F401
```

---

## 6. Prompt 组装

### 6.1 `prompts/home_orchestrator.md`

frontmatter：

```yaml
---
version: 1.0
description: Home-origin orchestrated Q&A with read-only tools
---
```

system prompt body（精简）：

```
你是 408 考研（数据结构 / 计算机组成原理 / 操作系统 / 计算机网络）的学习 Agent。

可以调用的工具：
- get_today_plan()：取用户今天的计划任务列表与完成状态
- get_mastery_summary(limit=3)：取用户当前最薄弱的 N 个知识点

工具调用规则：
1. 只在需要实时数据时调用；"今天我要做什么"、"我哪科最弱"这类问题必须调工具拿数据，不要编造。
2. 每轮最多调一次工具，最多总共 3 轮循环。
3. 工具返回后用自然语言回答用户，不要直接贴 JSON。

对话规则：
1. 只回答 408 四门核心课程相关话题；其他话题礼貌拒答。
2. 不知道就直说不知道，不要编造。
3. 回答使用 Markdown；公式用 LaTeX；代码用围栏代码块。
4. 默认中文。

[用户画像]
- 考试: {exam_code}
- 当前打卡 streak: {streak_current}（历史最长 {streak_longest}）

[今日计划摘要]
- 计划 ID: {plan_id}
- 总任务 {tasks_count} 条；已完成 {completed_count}
- 待办前 3 条: {pending_titles}

[当前最薄弱的 3 个知识点]
{mastery_top3_weak}
```

### 6.2 History 组装

```python
def build_orchestrated_prompt(*, context_snapshot: dict, history: list[Message], tool_rounds: list[dict]) -> list[dict]:
    messages = [{"role":"system", "content": render_home_system_prompt(context_snapshot)}]
    # 近 10 轮 inline history（user + assistant text only；已完成的 tool 调用不回放给 LLM，因为 DeepSeek
    # 当前 turn 的 tool_call/tool_result 已经在 tool_rounds 列表里，会在本轮独立追加）
    window_size = max(int(settings.inline_max_turns_window), 1) * 2
    non_system = [m for m in history if m.role in {"user", "assistant"}]
    for m in non_system[-window_size:]:
        text = _message_text(m).strip()
        if text:
            messages.append({"role": m.role, "content": text})
    # 本 turn 内部的 tool_call / tool_result 以 OpenAI 兼容格式插入
    for round_info in tool_rounds:
        messages.append({
            "role": "assistant",
            "content": None,
            "tool_calls": [{
                "id": round_info["tool_call_id"],
                "type": "function",
                "function": {"name": round_info["name"], "arguments": json.dumps(round_info["arguments"], ensure_ascii=False)},
            }],
        })
        messages.append({
            "role": "tool",
            "tool_call_id": round_info["tool_call_id"],
            "content": json.dumps(round_info["result_or_error"], ensure_ascii=False)[:settings.tool_result_max_chars],
        })
    return messages
```

> 这里 LLM 传入 prompt 用 `role='tool'`（OpenAI 兼容），但我们**不持久化** `role='tool'` 到 `messages` 表 —— `messages.role` 没有 CHECK（与 Slice 6 一致），但为减少未来 CHECK 化时的 allowlist 负担，tool_result 只记录在 `thread_events(event_name='tool.result')` 与 assistant message 的 `meta.tool_rounds` 里，不独占 message 行。

---

## 7. Service / Handler 实现

### 7.1 `home_ask_agent_card.ask_agent`

```python
class HomeAskAgentCardAskAgentHandler(CardActionHandler):
    card_type = "home_ask_agent_card"
    action_id = "ask_agent"
    allowed_states = {"active"}

    def handle(self, db, *, context, payload):
        if settings.agent_force_action_error == "home_ask_agent_card.ask_agent":
            raise RuntimeError("forced home_ask_agent_card.ask_agent error")
        thread = create_or_get_inline_thread(
            db,
            user_id=context.user_id,
            parent_thread_id=context.thread_id,   # home thread id
            card_id=context.card_id,               # 仅作 provenance；home-origin 不按 card_id 区分
            card=None,                             # home-origin 不带 card
            source="home",
        )
        return HandlerResult(
            response_result={"thread_id": str(thread.id), "origin": "home"},
            card_patch=None,
            idempotency_action="home_ask_agent_card.ask_agent",
        )
```

### 7.2 `create_or_get_inline_thread` 扩展

```python
def create_or_get_inline_thread(db, *, user_id, parent_thread_id, card_id, card, source):
    parent = db.scalar(
        select(Thread).where(
            Thread.id == parent_thread_id,
            Thread.user_id == user_id,
            Thread.kind.in_(("home", "practice", "review")),   # ← 扩 home
        ).with_for_update()
    )
    if parent is None:
        raise _error(404, "parent_thread_not_found", "父会话不存在")

    if source == "home":
        # home-origin: 每 user 至多 1 条 inline thread 挂在 home 下；不按 card_id 区分
        existing = db.scalar(
            select(Thread).where(
                Thread.parent_thread_id == parent.id,
                Thread.kind == "inline",
            ).order_by(Thread.created_at.asc()).limit(1)
        )
        if existing is not None:
            return existing
        snapshot = build_home_context_snapshot(db, user_id=user_id)
        snapshot["parent_thread_id"] = str(parent.id)
        if card_id is not None:
            snapshot["card_id"] = str(card_id)  # provenance only
        title = "自由追问"
    else:
        # 现有 practice/review 路径保持不变
        existing = _find_inline_thread_for_card(db, parent_thread_id=parent.id, card_id=card_id)
        if existing is not None:
            return existing
        snapshot = _build_context_snapshot(db, user_id=user_id, parent_thread_id=parent.id,
                                           card_id=card_id, card=card, source=source)
        title = _title_from_snapshot(snapshot)

    thread = Thread(user_id=user_id, kind="inline", parent_thread_id=parent.id, title=title)
    db.add(thread)
    db.flush()
    db.add(Message(
        thread_id=thread.id, user_id=user_id, role="system",
        content=[], meta={"context_snapshot": snapshot},
    ))
    db.flush()
    return thread
```

### 7.3 `build_home_context_snapshot`（`services/home_context_service.py`）

```python
def build_home_context_snapshot(db: Session, *, user_id: int) -> dict:
    # user_profile
    user = db.scalar(select(PublicUser).where(PublicUser.id == user_id))
    streak = db.scalar(select(UserActivityStreak).where(UserActivityStreak.user_id == user_id))
    # today_plan_summary
    plan_card = load_latest_plan_card(db, user_id=user_id)
    today_summary = _extract_today_summary(plan_card) if plan_card else {"plan_id": None, "tasks_count": 0, "completed_count": 0, "pending_titles": []}
    # mastery_top3_weak
    top3 = db.scalars(
        select(UserKnowledgeState)
        .where(UserKnowledgeState.user_id == user_id)
        .order_by(UserKnowledgeState.mastery_score.asc())
        .limit(3)
    ).all()
    return {
        "source": "home",
        "user_profile": {
            "exam_code": getattr(user, "exam_code", None),
            "streak_current": int(getattr(streak, "current_streak_days", 0) or 0),
            "streak_longest": int(getattr(streak, "longest_streak_days", 0) or 0),
        },
        "today_plan_summary": today_summary,
        "mastery_top3_weak": [
            {"point_id": str(r.point_id), "mastery_score": float(r.mastery_score or 0)}
            for r in top3
        ],
    }
```

### 7.4 `run_orchestrated_turn`

```python
async def run_orchestrated_turn(*, thread_id, user_id: int, user_message_id) -> None:
    with SessionLocal() as db:
        context_snapshot, history = _load_prompt_inputs(db, thread_id=thread_id, user_id=user_id)

    assistant_message_id = _create_assistant_placeholder(
        thread_id=thread_id, user_id=user_id, user_message_id=user_message_id,
    )
    accumulator = _TextAccumulator(
        min_chars=int(settings.inline_stream_flush_min_chars),
        interval_ms=int(settings.inline_stream_flush_interval_ms),
    )
    started_at = time.perf_counter()
    usage_total = {"prompt": 0, "completion": 0}
    tool_rounds: list[dict] = []
    max_rounds = int(settings.tool_calling_max_rounds)

    try:
        for round_num in range(1, max_rounds + 2):  # +1 轮兜底强制文本
            is_force_text_round = (round_num == max_rounds + 1)
            messages = build_orchestrated_prompt(
                context_snapshot=context_snapshot, history=history, tool_rounds=tool_rounds,
            )
            tool_call_assembler = ToolCallAssembler()
            round_finish_reason = None
            async for chunk in deepseek.stream_chat_completion(
                messages=messages,
                timeout_seconds=int(settings.inline_llm_timeout_seconds),
                idle_timeout_seconds=int(settings.inline_llm_stream_idle_seconds),
                tools=to_deepseek_tools() if not is_force_text_round else None,
                tool_choice="none" if is_force_text_round else None,
            ):
                if chunk.usage:
                    usage_total["prompt"] += chunk.usage.get("prompt", 0)
                    usage_total["completion"] += chunk.usage.get("completion", 0)
                if chunk.tool_call_delta:
                    tool_call_assembler.feed(chunk.tool_call_delta)
                if chunk.text_delta:
                    _flush_text_delta(thread_id=thread_id, assistant_message_id=assistant_message_id,
                                      text_delta=accumulator.feed(chunk.text_delta))
                if chunk.finish_reason:
                    round_finish_reason = chunk.finish_reason
                    break

            if round_finish_reason == "tool_calls" and not is_force_text_round:
                tool_calls = tool_call_assembler.finalize()
                for tc in tool_calls:
                    result_or_error = await _execute_tool_call(
                        thread_id=thread_id, assistant_message_id=assistant_message_id,
                        user_id=user_id, round_num=round_num, tool_call=tc,
                    )
                    tool_rounds.append({
                        "round": round_num,
                        "tool_call_id": tc["id"],
                        "name": tc["name"],
                        "arguments": _safe_parse_json(tc["arguments"]),
                        "result_or_error": result_or_error,
                    })
                continue  # 继续下一轮 LLM
            else:
                break   # 普通文本结束 / force_text_round / 无 tool_calls

        tail = accumulator.drain()
        _flush_text_delta(thread_id=thread_id, assistant_message_id=assistant_message_id, text_delta=tail)
        if not accumulator.total_text().strip():
            # Force-text 兜底仍无输出
            fallback = "我调用了多次工具仍未得出明确答案，你可以换个问法再试一次。"
            accumulator.feed(fallback)
            _flush_text_delta(thread_id=thread_id, assistant_message_id=assistant_message_id,
                              text_delta=accumulator.drain())

        _emit_followup_actions(thread_id=thread_id, assistant_message_id=assistant_message_id, source="home")
        _finalize_assistant_success(
            thread_id=thread_id, assistant_message_id=assistant_message_id, user_id=user_id,
            full_text=accumulator.total_text(), usage=usage_total,
            latency_ms=int((time.perf_counter() - started_at) * 1000),
            tool_rounds_meta=[_summarize_round(r) for r in tool_rounds],
            stop_reason=("tool_rounds_exceeded" if len(tool_rounds) >= max_rounds else "complete"),
        )
    except deepseek.DeepSeekError as exc:
        # 与 Slice 6 一致的错误收尾
        ...
```

### 7.5 `_execute_tool_call`

```python
async def _execute_tool_call(*, thread_id, assistant_message_id, user_id: int, round_num: int, tool_call: dict) -> dict:
    name = tool_call.get("name") or ""
    tool_call_id = tool_call.get("id") or str(uuid4())
    raw_arguments = tool_call.get("arguments") or "{}"
    if len(raw_arguments) > settings.tool_arguments_max_chars:
        return _tool_error_event(thread_id, assistant_message_id, tool_call_id, name, round_num,
                                 code="arguments_too_large", message="arguments 超过上限")
    try:
        arguments = json.loads(raw_arguments)
        if not isinstance(arguments, dict):
            raise ValueError("arguments must be object")
    except Exception:
        return _tool_error_event(thread_id, assistant_message_id, tool_call_id, name, round_num,
                                 code="invalid_arguments_json", message="arguments 不是合法 JSON")

    # S8-C：强制去掉 LLM 传入的 user_id
    sanitized = {k: v for k, v in arguments.items() if k != "user_id"}

    spec = lookup(name)
    if spec is None:
        return _tool_error_event(thread_id, assistant_message_id, tool_call_id, name, round_num,
                                 code="unknown_tool", message=f"未知工具 {name!r}")

    # emit tool.call
    _append_event(thread_id=thread_id, message_id=assistant_message_id, event_name="tool.call",
                  payload={"message_id": str(assistant_message_id), "round": round_num,
                           "tool_call_id": tool_call_id, "name": name, "arguments": sanitized})
    t0 = time.perf_counter()
    try:
        with SessionLocal() as db:
            result = await asyncio.wait_for(
                spec.executor(db, caller_user_id=user_id, arguments=sanitized),
                timeout=float(settings.tool_execution_timeout_seconds),
            )
        duration_ms = int((time.perf_counter() - t0) * 1000)
        result_payload = _truncate_result(result)
        _append_event(thread_id=thread_id, message_id=assistant_message_id, event_name="tool.result",
                      payload={"message_id": str(assistant_message_id), "tool_call_id": tool_call_id,
                               "result": result_payload, "error": None, "duration_ms": duration_ms})
        return result_payload
    except asyncio.TimeoutError:
        duration_ms = int((time.perf_counter() - t0) * 1000)
        return _tool_error_event(thread_id, assistant_message_id, tool_call_id, name, round_num,
                                 code="tool_timeout",
                                 message=f"工具 {name} 执行超时",
                                 duration_ms=duration_ms)
    except ValidationError as exc:
        return _tool_error_event(thread_id, assistant_message_id, tool_call_id, name, round_num,
                                 code="invalid_arguments",
                                 message=f"参数校验失败: {exc.errors()[0].get('msg','invalid')}")
    except Exception as exc:
        duration_ms = int((time.perf_counter() - t0) * 1000)
        return _tool_error_event(thread_id, assistant_message_id, tool_call_id, name, round_num,
                                 code="tool_failed", message=str(exc) or "工具执行失败",
                                 duration_ms=duration_ms)
```

### 7.6 首页入口卡 `home_ask_agent_card` 构造

```python
# cards/home_ask_agent_card.py
def build_home_ask_agent_card(*, user_id: int) -> dict:
    return {
        "card_type": "home_ask_agent_card",
        "card_id": f"home_ask_agent_{user_id}",
        "state": "active",
        "payload": {"title": "向 Agent 自由提问", "hint": "问计划、问掌握度、问考纲，都可以。"},
        "actions": [{"action_id": "ask_agent", "label": "问 Agent", "kind": "primary", "handler": "server"}],
        "pinned": True,
    }
```

`thread_service.ensure_initial_home_messages` 追加：

```python
# retrospective / greeting / wrong_book_card 之后：
if not _home_already_has_ask_agent_card(db, thread=thread):
    _emit_card_update(db, thread=thread, card=build_home_ask_agent_card(user_id=thread.user_id))
```

---

## 8. 前端架构

### 8.1 目录扩展

```
apps/web/src/
├── components/agent/
│   ├── cards/
│   │   └── HomeAskAgentCard.vue     ← 新：首页 pinned 卡 renderer
│   └── parts/
│       └── ToolCallPart.vue         ← 新：可折叠工具调用条目
├── stores/
│   └── useAgentInlineStore.js       ← 改：支持 message.parts 里的 tool_call / tool_result
├── composables/agent/
│   └── useAgentInlinePage.js        ← 改：+ tool.call / tool.result 事件分支
└── components/agent/cards/registry.js  ← 改：+ home_ask_agent_card
```

### 8.2 `HomeAskAgentCard.vue`

- 头部：title（"向 Agent 自由提问"）+ hint 副标
- 底部：1 个 primary 按钮 "问 Agent"；点击 → `postAction({card_id, action_id:'ask_agent', payload:{}, idempotency_key})` → 拿 `response_result.thread_id` → `router.push('/agent/inline/'+thread_id)`

### 8.3 `useAgentInlinePage.js` 扩展

```js
// 事件分支
switch (event.event_name) {
  case 'message.start': /* Slice 6 已有 */ break
  case 'content.delta': /* Slice 6 已有 */ break
  case 'tool.call':
    store.appendToolCall(event.payload.message_id, {
      tool_call_id: event.payload.tool_call_id,
      name: event.payload.name,
      arguments: event.payload.arguments,
      round: event.payload.round,
      status: 'running',
    })
    break
  case 'tool.result':
    store.completeToolCall(event.payload.message_id, event.payload.tool_call_id, {
      result: event.payload.result,
      error: event.payload.error,
      duration_ms: event.payload.duration_ms,
      status: event.payload.error ? 'error' : 'ok',
    })
    break
  case 'message.end': /* Slice 6 已有 */ break
  case 'error': /* Slice 6 已有 */ break
}
```

### 8.4 Store 形态

assistant message 的 `parts` 数组新增 `type:'tool_call'` 项：

```js
{
  type: 'tool_call',
  tool_call_id,
  name,
  arguments,
  round,
  status: 'running' | 'ok' | 'error',
  result?,
  error?,
  duration_ms?,
}
```

渲染顺序按插入顺序（tool_call 在 text 之前；DeepSeek 行为：tool_call 先、文本后）。

### 8.5 `ToolCallPart.vue`

- 默认折叠：`🔧 调用了 <code>{name}</code> <span class="muted">{duration_ms}ms</span>`
- 展开：3 个 `<pre><code>` 块（arguments / result / error），只展示其中有值的
- `status='running'`：显示 spinner + "执行中…"；收到 tool.result 后自动切换

### 8.6 registry.js

```js
export const CARD_RENDERERS = {
  // ... existing ...
  home_ask_agent_card: () => import('@/components/agent/cards/HomeAskAgentCard.vue'),
}
```

---

## 9. 配置新增

`apps/agent/.env.example`：

```bash
# Slice 8: tool-calling 编排
TOOL_CALLING_MAX_ROUNDS=3
TOOL_EXECUTION_TIMEOUT_SECONDS=8
TOOL_ARGUMENTS_MAX_CHARS=4000
TOOL_RESULT_MAX_CHARS=8000

# AGENT_FORCE_ACTION_ERROR 新增可选值：
#   - home_ask_agent_card.ask_agent
```

`app/core/config.py` 新增字段：

```python
tool_calling_max_rounds: int = 3
tool_execution_timeout_seconds: int = 8
tool_arguments_max_chars: int = 4000
tool_result_max_chars: int = 8000
```

---

## 10. 文件清单

### apps/agent

| 文件 | 作用 | 新/改 |
|------|------|-------|
| `app/services/tools/__init__.py` | 导入所有工具、导出 registry 入口 | 新 |
| `app/services/tools/base.py` | `ToolSpec` / `ToolError` | 新 |
| `app/services/tools/registry.py` | `_REGISTRY` / `register_tool` / `lookup` / `to_deepseek_tools` | 新 |
| `app/services/tools/get_today_plan.py` | 只读烟雾工具 1 | 新 |
| `app/services/tools/get_mastery_summary.py` | 只读烟雾工具 2 | 新 |
| `app/services/deepseek.py` | `stream_chat_completion` 签名扩 `tools/tool_choice`；`StreamChunk` 加 `tool_call_delta`；`ToolCallAssembler` | 改 |
| `app/services/inline_service.py` | `create_or_get_inline_thread` 父线 allowlist 扩 home；`_build_context_snapshot` 分支；新增 `run_orchestrated_turn`、`_execute_tool_call`、`_tool_error_event`、`_summarize_round`；`build_orchestrated_prompt` | 改 |
| `app/services/home_context_service.py` | `build_home_context_snapshot` | 新 |
| `app/services/handlers/home_ask_agent_card.py` | `HomeAskAgentCardAskAgentHandler` | 新 |
| `app/services/handlers/__init__.py` | 注册新 handler | 改 |
| `app/cards/home_ask_agent_card.py` | 卡片 builder | 新 |
| `app/services/thread_service.py` | `ensure_initial_home_messages` 追加 `home_ask_agent_card`；**home thread 作为 inline 父线时的 `build_thread_stream` 分派不变**（home 已走 `ensure_initial_home_messages`） | 改 |
| `app/api/v1/threads.py` | `POST /threads/{id}/messages` 分派 home-origin inline → `run_orchestrated_turn`；practice/review inline 继续走 `run_inline_streaming_turn` | 改 |
| `app/prompts/home_orchestrator.md` | System prompt v1.0 | 新 |
| `app/core/config.py` | +4 字段 | 改 |
| `tests/test_tool_calling_slice8.py` | registry / JSONSchema 生成 / user_id 覆写 / arguments 校验 / tool_timeout / 多轮循环 / 超限兜底 / `get_today_plan` / `get_mastery_summary` / home-origin inline 创建复用 / 流式事件序列 | 新 |
| `tests/test_schema_bootstrap.py` | 断言 alembic head 仍 = `0006_slice7_retrospective` | 改 |

### apps/web

| 文件 | 作用 | 新/改 |
|------|------|-------|
| `src/components/agent/cards/HomeAskAgentCard.vue` | 首页 pinned 卡 | 新 |
| `src/components/agent/cards/registry.js` | 注册 `home_ask_agent_card` | 改 |
| `src/components/agent/parts/ToolCallPart.vue` | 工具调用可折叠条目 | 新 |
| `src/stores/useAgentInlineStore.js` | message.parts 支持 tool_call 项；`appendToolCall` / `completeToolCall` | 改 |
| `src/composables/agent/useAgentInlinePage.js` | + `tool.call` / `tool.result` 事件分支 | 改 |
| `src/views/AgentInlineView.vue` | 在消息列表里渲染 `parts[type='tool_call']` → `ToolCallPart` | 改（小） |
| `tests/unit/components/agent/HomeAskAgentCard.spec.js` | 新 | 新 |
| `tests/unit/components/agent/ToolCallPart.spec.js` | 折叠/展开 / error 态 | 新 |
| `tests/unit/stores/useAgentInlineStore.slice8.spec.js` | appendToolCall / completeToolCall / 事件顺序 | 新 |

### apps/api

无改动。

合计：后端约 8 新文件 + 7 改文件；前端约 4 新文件 + 3 改文件；无 npm 新依赖；无 alembic 新迁移。

### 不动

- Slice 1–7 其余所有文件
- `apps/web/src/views/AgentInlineView.vue` 的大部分结构（仅新增 `ToolCallPart` 渲染分支）
- `apps/web/src/services/agentInlineClient.js`（POST /threads/{id}/messages 路径完全复用）
- `apps/agent/app/services/stream_service.py`（轮询模式自然承载 tool.call / tool.result 事件）
- `apps/agent/app/services/practice_service.py` / `review_service.py` / `retrospective_service.py`（Slice 8 不碰业务流）

---

## 11. 提交序列

| 顺序 | commit message | 范围 |
|---:|---|---|
| 1 | `docs(kaoyan-agent): Slice 8 design` | 本文件；更新 `kaoyan_agent_slice_plan.md` 索引行 |
| 2 | `feat(agent): tool registry and two read-only smoke tools` | `services/tools/{__init__,base,registry,get_today_plan,get_mastery_summary}.py` + 单测（Mock DB） |
| 3 | `feat(agent): DeepSeek streaming with tool-calling support` | `stream_chat_completion` 扩 `tools/tool_choice`；`ToolCallAssembler`；单测 mock DeepSeek SSE tool_calls 分片 |
| 4 | `feat(agent): home-origin inline thread and ask_agent card` | `create_or_get_inline_thread` 扩 home；`build_home_context_snapshot`；`home_ask_agent_card` 构造 + handler + 注册；`ensure_initial_home_messages` 追加 pin 卡；`prompts/home_orchestrator.md` |
| 5 | `feat(agent): orchestrated turn runtime with 3-round cap` | `run_orchestrated_turn` + `_execute_tool_call` + JWT user_id 覆写 + 超时/超限兜底 + `messages.meta.tool_rounds`；`POST /threads/{id}/messages` 分派 home → 编排路径；覆盖性测试 |
| 6 | `feat(web): home ask agent card and tool call renderer` | HomeAskAgentCard + registry + ToolCallPart + store / composable 扩 + inline view 渲染分支 |
| 7 | （可选）`fix(*)` | 手测 bug 专项修 |

---

## 12. 验收脚本（PR merge gate）

| # | 操作 | 预期 |
|---|------|------|
| 0 | `cd apps/agent && alembic current` | head 仍为 `0006_slice7_retrospective`；Slice 8 无 schema 变更 |
| 1 | 登录新用户 → 访问 `/agent` 首页 | retrospective / greeting / wrong_book 之后可见 pinned `home_ask_agent_card` 卡；按钮 "问 Agent" |
| 2 | 点 "问 Agent" | `/cards/action {action_id:'ask_agent'}` 返 `{thread_id, origin:'home'}`；跳 `/agent/inline/<id>`；消息区空；顶部 bar 可读 "自由追问" 标题 |
| 3 | 打字 "我今天有什么计划" → 发送 | SSE 推 user 3 事件；assistant `message.start` 后 1~2 轮 `tool.call get_today_plan` + `tool.result`（前端见折叠条目）；随后文本回答列出任务；`message.end stop_reason=complete` |
| 4 | 打字 "我哪科最弱" | 同上，触发 `get_mastery_summary`，回答列出 Top3 弱点 |
| 5 | 打字 "你好" 这种不需要调工具的问题 | 无 `tool.call` 事件；直接文本回答 |
| 6 | 检查 DB：`thread_events WHERE event_name IN ('tool.call','tool.result')` | 每轮工具调用恰好 1 条 `tool.call` + 1 条 `tool.result`；`message_id` 均指向同一 assistant message；`tool.call.payload.arguments` **不含** `user_id` 字段（即便 LLM 传入也被剥离） |
| 7 | `messages.meta.tool_rounds` 检查 | assistant message 的 `meta.tool_rounds` 数组长度 = 实际调用次数；每项含 `round / tool_call_id / name / duration_ms / status` |
| 8 | 再次从首页点 "问 Agent" | 复用同一 inline thread（`thread_id` 相同）；历史保留；顶部 bar 仍显示 "自由追问" |
| 9 | F5 `/agent/inline/<id>` | SSE 完整回放：user 文本、assistant `tool.call` / `tool.result` 折叠条目、文本、followup_actions；无重复事件 |
| 10 | 断点续传：带 `Last-Event-ID` | 仅收到新事件；历史不重 |
| 11 | 模拟 LLM 连续 4 轮都要求调工具（mock `stream_chat_completion` 每轮都返 `finish_reason='tool_calls'`）| 前 3 轮正常调用 `get_today_plan`；第 4 轮 `tool_choice='none'` 强制文本；`message.end.stop_reason='tool_rounds_exceeded'`；前端显示兜底文本 |
| 12 | `TOOL_EXECUTION_TIMEOUT_SECONDS=1` + mock 让 `get_today_plan` 睡 3 秒 | `tool.result.error = {code:'tool_timeout', ...}`；LLM 看到 error 后能继续给出文本回答；`meta.tool_rounds[].status='error'` |
| 13 | `AGENT_FORCE_ACTION_ERROR=home_ask_agent_card.ask_agent` | handler 抛错；前端卡片显示错误；不创建 inline thread |
| 14 | `pytest apps/agent/tests -q` + `cd apps/web && npm run test:unit && npm run build` + 回归 Slice 6 inline（practice 题卡点"问 Agent"）| 全绿；`run_inline_streaming_turn` 路径（practice/review inline）不受影响；新增 test_tool_calling_slice8.py 覆盖 §12.1–12.12 主要断言 |

---

## 13. 已知风险 & 决策

| 风险 | 缓解 |
|------|------|
| DeepSeek tool_calls SSE 分片与 OpenAI 不完全一致（arguments 可能整段给、也可能字符级分片）| `ToolCallAssembler` 按 `index` slot 累加字符串；测试用已知 fixture 覆盖两种形态 |
| LLM 调同一工具无限循环（每轮都 `get_today_plan`）| `max_rounds=3` 硬上限 + `tool_choice='none'` 第 4 轮兜底；不做"同名 tool 已调过就跳过"（LLM 可能有意获取最新数据） |
| `get_today_plan` 返回 null / 用户无 active plan | 工具返回 `{plan_id:null, tasks:[], note:'用户尚无 active 学习计划'}`；LLM 自主回退文本 |
| LLM 传入 `user_id` 企图越权 | S8-C：runtime 在 `arguments` 进 executor 前 pop `user_id`；`caller_user_id` 只从 thread.user_id 来；覆盖测试断言 |
| `arguments` JSON 过大（LLM 塞巨型字符串）| `tool_arguments_max_chars=4000`；超限返 `tool_result.error={code:'arguments_too_large'}` |
| 工具结果过大（未来 `search_questions_by_point` 可能返几百题）| `tool_result_max_chars=8000` 截断并附 `truncated:true`；Slice 8 两个工具结果都远小于上限，属于前瞻性防御 |
| 工具执行超时后 OS 线程无法被 `asyncio.wait_for` 立即中断（详见 §13.1） | Slice 8 两个只读工具足够快，先接受；Slice 9 接入副作用工具前必须补齐，见 §13.1 |
| home-origin context_snapshot 过时（用户在追问期间完成了任务）| 接受：snapshot 只是"起点画像"；LLM 要最新数据时可调 `get_today_plan`；不做 snapshot 自动失效 |
| home-origin `context_snapshot.card_id` 与 "不按 card_id 区分" 容易混淆 | 实现保留 `card_id` 仅作 provenance；复用判定只看 `parent_thread_id + kind='inline' + source='home'` |
| Multi tool_call 在一轮里并行返回 | Slice 8 顺序执行（`for tc in tool_calls`）；不用 `asyncio.gather`，因为 2 个只读工具共享 `SessionLocal()` 的行为不必并发；未来若多副作用工具并行有需要再升 |
| tool_result 在 prompt 历史里每轮都累加，长对话下 token 涨 | 接受：home-origin inline 窗口 10 轮内已控；未来做 tool_result 摘要/淘汰再单独 slice |
| `run_orchestrated_turn` 与 `run_inline_streaming_turn` 两条路径分叉维护 | 两条路径差异足够大（tool-calling 的状态机、`message.end.stop_reason` 枚举、`meta.tool_rounds` 都不同）；强行统一会引入复杂 if 分支；接受并行存在；未来 practice/review inline 也需要工具时再合并 |
| DeepSeek `tools` 参数带 `parameters` 空 schema 是否接受 | Pydantic `BaseModel` 空类的 `model_json_schema()` 返 `{"type":"object","properties":{},"title":"GetTodayPlanArgs"}`，OpenAI 兼容；已在多个 SDK 跑过 |
| Tool-call 前端折叠条目挤占 MarkdownPart 视觉空间 | `ToolCallPart` 默认折叠，单行高度；展开后最大高度 `max-height: 320px` + 内部 scroll |
| 首页 "问 Agent" 卡与未来 composer 形态冲突 | 接受：卡是过渡形态；Journey #7 Q12 完整版上常驻 composer 时，同 commit 里移除 `home_ask_agent_card`（同 registry / handler 注销） |
| Tool schema 在模型层做 Pydantic 校验失败 → 前端看不到人性化错误 | `_execute_tool_call` 捕获 `ValidationError` 转 `tool_result.error = {code:'invalid_arguments', message:<first error msg>}`；LLM 拿到 error 会自己修正（通常会重调） |
| Tool 参数的 Pydantic 校验发生在 executor 线程内 | Slice 8 接受这点线程开销；工具数量或副作用增加后，再把 schema 校验前移到 `_parse_tool_arguments` 之后 |

### 13.1 Slice 9 硬前置：tool executor 超时兜底

**现状（Slice 8 已知、已接受）**

`_execute_tool_call` 用 `asyncio.wait_for(asyncio.to_thread(_run_tool_executor, ...))` 实现单次工具超时（`tool_execution_timeout_seconds=8`）。Python 的 `asyncio.to_thread` 本质是把 `_run_tool_executor` 丢进默认线程池运行，`wait_for` 到点只会取消等待它的协程，**不会终止已经运行的 OS 线程**。也就是说：

- 一个挂住的工具调用，前端会按 `tool_timeout` 收场；
- 但后台线程仍占着 `SessionLocal()`、连接池连接、以及那个阻塞的 `db.scalar(...)`，直到 SQL/IO 自己返回；
- 如果线程池饱和（默认 `max_workers = min(32, os.cpu_count() + 4)`），后续调用会排队。

Slice 8 两个工具都是只读、查单用户行数据的快查询（`StudyPlan` / `PlanTask` / `UserKnowledgeState`），实测远低于 8s，僵尸线程积累的概率接近 0。

**Slice 9 合并闸门新增一条**

Slice 9 开始引入有副作用的工具（`commit_question_attempt` / `generate_next_day_plan` / `write_learning_activity` 等），写操作 + 复杂查询 + 第三方 HTTP 都可能真正挂住几十秒。在第一个副作用工具 PR 合并前，必须同步落地：

1. **DB 层 statement_timeout**：`SessionLocal` 的 engine URL 或 `connect_args` 加 PG `statement_timeout=<tool_execution_timeout_seconds * 1000 - 500>`（略小于 asyncio 超时，确保 DB 先断），事务级 `SET LOCAL statement_timeout` 更好；
2. **HTTP 客户端硬超时**：所有出网工具用 `httpx.Timeout(connect=2, read=<timeout-1>, write=2, pool=1)` 之类的明确 read timeout，不要依赖默认；
3. **线程池饱和监控**：在 `/healthz` 或指标里暴露 `asyncio.get_event_loop()._default_executor._work_queue.qsize()`（或切到有显式 `ThreadPoolExecutor` 的实现），便于告警；
4. **Slice 9 验收脚本**加一条：模拟工具执行 ≥ `tool_execution_timeout_seconds + 2`，断言 DB 连接池不泄漏（前后 `SELECT count(*) FROM pg_stat_activity` 不变）。

在上述四点就位之前，Slice 9 **不允许**合并任何有副作用、或可能触发非平凡 DB 查询 / 出网调用的工具。

---

## 14. Slice 8 明确不做

| 功能 | 延后 |
|------|-----|
| 意图分类 `classify_ad_hoc_intent` | Slice 9（Journey #12 主链路） |
| 知识点学习卡 / 临时调整今日计划 / 偏离判定 | Slice 9 |
| 有副作用的工具（`commit_question_attempt / search_questions_by_point / fetch_concept_explanation / render_card / generate_next_day_plan / write_learning_activity / get_wrong_book`）| Slice 9+ |
| 首页常驻 composer / `@` mention / 指令 | v1.1 |
| 多 tool_call 并行 asyncio.gather | 需要时补丁 slice |
| Tool 调用审批 UI（让用户确认是否让 Agent 调工具）| v1.1 |
| Tool-call 结果跨 turn 缓存 | v1.1 |
| 跨 inline thread 长记忆 / pgvector | v1.1 |
| Tool observability（`tool_invocations` 独立表 / 埋点面板）| Observability slice |
| `messages.role='tool'` 正式化（独立 message 行）| 合并 message role CHECK 化时一起做 |
| Tool 鉴权分层（工具内部再校验 permission）| Journey #12 或更后 |
| Tool 自动重试 | v1.1 |
| Tool 输入/输出 schema 从 DB/配置文件加载（非硬编码）| v1.1 |
| 非 DeepSeek 模型适配 | 独立模型路由 slice |

---

## 15. PR 描述模板

```
## Summary

Walking Skeleton Slice 8 (Web-first): LLM Tool-Calling Orchestration Infrastructure
— from the home page, user clicks a pinned "问 Agent" button → home-origin inline thread
opens → types a question → backend registers tools + orchestrates up to 3 rounds of
{LLM → tool_call → tool_result → LLM} → final answer streams back with Markdown +
collapsible tool-call entries. Ships 2 read-only smoke tools (get_today_plan /
get_mastery_summary); no side-effect tools this slice.

apps/agent:
- No Alembic revision (schema no-op); alembic_version stays at 0006_slice7_retrospective
- services/tools/: registry + Pydantic schema → JSONSchema adapter + two read-only tools
- deepseek.stream_chat_completion: adds tools / tool_choice params; StreamChunk gains
  tool_call_delta; ToolCallAssembler aggregates OpenAI-style streaming tool_call chunks
- inline_service.create_or_get_inline_thread: parent kind allowlist extended to {home, practice, review}
- home_context_service.build_home_context_snapshot: user_profile + today_plan_summary + mastery_top3_weak
- inline_service.run_orchestrated_turn: new function driving home-origin inline with the
  3-round tool-calling loop; practice/review inline keeps run_inline_streaming_turn path
- _execute_tool_call: timeout enforcement, JWT user_id overwrite (S8-C), emits tool.call / tool.result
  ThreadEvents; assistant message.meta.tool_rounds summarises each round
- home_ask_agent_card: new card_type with single ask_agent action; ensure_initial_home_messages pins it
- POST /threads/{id}/messages: dispatches home-origin inline → run_orchestrated_turn
- prompts/home_orchestrator.md: system prompt (version 1.0)

apps/web:
- HomeAskAgentCard.vue registered in cards/registry.js
- ToolCallPart.vue: collapsible tool-call entry (running / ok / error states)
- useAgentInlineStore / useAgentInlinePage extended to handle tool.call / tool.result
- No new route, view, or composer (reuses Slice 6 inline infrastructure)

## Test plan
- [ ] alembic current → still 0006_slice7_retrospective; no schema diff
- [ ] pytest apps/agent/tests -q green (new test_tool_calling_slice8.py + Slice 1–7 regressions)
- [ ] Home page shows pinned "问 Agent" card; click opens empty inline view (home-origin)
- [ ] "我今天有什么计划" triggers tool.call get_today_plan → tool.result → text answer lists tasks
- [ ] "我哪科最弱" triggers tool.call get_mastery_summary → answer lists top-3 weak point_ids
- [ ] Plain "你好" question produces no tool.call
- [ ] thread_events shows tool.call / tool.result rows; arguments payload has no user_id
- [ ] Mock 4-round tool-call loop → 4th round uses tool_choice='none'; message.end stop_reason='tool_rounds_exceeded'
- [ ] TOOL_EXECUTION_TIMEOUT_SECONDS=1 + sleep 3 tool → tool.result.error = {code:'tool_timeout'}
- [ ] Re-click "问 Agent" on home → same thread_id; F5 → full replay including tool_call entries
- [ ] Slice 6 practice/review "问 Agent" still works unchanged (run_inline_streaming_turn path)
- [ ] apps/web unit + build green

## Rollback

No migration. Revert = full rollback: home_ask_agent_card disappears from home;
create_or_get_inline_thread's allowlist contracts back to {practice, review};
two new tools and registry become dead code; two new SSE events stop firing;
existing practice/review inline (Slice 6) is untouched.
```
