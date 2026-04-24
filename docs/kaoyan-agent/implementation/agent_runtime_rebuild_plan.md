# Agent Runtime 重构迁移计划 v1.6

本文档配套规范：[../ui/card-system.md](../ui/card-system.md)
Gap 分析：见本目录 README / 上游讨论记录
决策：采用**重构派 + LangGraph 框架集成** —— 以 LangGraph StateGraph 为编排骨架、Pydantic AI 承接 Generator，重新设计 Agent Runtime，替换现有 `service 决定 → emit 卡片` 的散布式决策模式。

> **⚙️ 单人开发版本（v1.4 起）**
>
> 本文档面向**个人开发者**，作者一人承担产品 / 架构 / 前后端 / Eval 等全部角色。
>
> 已相应去除：多角色签字、团队 LangGraph 分享、A/B 对比、同行评审、Playwright 全套 E2E 等团队协同产物。
>
> 时间估算按"**作者自己的工作小时**"计，总量约 40-50 人周，换算成日历周数取决于作者每周投入时间（全职约 9 周；每周 20h 约 10-12 个月；每周 40h 约 6-7 个月）。

## 应用架构说明（v1.2 关键修正）

仓库里有两个独立的后端应用，**本次重构只针对 `apps/agent`**：

| 应用 | 职责 | 本次重构范围 |
|---|---|---|
| **`apps/api`** | 认证 / 题库 / 答题记录 / 错题本 / 笔记 / 讲解 / 评论 / 管理端 API | **不重构，长期保留**。Agent Runtime 会通过 HTTP 调用它读题库、写答题数据 |
| **`apps/agent`** | Agent Runtime（卡片生成、对话、编排）| **重构目标**。现有 service-emit 模式将被 LangGraph + Pydantic AI 架构替代 |

下文所有 `apps/agent/...` 路径指的是重构后的目录结构；所有 `apps/api/...` 路径则是保持现状的既有应用。

**版本演进**：
- v1.1：引入 LangGraph 替代自研 Orchestrator/Router/EventQueue；引入 Pydantic AI 替代自研 Generator 框架；总工期从 8-10 周缩短至 **7-9 周**。
- v1.2：修正 Agent Runtime 所在应用路径（`apps/api` → `apps/agent`）。原 v1.1 误以为 Agent 代码在 `apps/api`，实际 Agent 后端是独立应用 `apps/agent`。
- v1.3：集成 apps/agent 精确 gap 分析。§5.1 数据迁移精确到 4 个 alembic 版本；Phase 3 工作量说明（5 大 service 合计 4400 行需拆分）；Phase 7 加入 countdown → AgentHome 常驻区；Phase 10 加入旧学习端路由退役表 + 触发条件；§8 新增两条风险。
- v1.4：转为单人开发版本。4 个前置决策已确定（coach_persona 来源 / immersion_lock 存储 / version 递增语义 / apps/agent↔apps/api 边界）；去除团队协同产物（签字 / 分享 / A/B / 同行评审 / Playwright 全套）；Eval 样本规模压缩；§9 改写为单人工作量视角。
- v1.5：LLM 方案调整为 **DeepSeek V4 单厂商**（原 Anthropic Haiku/Sonnet/Opus 三档改为 deepseek-v4-flash + deepseek-v4-pro 两档）。原因：国内网络环境下 Anthropic API 直连不稳定，不具备生产可用性。Phase 0 POC 脚本同步简化：删除 Anthropic 稳定性打卡、只保留 LangGraph + DeepSeek + PostgresSaver 三方冒烟。Eval 通过率门槛统一为 ≥ 85%。
- v1.6：Phase 10 按当前“个人开发、未考虑上线”的真实语境重写：当前只做本地整理、依赖锁定、文档同步和无引用扫描；旧 service 删除、feature flag 移除、旧学习端路由退役、生产监控和值守全部转为未来上线前/后再评估事项。

---

## 0. 背景与目标

### 0.1 为什么重构而不是演进

Gap 分析显示：

- 基础设施（FastAPI / SQLAlchemy / PostgreSQL / SSE）健康，**可全量保留**
- 但**控制流方向反了**：现状是 `diagnostic_service / plan_service / ...` 各自决定何时推卡片，规范要求"LLM 决策 → Orchestrator 分发 → Generator 生成"
- 演进派（逐模块替换）的问题：旧 service 的"决策+生成"耦合深，每替一个都要同步改 LLM prompt 和前端渲染，中间态极不稳定
- 重构派一次性建立新的 Agent Runtime，旧 service 整体退役，**过渡期更短、最终状态更干净**

**代价**：重构期间业务迭代放缓，约 7-9 周只做地基；但考虑到当前处于 Web-first pivot 阶段（桌面刚删、前端就地改造），这是上重构的最佳时机。

### 0.2 为什么引入 LangGraph + Pydantic AI

如果从零搓 Orchestrator / Router / EventQueue / State checkpointing / Streaming 整套机制，自研成本约 2-3 周，且容易在边缘场景（断线恢复、人机协作、多步骤回滚）掉坑。

**LangGraph** 是 LangChain 出品的 graph-based agent 编排库，正好覆盖：

- **StateGraph**：以状态机方式组织 agent 流程，节点（LLM 调用 / 工具调用 / 规则判断）+ 边（条件路由）
- **Checkpointing**：PostgreSQL 后端存 agent 状态，断线重连 / 长会话恢复开箱即用
- **Streaming**：原生支持 SSE / WebSocket 流式输出
- **Human-in-the-loop**：interrupt 机制，我们"用户承诺动作"语义天然 fit
- **多 LLM 编排**：不同节点用不同模型（Router=deepseek-v4-flash 快决策、Generator/Conversation=deepseek-v4-pro 质量优先）

**Pydantic AI** 负责 Generator 的结构化输出——payload 字段级类型安全 + schema 校验，替代自研 jsonschema 校验层。

**业务规则仍然自研**：硬栏、对话缓冲区、coach_persona 适配、沉浸期规则、对话-结构同步这些**规范层的契约**由我们写在 LangGraph 节点和 prompt 里，框架不碰。

### 0.3 重构的目标状态

一句话：**前端和后端都是 LLM 的渲染端**——前端渲染 UI，后端渲染业务能力（题库、数据、规则），**真正的决策全部由 Agent Runtime 承接**。

具体要达到的能力（对齐 [card-system.md](../ui/card-system.md) §4）：

- 12 种 card_type 的 payload schema 运行时强校验
- LLM 通过 tool-calling 而非自由文本生成卡片指令
- 沉浸期阻塞与优先级调度（LangGraph 节点 + Redis 延迟队列）
- Router / Generator / Conversation 两档模型分级（Router 用 deepseek-v4-flash；Generator 与 Conversation 用 deepseek-v4-pro）
- 硬数据由后端只读注入，模型不得直接写
- 溯源线、coach_persona、对话-结构同步、22:30 兜底、主动推送全部上线

---

## 1. 目标架构

### 1.1 架构总览

