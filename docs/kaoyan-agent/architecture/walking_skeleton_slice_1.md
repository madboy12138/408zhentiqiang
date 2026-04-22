# Walking Skeleton — Slice 1：管道打通（Web-first 版）

**锚决策：** [../decisions/web_first_pivot.md](../decisions/web_first_pivot.md)（2026-04-22 pivot）；[../decisions/tech_stack.md](../decisions/tech_stack.md)；[../decisions/kaoyan_agent_slice_plan.md](../decisions/kaoyan_agent_slice_plan.md)

**目标：** 用户登录（复用 `apps/api`）→ SSE 建联 → 后端推 echo 消息 → 前端渲染。无卡片、无 LLM、无业务。

**前置：** `feature/kaoyan-agent` 分支已含脚手架（commit `d9ea2f1`，其中 `apps/desktop` 待删除、`apps/extension` 保留但不纳入本 Slice）。本 Slice 在 sub-branch `feature/kaoyan-agent-slice-1` 开发。

---

## 0. Step 0 前置步骤（首个提交）

本 Slice 首个提交（`feature/kaoyan-agent-slice-1` 分出后立即做）同时完成以下两件事，之后再进 §1 的代码开发：

### 0.1 `apps/api` 新增 U1 Alembic 迁移

- 目标：给 `public.users` 加 3 列：`email VARCHAR(255) NULL` / `auth_mode VARCHAR(16) NOT NULL DEFAULT 'password'` / `local_uuid VARCHAR(36) NULL`
- 文件：`apps/api/alembic/versions/0008_user_kaoyan_agent_fields.py`
- down_revision：`'0007_exam_schedules'`（当前最新 revision）
- 执行：`apps/api` 目录下 `alembic upgrade head`，验证三列存在
- 归属：虽为 `apps/agent` 所需，但迁移文件放 `apps/api/alembic/` 下——`public.*` 结构由 `apps/api` 的 Alembic 独占管理，`apps/agent` 不越权（见 §2）

### 0.2 删除 `apps/desktop` 目录

- `git rm -rf apps/desktop`
- 删除 `package.json` 里的 `dev:desktop` / `build:desktop` 等脚本（如有）
- 原因：Web-first pivot 后不再维护桌面壳（[../decisions/web_first_pivot.md](../decisions/web_first_pivot.md) §1）
- 本动作在 Walking Skeleton 其它切片及 main 上都是一次性的，随 `feature/kaoyan-agent-slice-1` 合回主 feature 分支生效

**Step 0 验收：** `git ls-tree HEAD apps/desktop` 返回空 + `apps/api` 启动成功 + `public.users` 三列齐全。通过后再开始 §1 开发。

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

**含义：** `apps/agent` 只验 access token（HS256 + `type=="access"`）。过期由前端调 `apps/api` 的 `/auth/refresh` 拿新 token，`apps/agent` 不参与 refresh。

**现用 refresh 机制（已验证，Slice 1 直接复用，无需改 `apps/api`）：**
- 端点：`POST /api/v1/auth/refresh`，body `{"refreshToken": "<token>"}`（也接受 Authorization header Bearer）
- 返回：`{accessToken, refreshToken, message}`（注意驼峰）
- 现用前端实现：[apps/web/src/services/apiClient.js](../../../apps/web/src/services/apiClient.js) 已完整实现 401 自动 refresh + 单飞 Promise，Slice 1 **直接复用**，不再新写 `apiAgent.js` 的 refresh 逻辑
- session 持久化：`sessionStorage` key `auth.session.v1`，由 [apps/web/src/adapters/authSessionStorage.js](../../../apps/web/src/adapters/authSessionStorage.js) 封装

## 2. Alembic 双实例策略

| 项 | apps/api（已有）| apps/agent（新建）|
|---|----------------|-----------------|
| 迁移目录 | `apps/api/alembic/` | `apps/agent/alembic/` |
| `version_table` | `alembic_version`（默认）| `alembic_version_kaoyan_agent`（避免冲突）|
| `version_table_schema` | `public` | `kaoyan_agent` |
| include_schemas | — | `True` |
| 管理范围 | `public.*` 所有表 | 仅 `kaoyan_agent.*` + `public.users` 扩展列（见 U1）|

