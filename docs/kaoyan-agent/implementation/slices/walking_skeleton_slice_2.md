# Walking Skeleton — Slice 2：单卡片往返（Web-first 版）

**锚决策：** [web_first_pivot.md](../../decisions/web_first_pivot.md)（2026-04-22 pivot）；[kaoyan_agent_slice_plan.md](../kaoyan_agent_slice_plan.md) §Slice 2；[agent_protocol_2_cards.md](../../protocol/agent_protocol_2_cards.md)（C1-C8 卡片协议）

**目标：** 用户首次进 `/agent` → 看到一条 welcome 文案 + 一张 `self_assessment` 卡 → 填 4 科 level（可选写 notes）→ 提交 → 后端事务写 `self_assessments` + `learning_activities` 两表 → SSE 推 `card.update state=completed` → 前端渲染只读已完成形态 + 顶部 ✓ 已保存。无 LLM、无 plan 生成。

**前置：** `feature/kaoyan-agent` 已含 Slice 1 实现（commits `e7d9eba`/`3b3c518`/`ae636d9`/`964d7ff`）。本 Slice 在 sub-branch `feature/kaoyan-agent-slice-2` 开发。

---

## 0. 前置 — Slice 1 实际实现与旧文档的差异

[walking_skeleton_slice_1.md](./walking_skeleton_slice_1.md) 写了 4 张表，但合入 `feature/kaoyan-agent` 的实际实现只建了 3 张：`threads` / `messages` / `thread_events`。**Slice 2 必须自建 [idempotency_keys 表](#3-数据模型新增-3-张表)**（旧 Slice 1 文档延后到这里是合理的，但需要明确说出来）。

实际 Slice 1 在协议和事件流上的几个关键决定，Slice 2 必须以此为基线：

| 项 | Slice 1 实际实现 | Slice 2 影响 |
|---|------------------|-------------|
| SSE 事件 id 来源 | 不是全局 sequence，而是每 thread 独立 `seq INTEGER`，由 `kaoyan_agent.threads.last_event_seq` 维护 | Slice 2 新事件（`card.update` 等）继续走 [thread_service.collect_stream_events](../../../../apps/agent/app/services/thread_service.py)，复用 seq 与 `Last-Event-ID` 续传 |
| 事件持久化 | 新增 `kaoyan_agent.thread_events`（PK = `thread_id, seq`），所有 SSE 事件**先落表再发流** | Slice 2 的 `card.update` 必须同样先落 `thread_events` 再发 SSE，事务边界天然清晰 |
| SSE 事件名 | 仅 `message.start` / `content.delta` / `message.end` | Slice 2 复用 `content.delta` 推卡片首次声明（type=card），新增 `card.update` 推 patch（见 §4） |
| 前端事件分发 | [useAgentHomeStore.handleStreamEvent](../../../../apps/web/src/stores/useAgentHomeStore.js) 只认 `message.start/content.delta/message.end`，且 `content.delta` 假设 payload 是 text | Slice 2 改造：`content.delta` 按 `payload.type` 分发到 text 或 card 处理器；新增 `card.update` 分支 |
| Message 渲染 | [AgentHomeView.vue](../../../../apps/web/src/views/AgentHomeView.vue) 用 `<pre>{{ message.text }}</pre>` 直接渲染合并的 text | Slice 2 重构 message 为 parts 数组，由 `MessageItem.vue` + `CardRenderer.vue` 按 part type 分发 |
| message.content schema | 已是 `JSONB list`（[Message](../../../../apps/agent/app/models/message.py)），目前只放 `[{"type":"text","text":"..."}]` | Slice 2 在数组里追加 `{"type":"card", ...envelope}` 项，DB schema 不需要改 |
| Idempotency | 旧 Slice 1 文档说要建表，**实际未建** | Slice 2 在 0002 迁移建表 + 实现 service 层中间件 |

---

## 1. 产品口径（4 项决策）

| # | 决策 | 含义 |
|---|------|------|
| **P-A** | **自评粒度 = 仅科目级**（4 科 × 4 档 `none/basic/intermediate/advanced`） | 对齐 [self_assessment.schema.json](../../protocol/card_schemas/self_assessment.schema.json) 的 `entries` 字段；落库策略见 §3.2 |
| **P-B** | **首次进 /agent 看到的顺序：welcome 文案（纯 text message）→ self_assessment 卡** | 不实现 `onboarding_welcome` 卡（留 Slice 3 完整 Onboarding 链路）；welcome 是 1 条 assistant message，content 只有 1 个 text part |
| **P-C** | **卡片字段 = level + notes**（每科一个可空文本框） | `notes` 是 schema optional 字段，落 `self_assessments` 行；`weak_chapters` Slice 2 不做 |
| **P-D** | **提交后形态 = 只读展开 + 顶部 "✓ 已保存"** | 卡片 state 从 `active` → `completed`；renderer 在 completed 态禁用所有输入控件 + 顶部加成功标记，不收起、不消失 |

---

## 2. 范围

**做：**

- 0002 迁移：`idempotency_keys` / `self_assessments` / `learning_activities` 三表 + `ALTER` 扩 `learning_activities.{type, ref_type}` 枚举
- 后端：`POST /api/v1/cards/action` 统一入口 + 5 分钟 idempotency 缓存 + `self_assessment.submit` handler（事务写 2 表 → 推 `card.update`）
- SSE 协议扩展：`content.delta` 支持 `type=card` payload；新增 `card.update` 事件
- 推卡触发：[ensure_initial_home_echo](../../../../apps/agent/app/services/thread_service.py) 改造为 `ensure_initial_home_messages`，按用户 `self_assessments` 是否有记录决定推 active 或 completed 卡
- 前端：cards registry + `SelfAssessmentCard.vue`（active 表单 / completed 只读两态）+ `cardActionClient.js`（idempotency_key 生成 + 错误回滚）
- 前端：重构 message 渲染为 parts-based，`MessageItem` 按 part type 分发到 text 或 card renderer
- 验收：首次登录见 welcome+卡 → 填→提交 → `self_assessments` 4 行 + `learning_activities` 1 行；同 idempotency_key 重复提交返缓存；强制 5xx 验事务回滚 + 前端按钮复位
- 测试：`pytest apps/agent/tests/`（新增 cards action / self assessment flow / idempotency / initial home messages 覆盖）+ 手测验收脚本（§12）

**不做（明确推迟）：**

- LLM 任何调用（Slice 3）
- `onboarding_welcome` / `diagnostic_test` / `plan_card` 等其他 12 类卡片
- `inline thread` / `pinned cards` / 推荐 bubbles
- 真流式 card 渲染（Slice 2 卡片 SSE 整包一次发）
- 卡片 `archived` / `dismissed` / `minimized` 态（Slice 2 只覆盖 `active` ↔ `completed`）
- `weak_chapters` 字段、章节级自评（v1.1）
- jsonschema 校验库（Slice 2 用 Pydantic 镜像 schema，见 §7.1）
- 多进程部署 / Redis（idempotency 单进程内存 + DB 双写即可）

---

## 3. 数据模型（新增 3 张表）

### 3.1 迁移文件 `0002_slice2_card_round_trip.py`

| 项 | 值 |
|---|----|
| revision | `0002_slice2_card_round_trip` |
| down_revision | `'0001_initial'` |
| 范围 | 仅 `kaoyan_agent.*` schema（`public.*` 不动） |
| 操作 | 1) `CREATE TABLE idempotency_keys` 2) `CREATE TABLE self_assessments` 3) `CREATE TABLE learning_activities` 4) `learning_activities` 上加 CHECK（含 `self_assessment` 枚举值） |

