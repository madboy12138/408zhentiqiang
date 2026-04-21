# Walking Skeleton — Slice 1：管道打通

**目标：** 用户登录 → SSE 建联 → 后端推 echo 消息 → 前端渲染。无卡片、无 LLM、无业务。

**前置：** `feature/kaoyan-agent` 分支已含脚手架（commit `d9ea2f1`）。本 Slice 在 sub-branch `feature/kaoyan-agent-slice-1` 开发。

---

## 1. 前置调研结论（apps/api JWT）

| 项 | 值 | 来源 |
|---|-----|------|
| 算法 | HS256 | `apps/api/app/core/config.py:18` |
| 密钥 env 变量 | `secret_key` | `apps/api/app/core/config.py:17` |
| access token claims | `sub`（account 字符串）/ `type="access"` / `iat` / `exp` / `jti` | `apps/api/app/core/security.py:22-40` |
| access token TTL | 60 min（默认） | `apps/api/app/core/config.py:19` |
| `fp` fingerprint | **仅 refresh token 有**；access token 无 | `apps/api/app/core/security.py:87` |
| 跨服务 refresh | 不可行（`fp = HMAC(secret_key, password_hash)`，需读 password_hash）| `apps/api/app/services/auth_service.py:217-219` |
| `users.id` 类型 | BIGINT 自增 | `apps/api/app/models/user.py:12` |

**含义：** apps/agent 只验 access token（HS256 + `type=="access"`）。过期则前端回 apps/api `/auth/refresh` 拿新 token，apps/agent 不参与 refresh。

## 2. Alembic 双实例策略

| 项 | apps/api（已有）| apps/agent（新建）|
|---|----------------|-----------------|
| 迁移目录 | `apps/api/alembic/` | `apps/agent/alembic/` |
| `version_table` | `alembic_version`（默认）| `alembic_version_kaoyan_agent`（避免冲突）|
| `version_table_schema` | `public` | `kaoyan_agent` |
| include_schemas | — | `True` |
| 管理范围 | `public.*` 所有表 | 仅 `kaoyan_agent.*` + `public.users` 扩展列（见 U1）|

**U1 归属：** `public.users` 加 3 列（`email` / `auth_mode` / `local_uuid`）**由 apps/api 的 Alembic 管理**。产出 SQL 片段给你合进 apps/api 的下一个 revision，apps/agent 不越权动 public 表结构。

## 3. 数据模型（4 张表）

SQLAlchemy 2.0 风格，application-layer UUID v7 生成（通过 `uuid_utils`）。

```python
# apps/agent/app/models/base.py
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass
```

```python
# apps/agent/app/models/session.py
class Session(Base):
    __tablename__ = "sessions"
    __table_args__ = {"schema": "kaoyan_agent"}

    id: Mapped[UUID] = mapped_column(PG_UUID, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("public.users.id", ondelete="CASCADE")
    )
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now()
    )
    ended_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    client: Mapped[str | None] = mapped_column(String(32))  # "desktop" / "extension"
```

```python
# apps/agent/app/models/thread.py
class Thread(Base):
    __tablename__ = "threads"
    __table_args__ = {"schema": "kaoyan_agent"}

    id: Mapped[UUID] = mapped_column(PG_UUID, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("public.users.id", ondelete="CASCADE")
    )
    kind: Mapped[str] = mapped_column(String(16))  # "home" / "inline"
    parent_thread_id: Mapped[UUID | None] = mapped_column(
        PG_UUID, ForeignKey("kaoyan_agent.threads.id")
    )
    title: Mapped[str | None] = mapped_column(String(200))
    context_ref_type: Mapped[str | None] = mapped_column(String(32))
    context_ref_id: Mapped[str | None]
    archived_at: Mapped[datetime | None] = mapped_column(TIMESTAMP(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now(), onupdate=func.now()
    )
```

```python
# apps/agent/app/models/message.py
class Message(Base):
    __tablename__ = "messages"
    __table_args__ = {"schema": "kaoyan_agent"}

    id: Mapped[UUID] = mapped_column(PG_UUID, primary_key=True)
    thread_id: Mapped[UUID] = mapped_column(
        PG_UUID, ForeignKey("kaoyan_agent.threads.id", ondelete="CASCADE")
    )
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("public.users.id", ondelete="CASCADE")
    )
    role: Mapped[str] = mapped_column(String(16))  # user/assistant/system/tool
    content: Mapped[list] = mapped_column(JSONB)   # 协议 content 数组
    meta: Mapped[dict | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now()
    )
```

