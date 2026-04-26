# AGENTS.md

> 本仓库的协作助手（Codex、Claude Code 子代理等）默认使用**简体中文**回复。
> 代码、命令、变量名按英文不变。

## 仓库速记

- 单平台：macOS / Linux / WSL2（POSIX-only），不再维护原生 Windows 入口与 `.ps1` 脚本
- 主战场：`apps/agent`（DeepSeek 驱动的 LangGraph agent，端口 8100）
- 配套：`apps/api`（FastAPI，8000）、`apps/web`（Vue3，5173）、`apps/admin`（Vue3，5174）
- 数据库：本机 PostgreSQL 16，单库 `zhentiqiang`，`apps/api` 与 `apps/agent` 共用
- Python：3.12，每个 app 各自独立 venv（`apps/api/.venv`、`apps/agent/.venv`）
- 开发栈编排：`scripts/dev-stack.mjs`（统一拉/停四个进程）

## 迁移链

- `apps/api`：`alembic upgrade head` 走 `apps/api/alembic/versions/`，head ≥ `0009_realign_api_schema_with_models`
- `apps/agent`：`alembic upgrade head` 走 `apps/agent/alembic/versions/`
- 两条链共用同一个数据库，分别管理各自表

## 评审输出语言

执行 `/codex:review`、`/codex:adversarial-review` 等评审任务时，最终结论与逐条评论使用简体中文输出。