### 3.2 `self_assessments`

按 P-A 仅科目级，对齐 [mvp_schema.sql](../../architecture/mvp_schema.sql) 既有定义但**简化字段集**：

```python
class SelfAssessment(Base):
    __tablename__ = "self_assessments"
    __table_args__ = (
        UniqueConstraint("user_id", "exam_code", "section", name="uq_self_assess_user_section"),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("public.users.id", ondelete="CASCADE"))
    exam_code: Mapped[str] = mapped_column(String(16), nullable=False)        # 固定 "408"
    section: Mapped[str] = mapped_column(String(16), nullable=False)          # DS / CO / OS / CN
    self_level: Mapped[str] = mapped_column(String(16), nullable=False)       # none/basic/intermediate/advanced
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)            # P-C 新增
    submitted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
```

**与 [mvp_schema.sql](../../architecture/mvp_schema.sql) 的偏差及理由：**

- 去掉 `chapter_number / chapter_id`：P-A 决策 Slice 2 不做章节级，避免假数据污染。v1.1 加章节级时再补回这两个字段（**届时本 Slice 2 写入的 4 行需要数据迁移：补 `chapter_id='__SUBJECT_AGGREGATE__'`、`chapter_number=0`，约束改为 `(user_id, exam_code, section, chapter_id)`**）。
- 加 `notes` 字段：对齐 P-C，落 schema 里既有的 `entries[subject].notes` 可选字段。
- `UNIQUE(user_id, exam_code, section)`：每用户每科至多 1 行，"重新提交"等于 UPSERT 更新现有行（Slice 2 的提交 handler 用 ON CONFLICT 处理）。

### 3.3 `learning_activities`

最小字段，`alignment` 留默认值：

```python
class LearningActivity(Base):
    __tablename__ = "learning_activities"
    __table_args__ = (
        CheckConstraint(
            "type IN ('lecture','practice','review','concept_explained','diagnostic','self_assessment')",
            name="ck_la_type",
        ),
        CheckConstraint(
            "ref_type IN ('watch_session','practice_session','question_attempt','review_session',"
            "'review_attempt','concept_explanation','diagnostic_test','self_assessment')",
            name="ck_la_ref_type",
        ),
        Index("idx_la_user_occurred", "user_id", "occurred_at"),
        {"schema": "kaoyan_agent"},
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("public.users.id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(32), nullable=False)
    ref_type: Mapped[str] = mapped_column(String(32), nullable=False)
    ref_id: Mapped[str] = mapped_column(Text, nullable=False)                 # 自评：self_assessments.id (any one of 4)
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    alignment: Mapped[str] = mapped_column(String(16), nullable=False, server_default="aligned")
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
```

**与 [mvp_schema.sql](../../architecture/mvp_schema.sql) 的偏差及理由：**

- `type` 和 `ref_type` 枚举**新增 `self_assessment`**：原 DDL 没这个值，Slice 2 必须加（否则 INSERT 直接违反 CHECK 约束）。这是 0002 迁移的核心 schema 变更。
- 不建 `idx_la_user_type_occurred` / `idx_la_ref` / `idx_la_user_alignment_date` / `idx_la_points_gin`：Slice 2 没有按 type/ref/alignment 查询的代码路径，这些索引留给后续切片按需补。
- 不要 `point_ids` / `plan_task_id` / `ad_hoc_intent_id` 字段：Slice 2 用不到；v1.1 真做关联时再加。**理由：**这些字段会触发额外的 FK 与默认值，Slice 2 提交 handler 会更复杂；按"做最少"原则推迟。
- 自评写 1 条 `learning_activities`（不是 4 条）：`ref_id` 取 4 条 `self_assessments` 中**第 1 条**（按 section 字典序 DS）的 id；这是个有意的简化——learning_activities 的语义是"一次自评行为"，不是"4 条自评内容"。

### 3.4 `idempotency_keys`

```python
class IdempotencyKey(Base):
    __tablename__ = "idempotency_keys"
    __table_args__ = (
        Index("idx_idempotency_user_action", "user_id", "action"),
        {"schema": "kaoyan_agent"},
    )

    key: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("public.users.id", ondelete="CASCADE"))
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    response_json: Mapped[dict] = mapped_column(JSONB_TYPE, nullable=False)
    status_code: Mapped[int] = mapped_column(Integer, nullable=False, server_default="200")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
```

**关键约束：** `key` 是全局 PK（不限 user）。这意味着前端**必须**用 UUID v4，碰撞概率近 0；同 key 命中后再次校验 `user_id` 匹配，否则返 422 `idempotency_key_user_mismatch`（防止跨用户复用）。

### 3.5 索引与回收