**U1 归属：** `public.users` 加 3 列（`email` / `auth_mode` / `local_uuid`）**由 `apps/api` 的 Alembic 管理**。产出 SQL 片段给你合进 `apps/api` 的下一个 revision，`apps/agent` 不越权动 public 表结构。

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
    client: Mapped[str | None] = mapped_column(String(32))  # "web"（Web-first 后主值）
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
  1. 从 Authorization header 取 token（不支持 query param / cookie 传输）
  2. jwt.decode(token, secret_key, algorithms=["HS256"])
  3. assert claims["type"] == "access"
  4. exp 由 jose 自动校验
  5. account = claims["sub"]
  6. SELECT id, account FROM public.users WHERE account = :account
  7. 缓存 account → user_id（内存 TTLCache，60s）
  8. 返 CurrentUser(id: int, account: str)
```

| 情况 | 响应 |
|------|------|
| 正常 | 200 + resource |
| token 缺失 | 401 + `WWW-Authenticate: Bearer` + `code: missing_token` |
| 签名错 | 401 + `code: invalid_token` |
| 过期 | 401 + `code: token_expired`（前端据此调 `apps/api /auth/refresh`）|
| `type != access` | 401 + `code: wrong_token_type` |
| account 找不到 | 401 + `code: user_not_found` |

## 5. API 端点

| method | path | 输入 | 输出 | 行为 |
|--------|------|------|------|------|
| GET | `/api/v1/healthz` | — | `{status, service}` | 已存（无 auth）|
| GET | `/api/v1/me` | JWT via Authorization header | `{user_id: int, account: str}` | 验 token + 查 users |
| POST | `/api/v1/threads` | `{kind?: "home"\|"inline", client?: "web"}` | `Thread` | `kind="home"` 每用户唯一，已存则返现有（幂等）|
| GET | `/api/v1/threads/{id}/stream` | JWT via Authorization header + `Last-Event-ID?` header | SSE stream (响应 `Content-Type: text/event-stream`) | 验 thread 属主；Slice 1 立即 echo 一条消息 + 每 15s heartbeat |

### `POST /api/v1/threads` 详细

```json
// Request
{ "kind": "home", "client": "web" }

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

**传输：** `Content-Type: text/event-stream`，通过 `Authorization: Bearer <access_token>` header 鉴权（浏览器 fetch+ReadableStream 自建客户端，见 §6）。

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

### 后端

- 库：`sse-starlette` → `EventSourceResponse`
- 分发：进程内 `dict[user_id, asyncio.Queue]`；Slice 1 单进程部署
- event id：DB 序列 `kaoyan_agent.sse_event_id_seq`（单调递增，跨进程亦安全）
- `Last-Event-ID` 续传：
  - 从请求 header 读 `Last-Event-ID`
  - 查 `messages` WHERE `thread_id = ?` AND `id > last_event_id` ORDER BY created_at
  - Slice 1 echo 场景：若 last_event_id >= 已发 echo 的 id，跳过 echo 不重发
- heartbeat：每 15s 发 `: keep-alive`（SSE 注释行，前端忽略）
- 客户端断开：`asyncio.CancelledError` 捕获 → 清理 Queue

### 前端（自建 fetch + ReadableStream 客户端）

**为什么不用 `EventSource`：** 浏览器原生 `EventSource` 不支持自定义请求头，无法传 `Authorization: Bearer`。Web-first 下不接受"把 token 放 query param"的取舍（日志/referer/浏览器历史泄露），因此前端自建。

**语言：** `apps/web` 当前代码是 **JavaScript + JSDoc**（无 TS 编译链），本 Slice 保持一致，不引入 TS 迁移成本。

封装要点：

