# Web Agent Docs

学习端 Web 已硬切到 408 考研 Agent 工作台。当前可维护的公开入口是 `/` 与 `/agent`，以及 Agent 必需的 `/agent/*` 内部路由。

## 当前结构

- `src/router/index.js`：Agent-only router，默认 `exam=408`。
- `src/views/AgentHomeView.vue`：主工作台与 timeline。
- `src/views/AgentPracticeView.vue`：练习 thread。
- `src/views/AgentReviewView.vue`：复盘 thread。
- `src/views/AgentInlineView.vue`：卡片内追问。
- `src/components/agent/`：卡片、消息块、surface、timeline 组件。

## 测试口径

- Web build：`npm run build:web`
- Web unit：`npm --workspace apps/web run test:unit`
- Web E2E：优先补 AgentHome、卡片 surface、认证、408 MVP cutover smoke。
