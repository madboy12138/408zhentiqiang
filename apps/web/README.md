# 408 Agent 学习端

本应用是 408 考研学习 Agent 的 Web 工作台。它不再承载传统真题刷题网站的公开产品入口；旧选科、模考、专项训练、错题中心页面已经退役，相关能力只通过 API/Agent 卡片作为内部底座继续演进。

## 正式路由

| 路由 | 说明 |
| --- | --- |
| `/` | 408 Agent 工作台 |
| `/agent` | 408 Agent 工作台 canonical URL |
| `/agent/practice/:threadId` | Agent 练习卡沉浸页 |
| `/agent/inline/:threadId` | Agent 卡片内追问页 |
| `/agent/review/:threadId` | Agent 错题 / 复盘页 |

学习端默认以 `408` 为当前考试上下文。登录、账号恢复、头像、Agent SSE、卡片 surface、倒计时等能力继续保留。

## 当前实现重点

| 模块 | 当前定位 |
| --- | --- |
| AgentHome | 默认学习工作台，承载对话、timeline、卡片流和 408 倒计时 |
| 卡片系统 | 渲染 plan、plan-adjustment、question、summary、wrong-book、retrospective、self-assessment、concept explanation 等卡片 |
| Attention Mode | 支持 canvas / immersive / modal 三种卡片打开形态 |
| 划选问 AI | immersive 卡片中的局部追问入口 |
| Auth | 学习端账号体系，供 Agent 工作台和数据底座鉴权使用 |

## 常用命令

推荐从仓库根运行：

```bash
npm run dev
npm run dev:web:start
npm run build:web
npm run test:web
```

当前本地入口为 `http://127.0.0.1:5173/`。

## 边界约束

- 新增学习端能力默认进入 Agent 工作台或 Agent 卡片系统。
- 计划调整建议通过 `plan_adjustment_card` 展示，用户采纳前不得在前端假设候选已写入计划。
- 不新增传统选科页、传统模考页、传统专项训练页、传统错题中心页。
- 与题库、作答、错题、批改相关的数据访问可以继续走 `apps/api`，但前端产品表达必须回到 Agent 语境。
- 与管理端共享的代码只允许来自 `packages/frontend-shared`。

## 依赖关系

- Agent 后端见 [apps/agent/README.md](../agent/README.md)
- API 数据底座见 [apps/api/README.md](../api/README.md)
- 管理端见 [apps/admin/README.md](../admin/README.md)