```python
# apps/agent/app/models/idempotency.py
class IdempotencyKey(Base):
    __tablename__ = "idempotency_keys"
    __table_args__ = {"schema": "kaoyan_agent"}

    key: Mapped[UUID] = mapped_column(PG_UUID, primary_key=True)
    user_id: Mapped[int] = mapped_column(
        BigInteger, ForeignKey("public.users.id", ondelete="CASCADE")
    )
    action: Mapped[str] = mapped_column(String(64))
    response_json: Mapped[dict] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(
        TIMESTAMP(timezone=True), server_default=func.now()
    )
    expires_at: Mapped[datetime] = mapped_column(TIMESTAMP(timezone=True))
```

### 索引

| 表 | 索引 |
|---|------|
| `sessions` | `idx_sessions_user_id (user_id)` |
| `threads` | `idx_threads_user_kind (user_id, kind)`<br>`idx_threads_parent (parent_thread_id)` WHERE parent IS NOT NULL<br>`idx_threads_context (context_ref_type, context_ref_id)` WHERE ctx IS NOT NULL |
| `messages` | `idx_messages_thread_created (thread_id, created_at)`<br>GIN on `content` |
| `idempotency_keys` | `idx_idempotency_user_action (user_id, action)`<br>过期清理：后台任务每 10 min 删 `expires_at < now()` |

## 4. Auth 流程

```
前端 fetch → Authorization: Bearer <access_token>
  ↓
apps/agent Depends(get_current_user):
  1. jwt.decode(token, secret_key, algorithms=["HS256"])
  2. assert claims["type"] == "access"
  3. exp 由 jose 自动校验
  4. account = claims["sub"]
  5. SELECT id, account FROM public.users WHERE account = :account
  6. 缓存 account → user_id（内存 TTLCache，60s）
  7. 返 CurrentUser(id: int, account: str)
```

| 情况 | 响应 |
|------|------|
| 正常 | 200 + resource |
| token 缺失 | 401 + `WWW-Authenticate: Bearer` |
| 签名错 | 401 + `code: invalid_token` |
| 过期 | 401 + `code: token_expired`（前端据此决定是否 refresh）|
| `type != access` | 401 + `code: wrong_token_type` |
| account 找不到 | 401 + `code: user_not_found` |

## 5. API 端点

| method | path | 输入 | 输出 | 行为 |
|--------|------|------|------|------|
| GET | `/api/v1/healthz` | — | `{status, service}` | 已存（无 auth）|
| GET | `/api/v1/me` | JWT | `{user_id: int, account: str}` | 验 token + 查 users |
| POST | `/api/v1/threads` | `{kind?: "home"\|"inline", client?: "desktop"\|"extension"}` | `Thread` | `kind="home"` 每用户唯一，已存则返现有（幂等）|
| GET | `/api/v1/threads/{id}/stream` | `Last-Event-ID?` header | SSE stream | 验 thread 属主；Slice 1 立即 echo 一条消息 + 每 15s heartbeat |

### `POST /api/v1/threads` 详细

```json
// Request
{ "kind": "home", "client": "desktop" }

// Response 200
{
  "id": "<uuid-v7>",
  "user_id": 42,
  "kind": "home",
  "parent_thread_id": null,
  "title": null,
  "created_at": "2026-04-22T10:00:00+08:00"
}
```

幂等：`UNIQUE(user_id) WHERE kind='home'` 数据库级保证；同时 Python 侧 upsert 语义。

### `GET /api/v1/threads/{id}/stream` 详细

Slice 1 echo 逻辑（自动触发，仅一次）：

```
event: message.start
id: 1
data: {"message_id":"<uuid>","thread_id":"<uuid>"}

event: content.delta
id: 2
data: {"index":0,"text_delta":"hello, user_id=42"}

event: message.end
id: 3
data: {"message_id":"<uuid>","meta":{"latency_ms":0}}

（之后每 15s 发 `: keep-alive` 注释心跳）
```

echo 消息同步落 `messages` 表（role=assistant），保证 `Last-Event-ID` 续传可用。

## 6. SSE 实现

- 库：`sse-starlette` → `EventSourceResponse`
- 分发：进程内 `dict[user_id, asyncio.Queue]`；Slice 1 单进程部署
- event id：DB 序列 `kaoyan_agent.sse_event_id_seq`（单调递增，跨进程亦安全）
- `Last-Event-ID` 续传：
  - 查 `messages` WHERE `thread_id = ?` AND `id > last_event_id` ORDER BY created_at
  - Slice 1 echo 场景：若 last_event_id >= 已发 echo 的 id，跳过 echo 不重发
- heartbeat：每 15s 发 `: keep-alive`（SSE 注释行，前端忽略）
- 客户端断开：`asyncio.CancelledError` 捕获 → 清理 Queue