```
┌─────────── Frontend (apps/web) ─────────────────────┐
│                                                      │
│  MessageStream · CardPart · CardOpenSurface          │
│  ├─ canvas mode (split: chat | card)                 │
│  ├─ immersive mode (card only + selection popover)   │
│  └─ modal mode (overlay)                             │
│                                                      │
│  Cross-cutting primitives:                           │
│  · useSelectionAskAI · OriginTrail · DraftStore      │
│  · DialogueStructureSync · MarginaliaLayer           │
│                                                      │
└──────────────────────┬───────────────────────────────┘
                       │ SSE / WebSocket（双向事件流）
┌──────────────────────┴───────────────────────────────┐
│                Agent Runtime (apps/api)              │
│                                                      │
│  ┌──────── Orchestrator (LangGraph StateGraph) ────┐ │
│  │                                                  │ │
│  │   [immersion_check] ─────→ (if blocked) [defer]  │ │
│  │         ↓                                        │ │
│  │      [router]  ─── deepseek-v4-flash                     │ │
│  │         │                                        │ │
│  │    ┌────┴──────────┬─────────────┐               │ │
│  │    ↓               ↓             ↓               │ │
│  │ [conversation]  [generator]   [update_card]      │ │
│  │   deepseek-v4-pro      deepseek-v4-pro                       │ │
│  │    │               ↓                             │ │
│  │    │          [guard_post]                       │ │
│  │    └──────→   [persist] ──→ [emit_sse]           │ │
│  │                                                  │ │
│  │  · Checkpointer: PostgresSaver（LangGraph 官方） │ │
│  │  · Deferred: Redis 延迟队列（沉浸期阻塞事件）     │ │
│  └──────────────────────────────────────────────────┘ │
│                                                      │
│  ┌──────────────── LLM 调用层 ────────────────────┐  │
│  │                                                │  │
│  │  Provider 抽象通过 langchain-core BaseChatModel：│  │
│  │  · langchain-deepseek   (v4-flash / v4-pro)     │  │
│  │  · langchain-deepseek    (fallback / 成本敏感)  │  │
│  │                                                │  │
│  │  节点内直接调用，不再自研 Provider 封装          │  │
│  │                                                │  │
│  │  Generators (Pydantic AI)                      │  │
│  │  ├─ Plan · Question · Summary · Explanation    │  │
│  │  └─ WrongBook · Retrospective · SelfAssessment │  │
│  │                                                │  │
│  └────────────────────────────────────────────────┘  │
│                                                      │
│  ┌──────────────── 状态与记忆 ────────────────────┐  │
│  │                                                │  │
│  │  UserProfile (含 coach_persona · 自评历史)     │  │
│  │  SessionState (含 immersion_lock)              │  │
│  │  PlanState (long/mid/today 版本链)             │  │
│  │  WrongBookState (含偏好信号)                   │  │
│  │  CardHistory (含 origin 追踪)                  │  │
│  │  RetrospectiveArchive                          │  │
│  │                                                │  │
│  └────────────────────────────────────────────────┘  │
│                                                      │
│  ┌──────────────── 后台服务 ──────────────────────┐  │
│  │                                                │  │
│  │  Scheduler (APScheduler · 独立于 LangGraph)    │  │
│  │  ├─ 22:30 兜底复盘                             │  │
│  │  ├─ 错题毕业/到期批处理                         │  │
│  │  └─ 长期计划阶段切换触发                        │  │
│  │                                                │  │
│  │  ProactiveEngine                               │  │
│  │  └─ 监测推送时机 → 统一走 LangGraph 入口         │  │
│  │                                                │  │
│  └────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────┘
                        │
┌──────────────────────┴───────────────────────────────┐
│              数据层 (PostgreSQL + Redis)             │
│                                                      │
│  PostgreSQL (学习数据 · 卡片历史 · 用户画像 · checkpoints)│
│  Redis (会话状态 · 延迟队列 · SSE 连接映射)           │
└──────────────────────────────────────────────────────┘
```

### 1.2 分层职责

**实现约定**：Orchestrator、Router、Guard（部分）、immersion 检查统一实现为 **LangGraph 节点**；Generators 通过 **Pydantic AI** 产出结构化 payload；LLM provider 通过 `langchain-core` 的 `BaseChatModel` 抽象，**不再自研 Provider 封装层**。

| 层 | 职责 | 实现 | 禁止 |
|---|---|---|---|
| **Orchestrator** | 接收用户 action 或系统触发，编排下一步（对话/生成/延后）| LangGraph StateGraph | 不直接生成 payload 内容 |
| **Router** | 快速决策：这个输入需要什么类型的响应（v4-flash 级决策）| LangGraph 节点 + 条件边 | 不参与内容生成 |
| **Guard** | schema 校验、action 白名单、state 转换合法性 | 独立 Python 模块 + Pydantic + jsonschema | 不做业务决策 |
| **Immersion 检查** | 检查 immersion_lock，决定 defer | LangGraph 节点 | 不做决策，只按规则判断 |
| **Deferred Queue** | 沉浸期延迟事件的队列与重放 | Redis (独立于 LangGraph) | 不做决策，只按规则调度 |
| **ConversationAgent** | 主对话回应、coach_persona 语气落地、tool-calling 触发卡片生成 | LangGraph 节点（deepseek-v4-pro）| 不直接写硬数据 |
| **Generators** | 按 card_type 生成合法 payload；接受 Orchestrator 注入的硬数据 | Pydantic AI 结构化输出 + LangGraph 节点包装 | 不决定何时生成、不跨卡调度 |
| **State Store** | 状态真相源，所有模块读同一份 | PostgreSQL + Redis + LangGraph Checkpointer | 不做业务逻辑 |
| **Scheduler** | 时间触发（22:30 复盘、到期批处理）| APScheduler（独立于 LangGraph 的同进程线程池）| 不绕过 Orchestrator 直接推卡 |
| **ProactiveEngine** | 监测推送机会，走标准 Orchestrator 入口 | 独立 Python 服务调用 LangGraph | 不做硬编码推送 |

**最重要的铁律**：**所有卡片生成路径必须经过 LangGraph Orchestrator**。没有旁路、没有后门。旧 service 里"service 直接 emit 卡片"的模式一律废除。

### 1.3 核心组件清单（新建 / 扩展）

| 模块路径（建议）| 职责 | 估工 |
|---|---|---|
| `apps/agent/orchestrator/graph.py` | LangGraph StateGraph 定义 | 0.5 周 |
| `apps/agent/orchestrator/state.py` | AgentState TypedDict | 0.2 周 |
| `apps/agent/orchestrator/nodes/immersion.py` | immersion_check 节点 | 0.3 周 |
| `apps/agent/orchestrator/nodes/router.py` | Router 节点（deepseek-v4-flash）| 0.3 周 |
| `apps/agent/orchestrator/nodes/conversation.py` | ConversationAgent 节点 | 0.8 周 |
| `apps/agent/orchestrator/nodes/generator_dispatch.py` | 按 card_type 分发到具体 Generator | 0.2 周 |
| `apps/agent/app/orchestrator/nodes/guard.py` | Guard 节点 + Pydantic + jsonschema | 0.4 周 |
| `apps/agent/orchestrator/nodes/persist.py` | 持久化 + SSE emit 节点 | 0.3 周 |
| `apps/agent/orchestrator/deferred_queue.py` | Redis 延迟队列（沉浸期事件）| 0.3 周 |
| `apps/agent/generators/` | 7 个 Generator（Pydantic AI） | 2.5 周 |
| `apps/agent/llm/` | langchain-deepseek 配置 + 模型角色分发 | 0.3 周 |
| `apps/agent/scheduler/` | APScheduler 封装 | 0.5 周 |
| `apps/agent/proactive/` | Proactive Engine | 1 周 |
| `apps/agent/state/redis_client.py` | Redis 接入 + SessionState 抽象 | 0.5 周 |
| `apps/agent/models/card.py`（扩展）| origin 字段、版本链 | 0.3 周 |
| `apps/agent/models/user_profile.py`（新增）| coach_persona + 历史 | 0.3 周 |

---

## 2. 技术栈决策

### 2.1 LLM 分级与 Provider

| 角色 | 模型 | 说明 |
|---|---|---|
| **Router / Trigger Judge** | deepseek-v4-flash | 快决策、低成本、thinking 关 |
| **Generators** | deepseek-v4-pro | 结构化生成，`with_structured_output` + Pydantic，thinking 关 |
| **ConversationAgent** | deepseek-v4-pro | 主对话；coach persona 细腻场景可开 thinking 模式 |

**Provider 抽象**：直接用 `langchain-core` 的 `BaseChatModel` 接口，无需自研。

- **`langchain-deepseek`**：单厂商，覆盖所有 LLM 调用
- LangGraph 节点内部直接 `ChatDeepSeek(model="deepseek-v4-pro").invoke(...)` 调用，按角色配置
- 如 `langchain-deepseek` 未及时支持 V4 模型名，fallback 到 `ChatOpenAI(base_url="https://api.deepseek.com")`（DeepSeek 兼容 OpenAI 接口）