| 表 | 索引 / 约束 |
|---|------|
| `self_assessments` | `UNIQUE(user_id, exam_code, section)` |
| `learning_activities` | `INDEX(user_id, occurred_at)` |
| `idempotency_keys` | `INDEX(user_id, action)`；过期清理：FastAPI lifespan 启动时跑一次 `DELETE WHERE expires_at < now()`（MVP 不做后台周期任务，单进程启动够用） |

---

## 4. 协议扩展

### 4.1 `messages.content` 新增 card part

Slice 1 只用 text part：

```json
{ "type": "text", "text": "hello, user_id=42" }
```

Slice 2 在同一 JSONB list 里追加 card part（**同一 message 可同时含 0~N 个 text 和 0~N 个 card**）：

```json
{
  "type": "card",
  "card_id": "01938e8c-...",      // uuid v7
  "card_type": "self_assessment",
  "card_version": "1.0",
  "state": "active",                // active / completed（Slice 2 仅这两态）
  "payload": { /* 见 §4.4 */ },
  "actions": [
    {
      "action_id": "submit",
      "label": "提交自评",
      "kind": "primary",
      "handler": "server"
    }
  ],
  "meta": {
    "source": "system",             // Slice 2 全部 "system"，Slice 3 起会有 "llm"
    "journey": "journey_1_onboarding"
  }
}
```

**持久化策略：** 卡片首次声明时，整个 envelope 落 `messages.content` JSONB；**收到 `card.update` 时，handler 同事务内 update `messages.content`**（用 PostgreSQL JSONB path update 或读出—patch—写回）。这样消息恢复（reload thread）能直接看到最新 state，不需要重放所有 `card.update` 事件。

### 4.2 SSE 事件名（Slice 2 使用集）

| 事件名 | 来源 | 时机 | payload 形态 |
|--------|------|------|------|
| `message.start` | Slice 1 已有 | 一条 message 开始 | `{"message_id":"...","role":"assistant"}` |
| `content.delta` | Slice 1 扩展 | 一条 message 内的某个 part | text: `{"index":0,"type":"text","text":"..."}`<br>**card（新）**：`{"index":1,"type":"card","card":<完整 envelope>}` |
| `message.end` | Slice 1 已有 | message 完成 | `{"message_id":"...","stop_reason":"complete"}` |
| `card.update`（**新**） | Slice 2 新增 | 卡片 state/payload 局部变化 | `{"card_id":"...","patch":{"state":"completed","payload":{"submitted_at":"..."}},"updated_at":"..."}` |

**`card.update` 的 patch 语义：** 协议 [agent_protocol_2_cards.md](../../protocol/agent_protocol_2_cards.md) §C5 定义为 RFC 7396 JSON Merge Patch（浅合并）。Slice 2 实现深度限制为 2 层（`state` 直接覆盖、`payload.<key>` 直接覆盖、`payload.<key>.<subkey>` 不支持嵌套合并）。够用且不需要 jsonpatch 依赖。

### 4.3 卡片包络字段（Slice 2 严格集）

| 字段 | Slice 2 取值 | 备注 |
|------|------|------|
| `card_id` | uuid v7（应用层用 `uuid_utils`） | 同 `messages.id` 风格 |
| `card_type` | `"self_assessment"` | 唯一支持值 |
| `card_version` | `"1.0"` | 与 [self_assessment.schema.json](../../protocol/card_schemas/self_assessment.schema.json) 对应 |
| `state` | `"active"` 或 `"completed"` | `pending` 跳过（不流式）；`archived/dismissed` Slice 2 不做 |
| `payload` | 见 §4.4 | active 态：用户未填值；completed 态：含 entries / submitted_at |
| `actions` | active 态 1 条 `submit`；completed 态空数组 | |
| `meta.source` | `"system"` | 硬编码触发，非 LLM |

### 4.4 self_assessment payload（active vs completed）

**active 态（首次推送给从未自评的用户）：**

```json
{
  "subjects": ["DS", "CO", "OS", "CN"],
  "entries": {}
}
```

**completed 态（用户已提交过、或刚提交完触发 card.update 后的最终态）：**

```json
{
  "subjects": ["DS", "CO", "OS", "CN"],
  "entries": {
    "DS": { "level": "basic", "notes": "数据结构链表不熟" },
    "CO": { "level": "intermediate", "notes": null },
    "OS": { "level": "basic", "notes": null },
    "CN": { "level": "advanced", "notes": "本科学过" }
  },
  "submitted_at": "2026-04-22T15:30:00+08:00",
  "self_assessment_id": "01938e8c-..."   // 取第 1 条（DS）的 id
}
```

校验：服务端用 §7.1 的 Pydantic 模型；前端**不做**结构校验（只做必填 4 科 level）。

---

## 5. 推卡触发逻辑

### 5.1 改造点

[thread_service.ensure_initial_home_echo](../../../../apps/agent/app/services/thread_service.py) 现在的逻辑是"首次连接 → 推一条 hello echo"。Slice 2 替换为 `ensure_initial_home_messages`：

```python
def ensure_initial_home_messages(db: Session, *, thread: Thread) -> list[StreamEvent]:
    if thread.kind != "home":
        return []
    if int(thread.last_event_seq or 0) > 0:
        return []  # 已经初始化过

    user_id = int(thread.user_id)
    has_self_assessment = bool(
        db.scalar(select(SelfAssessment.id).where(SelfAssessment.user_id == user_id).limit(1))
    )

    events: list[StreamEvent] = []
    events += _emit_welcome_message(db, thread=thread)
    events += _emit_self_assessment_card(
        db, thread=thread, completed=has_self_assessment
    )
    return events
```

### 5.2 Welcome 文案（P-B）

固定文本，写死在代码常量：

```
欢迎使用 408 备考 Agent。先用 30 秒做个自评，让我了解你的基础。
```

落 1 条 assistant message，content = `[{"type":"text","text":"<上面文案>"}]`，触发 3 个事件 `message.start` → `content.delta(type=text)` → `message.end`。

### 5.3 self_assessment 卡注入

落第 2 条 assistant message，content = `[{"type":"card", ...envelope}]`，触发 3 个事件 `message.start` → `content.delta(type=card, payload.card=envelope)` → `message.end`。

**已提交场景（用户清缓存重连 / 第二天再来）：** 后端查到 `self_assessments` 已有 4 行 → 卡片 envelope 的 `state="completed"`、`payload.entries` 从 DB 回填、`actions=[]`。前端 renderer 直接进 completed UI 分支，不可再编辑。

