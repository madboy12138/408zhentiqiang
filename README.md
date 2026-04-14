# 考研真题墙 Monorepo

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
  - 题目 Markdown 源
- `assets`
  - 题图静态资源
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
npm install          # 安装根工作区依赖
npm run dev          # 一键启动固定端口开发栈：后端 8000、学习端 5173、管理端 5174
npm run dev:stop     # 停止本仓库占用 8000/5173/5174 的开发进程
npm run dev:doctor   # 检查固定端口占用、后端健康状态、前端当前目标后端地址
npm run dev:api:logs # 单独启动后端并持续输出日志，适合排查接口或数据库问题
npm run dev:api:public -- -FrontendOrigin https://web-xxxx.ngrok-free.app
npm run dev:api:stop # 单独停止后端开发进程
npm run dev:web      # 单独启动学习端开发服务器
npm run dev:web:public -- -ApiBaseUrl https://api-xxxx.ngrok-free.app
npm run dev:web:public:dist # 构建学习端并以生产静态文件方式启动 5173
npm run dev:admin    # 单独启动管理端开发服务器
npm run dev:ngrok:auth -- -Authtoken <你的token>
npm run dev:ngrok:api # 为本机 8000 端口创建 ngrok 临时公网入口
npm run dev:ngrok:web # 为本机 5173 端口创建 ngrok 临时公网入口
npm run build:web    # 构建学习端生产包
npm run build:admin  # 构建管理端生产包
npm run test:api     # 运行后端测试
npm run test:web     # 运行学习端测试
npm run test:admin   # 运行管理端测试
npm test             # 运行仓库统一测试入口
```

当前默认测试入口不包含 PostgreSQL smoke；相关步骤仍按 [apps/api/README.md](apps/api/README.md) 中的可选说明执行。

推荐优先使用 `npm run dev`，它会固定启动：

- 后端 `http://127.0.0.1:8000`
- 学习端 `http://127.0.0.1:5173`
- 管理端 `http://127.0.0.1:5174/admin/`

`npm run dev:stop` 会清理当前仓库残余的固定端口进程，`npm run dev:doctor` 会打印开发链路诊断结果。

`npm run dev:api:logs` 会在后台启动后端，并把日志统一写到 `artifacts/logs/`。
如果再次启动时提示 `Port 8000 is already in use`，通常说明后端已经在跑，或上一次进程还没退出；可以先执行 `npm run dev:api:stop`。

开发、迁移和导题命令仍然主要在 `apps/api` 下执行；后端测试现在可以直接从仓库根运行。详细说明见 [apps/api/README.md](apps/api/README.md)。

## 临时外网访问

仓库默认开发脚本固定绑定 `127.0.0.1`，如果需要给外网用户临时访问，推荐用 `ngrok`：

- 先跑 `npm run dev:ngrok:auth -- -Authtoken <你的token>`
- 先跑 `npm run dev:api:public`
- 优先跑 `npm run dev:web:public:dist`
- 再跑 `npm run dev:ngrok:web`，拿到学习端公网地址

详细步骤见 [临时外网访问（ngrok）说明](docs/dev/临时外网访问-ngrok.md)。

## 应用入口

- 学习端
  - `/practice`（遗留跳转入口，会转到 `/mock-exam` 或 `/exam-select`）
  - `/wrong-book`
  - `/wrong-book/review`
  - `/mock-exam`
  - `/mock-exam/session/:sessionId`
  - `/mock-exam/result/:sessionId`
  - `/mock-exam/review/:sessionId`
- 管理端
  - `/admin/login`
  - `/admin/authoring`
- 后端与静态资源
  - `/api/v1/*`
  - `/question-assets/*`
  - `/uploads/*`

## 托管约束

同源部署时需要满足以下回退规则：

- `/admin/*`
  - 回退到 admin 应用的 `index.html`
- `/practice`、`/wrong-book`、`/mock-exam*`
  - 回退到 web 应用的 `index.html`
- `/api/v1/*`、`/question-assets/*`、`/uploads/*`
  - 不参与前端 SPA rewrite，直接交给后端或静态资源服务

仓库内当前没有绑定具体 Nginx、Caddy 或 Docker 配置；这里只约束必须满足的路由行为。