## 7. 前端架构

```
apps/desktop/src/
├── main.ts                    # createApp + pinia + router
├── App.vue                    # <router-view/>
├── router/index.ts            # 2 路由：/login /thread
├── views/
│   ├── LoginView.vue          # <input v-model="token"> + 保存按钮
│   └── ThreadView.vue         # 主 UI：messages + SSE 状态灯
├── stores/
│   ├── auth.ts                # access_token + currentUser + localStorage 持久化
│   └── thread.ts              # current thread + messages[]
├── services/
│   ├── api.ts                 # fetch wrapper（自动注入 Authorization）
│   └── sse.ts                 # EventSource 封装 + 断线重连 + Last-Event-ID
├── components/
│   ├── MessageList.vue
│   └── MessageItem.vue        # 仅渲染 text part（Slice 2 加 card）
└── env.d.ts                   # TS 声明
```

### 登录（Slice 1 简化）

不做 OAuth / 跳转 apps/api。`LoginView.vue` 提供 textarea，用户从 apps/api 的 `/auth/login` 手动拿 access token 粘进来，存 `localStorage`。Slice 2+ 再做正式登录。

### SSE client（关键点）

```ts
// services/sse.ts 核心
class SSEClient {
  private es: EventSource | null = null
  private lastEventId: string | null = null

  connect(threadId: string, token: string, onMessage: (ev) => void) {
    // 注意：原生 EventSource 不支持自定义 header
    // 解决：token 走 query param（仅 localhost/Tauri 场景接受）
    const url = `${API_BASE}/api/v1/threads/${threadId}/stream?token=${token}`
    this.es = new EventSource(url)
    this.es.addEventListener('message.start', onMessage)
    this.es.addEventListener('content.delta', onMessage)
    this.es.addEventListener('message.end', onMessage)
    this.es.onerror = () => this.reconnect(threadId, token, onMessage)
  }

  private reconnect(threadId, token, onMessage) {
    // EventSource 会自己重连；手动重连只在需要传 Last-Event-ID 时做
    setTimeout(() => this.connect(threadId, token, onMessage), 2000)
  }
}
```

**安全权衡：** Slice 1 为开发便利用 query param 传 token；Slice 2+ 换自建 SSE 客户端（fetch + ReadableStream）支持 Authorization header。或前端用 Bearer token 先换一次性 `stream_token` 再连。

## 8. 配置新增

`apps/agent/.env.example`：

```bash
# 与 apps/api 共享
SECRET_KEY=change-this-in-production

# apps/agent 专属
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/zhentiqiang
DATABASE_SCHEMA=kaoyan_agent

JWT_ALGORITHM=HS256

# Slice 3 才用
DEEPSEEK_API_KEY=
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat

# 开发调试
ENV=dev
DEBUG=true
```

`apps/agent/app/core/config.py` 已预留字段。

## 9. 文件清单

### apps/agent（新增 14 文件，~400 行）

| 文件 | 作用 |
|------|------|
| `alembic.ini` | Alembic 配置 |
| `alembic/env.py` | 异步连接 + target_metadata + include_schemas + schema 创建 |
| `alembic/versions/0001_initial.py` | `CREATE SCHEMA kaoyan_agent` + 4 张表 + 索引 |
| `app/core/db.py` | async engine + sessionmaker + `get_db` 依赖 |
| `app/core/security.py` | `get_current_user` + JWT 解码 + TTLCache |
| `app/models/__init__.py` | re-export |
| `app/models/base.py` | `DeclarativeBase` |
| `app/models/session.py` / `thread.py` / `message.py` / `idempotency.py` | ORM |
| `app/api/v1/me.py` | `/me` endpoint |
| `app/api/v1/threads.py` | POST/GET threads |
| `app/api/v1/sse.py` | SSE stream + echo |
| `app/services/sse_hub.py` | 分发 + heartbeat + reconnect |
| `app/main.py` 改 | include 新 router + lifespan（启动时清过期 idempotency）|
| `tests/test_auth.py` | JWT 解码 / 过期 / 无效 / wrong type |
| `tests/test_threads.py` | POST 幂等 + GET /me |
| `tests/test_sse.py` | 建联 + echo + heartbeat |
| `.env.example` | 配置模板 |

### apps/desktop（新增/改 10 文件，~300 行）