**为什么不用 Anthropic**：国内网络下 `api.anthropic.com` 直连不稳，生产不可用；三方代理（LaoZhang / OpenRouter 等）加价 20-50% 且稳定性不保证。选 DeepSeek 一条路走到底，未来需要 Anthropic 质感再升级方案，代码因 `BaseChatModel` 抽象不用大改。

### 2.2 存储

| 存储 | 用途 | 新增/复用 |
|---|---|---|
| PostgreSQL | 长期数据（用户、卡片历史、计划版本链、错题本、复盘档案）+ **LangGraph checkpoints** | 复用 + 扩展 schema |
| Redis | 会话状态（immersion_lock、延迟队列、SSE 连接映射）| **新增依赖** |
| 本地存储（前端）| session 草稿（`agent:card-draft:<type>:<id>`）、coach_persona 缓存 | 新增约定 |

**LangGraph Checkpointer**：用官方 `langgraph.checkpoint.postgres.PostgresSaver`，checkpoints 表由 LangGraph 自动管理，和我们业务表同库不同 schema（`langgraph_checkpoints`）。

**为什么加 Redis**：LangGraph 的 state 在单次调用内共享，但**跨调用的延迟队列**（沉浸期阻塞的事件）需要独立持久化；用 Postgres 做这个太重，用 Redis list + pub/sub 更合适。

### 2.3 任务调度

**APScheduler**（独立于 LangGraph 的同进程线程池），按 user 时区调度。任务类型：

- 每日 22:30 检查未复盘用户 → 调用 LangGraph Orchestrator 入口
- 每日 00:00 错题到期批处理（SQL 到期 + 规则毕业；LLM 批量判定预留 hook）
- 每日 00:10 检查长期计划整体到期 → 生成下一份 pending PlanCard
- 每周 / 每阶段的长期计划节奏检查由 ProactiveEngine 监测

**不引入 Celery/RQ** —— MVP 阶段 APScheduler 足够，未来扩容再换重量级方案。

### 2.4 前端状态管理

- **Pinia** 管卡片渲染状态、用户画像缓存、immersion 本地副本
- 卡片注册表（[apps/web/src/components/agent/cards/registry.js](../../../apps/web/src/components/agent/cards/registry.js)）收敛到 12 种
- 新增 `useSurfaceMode` composable 管 canvas/immersive/modal 切换
- `CardOpenSurface.vue` 重构：新增 canvas 形态实现（左对话右卡）

### 2.5 测试与 Eval 工具链

- **pytest** 继续作为后端单元 / 集成测试主框架
- **LangSmith**（可选）：LangGraph 配套的 tracing / eval 工具，用于开发期调试节点跑到哪步。生产环境可以关闭
- **LLM Eval**：每个 Generator 独立 golden set（见 §6.2），自建简单评分器（对比 Pydantic schema 校验通过率 + 关键字段断言）
- **对话质量回归**：ConversationAgent 针对 3 种 coach_persona 各维护 20-30 个对话 golden，切换语气前后对比
- **E2E**：Playwright（已有 plugin），覆盖 onboarding 完整流、日常练习闭环、复盘闭环

### 2.6 LangGraph 集成说明

**StateGraph 核心状态（简化版）**：

```python
from typing import TypedDict, Literal
from typing_extensions import NotRequired

class AgentState(TypedDict):
    # 输入
    user_id: str
    session_id: str
    user_action: NotRequired[dict]      # 用户触发
    trigger_type: NotRequired[str]      # 系统触发（scheduler / proactive）

    # 上下文快照（每次从 DB/Redis 注入）
    immersion_lock: NotRequired[dict]   # 当前沉浸态卡（如有）
    coach_persona: str                  # temperate / rigorous / adaptive
    user_context: dict                  # 计划 / 错题本 / 今日进度 等

    # 决策结果
    router_decision: NotRequired[Literal["generate_card", "chat", "update", "defer", "noop"]]
    target_card_type: NotRequired[str]
    generation_hints: NotRequired[dict]

    # 输出
    generated_payload: NotRequired[dict]
    chat_message: NotRequired[str]
    deferred: bool                      # 是否被 immersion 延后
```

**核心节点流程**：

```python
graph = StateGraph(AgentState)

graph.add_node("immersion_check", check_immersion)
graph.add_node("router", run_router)          # deepseek-v4-flash
graph.add_node("conversation", run_conversation)  # deepseek-v4-pro
graph.add_node("generator_dispatch", dispatch_generator)
graph.add_node("guard_post", validate_payload)
graph.add_node("persist", persist_and_emit)
graph.add_node("defer", enqueue_deferred)

graph.set_entry_point("immersion_check")
graph.add_conditional_edges(
    "immersion_check",
    lambda s: "defer" if s.get("deferred") else "router",
    {"defer": "defer", "router": "router"},
)
graph.add_conditional_edges(
    "router",
    lambda s: s["router_decision"],
    {
        "generate_card": "generator_dispatch",
        "chat": "conversation",
        "update": "generator_dispatch",  # 带 existing_card_id
        "defer": "defer",
        "noop": END,
    },
)
graph.add_edge("generator_dispatch", "guard_post")
graph.add_edge("guard_post", "persist")
graph.add_edge("conversation", "persist")
graph.add_edge("persist", END)
graph.add_edge("defer", END)

# Checkpointer
from langgraph.checkpoint.postgres import PostgresSaver
checkpointer = PostgresSaver.from_conn_string(POSTGRES_URL)
app = graph.compile(checkpointer=checkpointer)
```

**沉浸期阻塞**：`check_immersion` 节点检查 Redis 里的 `immersion_lock:<user_id>`，若非空且当前事件不是来自该沉浸卡（如用户的 submit），则 state 的 `deferred` 置 true，走 defer 节点把事件推到 Redis list `deferred:<user_id>`。沉浸期结束时（session submit / dismissed），Orchestrator 的 `post_immersion_drain` hook 把队列重放回 LangGraph 入口。

**DeepSeek 接入**：`pip install langchain-deepseek`，在节点内 `ChatDeepSeek(model="deepseek-v4-flash" or "deepseek-v4-pro")`。若包版本落后不支持 V4，退回 `ChatOpenAI(base_url="https://api.deepseek.com")` 。

---

## 3. 迁移策略

### 3.1 总体策略：**并行搭建 + 一次性切换**

```
[当前架构] ───────────────────────────────────────[弃用]
    │                                               ↑
    │ 数据只读迁移                                  │
    ↓                                               │
[新 Runtime 骨架]────[逐卡接入]────[全部就绪]────[切换]
(LangGraph + Pydantic AI)                           ↓
                                              [新架构生产]
```

**不走灰度用户分流**的理由：
- 当前处于 pivot 期，用户规模小、可控
- 并行灰度的复杂度（两套 Runtime 同时维护 + 数据双写）超过收益
- 一次性切换更干净，7-9 周内完成

**数据连续性**：
- DB schema 向前兼容（新字段 nullable），切换不需要 dump-and-restore
- 切换前 24 小时暂停后端变更，做最终数据快照备份

### 3.2 数据兼容性原则

| 数据 | 兼容策略 |
|---|---|
| 现有 `cards` 表行 | 加 `origin JSONB NULL` 字段，老行 NULL；读时 `origin || {}` |
| 现有 `users` 表行 | 加 `coach_persona VARCHAR(16) NULL`；切换后为老用户默认值"折中自适应" |
| 现有 `messages` 表 | 无需改动（消息流语义不变）|
| 现有 `plans` 表 | 加 `previous_version_id UUID NULL`、`version INT DEFAULT 1` |
| 已退役卡片（Greeting/HomeAsk/OnboardingWelcome）| 渲染器保留 90 天支持回溯，不再生成新行 |
| LangGraph checkpoints 表 | 新建独立 schema `langgraph_checkpoints`，由 LangGraph 自治 |