**幂等：** `last_event_seq > 0` 跳过整个初始化（已经发过的事件用 `Last-Event-ID` 续传补齐，不会重复推）。

### 5.4 与 Slice 3 的衔接

Slice 3 把 `ensure_initial_home_messages` 改造为：检查 onboarding 阶段（self_assessment / diagnostic / plan）依次推对应的卡。Slice 2 的代码结构已为此预留——加分支即可，不需要重写。

---

## 6. POST /api/v1/cards/action

### 6.1 请求

```http
POST /api/v1/cards/action
Authorization: Bearer <access_token>
Content-Type: application/json

{
  "card_id": "01938e8c-...",
  "action_id": "submit",
  "payload": {
    "entries": {
      "DS": { "level": "basic", "notes": "链表不熟" },
      "CO": { "level": "intermediate" },
      "OS": { "level": "basic" },
      "CN": { "level": "advanced" }
    }
  },
  "idempotency_key": "f47ac10b-58cc-4372-a567-0e02b2c3d479"
}
```

### 6.2 响应

**200（成功 / 幂等命中）：**

```json
{
  "card_id": "01938e8c-...",
  "action_id": "submit",
  "status": "ok",
  "result": {
    "self_assessment_ids": ["01938...", "01938...", "01938...", "01938..."],
    "learning_activity_id": "01938..."
  }
}
```

并通过 SSE 推 `card.update`（前端订阅、UI 切 completed 态）。

**202**：Slice 2 不用——所有 handler 同步执行。Slice 3 LLM handler 才会用 202 + 异步推流。

### 6.3 错误码表

| HTTP | code | 触发条件 | 含义 |
|------|------|---------|------|
| 401 | `missing_token` / `invalid_token` / `token_expired` | 同 Slice 1 | 由 [get_current_user](../../../../apps/agent/app/core/security.py) 抛 |
| 404 | `card_not_found` | `card_id` 在 `messages.content` 里查不到（按当前 user 的所有 thread 范围）或不属于该 user | |
| 409 | `card_state_invalid` | 卡片当前 state 不允许该 action（如 already `completed` 还提交） | 前端做了 disable，但服务端兜底 |
| 422 | `unknown_action` | `action_id` 不在该 card_type 注册的 actions 列表 | |
| 422 | `schema_invalid` | `payload` 不符合该 card_type+action_id 的 Pydantic 模型 | detail 里带具体字段路径 |
| 422 | `idempotency_key_user_mismatch` | `idempotency_key` 已被其他 user 使用 | 前端不应碰到，防御性 |
| 500 | `server_error` | handler 内异常 → 事务回滚 + 不写 idempotency | |

错误响应体：

```json
{
  "detail": {
    "code": "schema_invalid",
    "message": "entries.DS.level: 必须是 none/basic/intermediate/advanced",
    "field": "entries.DS.level"
  }
}
```

### 6.4 处理流程伪代码

```
POST /cards/action
  ↓
get_current_user (JWT)
  ↓
查 idempotency_keys WHERE key = req.idempotency_key
  命中: 校验 user_id 匹配 → 返存的 (status_code, response_json)
  miss: 继续
  ↓
查 messages.content 找 card envelope（user_id 范围内）
  not found → 404 card_not_found
  ↓
按 card_type + action_id 路由到 handler（注册表）
  unknown → 422 unknown_action
  state 不允许 → 409 card_state_invalid
  ↓
Pydantic 校验 payload
  失败 → 422 schema_invalid + field path
  ↓
开事务:
  1. handler 执行业务（写 self_assessments x4, learning_activities x1）
  2. 更新 messages.content 里 card part: state=completed, payload merge
  3. 写 thread_events: card.update 事件 + seq+1
  4. 写 idempotency_keys (key, user_id, action, response_json, expires_at=now+5min)
  COMMIT
  ↓
推送 card.update 事件到 SSE 队列（如果该 thread 当前有活跃连接）
  ↓
返 200 + response
```

**事务边界：** 4 步全部在同一个 SQLAlchemy session 的 transaction 内。任何一步抛错 → ROLLBACK → 不返 200、不发 SSE、不写 idempotency。

**SSE 推送方式：** Slice 2 单进程下，`card.update` 事件已经在 `thread_events` 表里（事务提交后），等下一次客户端连接就能用 `Last-Event-ID` 拉到。**Slice 2 不实现服务端主动推送队列（in-memory pub-sub）**——前端在 POST 200 后**立即触发一次 SSE 重连**（带 `Last-Event-ID`），就能拿到事件。这是 MVP 简化。Slice 3 真流式时再做 in-memory queue。

> **设计权衡：** "POST 后立即重连"听起来像 hack，但好处是单一数据源（`thread_events` 表），不需要维护 in-memory queue 的一致性。代价是单次提交多一次 HTTP/SSE 连接成本，对于 MVP 自评这种低频操作完全可接受。

---

## 7. self_assessment.submit handler

### 7.1 Pydantic 模型（镜像 self_assessment.schema.json）

```python
# apps/agent/app/cards/self_assessment.py
from pydantic import BaseModel, Field
from typing import Literal

LevelStr = Literal["none", "basic", "intermediate", "advanced"]
SectionStr = Literal["DS", "CO", "OS", "CN"]


class SelfAssessmentEntry(BaseModel):
    level: LevelStr
    notes: str | None = Field(default=None, max_length=500)


class SelfAssessmentSubmitPayload(BaseModel):
    entries: dict[SectionStr, SelfAssessmentEntry]

    def model_post_init(self, _context) -> None:
        missing = {"DS", "CO", "OS", "CN"} - set(self.entries.keys())
        if missing:
            raise ValueError(f"entries 缺少必填科目: {sorted(missing)}")
```

**为什么用 Pydantic 而不是 jsonschema 库：**

- Slice 2 只校验一种 payload，引入 jsonschema 是过度工程
- Pydantic 错误信息天然带字段路径，对接 `422 schema_invalid` 错误码更顺
- Slice 3 LLM 出参校验（更复杂、更动态）才考虑加 jsonschema 库
- [self_assessment.schema.json](../../protocol/card_schemas/self_assessment.schema.json) 仍是契约源——Pydantic 模型与之偏差由 PR review 守门

