---
name: kaoyanAgent 技术栈
description: MVP 技术栈决策，贴合 408zhentiqiang 已有项目并为拓展留空间
type: project
originSessionId: 119638de-ebfc-49f8-b735-becd1e146a2f
---
**决策日期：** 2026-04-21

**决策原则（用户明确）：** 尽量贴合 408zhentiqiang 已有项目以减小迁移成本，同时为后续产品拓展（Web 版、B2B、多 LLM 路由）留空间。

## 技术栈决策

| 模块 | 选型 | 关键说明 |
|------|------|---------|
| 桌面应用框架 | Tauri 2 | 前端层嵌入 Vue 3；未来 Web 版只需替换 WebView |
| 桌面前端栈 | Vue 3.5 + Vite 7 + Vue Router 4 | 与 `apps/web` 一致，直接复用 `@zhentiqiang/frontend-shared` |
| 浏览器插件 | Vue 3 + Vite + `@crxjs/vite-plugin` | MV3 标准，Chrome/Edge/Firefox 通吃 |
| Markdown/公式渲染 | markdown-it + markdown-it-texmath + katex + mathlive + vditor | 复用 frontend-shared 现成能力 |
| 新 Agent 后端 | Python 3 + FastAPI + SQLAlchemy 2 + Alembic | 与 `apps/api` 同语言同 ORM |
| 数据库 | PostgreSQL，同实例独立 schema `kaoyan_agent` | 学习数据新 schema；题目/知识点只读 `apps/api` 侧 schema 或走 API |
| 本地数据存储形态 | 直连 PostgreSQL（需要网络） | 无本地 SQLite 缓存；离线不是核心卖点 |
| 向量检索 | pgvector 扩展 | 同一 PostgreSQL 实例内 |
| LLM 抽象层 | 自建 Provider 抽象 | 换模型/路由/降级改配置，不动业务代码 |
| LLM 首发供应商 | DeepSeek | 国内直连、成本低、中文强；Provider 层可随时加 Claude / 智谱 / 通义 |
| 包管理 | npm workspaces monorepo（前端侧）+ 独立 Python 项目（后端侧） | 前端并入 408zhentiqiang 的 workspaces 或独立，待定 |
| 测试 | Vitest（单测）+ Playwright（e2e）+ pytest（后端） | 与 `apps/web` 和 `apps/api` 一致 |

## 待后续确认细节

| 项目 | 说明 |
|------|------|
| kaoyanAgent 代码仓库位置 | 独立 repo / 并入 408zhentiqiang monorepo 作为新的 app 或新的 worktree |
| 新 Agent 后端对 `apps/api` 的调用形态 | 内部 HTTP / 共享 SQLAlchemy 模型导入 / 仅读数据库 schema |
| 鉴权一致性 | 是否共用 `apps/api` 的 JWT 鉴权（python-jose），以便桌面端登录后也能调旧后端 |
| 浏览器插件与桌面端的通信 | localhost HTTP / WebSocket / native messaging |

**How to apply:**
- 所有前端代码默认 Vue 3 + Vite；不引入 React / Svelte / SolidJS。
- 所有后端代码默认 Python/FastAPI；不引入 Node 后端。
- 数据库表放 `kaoyan_agent` schema，不污染旧 schema。
- LLM 调用走抽象层，业务代码不能直接 import DeepSeek SDK。
- 新代码沿用 `apps/web` 和 `apps/api` 的测试框架和目录约定。