### 3.3 Feature Flag

切换前可用 `feature_flags.agent_runtime_v2 = false/true` 控制，切换后保留 flag 一周用于应急回滚。

---

## 4. 分期实施计划

总计 **7-9 周**，10 个 Phase，每个 Phase 有明确可验收交付物。

### Phase 0 · 准备期（1 周）

**目标**：所有决策和依赖就位，关键技术栈打通。

**任务 · 技术验证**：
- [ ] **LangGraph + DeepSeek V4 + PostgresSaver 冒烟 POC**（< 半天）
  - 跑通 `langgraph-postgres` checkpointer 连 Postgres
  - 跑通 `langchain-deepseek` 调用 deepseek-v4-flash 与 deepseek-v4-pro
  - 最小 Demo：StateGraph 3 节点（router / generate / persist）+ checkpoint 持久化
  - 脚本已准备好：`apps/agent/phase0_poc/langgraph_deepseek_poc.py`
- [ ] Redis 开发环境起盘（docker-compose 加入）

**前置决策已确定**（单人开发，作者个人决定，无需会议）：
- ✅ `coach_persona` 来源：**onboarding 时显式让用户选（温和 / 陪练 / 折中）**，后续可在设置里改。不做自适应（单人开发调试成本高）
- ✅ `immersion_lock` 存储：**Redis-only**，TTL 处理会话过期，不做 DB 审计后盾。真有问题看日志即可
- ✅ 卡片版本链 `version` 递增：**只在 payload 实质重生成时 +1**。用户 state 操作（toggle 错题本 / 批注 / 追加等）只更新 state，不动 version
- ✅ `apps/agent` ↔ `apps/api` HTTP 边界：**Agent 主动 HTTP 调 API**（查询与写入皆是）。新建 `apps/agent/app/api_client/` 集中封装超时 / 重试 / 认证 header。不引入消息队列 / 消息代理

**任务 · 其他**：
- [ ] 创建 `feature/agent-runtime-v2` 分支
- [ ] 12 种 card_type 的 JSON Schema 审查（补齐字段约束）
- [ ] 个人排期：估算自己每周可投入小时数，换算出完成日历时间

**交付物**：
- POC 代码跑通（`apps/agent/phase0_poc/langgraph_deepseek_poc.py` 输出三个 Test 全部 ✅）
- card schema v2 定稿

**风险**：若 `langchain-deepseek` 包不及时支持 V4 模型名（deepseek-v4-flash / deepseek-v4-pro），改用 `langchain-openai` 的 `ChatOpenAI` + DeepSeek 兼容 endpoint 走接。该 fallback 已在 POC 脚本注释中。

---

### Phase 1 · 数据层扩展（1 周）

**目标**：数据库支持新架构所需的所有字段，可双向读写但不激活。

**任务**：
- [x] Alembic `0008_origin_persona_version`：`message` 表加 `origin JSONB NULL` / `coach_persona VARCHAR(16) NULL` / `previous_version_id UUID NULL`
- [x] Alembic `0009_user_profile`：新建 `user_profile` 表（coach_persona 当前值 / 自评历史 / onboarding 状态）
- [x] Alembic `0010_session_state`：新建 `session_state` 表（Redis 延迟队列的持久化后盾，可选；本版决策为 Redis-only，表预留未来审计）
- [x] Alembic `0011_deferred_events`：`thread_events` 表加 `payload_schema_version INT` / `deferred_at TIMESTAMP NULL` / `deferred_reason VARCHAR NULL`
- [x] LangGraph Checkpointer schema 初始化（`langgraph_checkpoints` 独立 schema）
- [x] SQLAlchemy model 同步扩展
- [x] 对应 Pydantic model 同步（12 种 card_type 各一个，含 action_id 白名单 enum）

**交付物**：所有 schema 变更 merge 到主分支（向前兼容，旧代码不受影响）。

**验收**：旧 API 跑通所有现有测试，新字段均有默认 NULL。

---

### Phase 2 · Guard 层与 Schema 校验（1 周）

**目标**：所有卡片生成路径开始走 Guard 校验，不合规直接拒绝。

**任务**：
- [x] 新建 `apps/agent/app/orchestrator/nodes/guard.py`
  - `validate_card_payload(card_type, payload)` — Pydantic + jsonschema 双校验
  - `validate_action(card_type, action_id)` — 白名单
  - `validate_state_transition(from, to)` — 状态机
- [x] 在所有现有 `*_service.py` 的 card emit 点前插入 Guard 调用（**这是过渡期的双保险**，切换时 service 将全部下线）
- [x] 硬数据字段标记机制：`payload.system_fields` 列表，LLM 输出若包含这些字段一律 reject
- [x] 单元测试：每种 card_type 的合法 / 非法 payload 各 5 个样本

**交付物**：Guard 层上线，旧架构已受 Guard 保护。

**验收**：所有旧单元测试通过；Guard 拒绝率在生产日志里可观测。

---

### Phase 3 · Generator 拆分（2 周，可并行，工作量偏紧）

**目标**：7 种核心 Generator 用 Pydantic AI 实现，每个独立 prompt + 类型化输出 + 单元测试。

**工作量注意**：根据 apps/agent 精确 gap 分析，5 个大 service 合计约 4400 行代码需要拆分（plan_service 399L / practice_service 392L / review_service 546L / retrospective_service 865L / inline_service 601L / onboarding_dialog_service 473L / thread_service 521L）。Generator 本体实现不重（现有 `apps/agent/app/cards/` 已有 builder 函数可复用），**主要负担在把决策逻辑从 service 里剥离**。2 周估算偏紧，允许延至 2.5 周。

**任务**：
- [x] `PlanGenerator`（mode: long_term / mid_term / today）
- [x] `QuestionGenerator`（mode: practice / review / diagnostic / mock_exam）
- [x] `SummaryGenerator`（同上 4 mode，payload 不依赖 LLM，可直接从 session 数据计算）
- [x] `ExplanationGenerator`（含 curated 锚点注入 + 模型演绎分离）
- [x] `WrongBookGenerator`（4 variant）
- [x] `RetrospectiveGenerator`（硬数据只读注入 + 模型叙事生成两段分离）
- [x] `SelfAssessmentGenerator`（支持对话-结构同步推断）
- [x] 每个 Generator 的 golden eval（单人开发版 10-15 样本/Generator）

**Generator 统一接口（Pydantic AI）**：

```python
from pydantic_ai import Agent
from apps.api.models.cards import PlanCardPayload  # Pydantic model

plan_agent = Agent(
    "deepseek-v4-pro",
    result_type=PlanCardPayload,
    system_prompt=PLAN_GENERATOR_SYSTEM_PROMPT,
)

async def generate_plan(
    context: GenerationContext,
    system_data: dict,
) -> PlanCardPayload:
    result = await plan_agent.run(
        user_prompt=build_user_prompt(context),
        message_history=context.recent_turns,
    )
    return result.data  # 已是校验通过的 Pydantic 对象
```

**交付物**：7 个 Generator 独立可调用，golden eval 通过率 ≥ 85%。

**验收**：各自 CLI 入口可手动触发生成，输出通过 Guard 校验。

---

### Phase 4 · LangGraph Orchestrator（0.5 周）

**目标**：LangGraph StateGraph 定义完毕，能跑通"用户 action → Router → Generator/Conversation → persist"完整路径。**暂不含沉浸期阻塞**。

**任务**：
- [x] `apps/agent/orchestrator/state.py`：AgentState TypedDict 定义
- [x] `apps/agent/orchestrator/graph.py`：StateGraph 装配（不含 immersion / defer 节点）
- [x] `apps/agent/orchestrator/nodes/router.py`：Router 节点 prompt + tool schema（`generate_card` / `push_chat_message` / `update_existing_card` / `noop`）
- [x] `apps/agent/orchestrator/nodes/generator_dispatch.py`：按 `target_card_type` 分发到具体 Generator
- [x] `apps/agent/orchestrator/nodes/persist.py`：写 DB + emit SSE
- [x] PostgresSaver checkpointer 挂载
- [x] 端到端集成测试：5 种典型场景（诊断提交 / 计划采纳 / 练习提交 / 错题踢出 / 主动复盘触发）
- [ ] LangSmith tracing 开发环境接入（可选）