### 7.2 Handler 实现

```python
# apps/agent/app/services/handlers/self_assessment.py
from datetime import datetime, timezone
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.cards.self_assessment import SelfAssessmentSubmitPayload
from app.models import LearningActivity, SelfAssessment


def handle_self_assessment_submit(
    db: Session,
    *,
    user_id: int,
    card_envelope: dict,
    payload: dict,
) -> dict:
    parsed = SelfAssessmentSubmitPayload.model_validate(payload)

    submitted_at = datetime.now(timezone.utc)
    inserted_ids: dict[str, str] = {}

    # UPSERT 4 行 self_assessments（再次提交场景：覆盖 level/notes，submitted_at 刷新）
    for section in ("DS", "CO", "OS", "CN"):
        entry = parsed.entries[section]
        stmt = pg_insert(SelfAssessment).values(
            user_id=user_id,
            exam_code="408",
            section=section,
            self_level=entry.level,
            notes=entry.notes,
            submitted_at=submitted_at,
        ).on_conflict_do_update(
            index_elements=["user_id", "exam_code", "section"],
            set_={"self_level": entry.level, "notes": entry.notes, "submitted_at": submitted_at},
        ).returning(SelfAssessment.id)
        sa_id = db.scalar(stmt)
        inserted_ids[section] = str(sa_id)

    # 1 行 learning_activities，ref_id 取 DS 的 id
    activity = LearningActivity(
        user_id=user_id,
        type="self_assessment",
        ref_type="self_assessment",
        ref_id=inserted_ids["DS"],
        duration_ms=0,
        alignment="aligned",
        occurred_at=submitted_at,
    )
    db.add(activity)
    db.flush()

    # 测试钩子：通过环境变量强制抛 5xx 验事务回滚（§12 验收脚本 4）
    _maybe_force_error()

    return {
        "self_assessment_ids": [inserted_ids[s] for s in ("DS", "CO", "OS", "CN")],
        "learning_activity_id": str(activity.id),
        "submitted_at": submitted_at.isoformat(),
        "completed_payload": {
            "subjects": ["DS", "CO", "OS", "CN"],
            "entries": {s: parsed.entries[s].model_dump() for s in ("DS", "CO", "OS", "CN")},
            "submitted_at": submitted_at.isoformat(),
            "self_assessment_id": inserted_ids["DS"],
        },
    }


def _maybe_force_error() -> None:
    import os
    if os.environ.get("AGENT_FORCE_ACTION_ERROR") == "self_assessment.submit":
        raise RuntimeError("forced error for rollback verification")
```

**调用方（card_service）拿 `completed_payload` 用来生成 `card.update` patch，并 patch `messages.content` 里的 card part。**

### 7.3 card_service 写 thread_events

```python
def emit_card_update_event(
    db: Session, *, thread: Thread, card_id: str, patch: dict
) -> StreamEvent:
    next_seq = int(thread.last_event_seq) + 1
    payload = {
        "card_id": card_id,
        "patch": patch,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    db.add(
        ThreadEvent(
            thread_id=thread.id,
            seq=next_seq,
            message_id=None,           # card.update 不绑定到具体 message
            event_name="card.update",
            payload=payload,
        )
    )
    thread.last_event_seq = next_seq
    db.flush()
    return StreamEvent(seq=next_seq, event_name="card.update", payload=payload)
```

---

## 8. Idempotency 中间件

### 8.1 行为

| 场景 | 行为 |
|------|------|
| key 不存在 | handler 执行 → 成功后写 `(key, user_id, action, response_json, status_code=200, expires_at=now+5min)` |
| key 存在 + user_id 匹配 + 未过期 | **直接返存的 (status_code, response_json)，不重新执行 handler，不再发 SSE** |
| key 存在 + user_id 不匹配 | 返 422 `idempotency_key_user_mismatch` |
| key 存在 + 已过期 | 视为不存在，重新执行（Slice 2 不主动删过期行，靠 lifespan startup 清） |
| handler 失败（任何异常） | 不写 idempotency，让客户端用同 key 重试时仍走真正的 handler |

### 8.2 实现

```python
# apps/agent/app/services/card_service.py
def execute_card_action(
    db: Session,
    *,
    user_id: int,
    request: CardActionRequest,
) -> tuple[int, dict]:
    cached = db.scalar(
        select(IdempotencyKey).where(IdempotencyKey.key == request.idempotency_key)
    )
    if cached:
        if cached.user_id != user_id:
            raise HTTPException(422, detail={"code": "idempotency_key_user_mismatch", ...})
        if cached.expires_at > datetime.now(timezone.utc):
            return cached.status_code, cached.response_json

    # ... 走 handler ...
    response = {...}

    db.add(
        IdempotencyKey(
            key=request.idempotency_key,
            user_id=user_id,
            action=f"{card_type}.{action_id}",
            response_json=response,
            status_code=200,
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
        )
    )
    db.commit()
    return 200, response
```

### 8.3 Lifespan 清理

```python
# apps/agent/app/main.py
@app.on_event("startup")
async def cleanup_expired_idempotency():
    async with async_session() as session:
        await session.execute(
            delete(IdempotencyKey).where(IdempotencyKey.expires_at < func.now())
        )
        await session.commit()
```

> 单次启动清一次足够 MVP 使用。多进程或长时运行真的需要后台周期任务时再加。

---

## 9. 前端架构

### 9.1 目录扩展

```
apps/web/src/
├── components/agent/                           # 全部 Slice 2 新增
│   ├── MessageItem.vue                         # 新：按 part type 分发（替代 AgentHomeView 里的 <pre>）
│   ├── parts/
│   │   ├── TextPart.vue                        # 新：渲染 {type:"text"}
│   │   └── CardPart.vue                        # 新：路由到 cards/registry 找 renderer
│   └── cards/
│       ├── registry.js                         # 新：(card_type, version_major) → Vue 组件
│       └── SelfAssessmentCard.vue              # 新：active 表单 / completed 只读 双态 renderer
├── services/
│   ├── agentClient.js                          # 改：导出 postCardAction
│   └── cardActionClient.js                     # 新：idempotency_key 生成 + 提交后触发 SSE 重连
├── stores/
│   └── useAgentHomeStore.js                    # 改：handleStreamEvent 扩展 card 分支；message 改 parts 数组结构
├── views/
│   └── AgentHomeView.vue                       # 改：消息渲染从 <pre> 换成 <MessageItem>
└── composables/agent/
    └── useAgentHomePage.js                     # 改：暴露 submitCardAction 方法
```