| 文件 | 作用 |
|------|------|
| `src/main.ts` 改 | + router / pinia |
| `src/App.vue` 改 | `<router-view/>` |
| `src/router/index.ts` | 2 路由 + 守卫（未登录跳 /login）|
| `src/views/LoginView.vue` | textarea + 保存到 localStorage |
| `src/views/ThreadView.vue` | MessageList + SSE 状态灯 + 重连按钮 |
| `src/stores/auth.ts` | access_token persistence + currentUser |
| `src/stores/thread.ts` | current thread + messages 数组 |
| `src/services/api.ts` | fetch wrapper + Auth header + 401 处理 |
| `src/services/sse.ts` | EventSource 封装 + 重连 + Last-Event-ID |
| `src/components/MessageList.vue` / `MessageItem.vue` | 渲染 text part |
| `src/env.d.ts` | Vite env 声明 |

### apps/api 变更（U1 迁移）

| 文件 | 作用 |
|------|------|
| `apps/api/alembic/versions/00XX_user_kaoyan_agent_fields.py` | 加 3 列：`email VARCHAR(255) NULL` / `auth_mode VARCHAR(16) NOT NULL DEFAULT 'password'` / `local_uuid VARCHAR(36) NULL` |

## 10. 验收脚本（PR merge gate）

| # | 操作 | 预期 |
|---|------|------|
| 1 | apps/api 启动，用测试账户登录拿 access_token | 拿到 60 min 有效 token |
| 2 | apps/agent 启动 `uvicorn app.main:app --port 8100` | `GET /api/v1/healthz` 200 |
| 3 | apps/api `/auth/login` 流畅，`public.users` 3 列存在 | migration 生效 |
| 4 | `curl -H "Authorization: Bearer $T" http://localhost:8100/api/v1/me` | 200 + `{user_id, account}` |
| 5 | `curl http://localhost:8100/api/v1/me`（不带 token）| 401 + `code: missing_token` |
| 6 | 过期 token 请求 `/me` | 401 + `code: token_expired` |
| 7 | `POST /api/v1/threads {kind:"home"}` | 返 Thread；第二次返同 id |
| 8 | apps/desktop `npm install && npm run dev` 启动 | localhost:1420 开 |
| 9 | 粘 token → 进 ThreadView | SSE 状态灯绿 + 一条消息 "hello, user_id=..." |
| 10 | 杀 apps/agent 重启 | 前端 ≤ 5s 重连 + 不重复 echo |
| 11 | `pytest apps/agent/tests/` | 全绿 |

## 11. 已知风险 & 决策

| 风险 | 缓解 |
|------|------|
| SSE 在 Tauri webview 原生支持 | Slice 1 只验 `npm run dev`（浏览器场景）；Tauri 打包验证延到 Walking Skeleton 合入 main 前 |
| EventSource 无法传 Authorization header | Slice 1 用 query param `?token=`（仅 dev 可接受）；Slice 2+ 换 fetch+ReadableStream 或 stream_token 换取模式 |
| asyncpg + SQLAlchemy 2.0 异步 | 官方支持路径；`pytest-asyncio` |
| 内存 TTLCache 多进程不共享 | Slice 1 单进程；多进程部署 Slice 2+ 换 Redis |
| `public.users.is_active` 是否存在 | 实现时 verify；不存在则不加该 where 条件 |
| message_id 还是 event_id 作为 `Last-Event-ID` | 用 event_id 独立 seq（跨 message 单调）；message_id 仅业务标识 |

## 12. Slice 1 明确不做

| 功能 | 延后到 |
|------|-------|
| 卡片 | Slice 2 |
| 正式登录流 | Slice 2 或后续专项 |
| LLM 调用 | Slice 3 |
| Idempotency middleware 完整实现 | Slice 2（Slice 1 只建表）|
| Redis | 多进程部署需要时 |
| Tauri 打包验证 | Walking Skeleton 合入前 |
| `learning_activities` 表 | Slice 2 |
| `public.users` 3 列的实际写入 | 正式登录流实现时 |

---

## PR 描述模板（实现时复用）

```
## Summary
Walking Skeleton Slice 1: auth plumbing + SSE pipe + empty thread.

- Alembic init for kaoyan_agent schema (4 tables: sessions / threads / messages / idempotency_keys)
- JWT HS256 verification sharing apps/api's secret_key; account→user_id resolution with 60s TTLCache
- 3 endpoints: GET /me, POST /threads (home idempotent), GET /threads/{id}/stream (SSE echo)
- apps/desktop: token paste login + SSE client with Last-Event-ID reconnect + text MessageItem renderer

## Test plan
- [ ] pytest apps/agent/tests/ 全绿
- [ ] apps/api 登录拿 access token → apps/agent /me 200
- [ ] POST /threads 幂等（同用户两次返同 id）
- [ ] apps/desktop 粘 token → SSE 建联 → 看到 echo 消息
- [ ] 杀后端重启 → 前端 5s 内重连不重复
- [ ] 过期 token → 401 + `code: token_expired`
```