**交付物**：LangGraph Orchestrator 可在测试环境跑通端到端。

**验收**：5 种典型场景的集成测试通过；checkpoint 能跨调用持久化和恢复。

**相比 v1.0 的工时减少理由**：v1.0 自研 Orchestrator/Router/EventQueue 需 1.5 周，这里 LangGraph 提供 StateGraph + Checkpointer + 条件路由，自研工作只剩节点函数本身和 prompt。

---

### Phase 5 · 沉浸期阻塞 + Redis 延迟队列（0.5 周）

**目标**：沉浸期硬栏生效，Proactive / 延迟事件能正确排队。

**任务**：
- [x] `apps/agent/state/redis_client.py`：SessionState 抽象（immersion_lock 读写）
- [x] `apps/agent/orchestrator/nodes/immersion.py`：immersion_check 节点
- [x] `apps/agent/orchestrator/deferred_queue.py`：Redis list + pub/sub 实现的延迟队列
- [x] `apps/agent/orchestrator/nodes/defer.py`：defer 节点
- [x] LangGraph 图加入 immersion_check 和条件边
- [x] 沉浸期结束触发：在 QuestionCard 的 submit 处理后，释放 `immersion_lock` 并调用 `drain_deferred(user_id)` 重放队列到 LangGraph（当前无 dismiss server handler）
- [x] 单元 + 集成测试：immersion 中推送卡片被挡、结束后正常弹出

**交付物**：沉浸期硬栏在生产配置下生效。

**验收**：模拟用户在 QuestionCard immersive 期间，Proactive Engine 推送 ConceptExplanation——被延后到 session 结束后才到达前端。

**相比 v1.0 的工时减少理由**：v1.0 需要自研 Event Queue + 状态机 1 周，这里 LangGraph state 已经处理了"单次调用内的状态传递"，延迟队列只需 Redis list 即可。

---

### Phase 6 · ConversationAgent（1 周）

**目标**：主对话能力上线，含 coach_persona 三种人格语气、tool-calling 卡片生成、对话缓冲区协商。

**任务**：
- [x] 6a：折中人格 ConversationAgent 骨架 + LangGraph tool-calling 接线
- [x] 6b：温和 / 陪练人格 prompt、对话缓冲区 few-shot、对话 golden 自评
- [x] `apps/agent/orchestrator/nodes/conversation.py`：ConversationAgent 节点
- [x] 三种 coach_persona 的 system prompt 模板（温和 / 陪练 / 折中）
- [x] Tool schema 对接 LangGraph state 更新（`request_generate_card` / `defer_request` / `push_chat_message`）
- [x] 对话缓冲区范式（规范 §4.2 的三种场景）写入 prompt 的 few-shot 示例
- [x] 对话质量 golden set（每人格 5-10 个对话样本，作者自己评审）

**交付物**：ConversationAgent 可独立测试，与 LangGraph 集成测试通过。

**验收**：三种人格在相同场景下的措辞差异可辨识（作者自评），且均不违反对话缓冲区原则。

---

### Phase 7 · 前端 Attention Mode 对齐（2 周）

**目标**：前端渲染端完全对齐规范，canvas / immersive / modal 三种 surface mode 可用。

**任务**：
- [x] `CardOpenSurface.vue` 重构：`mode: 'canvas' | 'immersive' | 'modal'`
- [x] Canvas 模式实现：左对话 45% + 右卡片 55% 分屏
- [x] Immersive 模式实现：全屏卡片 + 划选问 AI 浮层（useSelectionAskAI composable）
- [x] 窄屏降级规则（canvas → modal、immersive 保持）
- [x] `CardSummaryTile.vue` 新增 origin breadcrumb slot
- [x] `cardSummary.js` 更新：读取 origin 字段生成 breadcrumb 文案
- [x] 卡片注册表收敛到 12 种（删除 3 张 deprecated 的注册）
- [x] 本地草稿标准迁移：旧的 `agent:diagnostic:draft:*` 迁到 `agent:card-draft:<type>:<id>`
- [x] 2-3 秒延迟首句：session submit 触发后 canvas 开启，Agent 首句延迟定时器
- [x] 对话-结构同步 UI：SelfAssessmentCard 表单字段的"✨ Agent 推断"chip + 覆盖交互
- [x] ConceptExplanationCard 批注与追加：划线高亮组件 + 底部"我的补充"编辑器
- [x] **倒计时整合到 AgentHome 的 app-shell 常驻区**（顶栏或侧边栏角落）。复用既有 `useExamCountdown` composable 和 `components/countdown/`；不做成卡片（考生对"距考 X 天"的持续可见性需求例外于"无常驻入口"原则）

**交付物**：12 种当前 `card_type` 在新前端上正常渲染，3 张 deprecated 卡不再注册。

**验收**：Playwright E2E 覆盖每种 surface mode 的主要交互路径。

**注意**：若前端只有 1 人，本阶段可能需延长至 2.5-3 周；建议前端在 Phase 6 期间开始并行，或临时增援 1 人。

---

### Phase 8 · 调度器 + Proactive Engine（1 周）

**目标**：22:30 兜底、错题到期批处理、主动推送机制全部上线。

**任务**：
- [x] APScheduler 集成 + 健康检查端点
- [x] `22:30` 每日任务：按用户时区扫未复盘 → 调用 LangGraph Orchestrator 入口
- [x] `00:00` 每日任务：错题到期计算（SQL 到期 + 规则毕业；LLM 批量判定预留 hook）
- [x] `00:10` 每日任务：长期计划整体到期 → pending PlanCard
- [x] `ProactiveEngine`：长时间静默检测、薄弱点积累检测、计划阶段切换
- [x] 所有触发都走 LangGraph，**禁止调度器直接生成卡片**
- [x] 集成测试：mock 时间推进，验证 22:30 行为

**交付物**：调度器在开发环境连跑 72 小时无故障。

**验收**：22:30 兜底复盘卡在未复盘用户账号下按时出现。

---

### Phase 9 · 个人开发者轻量验收（已完成）

**目标**：在 A 语境（个人开发、未上线、无真实用户流量）下，证明新 Agent Runtime 的本地核心路径可运行；生产部署事项不再作为当前 Phase 9 阻塞项。

**当前验收任务**：
- [x] Playwright E2E 当前套件全绿：AgentHome 布局、卡片 surface、认证错误态、账号恢复、AgentHome auth-refresh
- [x] 核心后端 pytest 通过：onboarding 路由、health、orchestrator phase4、ConversationAgent
- [x] deterministic LangGraph load smoke 通过，确认本地编排 + persist 基线无回归
- [x] 真 LLM + 本机 Postgres smoke 通过：`deepseek-v4-pro` 1 用户链路可跑通；ConversationAgent 对强制 tool_call 显式关闭 thinking mode，避免 `tool_choice="required"` 被 reasoner 路径拒绝
- [x] `account-recovery.edge.spec.js` 从 known-fail 恢复，`.dev-code-tip` 正常渲染
- [x] `auth-refresh.edge.spec.js` 已按 AgentHome 新路径重写
- [x] `agent_runtime_v2_enabled` 已接入消息入口分流，并在 `/healthz` 暴露当前状态
- [x] 切换 runbook 已更新为未来上线参考文档

**人工体验建议**：找 1-2 个外部体验者跑 20-30 分钟，覆盖登录、首次对话、计划卡、题卡、划选问 AI、账号恢复；反馈记录到 issue 或本地 notes 即可，不作为 Phase 9 阻塞项。

**暂缓到真正上线前**：
- 数据迁移演练：需要生产快照或 staging 数据
- Grafana / Prometheus 面板实配：需要生产部署
- 10-20 并发真 LLM 压测：有真实上线决定后再跑，避免无意义消耗额度
- 正式切换 + 48h 值守：只在有公网/生产流量时执行

