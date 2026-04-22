# 决策记录（Decisions Log）

本目录只保留 ADR / 决策快照。用户旅程、协议契约、实施切片已拆到独立目录。

**最后更新：** 2026-04-22（文档目录按用途重组）

## Pivot

| 文件 | 内容 |
| --- | --- |
| [web_first_pivot.md](./web_first_pivot.md) | 2026-04-22：产品形态 pivot 到 Web-first；桌面删除、插件延后、本地课程包删除 |

## 产品与范围

| 文件 | 内容 |
| --- | --- |
| [mvp_scope.md](./mvp_scope.md) | MVP 工程形态、考试绑定、冷启动、数据入口 |
| [product_form.md](./product_form.md) | Agent-first，对话内渲染可交互卡片，多卡片用 web portal 实现 |
| [mvp_quiz_direction.md](./mvp_quiz_direction.md) | 题库是主动刷题入口，不做学完强制小测 |

## 工程基线

| 文件 | 内容 |
| --- | --- |
| [tech_stack.md](./tech_stack.md) | Vue 3 + Vite + FastAPI + PostgreSQL + DeepSeek + fetch+ReadableStream SSE + apps/api JWT |
| [repo_structure.md](./repo_structure.md) | 就地改造 apps/web；新建 apps/agent；删 apps/desktop；apps/extension 延后 |
| [monorepo_context.md](./monorepo_context.md) | 408zhentiqiang 已有资产、题库来源与认证接入方 |

## 数据决策

| 文件 | 内容 |
| --- | --- |
| [data_model.md](./data_model.md) | Schema / PK / ref 规范、`users` 扩展、JWT 集成、apps/api 调研事实 |

## 关联入口

| 入口 | 内容 |
| --- | --- |
| [用户旅程](../journeys/README.md) | onboarding、日常打开、刷题、错题复习、内联提问、一日复盘 |
| [协议契约](../protocol/README.md) | 对话协议、卡片协议、集成模式、完整协议手册、card schema |
| [实施设计](../implementation/README.md) | slice 总计划与 Slice 1-8 详细设计 |

## 与 memory 系统的关系

- 本目录是 Claude 用户级 memory 的镜像导出，首要用途是让决策进入 git 历史。
- memory 是源，本目录可能滞后。
- 决策变更流程：改 memory，再同步更新 `docs/kaoyan-agent/decisions/*.md`。
- 产品形态级变更先写新的 ADR，再统一修订受影响的 ADR。
