# 408 真题墙学习端

本应用是独立的学习端 Vue 3 + Vite 前端，只负责学习侧体验，不承载管理端页面。

## 固定路由

- `/practice`
- `/wrong-book`
- `/mock-exam`
- `/mock-exam/session/:sessionId`
- `/mock-exam/result/:sessionId`
- `/mock-exam/review/:sessionId`

需要登录的页面会保留当前目标地址，由学习端壳层展示登录门禁；登录成功后直接解锁并渲染该目标页面。

## 常用命令

推荐从仓库根运行 workspace 命令：

```bash
npm run dev
npm run dev:web
npm run build:web
npm run test:web
```

其中 `npm run dev` 会按固定端口同时启动后端、学习端和管理端；学习端入口为 `http://127.0.0.1:5173/practice`。

如果只在当前目录操作，也可以执行：

```bash
npm run check:cycles
npm run check:structure
npm run test:unit
npm run test:e2e
npm run build
```

## 结构约束

- `src/router`、`src/layouts`、`src/views` 只保留学习端代码
- `src/repositories` 只承载学习端 API 访问
- `src/adapters/authSessionStorage.js` 继续通过 `@408zhentiqiang/frontend-shared/session` 复用轻量 session channel
- 不允许引入任何 admin 路由、admin store、admin repository、admin E2E/单测

当前结构检查脚本：

- `scripts/check-cycles.mjs`
- `scripts/check-learning-boundaries.mjs`

## 依赖关系

- 后端 API 与静态资源由 [apps/api/README.md](../api/README.md) 说明
- 管理端说明见 [apps/admin/README.md](../admin/README.md)
- 学习端专属文档入口见 [apps/web/docs/README.md](docs/README.md)
- 跨端链路与正式说明文档入口见 [docs/README.md](../../docs/README.md)

## 内容与资源来源

- 题目 Markdown 源：`/content/questions`
- 讲解 Markdown 源：`/content/guides`
- 题图静态资源：`/assets/question-assets`
- 讲解配图静态资源：`/assets/guide-assets`

学习端运行时统一通过后端接口读取数据，不直接从这些目录加载文件。