**交付物**：本地轻量验收通过，新 Runtime 可进入 Phase 10 前整理；生产上线仍以 `cutover_plan.md` 的 T-24h/T-0 清单为准。

**验收**：当前 A 语境验收完成；生产部署相关事项转入 `cutover_plan.md`，Phase 10 只处理本地整理与维护准备。

---

### Phase 10 · 本地整理与维护准备（1-2 天，未上线语境）

当前还没有上线计划，因此 Phase 10 不做生产切换后的破坏性退役。目标是降低后续维护负担，同时保留本地切换、对照和回退能力。

**当前可做**：

- [ ] README / architecture 文档更新：记录 Agent Runtime 当前入口、验证命令、feature flag 用法
- [ ] LangGraph / LangChain / DeepSeek 相关依赖版本锁定：记录当前可用组合，升级单独评估
- [x] 无引用扫描：第一批确认 deprecated home cards 与 legacy draft migration 可删除；旧 service / 旧学习端路由继续保留
- [x] 老 card schema 清理：删除 `greeting` / `home_ask_agent_card` / `onboarding_welcome` 后端兼容代码与前端旧分类残留
- [ ] `cutover_plan.md` 明确标记为未来上线参考，不作为当前执行计划

**当前明确不做**：

- [ ] 不移除 `agent_runtime_v2_enabled`：它仍是本地切换与验证开关
- [ ] 不批量删除旧 `*_service.py`：`apps/agent/app/services` 下仍有现役基础设施，删除必须逐文件判定
- [ ] 不退役前端旧学习端路由：旧 View 暂时保留为本地对照和功能备份
- [ ] 不做 Grafana / Prometheus 面板、生产快照演练、48h 值守：这些只在真正考虑上线时才有意义

**前端旧学习端路由处理原则**：

以下 View 及其相关 service / route / 组件暂不删除。未来只有在 Agent 已完整承接对应能力，且作者确认不再需要旧页面作为本地对照时，才按功能域分批删除：

| 旧 View | 当前处理 | 未来删除条件 |
| --- | --- | --- |
| `ExamSelectionView` / `ExamSessionView` / `ExamResultView` / `ExamReviewView` | 保留 | QuestionCard (practice/diagnostic mode) + SessionSummaryCard 被作者实际使用确认可替代 |
| `MockExamView` | 保留 | MockExamCard 或等价 Agent 流程完成；若不再做模考能力，可另行决定删除 |
| `WrongBookWorkspaceView` / `WrongBookReviewView` | 保留 | WrongBookCard + ReviewQuestionCard 覆盖错题筛选、复盘、移出错题本 |
| `PracticeWorkspaceView` | 保留 | QuestionCard practice mode 支持按年份/科目进入练习 |
| `SpecialPracticeView` | 保留 | QuestionCard + ConceptExplanationCard 覆盖专项练习、讲义、笔记 |

若未来删除，动作顺序改为：
1. 先删一组功能域，不跨域混删
2. 删除路由、Vue 文件、composables、stores、unit tests
3. 跑对应前端单测 / smoke，确认 AgentHome 不受影响
4. 再清理相关后端 service 或 card schema

**Playwright E2E spec 整理状态**（已前置到 Phase 9 前执行，理由见下）：

- 锚定在老 View 路由（`/mock-exam` / `/exam-select` / `/wrong-book` 等）的 E2E spec **在 Phase 9 前已删除**，不等 View 本身退役。理由：单人 + 未上线 (A 语境) 下老 E2E 的"回归兜底"价值为零（没真实用户流量），留着只增加 CI 时间和维护心智。
- 已删除清单（18 个）：`exam-*` 系 / `mock-exam-*` 系 / `wrong-book-exam-switch` / `profile-subject-switch` / `route-navigation` / `slice{7,8,9}-*` / `welcome.*` / `smoke.*` / `desktop-ux-audit` / 老版 `auth-refresh`
- 连带清理孤儿 helper：`tests/helpers/examSession.js` / `tests/helpers/desktopUxAudit.js`
- 保留的 E2E（6 个）：`agent-home-layout.{edge,mobile}.spec.js` / `agent-card-surface.{edge,mobile}.spec.js`（Phase 7 新 runtime）+ `auth-errors.edge.spec.js` / `account-recovery.edge.spec.js`（apps/api 认证层，与 Agent runtime 架构无关）
- 已补 `auth-refresh` 在 AgentHome 上的新 E2E（原 spec 走 `/mock-exam`，已随老路由退役一并删除）

---

## 5. 数据迁移

### 5.1 数据库 Schema 变更（按 alembic migration 规划）

基于 apps/agent 精确 gap 分析，真实的 schema 变更涉及 `message` / `user_profile` / `thread_events` 三张表（不是原 v1.1 误写的 `cards` / `plans`）。

| Migration 版本 | 变更 | 涉及表 |
| --- | --- | --- |
| `0008_origin_persona_version` | + `message.origin JSONB NULL`、+ `message.coach_persona VARCHAR(16) NULL`、+ `message.previous_version_id UUID NULL` | `message` |
| `0009_user_profile` | 新建 `user_profile` 表（coach_persona 当前值 / 自评历史快照数组 / onboarding 完成状态） | `user_profile`（新） |
| `0010_session_state` | 新建 `session_state` 表作为 Redis `immersion_lock` 的持久化后盾（Redis 为主通道、DB 为审计）| `session_state`（新，可选） |
| `0011_deferred_events` | + `thread_events.payload_schema_version INT`、+ `.deferred_at TIMESTAMP NULL`、+ `.deferred_reason VARCHAR NULL` | `thread_events` |

LangGraph 的 checkpoint 表由 `PostgresSaver.setup()` 自动创建在独立 schema `langgraph_checkpoints`，**不走 alembic**。

向前兼容：所有新字段 nullable，老行不受影响。

### 5.2 旧卡片数据的处理

- 老 GreetingCard / HomeAskAgentCard / OnboardingWelcomeCard 行**保留**，`deprecated: true` 通过 cardSummary.js 元信息标记；前端渲染器保留 90 天
- 其余 10 种 card_type 老行数据**直接兼容**（origin 为 NULL 不影响渲染）
- 切换后 30 天做一次数据回溯统计，确认无业务异常再考虑清理老 deprecated 卡

### 5.3 无破坏性操作原则

- 所有 schema 变更均为 additive
- 不删除任何既有字段
- 不修改任何既有字段语义
- 枚举值只加不删

---

## 6. 测试策略

### 6.1 分层测试

| 层 | 工具 | 覆盖重点 |
|---|---|---|
| 单元测试 | pytest | Guard / Generator 的独立逻辑 |
| 节点测试 | pytest + LangGraph test utilities | 单个节点在给定 state 下的行为 |
| 集成测试 | pytest + testcontainers | Postgres + Redis + LangGraph 联合场景（immersion queue、版本链）|
| LLM Eval | 自建评分器（或 LangSmith evals）| 每个 Generator 的 golden set 通过率 |
| 对话 Eval | 作者本人评审 | 3 种 coach_persona 的对话质量小样本检查 |
| E2E | Playwright smoke | 关键用户流的冒烟（不求覆盖率，只求不崩）|

### 6.2 Generator Eval 最小标准（单人开发版）

每个 Generator 维护 **10-15 个样本**（不是团队版的 50 个）：

- **输入**：GenerationContext + system_data
- **预期断言**：payload 通过 Guard 校验、关键字段在合理范围、无幻觉字段
- **通过率门槛**：≥ 85%（DeepSeek V4 主力）
- **回归**：prompt 改动时跑 Eval；单人可容忍"改了 prompt 忘跑 Eval 被 bug 提醒"的风险

### 6.3 对话 Eval

每人格 **5-10 个对话样本**（不是团队版的 25 个），覆盖：