**语言：** 严格保持 [walking_skeleton_slice_1.md](./walking_skeleton_slice_1.md) §7 的 JS + JSDoc 决定，**不引入 TS**。原 [kaoyan_agent_slice_plan.md](../kaoyan_agent_slice_plan.md) §Slice 2 写的 `registry.ts` / `actions.ts` 是历史口径，本 Slice 2 文档以 `.js` 为准。

### 9.2 store 改造（关键点）

`messages` 数组中的 message 结构从「字符串 text 拼接」改为「parts 数组」：

```js
// before (Slice 1)
{ id, role, text: 'hello, user_id=42', status, ... }

// after (Slice 2)
{
  id, role, status,
  parts: [
    { type: 'text', text: '欢迎使用...' },
    { type: 'card', card_id: '...', card_type: 'self_assessment',
      card_version: '1.0', state: 'active', payload: {...}, actions: [...], meta: {...} }
  ],
  cardIds: ['...'],   // 反向索引：方便 card.update 快速定位 message
  ...
}
```

`handleStreamEvent` 新分支：

```js
function handleStreamEvent(eventName, payload, meta) {
  recordLastEventId(meta?.eventId)
  if (eventName === 'message.start') return startMessage(payload)
  if (eventName === 'content.delta') {
    if (payload?.type === 'card') return appendCardPart(payload)
    return appendTextPart(payload)            // 默认 text
  }
  if (eventName === 'message.end') return finishMessage(payload)
  if (eventName === 'card.update') return applyCardPatch(payload)
}

function applyCardPatch({ card_id, patch }) {
  for (const message of messages.value) {
    const cardPart = message.parts?.find(p => p.type === 'card' && p.card_id === card_id)
    if (!cardPart) continue
    if (patch.state) cardPart.state = patch.state
    if (patch.payload) cardPart.payload = { ...cardPart.payload, ...patch.payload }
    if (patch.actions !== undefined) cardPart.actions = patch.actions
    return
  }
}
```

### 9.3 SelfAssessmentCard.vue 双态

```vue
<template>
  <article class="card" :data-state="state">
    <header class="card-head">
      <h3>自我评估</h3>
      <span v-if="state === 'completed'" class="badge-success">✓ 已保存</span>
    </header>

    <div v-for="section in SUBJECTS" :key="section" class="row">
      <label class="row-label">{{ SUBJECT_LABEL[section] }}</label>
      <div class="row-controls">
        <label v-for="lv in LEVELS" :key="lv" class="radio">
          <input
            type="radio"
            :name="`level-${section}`"
            :value="lv"
            v-model="form[section].level"
            :disabled="state === 'completed'"
          />
          {{ LEVEL_LABEL[lv] }}
        </label>
      </div>
      <textarea
        class="row-notes"
        v-model="form[section].notes"
        :disabled="state === 'completed'"
        :placeholder="`备注（可选，例如 '${SUBJECT_LABEL[section]} 哪部分没把握'）`"
        maxlength="500"
      />
    </div>

    <footer v-if="state === 'active'" class="card-foot">
      <button
        type="button"
        class="primary-btn"
        :disabled="!isFormValid || submitting"
        @click="onSubmit"
      >
        {{ submitting ? '提交中...' : '提交自评' }}
      </button>
      <p v-if="errorText" class="inline-error">{{ errorText }}</p>
    </footer>
  </article>
</template>
```

**关键点：**

- `state === 'completed'` 时所有 input 都 disabled，但**不卸载**——用户能看到自己填了什么
- `submitting` 与 `errorText` 是组件内 ref；提交失败后按钮复位 + 显示错误，**不重置 form 内容**（用户可以改了再提交）
- `isFormValid`：4 科 level 都已选

### 9.4 cardActionClient.js

```js
import { v4 as uuidv4 } from 'uuid'   // 已是 apps/web 现有依赖；如未装，加 `npm i uuid`
import { requestAgentJson } from './agentClient'

export async function submitCardAction({ cardId, actionId, payload }) {
  const idempotencyKey = uuidv4()
  return await requestAgentJson('/api/v1/cards/action', {
    method: 'POST',
    data: { card_id: cardId, action_id: actionId, payload, idempotency_key: idempotencyKey },
    defaultErrorMessage: '操作失败，请稍后重试'
  })
}
```

**乐观 UI（P-D 决策对应）：** Slice 2 **不做乐观 UI**——`submit` 是 `server` kind。点击后：
1. 按钮立即 disable + 显示 "提交中..."（loading 状态，**不改 card.state**）
2. 等 200 响应
3. SSE 重连后收到 `card.update` 事件，store 把 `state` 切到 `completed`
4. 组件 reactive 自动切换到 completed UI

如果 200 响应后 SSE 重连失败：用户看到按钮卡在 "提交中..."。**降级策略：** 收到 200 后若 5 秒内没收到 `card.update`，组件本地把 `state` 切到 `completed`（用 props.payload 自填），加一行小字 "（同步状态时遇到问题，刷新页面查看完整状态）"。这是兜底，正常路径不应触发。

### 9.5 提交后的 SSE 重连

[useAgentHomePage.js](../../../../apps/web/src/composables/agent/useAgentHomePage.js) 增加：

```js
async function submitCardAction({ cardId, actionId, payload }) {
  const result = await submitCardActionRequest({ cardId, actionId, payload })
  // POST 成功后立即 reconnect SSE，带 Last-Event-ID，拉取 card.update
  agentSseClient.connect({
    threadId: agentHomeStore.thread.value.id,
    lastEventId: agentHomeStore.lastEventId.value
  })
  return result
}
```

`agentSseClient.connect` 已支持"在已连接时调用就先 disconnect 再 reconnect"（Slice 1 实现），所以一行调用就能完成。

---

## 10. 配置新增

`apps/agent/.env.example` 增加：

