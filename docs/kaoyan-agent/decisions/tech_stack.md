---
name: kaoyanAgent 技术栈（Web-first 版）
description: MVP 技术栈：Vue 3 + Vite Web 应用 + FastAPI + PostgreSQL；删除 Tauri/浏览器插件相关技术决策
type: project
---

**锚决策：** [web_first_pivot.md](./web_first_pivot.md)（2026-04-22 pivot）

**决策原则：** 尽量贴合 408zhentiqiang 已有项目以减小迁移成本，同时保证"浏览器内对话 + 可交互卡片 + SSE 流式"三个核心能力在 MVP 可靠落地。

## 技术栈决策

| 模块 | 选型 | 关键说明 |
|------|------|---------|
| **前端形态** | Web 单页应用 | 部署到域名，用户直接访问；无需下载客户端、无需安装插件 |
| **前端栈** | Vue 3.5 + Vite 7 + Vue Router 4 + Pinia | 与 `apps/web` 一致，直接复用 `@zhentiqiang/frontend-shared` |
| **前端代码位置** | `apps/web/`（就地改造） | 不新开 `apps/web-agent`，详见 [repo_structure.md](./repo_structure.md) |
| **卡片渲染** | Vue 3 `<Teleport>` + Pinia 状态机 | 承载 portal 分屏/浮层语义（[product_form.md](./product_form.md)）|
| **Markdown/公式渲染** | markdown-it + markdown-it-texmath + katex + mathlive + vditor | 复用 frontend-shared 现成能力 |
| **SSE 客户端** | 自建，基于 `fetch()` + `ReadableStream` | **不使用 `EventSource`**。原因：EventSource 不支持自定义 header，无法带 `Authorization: Bearer`；自建客户端可同时处理 Bearer header、Last-Event-ID 重连、卡片增量解析 |
| **新 Agent 后端** | Python 3 + FastAPI + SQLAlchemy 2 + Alembic | 与 `apps/api` 同语言同 ORM |
| **数据库** | PostgreSQL，同实例独立 schema `kaoyan_agent` | 学习数据新 schema；题目/知识点只读 `apps/api` 侧 schema 或走 API |
| **向量检索** | pgvector | 同一 PostgreSQL 实例内；MVP 不强制启用，Walking Skeleton 合入 main 后再落 |
| **LLM 抽象层** | 自建 Provider 抽象 | 换模型/路由/降级改配置，不动业务代码 |
| **LLM 首发供应商** | DeepSeek | 国内直连、成本低、中文强；Provider 层可随时加 Claude / 智谱 / 通义 |
| **包管理** | npm workspaces（前端）+ 独立 Python 项目（后端）| 前端并入 408zhentiqiang 的 workspaces |
| **测试** | Vitest（单测）+ Playwright（e2e）+ pytest（后端）| 与 `apps/web` 和 `apps/api` 一致 |

## 认证与部署

| 维度 | 决策 |
|------|------|
| **登录** | **复用 `apps/api` 的 `/auth/login`**（HS256 JWT）。`apps/web` 统一从那里拿 access token 和 refresh token |
| **Token 存储** | Access token：`localStorage.kaoyan_agent_access_token`；Refresh token：httpOnly cookie（由 `apps/api` 设置）。未来有需要可升级到内存态 + silent refresh |
| **Token 刷新** | 过期时前端调 `apps/api` 的 `/auth/refresh` 拿新 access token，`apps/agent` 不参与 refresh 流程 |
| **`apps/agent` 验证 token** | `Authorization: Bearer <access_token>` header；HS256 解密 + `claims.type == "access"` + `exp` 校验；`claims.sub` 查 `public.users.account` → `users.id` |
| **CORS（开发）** | `apps/agent` 允许 `http://localhost:5173`（`apps/web` Vite dev server）+ `credentials: true` |
| **CORS（生产）** | 生产同域部署，nginx 按路径分流，浏览器层面不跨域 |
| **dev server 代理** | `apps/web/vite.config.ts` 增加 `/api/agent/*` → `http://localhost:8100`（`apps/agent` 端口）；`/api/*`（不含 `/api/agent/*`）→ `http://localhost:8000`（`apps/api`）|
| **生产部署拓扑** | nginx 同域，`/api/agent/*` → `apps/agent`；`/api/*`（其余）→ `apps/api`；静态前端直出 |

## 已删除 / 不做的技术决策

| 原决策 | 状态 |
|--------|------|
| Tauri 2 桌面应用框架 | **删除**。无桌面壳需求 |
| 桌面 WebView 打包、Tauri 文件系统 API、native messaging | **删除** |
| 浏览器插件（`@crxjs/vite-plugin` + MV3） | **延后**，Walking Skeleton 合入 main 后独立启动 |
| 本地 SQLite 缓存 / 本地数据存储形态 | **删除**。Web 前端不做本地数据库；离线不是 MVP 卖点 |
| EventSource-based SSE 客户端 | **删除**。见上文"SSE 客户端"行 |
| Slice 1 登录用"粘 access token" | **删除**。MVP 起就走 `apps/api` `/auth/login` 正式登录 |

## 待后续确认细节

| 项目 | 说明 |
|------|------|
| `apps/web` 改造范围 | 就地替换主入口 vs. 保留旧路由渐进迁移，详见 [repo_structure.md](./repo_structure.md) |
| refresh token 策略细节 | `apps/api` 现有 refresh 路径的 fingerprint 机制对 Web 场景是否够用，等实现时 verify |
| SSE 长连接经 nginx 的 buffering 配置 | 生产部署时需要配置 `proxy_buffering off` + `proxy_read_timeout` 调长；MVP 期间 localhost 直连不涉及 |

**How to apply:**
- 所有前端代码默认 Vue 3 + Vite；不引入 React / Svelte / SolidJS；不引入 Tauri / Electron。
- 所有后端代码默认 Python/FastAPI；不引入 Node 后端。
- 数据库表放 `kaoyan_agent` schema，不污染旧 schema。
- LLM 调用走抽象层，业务代码不能直接 import DeepSeek SDK。
- 认证统一走 `apps/api` JWT，`apps/agent` 只验证不签发、不刷新。
- 新增 SSE 能力一律走自建 fetch+ReadableStream 客户端，不引入 EventSource。
