# 考研真题墙后台管理台

本应用是独立的管理端 Vite 前端，`base` 固定为 `/admin/`，对外入口保持为：

- `/admin/login`
- `/admin/authoring`
- `/admin/guides`

补充文档：

- [录题工作流双端边界说明](../../docs/backend/录题工作流双端边界说明.md)

## 常用命令

推荐从仓库根运行：

```bash
npm run dev
npm run dev:admin
npm run build:admin
npm run test:admin
```

当前本地开发端口固定为 `5174`，推荐通过 `npm run dev` 统一启动到 `http://127.0.0.1:5174/admin/`。Playwright 冒烟与后端联调也基于这个端口。

## 边界约束

- 管理端拥有独立 router、独立 session storage key、独立 `requestAdminJson`
- 不得 import `apps/web/src`
- 与学习端共享的代码只允许来自 `packages/frontend-shared`
- 所有管理端 API 继续走 `/api/v1/admin/*`

## 托管说明

同源部署时，`/admin/*` 必须统一回退到本应用的 `index.html`；`/api/v1/*` 与静态资源路径不能被前端 rewrite 拦截。