```js
// apps/web/src/services/sseClient.js
import { readAuthSession } from '../adapters/authSessionStorage'

export class SSEClient {
  constructor() {
    this.controller = null
    this.lastEventId = null
    this.reconnectDelayMs = 2000
  }

  async connect(url, onEvent) {
    this.controller = new AbortController()
    const accessToken = readAuthSession()?.accessToken || ''
    const headers = {
      Authorization: `Bearer ${accessToken}`,
      Accept: 'text/event-stream',
    }
    if (this.lastEventId) headers['Last-Event-ID'] = this.lastEventId

    try {
      const res = await fetch(url, {
        method: 'GET',
        headers,
        signal: this.controller.signal,
        credentials: 'omit', // Bearer header 已鉴权，不需要 cookie
      })
      if (!res.ok || !res.body) throw new Error(`SSE failed ${res.status}`)
      await this.readStream(res.body, onEvent)
    } catch (err) {
      if (err?.name === 'AbortError') return
      setTimeout(() => this.connect(url, onEvent), this.reconnectDelayMs)
    }
  }

  async readStream(body, onEvent) {
    const reader = body.pipeThrough(new TextDecoderStream()).getReader()
    let buffer = ''
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      buffer += value
      let sep
      while ((sep = buffer.indexOf('\n\n')) !== -1) {
        const raw = buffer.slice(0, sep)
        buffer = buffer.slice(sep + 2)
        const ev = this.parseEvent(raw)
        if (!ev) continue
        if (ev.id) this.lastEventId = ev.id
        onEvent(ev)
      }
    }
  }

  parseEvent(raw) {
    const lines = raw.split('\n')
    let event = 'message'
    let id
    const dataLines = []
    for (const line of lines) {
      if (line.startsWith(':')) continue
      if (line.startsWith('event:')) event = line.slice(6).trim()
      else if (line.startsWith('id:')) id = line.slice(3).trim()
      else if (line.startsWith('data:')) dataLines.push(line.slice(5).trim())
    }
    if (dataLines.length === 0) return null
    return { event, id, data: dataLines.join('\n') }
  }

  disconnect() {
    this.controller?.abort()
    this.controller = null
  }
}
```

> token 刷新后，`readAuthSession()` 会返回新 accessToken；本客户端每次 `connect()` 时重新读取，不持有旧 token。
> 401 由重连逻辑隐式处理：后端返 401 → `!res.ok` 分支 → 延迟重连 → 届时 [apiClient.js](../../../apps/web/src/services/apiClient.js) 已并发触发 refresh → 新 token 落 sessionStorage → 下一次 connect 自动拿到。

关键行为：
- `Authorization: Bearer` header 每次连接都带
- `Last-Event-ID` header 在重连时带上（后端据此决定是否重放 echo）
- 心跳行（`:` 开头）不派发事件
- `AbortController` 提供主动断开能力
- 捕获非主动断开的错误 → 固定延迟重连（2s，MVP 简化，v1.1 加指数退避）

## 7. 前端架构（`apps/web` 改造）

**代码物理位置：** 在现有 `apps/web/src/` 内新增模块；不新开 `apps/web-agent` 目录（见 [../decisions/repo_structure.md](../decisions/repo_structure.md)）。

**路由策略：** Slice 1 **只新增 `/agent` 路径**，不改默认路由 `/`。现有 `/`、`/exam-select`、`/wrong-book`、`/mock-exam/*`、`/practice` 等原学习端路由全部保留不动，确保 feature 分支在开发期仍可运行原学习端。Walking Skeleton 三切片合入 main 时再另起独立 PR 做"主入口翻转"（把 `/` 指向 `AgentHomeView`），不属于本 Slice 范围。

**语言：** `apps/web` 当前是 Vue 3 + JavaScript（无 TS 编译链）。Slice 1 保持 `.js` + JSDoc，不做 TS 迁移。

```
apps/web/src/
├── main.js                      # 不动
├── App.vue                      # 不动（Slice 2 起在 router-view 外层加卡片 portal）
├── router/
│   └── index.js                 # 改：新增 /agent 路由（指向 AgentHomeView）；其它路由不动
├── views/
│   ├── AgentHomeView.vue        # 新：ThreadView（消息流 + SSE 状态灯 + 重连按钮）
│   └── ...                      # 旧 views 全保留
├── adapters/
│   └── authSessionStorage.js    # 复用现用 session channel，不改
├── stores/
│   └── thread.js                # 新：current thread + messages[]（pinia）
├── services/
│   ├── apiClient.js             # 复用：401 自动 refresh 已实现，agent 请求直接走它
│   └── sseClient.js             # 新：见 §6 fetch+ReadableStream 封装
├── composables/
│   └── agent/
│       └── useAgentThread.js    # 新：封装 sse 连接 + 消息状态
├── components/
│   └── agent/
│       ├── MessageList.vue      # 新
│       └── MessageItem.vue      # 新：仅渲染 text part（Slice 2 加 card）
└── vite.config.js               # 改：新增 /api/agent/* 代理到 http://localhost:8100
```