- 常规场景（用户问计划、反馈计划）
- 冲突场景（用户拒绝今日任务、模型想挑战）
- 异常场景（用户情绪低落、用户自我否定）

作者本人 5 分制打分：**语气一致性、对话缓冲区合规性、事实正确性**。无需同行评审。

### 6.4 LangGraph 特有测试

- **图结构测试**：节点 / 边的完整性（无死循环、无不可达节点）
- **Checkpointer 恢复测试**：模拟中断，验证从 checkpoint 恢复后 state 一致
- **状态隔离测试**：多用户并发，确认 thread_id 正确隔离

---

## 7. 切换与回滚

### 7.1 切换前检查清单（单人开发版）

- [ ] 所有 Phase 的验收标准达成
- [ ] Generator Eval 通过率 ≥ 90%（或 DeepSeek fallback 的 ≥ 85%）
- [ ] 对话 Eval 作者自评 ≥ 4/5
- [ ] Playwright smoke 关键用户流通过
- [ ] 本地 50 并发压测 P95 < 2s（对话）、< 5s（卡生成）
- [ ] 数据迁移演练成功（本地 staging 环境跑一次）
- [ ] 简易监控面板（至少：LangGraph 调用数、Guard 拒绝率、LLM 错误率、延迟队列深度）
- [ ] 回滚预案自测一次

### 7.2 切换流程

```
T-24h: 冻结后端变更，最终数据快照
T-0:   设置 feature_flags.agent_runtime_v2 = true
T+5m:  冒烟测试（1 个测试账号走完 onboarding 流）
T+15m: 冒烟通过 → 全量放开；冒烟失败 → 立即回滚
T+48h: 保持观察，每 12h 看一次指标
```

### 7.3 回滚预案

**回滚触发条件**：

- 任何核心流程（onboarding / 做题闭环 / 复盘）出现大面积失败
- LangGraph P95 延迟 > 10s 持续 15 分钟
- LLM 调用错误率 > 20% 持续 10 分钟
- 数据一致性异常（新老卡片混流导致错乱）
- LangGraph checkpoint 增长异常（单用户 > 10MB）

**回滚动作**：

```
1. feature_flags.agent_runtime_v2 = false
2. 清理 Redis 里新 Runtime 写入的 immersion_lock / 延迟队列
3. 老 service 接管（代码还在）
4. LangGraph checkpoints 保留（用于事后分析，不清理）
5. 事故报告：Phase 复盘 + 修复 + 重新切换
```

回滚不会损失用户数据，因为 schema 是 additive 的，新字段老代码视而不见。

---

## 8. 风险登记册

| 优先级 | 风险 | 影响 | 缓解 |
|---|---|---|---|
| 🔴 | LLM 输出 tool_call 不稳定（Router 误判）| 卡片生成错乱 | Router 输出双重校验 + Eval 前置门槛 + fallback 到规则路由 |
| 🔴 | DeepSeek V4 API 限流或宕机 | 主力 LLM 暂不可用 | 配额充足前置；重试 + 指数退避；监控告警；紧急时切 `ChatOpenAI` 指向其他兼容 endpoint |
| 🟡 | **LangGraph 破坏性更新**（0.x 版本期可能频发）| 升级成本高 | Phase 10 锁定版本；每季度专项升级演练；关注 changelog |
| 🟡 | `langchain-deepseek` 包未及时支持 V4 模型 | 调用失败 | fallback 到 `langchain-openai` + DeepSeek endpoint |
| 🟡 | DeepSeek V4 thinking 模式延迟高（10-30s）| 对话体感变慢 | Conversation 默认 thinking 关；只在明确需要细腻推理时开 |
| 🟡 | apps/agent ↔ apps/api 交互逻辑散落 | 数据同步漏洞 | Phase 0 决策已定：Agent 主动 HTTP 调 API；Phase 1 新建 `apps/agent/app/api_client/` 集中封装 |
| 🟡 | 5 个大 service（4400 行）拆分工作量可能超出 Phase 3 的 2 周估算 | Phase 3 延期 | 按 service 体量前瞻排期；允许 Phase 3 内部灵活分批合入 |
| 🟡 | 沉浸期 detection 遗漏边缘情况 | 硬栏被绕过 | 延迟队列审计日志 + 压力测试 + 前端双重检查 |
| 🟡 | 老卡片数据兼容性问题 | 用户历史记录显示异常 | schema additive 原则 + 前端 null 兼容 + 灰度回滚 |
| 🟡 | Generator Eval 覆盖不全 | 生产幻觉 | 每周扩充 golden set + 上线后一周每日 review 卡片样本 |
| 🟡 | 对话质量 regress（相对旧系统）| 用户体感下降 | deepseek-v4-pro + Few-shot golden 回归 + 小样本自评；必要时开 thinking 模式 |
| 🟢 | 单人开发瓶颈：作者生病或临时停工 | 整体进度卡在某个 Phase | 每个 Phase 结束先 commit 再进入下一个；保持文档同步更新，方便未来回头续写 |
| 🟢 | APScheduler 单机部署不稳 | 22:30 兜底偶尔漏触发 | 健康检查端点 + 幂等触发 + 告警 |
| 🟢 | 前端 canvas 模式在低端机卡顿 | 体验下降 | 降级到 modal + 性能监控 |
| 🟢 | 文档维护跟不上实现 | 后续扩展无依据 | 每个 Phase 结束同步更新 card-system.md 与本文档 |

---

## 9. 工作量与时间

### 9.1 单人工作量估算

总量约 **40-50 人周**，按 Phase 分配：

| Phase | 工作量 | 说明 |
|---|---|---|
| Phase 0 · 准备期 | 2-3 人天 | DeepSeek POC 冒烟 + Postgres / Redis 环境起盘（v1.5 删去 Anthropic 稳定性打卡）|
| Phase 1 · 数据层扩展 | 3-4 人天 | 4 个 alembic migration + Pydantic model |
| Phase 2 · Guard 层 | 3-4 人天 | schema / action / state 校验 + 硬数据白名单 |
| Phase 3 · Generator 拆分 | **12-15 人天** | 最重的一期：7 个 Generator + 4400 行旧 service 拆分 |
| Phase 4 · LangGraph Orchestrator | 3-4 人天 | StateGraph 装配 + 节点串联 |
| Phase 5 · 沉浸期 + Redis 队列 | 2-3 人天 | Redis 接入 + immersion 节点 |
| Phase 6 · ConversationAgent | 5-7 人天 | 3 种人格 prompt + tool-calling + 对话 Eval |
| Phase 7 · 前端 Attention Mode 对齐 | **10-12 人天** | canvas / immersive / modal 重构 + 5 个跨卡原语 + countdown 接入 |
| Phase 8 · 调度器 + Proactive | 3-4 人天 | APScheduler + 22:30 兜底 + 主动推送 |
| Phase 9 · Eval + 本地验收 | 2-3 人天 | Playwright smoke + 核心 pytest + deterministic load + 1 用户真 LLM smoke |
| Phase 10 · 本地整理 | 1-2 人天 | 文档同步 + 依赖锁定 + 无引用扫描；不做上线后退役 |

**合计**：51-68 人天 ≈ **10-14 人周**（乐观估）/ **13-17 人周**（含缓冲）。

### 9.2 日历时间换算

取决于你每周能投入多少小时：

| 每周投入 | 完成时间 | 说明 |
|---|---|---|
| 全职（40h/周） | 3-4 个月 | 紧凑，需高投入度 |
| 半程（20h/周） | 6-8 个月 | 可持续，有余力兼顾其他事情 |
| 业余（10h/周） | 12-16 个月 | 长跑，建议配合明确的 Phase 节奏 |

**建议**：Phase 3（Generator 拆分）和 Phase 7（前端对齐）是两个最重的 phase，尽量不要在这两期间穿插其他事情，避免上下文切换成本。

### 9.3 外部依赖