```bash
# Slice 2: idempotency 缓存窗口（默认 300 秒 = 5 分钟）
IDEMPOTENCY_TTL_SECONDS=300

# Slice 2 测试钩子：设为 'self_assessment.submit' 时强制抛 5xx 验回滚
# 上线前必须 unset
AGENT_FORCE_ACTION_ERROR=
```

`apps/agent/app/core/config.py` 加对应字段（复用 pydantic-settings）。

---

## 11. 文件清单

### apps/agent（新增 11 文件 + 改 3 文件，~600 行）

| 文件 | 作用 |
|------|------|
| `alembic/versions/0002_slice2_card_round_trip.py` | 3 张表 + ALTER 枚举 |
| `app/models/idempotency.py` | ORM |
| `app/models/self_assessment.py` | ORM |
| `app/models/learning_activity.py` | ORM |
| `app/models/__init__.py` 改 | re-export 新 3 个 |
| `app/cards/__init__.py` | 占位 |
| `app/cards/self_assessment.py` | Pydantic schema（提交 payload） |
| `app/api/v1/cards.py` | `POST /cards/action` |
| `app/services/card_service.py` | 中央调度（idempotency / handler 注册表 / card.update 事件） |
| `app/services/handlers/__init__.py` | handler 注册表 |
| `app/services/handlers/self_assessment.py` | submit handler（写 2 表 + UPSERT） |
| `app/services/thread_service.py` 改 | `ensure_initial_home_echo` → `ensure_initial_home_messages`（welcome + 自评卡注入；含 completed 回填） |
| `app/main.py` 改 | include cards router + lifespan 清过期 idempotency |
| `tests/test_cards_action.py` | 新：错误码全覆盖 + 200 路径 |
| `tests/test_self_assessment_flow.py` | 新：UPSERT / 完整 entries / 推 card.update |
| `tests/test_idempotency.py` | 新：命中缓存 / 跨用户拒绝 / 过期重试 / handler 失败不落 idempotency |
| `tests/test_initial_home_messages.py` | 新：未提交场景推 active 卡 / 已提交场景推 completed 卡 |

### apps/web（新增 6 文件 + 改 4 文件，~500 行）

| 文件 | 作用 |
|------|------|
| `src/components/agent/MessageItem.vue` 新 | parts 分发 |
| `src/components/agent/parts/TextPart.vue` 新 | text part 渲染（替代 `<pre>`） |
| `src/components/agent/parts/CardPart.vue` 新 | card part → 找 registry → 挂载具体 renderer |
| `src/components/agent/cards/registry.js` 新 | `(card_type, version_major) → component` |
| `src/components/agent/cards/SelfAssessmentCard.vue` 新 | active 表单 + completed 只读 |
| `src/services/cardActionClient.js` 新 | submitCardAction（uuid v4 + 触发 SSE 重连） |
| `src/services/agentClient.js` 改 | re-export submitCardAction |
| `src/stores/useAgentHomeStore.js` 改 | message → parts 数组；handleStreamEvent 加 card 分支与 card.update 分支 |
| `src/views/AgentHomeView.vue` 改 | 消息渲染换成 `<MessageItem>` |
| `src/composables/agent/useAgentHomePage.js` 改 | 暴露 `submitCardAction` |

### 不需要改的（明确 hands-off）

- `apps/web/src/router/index.js`（Slice 2 不新增路由）
- `apps/web/vite.config.js`（代理 Slice 1 已配置好）
- `apps/web/src/services/apiClient.js`、`adapters/authSessionStorage.js`（auth 全复用）
- `apps/agent/app/core/security.py`、`api/v1/me.py`、`api/v1/threads.py` 的 endpoint 定义本身（threads.py 通过 thread_service 改造间接受影响，但 endpoint 签名不变）

---

## 12. 验收脚本（PR merge gate）

| # | 操作 | 预期 |
|---|------|------|
| 0 | `cd apps/agent && alembic upgrade head` | 0002 revision 在 `alembic_version_kaoyan_agent` 表中；`kaoyan_agent.{idempotency_keys, self_assessments, learning_activities}` 三表存在；`learning_activities` 的 CHECK 含 `self_assessment` 枚举 |
| 1 | 用一个**全新**用户登录 → 访问 `/agent` | 看到 2 条 assistant 消息：① "欢迎使用 408 备考 Agent..." ② 一张可填的 self_assessment 卡（4 科 radio 默认未选 + notes 文本框 + "提交自评" 按钮 disabled） |
| 2 | 4 科都选个 level，DS 写 notes "链表不熟" → 点提交 | 按钮立即变 "提交中..."；< 2s 后变只读，顶部出现 "✓ 已保存" badge；`SELECT * FROM kaoyan_agent.self_assessments WHERE user_id = X` 返 4 行；`SELECT * FROM kaoyan_agent.learning_activities WHERE user_id = X` 返 1 行 type/ref_type 都是 `self_assessment` |
| 3 | F5 刷新 `/agent` | 仍看到欢迎 + 自评卡，**卡片直接是 completed 态**（4 科已选值回填、notes 回填、按钮消失、顶部 ✓ 已保存） |
| 4 | 抓取 step 2 的 `idempotency_key`，curl 重发同样的 POST | 200 + 与 step 2 完全相同的 response（self_assessment_ids 一致）；DB 里 `self_assessments` 仍是 4 行（没翻倍） |
| 5 | `export AGENT_FORCE_ACTION_ERROR=self_assessment.submit`，重启 apps/agent，**用另一个新用户**提交一次 | 500 + `code: server_error`；DB 里该 user 无 `self_assessments` / `learning_activities` 行；`idempotency_keys` 也无该 key 记录；前端按钮复位为 "提交自评"，下方显示错误信息 |
| 6 | unset 错误钩子，同一 idempotency_key 用真实 handler 重试 | 200 + 正常落 4 行 |
| 7 | 故意让 4 科其中一科 level 为 `"foo"` → curl POST | 422 + `code: schema_invalid` + `field: entries.<section>.level` |
| 8 | curl POST 用别人的有效 `idempotency_key` 但当前用户的 token | 422 + `code: idempotency_key_user_mismatch` |
| 9 | 杀 apps/agent 重启，前端断线 5s 自动重连 | 不重复推 welcome / 自评卡（`last_event_seq > 0` 跳过初始化）；`card.update` 事件按 `Last-Event-ID` 续传到达 |
| 10 | `pytest apps/agent/tests/` | 全绿（含 test_cards_action / test_self_assessment_flow / test_idempotency / test_initial_home_messages） |
| 11 | 访问 `/`、`/exam-select`、`/wrong-book`、`/mock-exam/*` | 行为与 Slice 1 完全一致（回归） |

