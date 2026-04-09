# 408 真题墙 Monorepo

本仓库采用标准 monorepo 结构，正式目录如下：

- `apps/web`
  - 学习端 Vue 应用
- `apps/admin`
  - 管理端 Vue 应用
- `apps/api`
  - FastAPI 后端
- `packages/frontend-shared`
  - 前端轻量共享工具
- `content`
  - 题目与讲解 Markdown 源
- `assets`
  - 题图与讲解配图静态资源
- `docs`
  - 跨端架构与业务链路文档
- `artifacts`
  - 非源码产物与调试输出

## 文档入口

- [项目文档总入口](docs/README.md)

正式说明文档、跨端链路文档和内容生产流程文档统一从这里进入。

## 常用命令

常用命令统一从仓库根执行：

```bash
npm install
npm run dev
npm run dev:stop
npm run dev:doctor
npm run dev:api:logs
npm run dev:api:stop
npm run dev:web
npm run dev:admin
npm run build:web
npm run build:admin
npm run test:api
npm run test:web
npm run test:admin
npm test
```

推荐优先使用 `npm run dev`，它会固定启动：

- 后端 `http://127.0.0.1:8000`
- 学习端 `http://127.0.0.1:5173`
- 管理端 `http://127.0.0.1:5174/admin/`

`npm run dev:stop` 会清理当前仓库残余的固定端口进程，`npm run dev:doctor` 会打印开发链路诊断结果。

`npm run dev:api:logs` 会在后台启动后端，并把日志统一写到 `artifacts/logs/`。
如果再次启动时提示 `Port 8000 is already in use`，通常说明后端已经在跑，或上一次进程还没退出；可以先执行 `npm run dev:api:stop`。

开发、迁移和导题命令仍然主要在 `apps/api` 下执行；后端测试现在可以直接从仓库根运行。详细说明见 [apps/api/README.md](apps/api/README.md)。

## 应用入口

- 学习端
  - `/practice`
  - `/wrong-book`
  - `/wrong-book/review`
  - `/mock-exam`
  - `/mock-exam/session/:sessionId`
  - `/mock-exam/result/:sessionId`
  - `/mock-exam/review/:sessionId`
- 管理端
  - `/admin/login`
  - `/admin/authoring`
  - `/admin/guides`
- 后端与静态资源
  - `/api/v1/*`
  - `/question-assets/*`
  - `/guide-assets/*`
  - `/uploads/*`

## 托管约束

同源部署时需要满足以下回退规则：

- `/admin/*`
  - 回退到 admin 应用的 `index.html`
- `/practice`、`/wrong-book`、`/mock-exam*`
  - 回退到 web 应用的 `index.html`
- `/api/v1/*`、`/question-assets/*`、`/guide-assets/*`、`/uploads/*`
  - 不参与前端 SPA rewrite，直接交给后端或静态资源服务

仓库内当前没有绑定具体 Nginx、Caddy 或 Docker 配置；这里只约束必须满足的路由行为。