- DeepSeek API 账号 + 配额（Phase 0 前置，注册 https://platform.deepseek.com，充值几块钱够 POC）
- 本地 Redis（docker 起一个 `redis:7` 即可）
- 本地 Postgres（docker 起一个 `postgres:16` 即可）
- `langgraph` / `langchain-deepseek` / `pydantic-ai` 包版本锁定（Phase 0 确定）

题库与讲解资源（QuestionGenerator、ExplanationGenerator 依赖）用 `apps/api` 已有内容，无额外依赖。

---

## 10. 验收标准

迁移被认定为**完成**，当且仅当：

- [ ] 生产环境运行新 Runtime ≥ 7 天无重大事故
- [ ] 12 种 card_type 全部通过 LangGraph Orchestrator 生成（可在 LangGraph trace 中审计）
- [ ] 老 `*_service.py` 下的"service 直接 emit 卡片"路径全部废除
- [ ] 沉浸期硬栏在真实用户场景下生效（延迟队列审计日志至少 10 次阻挡事件）
- [ ] 22:30 兜底复盘连续 3 天按用户时区准确触发
- [ ] Generator Eval 通过率 ≥ 85%（DeepSeek V4 主力）
- [ ] 用户反馈无"卡片莫名出现 / 消失"类体验问题
- [ ] [card-system.md](../ui/card-system.md) 规范的所有"硬栏"条款均有代码实现
- [ ] 本文档 §5.2 的 deprecated 卡片仍可正确渲染历史数据
- [ ] LangGraph checkpoint 存储增长线性可预测（单用户 < 1MB/天）

---

## 附录

### A. 目录结构变化

```
apps/agent/
├── orchestrator/          # 新增（LangGraph）
│   ├── __init__.py
│   ├── graph.py           # StateGraph 装配
│   ├── state.py           # AgentState TypedDict
│   ├── nodes/
│   │   ├── immersion.py   # 沉浸期检查
│   │   ├── router.py      # Router（deepseek-v4-flash）
│   │   ├── conversation.py# ConversationAgent（deepseek-v4-pro, thinking 可选）
│   │   ├── generator_dispatch.py  # Generator 分发
│   │   ├── guard.py       # Schema / 状态校验
│   │   ├── persist.py     # DB + SSE
│   │   └── defer.py       # 延迟排队
│   └── deferred_queue.py  # Redis list + pub/sub
├── generators/            # 新增（Pydantic AI）
│   ├── __init__.py
│   ├── base.py            # GenerationContext 等共享
│   ├── plan_generator.py
│   ├── question_generator.py
│   ├── summary_generator.py
│   ├── explanation_generator.py
│   ├── wrongbook_generator.py
│   ├── retrospective_generator.py
│   └── self_assessment_generator.py
├── llm/                   # 简化
│   ├── __init__.py
│   └── model_config.py    # 角色→模型映射（deepseek-v4-flash / deepseek-v4-pro）
├── proactive/             # 新增
│   ├── __init__.py
│   └── engine.py
├── scheduler/             # 新增
│   ├── __init__.py
│   └── jobs.py
├── state/                 # 新增
│   ├── __init__.py
│   ├── session_state.py
│   └── redis_client.py
├── services/              # 逐步清空 → 最终删除
│   ├── diagnostic_service.py  # 待迁移
│   ├── plan_service.py        # 待迁移
│   └── ...
├── models/
│   ├── card.py            # 扩展（origin / surface_mode）
│   ├── user.py            # 扩展（coach_persona）
│   ├── user_profile.py    # 新增
│   └── cards/             # Pydantic payload models（12 种 card_type 各一）
└── routers/               # 现有 API 路由基本保持不变

apps/web/src/
├── components/agent/
│   ├── cards/
│   │   ├── registry.js              # 收敛到 12 种
│   │   └── _shared/
│   │       ├── CardOpenSurface.vue  # 重构：加 canvas mode
│   │       ├── OriginTrail.vue      # 新增
│   │       └── DialogueStructureSync.vue  # 新增
│   └── parts/
│       └── CardPart.vue
├── composables/
│   ├── useSelectionAskAI.js   # 新增
│   ├── useSurfaceMode.js      # 新增
│   └── useCardDraft.js        # 新增（标准化草稿存储）
└── stores/
    └── userProfile.js         # 新增（coach_persona 等）
```

### B. Breaking Changes 清单

**对前端的 breaking**：
- `CardOpenSurface.vue` props 新增 `attentionMode`（必填）；传统用法需迁移到新 API
- 卡片组件统一 emit `request-close` 以外新增 `request-surface-mode-change`

**对后端的 breaking**：
- 旧 `*_service.py` 中的 `emit_card()` 路径全部走 LangGraph Orchestrator
- 卡片返回的 payload 必含 `origin` 字段（可为 null）
- SSE 事件新增 `card_deferred` / `card_queued` 事件类型

**对模型调用的 breaking**：
- Prompt 从"生成对话文本"改为"生成 tool_call"（通过 LangGraph Router 节点结构化）
- 硬数据字段列表由 Guard 配置而非 prompt 约定

**新增依赖**（Phase 0 锁版本）：
- `langgraph` ≥ 0.2（具体版本 Phase 0 确定）
- `langchain-core` ≥ 0.3
- `langchain-deepseek` ≥ 0.1（V4 支持不及时则 fallback 到 `langchain-openai`）
- `pydantic-ai` ≥ 0.0.15
- `redis` ≥ 5.0
- `apscheduler` ≥ 3.10
- `psycopg[binary]` ≥ 3.2（LangGraph PostgresSaver 依赖）

### C. 开发者 Onboarding 指南

未来回头续写的作者本人（或未来加入的协作者）入门路径：

1. 阅读 [../ui/card-system.md](../ui/card-system.md)（产品契约）
2. 阅读本文档 §0-2（背景 + 目标架构 + 技术栈）+ §10（验收标准）
3. **学 LangGraph 基础**：官方 quickstart + 一个 StateGraph 示例（约 1 个工作日）
4. 跑通本地开发环境（docker-compose up + pnpm install + pnpm dev）
5. 阅读 [../architecture/core_plugin_architecture.md](../architecture/core_plugin_architecture.md)（历史架构，理解为什么重构）
6. 参与一个 Phase 的 PR review

### D. 关键代码片段参考（供 Phase 0 POC 使用）

**最小 LangGraph POC**：

```python
# apps/agent/orchestrator/graph.py (Phase 0 POC 版本)
from typing import TypedDict
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.postgres import PostgresSaver
from langchain_deepseek import ChatDeepSeek

class AgentState(TypedDict):
    user_action: dict
    router_decision: str | None
    generated_card: dict | None

def route(state: AgentState) -> AgentState:
    # deepseek-v4-flash 决策
    llm = ChatDeepSeek(model="deepseek-v4-flash")
    # ... tool-calling prompt，返回决策
    return {"router_decision": "generate_card"}

def generate(state: AgentState) -> AgentState:
    # deepseek-v4-pro 生成
    llm = ChatDeepSeek(model="deepseek-v4-pro")
    # ... 生成 payload
    return {"generated_card": {...}}

def persist(state: AgentState) -> AgentState:
    # 写 DB + emit SSE
    return state

graph = StateGraph(AgentState)
graph.add_node("route", route)
graph.add_node("generate", generate)
graph.add_node("persist", persist)
graph.set_entry_point("route")
graph.add_edge("route", "generate")
graph.add_edge("generate", "persist")
graph.add_edge("persist", END)

checkpointer = PostgresSaver.from_conn_string(POSTGRES_URL)
app = graph.compile(checkpointer=checkpointer)
```

---

**文档版本**：v1.5
**最近更新**：2026-04-24
**owner**：作者本人（单人全栈开发）
**关联文档**：
- [../ui/card-system.md](../ui/card-system.md) — 卡片系统规范
- [kaoyan_agent_slice_plan.md](kaoyan_agent_slice_plan.md) — 原 slice 规划（本文档上线后冻结）
- [../architecture/core_plugin_architecture.md](../architecture/core_plugin_architecture.md) — 旧架构参考
