# zhentiqiang Monorepo

本仓库当前是一个围绕多学科、多考试题库运行的 monorepo，已包含学习端、管理端、FastAPI 后端、共享考试配置、Markdown 题库源与静态资源目录约定。

正式目录如下：

- `apps/web`
  - 学习端 Vue 应用
- `apps/admin`
  - 管理端 Vue 应用
- `apps/api`
  - FastAPI 后端
- `packages/frontend-shared`
  - 前端共享考试配置、Markdown 与 session 能力
- `config/exams`
  - 考试定义入口、考试结构配置、学习端展示卡片配置
- `content`
  - 题目 Markdown 源
- `assets`
  - 题图与讲解资源
- `docs`
  - 正式说明文档
- `artifacts`
  - 调试输出与非源码产物

## 文档入口

- [项目文档总入口](docs/README.md)

## 当前考试范围

当前正式口径覆盖 `408 / 396 / 333 / 199 / 301 / 302 / 303` 七个考试实例。

其中题库源文件覆盖情况如下：

| examCode | 当前年份覆盖 | 题目文件数 | 当前定位 |
| --- | --- | --- | --- |
| `408` | `2009-2026` | `846` | 主线真题题库 |
| `396` | `2011-2020`、`2022-2026` | `656` | 已有多年题源，支持客观题、综合题、写作题与填空题 |
| `333` | `2024-2026` | `80` | 已有近三年题源 |
| `199` | `2026` | `10` | 联调样卷，覆盖数学、逻辑、写作 |
| `301` | `2010`、`2026` | `32` | 公共课题源起点，含解答题与填空题 |
| `302` | `2026` | `1` | smoke 题 |
| `303` | `2026` | `1` | smoke 题 |

## 常用命令

常用命令统一从仓库根执行：

```bash
# 安装根工作区依赖
npm install

# 同时启动后端、学习端、管理端的本地开发环境
npm run dev

# 停止仓库占用的固定开发端口进程
npm run dev:stop

# 检查本地开发链路状态与常见问题
npm run dev:doctor

# 后台启动后端，并把日志写入 artifacts/logs/
npm run dev:api:logs

# 以临时外网访问模式启动后端，并把学习端公网地址加入 CORS 白名单
npm run dev:api:public -- -FrontendOrigin https://web-xxxx.ngrok-free.app

# 停止本地后端开发进程
npm run dev:api:stop

# 启动学习端本地开发服务
npm run dev:web

# 以指定公网后端地址启动学习端开发服务，便于外网联调
npm run dev:web:public -- -ApiBaseUrl https://api-xxxx.ngrok-free.app

# 构建学习端 dist 并启动可对外转发的静态服务
npm run dev:web:public:dist

# 启动管理端本地开发服务
npm run dev:admin

# 配置本机 ngrok Authtoken
npm run dev:ngrok:auth -- -Authtoken <你的token>

# 为本地后端 8000 端口启动 ngrok 隧道
npm run dev:ngrok:api

# 为本地学习端 5173 端口启动 ngrok 隧道
npm run dev:ngrok:web

# 构建学习端生产包
npm run build:web

# 构建管理端生产包
npm run build:admin

# 运行后端测试
npm run test:api

# 运行学习端测试
npm run test:web

# 运行管理端测试
npm run test:admin

# 首次运行前端 E2E 前，安装 Playwright 浏览器
npm run test:e2e:install

# 依次运行后端、学习端、管理端全部测试
npm test
```

当前默认测试入口不包含 PostgreSQL smoke；相关步骤仍按 [apps/api/README.md](apps/api/README.md) 中的可选说明执行。

推荐优先使用 `npm run dev`，它会固定启动：

- 后端 `http://127.0.0.1:8000`
- 学习端 `http://127.0.0.1:5173`
- 管理端 `http://127.0.0.1:5174/admin/`

`npm run dev:stop` 会清理当前仓库残余的固定端口进程，`npm run dev:doctor` 会打印开发链路诊断结果。

`npm run dev:api:logs` 会在后台启动后端，并把日志统一写到 `artifacts/logs/`。如果再次启动时提示 `Port 8000 is already in use`，通常说明后端已经在运行，或上一次进程还未退出；可以先执行 `npm run dev:api:stop`。

## 临时外网访问

仓库默认开发脚本固定绑定 `127.0.0.1`。如果需要给外网用户临时访问，推荐用 `ngrok`：

- 先跑 `npm run dev:ngrok:auth -- -Authtoken <你的token>`
- 再跑 `npm run dev:api:public`
- 优先跑 `npm run dev:web:public:dist`
- 最后跑 `npm run dev:ngrok:web`

详细步骤见 [临时外网访问（ngrok）说明](docs/dev/临时外网访问-ngrok.md)。

## 应用入口

### 学习端

- `/`
  - 默认选科页
- `/exam-select`
  - 显式选科页
- `/wrong-book`
- `/wrong-book/review`
- `/mock-exam`
- `/mock-exam/session/:sessionId`
- `/mock-exam/result/:sessionId`
- `/mock-exam/review/:sessionId`

### 管理端

- `/admin/login`
- `/admin/authoring`

### 后端与静态资源

- `/api/v1/*`
- `/question-assets/*`
- `/uploads/*`

## 托管约束

同源部署时需要满足以下回退规则：

| 路径 | 回退目标 |
| --- | --- |
| `/admin/*` | 管理端 `index.html` |
| `/`、`/exam-select`、`/wrong-book*`、`/mock-exam*` | 学习端 `index.html` |
| `/api/v1/*`、`/question-assets/*`、`/uploads/*` | 直接交给后端或静态资源服务 |

仓库当前只约束必须满足的路由行为，不绑定具体 Nginx、Caddy 或 Docker 配置。