### 登录（Slice 1 正式接入）

Slice 1 **不新写登录页**，直接复用 `apps/web` 现用登录页及 `authSessionStorage`。流程：

1. 用户访问 `/agent`（未登录时现用 router guard 会跳 `/login`）
2. 现用 `/login` POST `apps/api /auth/login` → 拿到 `{accessToken, refreshToken, user}`（驼峰）
3. `writeAuthSession({user, accessToken, refreshToken})` → 落 `sessionStorage` key `auth.session.v1`
4. 跳回 `/agent`，`AgentHomeView` mount 时调用 `sseClient.connect('/api/agent/v1/threads/<id>/stream', onEvent)`，客户端自动从 `readAuthSession()` 取 accessToken 注入 `Authorization: Bearer` header
5. 其它 `/api/agent/*` REST 请求走现用 [apiClient.js](../../../apps/web/src/services/apiClient.js) 的 `requestJson(path, {auth: true})`，**401 自动 refresh + 单飞 Promise 已实现**，无需改动
6. Refresh 流程：body `{refreshToken}` → POST `/api/v1/auth/refresh` → 新 `{accessToken, refreshToken}` 回写 `sessionStorage` → 重试原请求

**不做：** OAuth / 扫码登录 / 社交账号 / 新写登录 UI。MVP 直接复用现用 account+password 登录页。

### dev server 代理

`apps/web/vite.config.js`：

```js
import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'

export default defineConfig({
  plugins: [vue()],
  server: {
    port: 5173,
    proxy: {
      // 顺序很重要：更具体的 /api/agent 要在 /api 之前
      '/api/agent': {
        target: 'http://localhost:8100',
        changeOrigin: true,
      },
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})
```

> 注意：现用 `apps/web/vite.config.js` 的 plugins / alias / 其它配置保留，只追加 proxy。Slice 1 不替换整个 vite 配置。

### CORS（后端配合）

`apps/agent` FastAPI `CORSMiddleware`：

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # apps/web Vite dev
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type", "Last-Event-ID"],
)
```

生产同域部署，nginx 分路径，不跨域。

## 8. 配置新增

`apps/agent/.env.example`：

```bash
# 与 apps/api 共享
SECRET_KEY=change-this-in-production

# apps/agent 专属
DATABASE_URL=postgresql+asyncpg://postgres:postgres@localhost:5432/zhentiqiang
DATABASE_SCHEMA=kaoyan_agent

JWT_ALGORITHM=HS256

# CORS
CORS_ALLOW_ORIGINS=http://localhost:5173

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
| `alembic/versions/0001_initial.py` | `CREATE SCHEMA kaoyan_agent` + 4 张表 + 索引 + `sse_event_id_seq` |
| `app/core/db.py` | async engine + sessionmaker + `get_db` 依赖 |
| `app/core/security.py` | `get_current_user` + JWT 解码 + TTLCache（**只从 Authorization header 取 token**）|
| `app/models/__init__.py` | re-export |
| `app/models/base.py` | `DeclarativeBase` |
| `app/models/session.py` / `thread.py` / `message.py` / `idempotency.py` | ORM |
| `app/api/v1/me.py` | `/me` endpoint |
| `app/api/v1/threads.py` | POST/GET threads |
| `app/api/v1/sse.py` | SSE stream + echo（Bearer 鉴权）|
| `app/services/sse_hub.py` | 分发 + heartbeat + reconnect |
| `app/main.py` 改 | include 新 router + lifespan（启动时清过期 idempotency） + CORSMiddleware |
| `tests/test_auth.py` | JWT 解码 / 过期 / 无效 / wrong type / **query param 不允许** |
| `tests/test_threads.py` | POST 幂等 + GET /me |
| `tests/test_sse.py` | fetch 建联 + echo + heartbeat + Last-Event-ID header 续传 |
| `.env.example` | 配置模板（含 CORS_ALLOW_ORIGINS）|