---

## 13. 已知风险 & 决策

| 风险 | 缓解 |
|------|------|
| 提交后"立即重连 SSE"模式在网络差时延迟感知大 | 9.4 兜底策略：5s 没收到 `card.update` 时本地切 completed 态。Slice 3 上 in-memory pub-sub 后此问题消失 |
| `card.update` 同事务内 update `messages.content` JSONB 在并发 update 同 message 时可能丢更新 | Slice 2 单进程 + 单一 handler 写、用户操作低频，不会触发；多进程时改为 `SELECT ... FOR UPDATE` on message row |
| Pydantic 模型与 `self_assessment.schema.json` 漂移 | 新增 `tests/test_self_assessment_schema_consistency.py`：解析 schema.json + 用 jsonschema 校验若干典型 valid/invalid 样本，再与 Pydantic 校验结果对比，差异即漂移信号。**Slice 2 可选做**，建议补 |
| `learning_activities` 加 `self_assessment` 枚举值后，未来 Slice 5/6 真的做"对齐性分析"时口径会很怪（自评不是学习活动） | 接受。Slice 2 的简化是有意的——把"用户做了一次自评行为"也视为 activity 是个合理抽象。后续如果分析需要排除自评，加 `WHERE type != 'self_assessment'` 即可 |
| `ref_id` 单选 DS 那行的 id 语义弱 | 仅作为反查索引；如未来要"从 learning_activity 反查 4 行自评"，改 `ref_id` 为 thread_id 或新增 `meta_json` 字段。Slice 2 不预先优化 |
| UPSERT 让"重新提交"路径过于平滑（用户误以为可以无限改）| Slice 2 接受。P-D 决策的 completed 态前端**禁用**了 input，UI 层面用户无法重提；唯有走 curl 才能重提，这是预期 |
| 旧 Slice 1 文档说要建 `idempotency_keys`、实际 commit 没建 | 本 Slice 2 文档第 0 节已澄清；落地后回头给 [walking_skeleton_slice_1.md](./walking_skeleton_slice_1.md) 加一段"实际实现差异"勘误（Slice 2 合入后另起一个文档同步 PR） |
| 同一卡片在 messages.content 与 thread_events 双写 → 数据可能不一致 | 同事务保证；测试 `test_self_assessment_flow.py` 校验两处状态对齐 |

---

## 14. Slice 2 明确不做

| 功能 | 延后到 |
|------|-------|
| 任何 LLM 调用（welcome 文案、卡片文案均硬编码） | Slice 3 |
| `onboarding_welcome` 卡（独立 card_type） | Slice 3 |
| `diagnostic_test` / `plan_card` / `greeting` | Slice 3 |
| Pinned cards 区域 | Walking Skeleton 合入 main 后 |
| Inline thread / Bubble 推荐 | 同上 |
| 真流式 card 渲染（pending → active 多次 patch） | v1.1 |
| 卡片 `archived` / `dismissed` / `minimized` 态 | v1.1（[product_form.md](../../decisions/product_form.md)） |
| 章节级自评（25 章） | v1.1 |
| weak_chapters 字段 | v1.1 |
| In-memory SSE pub-sub（提交后服务端主动推） | Slice 3 |
| jsonschema 库引入 | Slice 3（用于 LLM 出参校验） |
| Idempotency 后台周期清理 | 多进程部署需要时 |
| 跨 thread 的 card_id 全局查询索引 | 真有跨 thread 卡片需求时 |

---

## 15. 提交序列

| 顺序 | commit message | 范围 |
|---:|---|---|
| 1 | `docs(kaoyan-agent): Slice 2 design` | Slice 2 详细设计与文档索引 |
| 2 | `feat(agent): Slice 2 schema migration and ORM` | 0002 migration、ORM、配置 |
| 3 | `feat(agent): Slice 2 cards action endpoint` | cards action API、handler、thread event、后端测试 |
| 4 | `feat(web): Slice 2 self assessment card round trip` | parts 渲染、self assessment card、card action client、前端测试 |

---

## PR 描述模板（实现时复用）

```
## Summary
Walking Skeleton Slice 2 (Web-first): single card round-trip — welcome message + self_assessment card.

apps/agent (changes):
- Alembic 0002: idempotency_keys / self_assessments / learning_activities (with self_assessment enum)
- POST /api/v1/cards/action with 5min idempotency cache + Pydantic payload validation
- self_assessment.submit handler: UPSERT 4 rows + 1 learning_activity in single tx, emits card.update SSE event
- thread_service: ensure_initial_home_messages replaces echo — injects welcome text + self_assessment card (active or completed based on user state)

apps/web (changes):
- Message rendering refactored to parts-based (TextPart / CardPart)
- cards/registry.js + SelfAssessmentCard.vue (active form + completed read-only)
- cardActionClient.js: uuid v4 idempotency_key + post-submit SSE reconnect
- Store handleStreamEvent extended for card content delta + card.update event

## Test plan
- [ ] alembic upgrade head -> 3 new tables + learning_activities CHECK includes 'self_assessment'
- [ ] pytest apps/agent/tests/ green (cards_action / self_assessment_flow / idempotency / initial_home_messages)
- [ ] New user logs in -> sees welcome + active self_assessment card
- [ ] Submit -> 4 self_assessments rows + 1 learning_activities row (verified in DB)
- [ ] Refresh -> card returns as completed with prior values
- [ ] Same idempotency_key replay -> 200 + identical response, no DB duplicates
- [ ] AGENT_FORCE_ACTION_ERROR=self_assessment.submit -> 500, no rows written, button reset, no idempotency record
- [ ] Bad enum value -> 422 schema_invalid with field path
- [ ] Cross-user idempotency_key reuse -> 422 idempotency_key_user_mismatch
- [ ] Kill backend, reconnect within 5s -> Last-Event-ID resumes card.update without re-emitting initial messages
- [ ] /exam-select / /wrong-book / /mock-exam regression OK
```