### apps/web（新增/改 7 文件，~250 行）

| 文件 | 作用 |
|------|------|
| `src/router/index.js` 改 | 新增 `/agent` 路由指向 AgentHomeView；其它路由不动 |
| `src/views/AgentHomeView.vue` 新 | MessageList + SSE 状态灯 + 重连按钮 |
| `src/stores/thread.js` 新 | pinia：current thread + messages[] |
| `src/services/sseClient.js` 新 | §6 fetch+ReadableStream 封装 |
| `src/composables/agent/useAgentThread.js` 新 | 封装 SSE 连接 + 消息状态机 |
| `src/components/agent/MessageList.vue` / `MessageItem.vue` 新 | 渲染 text part |
| `src/vite.config.js` 改 | 追加 `/api/agent/*` 代理到 `http://localhost:8100`，不替换其它配置 |

> 登录页 / session channel / `apiClient.js` 的 401 refresh 全部复用现用实现，**不需要新增 `apiAgent.js` / `apiAuth.ts` / `stores/auth.ts`**。

### apps/api 变更（Step 0.1 U1 迁移，**Slice 1 首个提交完成**）

| 文件 | 作用 |
|------|------|
| `apps/api/alembic/versions/0008_user_kaoyan_agent_fields.py` | 加 3 列：`email VARCHAR(255) NULL` / `auth_mode VARCHAR(16) NOT NULL DEFAULT 'password'` / `local_uuid VARCHAR(36) NULL`；down_revision=`'0007_exam_schedules'` |

### apps/desktop（Step 0.2 删除，**Slice 1 首个提交完成**）

详见 §0.2。验收脚本 step 15 校验。

## 10. 验收脚本（PR merge gate）

| # | 操作 | 预期 |
|---|------|------|
| 0a | Step 0.1：`apps/api` alembic 升级到 head | `public.users` 三列 `email` / `auth_mode` / `local_uuid` 齐全，`0008` revision 在 `alembic_version` 表中 |
| 0b | Step 0.2：`git ls-tree HEAD apps/desktop` | 返回空；`package.json` 无 `dev:desktop` 脚本 |
| 1 | `apps/api` 启动，用 `/auth/login` 拿 `accessToken` | 拿到 60 min 有效 token（驼峰字段名）|
| 2 | `apps/agent` 启动 `uvicorn app.main:app --port 8100` | `GET /api/v1/healthz` 200 |
| 3 | `curl -H "Authorization: Bearer $T" http://localhost:8100/api/v1/me` | 200 + `{user_id, account}` |
| 4 | `curl http://localhost:8100/api/v1/me`（不带 token）| 401 + `code: missing_token` |
| 5 | `curl 'http://localhost:8100/api/v1/me?token=$T'`（token 放 query）| 401 + `code: missing_token`（明确拒绝 query param）|
| 6 | 过期 token 请求 `/me` | 401 + `code: token_expired` |
| 7 | `POST /api/v1/threads {kind:"home"}` 带 Bearer | 返 Thread；第二次返同 id |
| 8 | `apps/web` 依赖已装，`npm run dev:web`（或现用 script）启动 | localhost:5173 开，`/` 仍是 `ExamSelectionView`（原学习端未被破坏）|
| 9 | 现用登录页登录 → 访问 `/agent` | `sessionStorage['auth.session.v1']` 含 `accessToken`/`refreshToken`/`user`；AgentHomeView 挂载 |
| 10 | AgentHomeView mount | SSE 状态灯绿 + 一条消息 "hello, user_id=..." |
| 11 | 杀 `apps/agent` 重启 | 前端 ≤ 5s 重连 + **Last-Event-ID 带上**，后端不重复 echo |
| 12 | token 过期场景（手动缩 access TTL 到 1min 后等过期）| `/api/agent/*` REST 请求经 `apiClient.requestJson` 自动 refresh 重放成功；SSE 断线重连后用新 token 连上 |
| 13 | `pytest apps/agent/tests/` | 全绿 |
| 14 | 访问 `/` 和 `/exam-select` / `/wrong-book` 等原路由 | 行为与 pivot 前完全一致（回归测试）|

## 11. 已知风险 & 决策

| 风险 | 缓解 |
|------|------|
| fetch+ReadableStream 自建客户端比 EventSource 实现复杂 | §6 给完整参考实现；覆盖 tests/test_sse.py 重连与 Last-Event-ID 路径 |
| nginx 生产部署对 SSE 长连接的 buffering 问题 | MVP 期间 dev-only 验收；合入 main 前另起任务配置 `proxy_buffering off` + `proxy_read_timeout` |
| asyncpg + SQLAlchemy 2.0 异步 | 官方支持路径；`pytest-asyncio` |
| 内存 TTLCache 多进程不共享 | Slice 1 单进程；多进程部署 Slice 2+ 换 Redis |
| message_id 还是 event_id 作为 `Last-Event-ID` | 用 event_id 独立 seq（跨 message 单调）；message_id 仅业务标识 |
| CORS 配置遗漏 Last-Event-ID 自定义 header | §7 的 `allow_headers` 已包含；e2e 测试验证 |
| SSE 客户端独立触发 refresh 会与 apiClient 单飞 Promise 争抢 | SSE 不主动触发 refresh：401 由"延迟重连"路径隐式恢复，等 REST 请求或 `apiClient.refreshPromise` 更新 sessionStorage 后下一次 connect 自动用新 token；Slice 1 的 echo 场景不需要更激进的方案 |
| 现用 `apiClient.refresh` 在 Slice 1 期间并发多请求只保留一个 Promise，但 SSE 不走这条路 | 同上；Slice 2 出现真实卡片 action 后，SSE 的 401 可考虑改为"触发一次 REST ping → 走 refresh → 重连"，本 Slice 先不做 |

## 12. Slice 1 明确不做

| 功能 | 延后到 |
|------|-------|
| 卡片 | Slice 2 |
| 正式登录 UX（记住我 / 找回密码 / 社交登录）| 后续专项 |
| LLM 调用 | Slice 3 |
| Idempotency middleware 完整实现 | Slice 2（Slice 1 只建表）|
| Redis | 多进程部署需要时 |
| **Tauri / 桌面打包** | **不做**，已从计划移除（Web-first pivot）|
| **浏览器插件连通** | **延后**，Walking Skeleton 合入 main 后另起 |
| `learning_activities` 表 | Slice 2 |
| `public.users` 3 列的实际写入 | 认证升级项目时再用 |
| 卡片 `minimized` 态 / mini dock | v1.1（见 [../decisions/product_form.md](../decisions/product_form.md)）|

---

## PR 描述模板（实现时复用）

```
## Summary
Walking Skeleton Slice 1 (Web-first): auth via apps/api + SSE pipe + empty thread.

Step 0 (first commit):
- apps/api alembic 0008: public.users add email / auth_mode / local_uuid
- apps/desktop directory removed (Web-first pivot)

apps/agent (new):
- Alembic init for kaoyan_agent schema (4 tables + sse_event_id_seq, version_table isolated)
- JWT HS256 verification sharing apps/api's secret_key (Authorization header only, no query param)
- 3 endpoints: GET /me, POST /threads (home idempotent), GET /threads/{id}/stream (SSE echo)

apps/web (changes):
- New /agent route -> AgentHomeView; existing routes untouched
- sseClient.js (fetch+ReadableStream, Last-Event-ID reconnect)
- Session/refresh reuse existing authSessionStorage + apiClient.js (no new auth code)
- vite proxy /api/agent/* -> localhost:8100

## Test plan
- [ ] apps/api alembic upgrade head -> public.users 3 列齐全
- [ ] git ls-tree HEAD apps/desktop 返回空
- [ ] pytest apps/agent/tests/ 全绿
- [ ] apps/api /auth/login 正常，apps/agent /me 200
- [ ] POST /threads 幂等（同用户两次返同 id）
- [ ] apps/web /agent 访问 → SSE 建联 → echo 消息渲染
- [ ] query param 传 token 被拒（401 missing_token）
- [ ] 杀后端重启 → 前端 5s 内重连，Last-Event-ID 生效，不重复 echo
- [ ] 过期 access token → apiClient 自动 refresh body 传 refreshToken 重放
- [ ] 原 /exam-select / /wrong-book / /mock-exam 回归正常
```
