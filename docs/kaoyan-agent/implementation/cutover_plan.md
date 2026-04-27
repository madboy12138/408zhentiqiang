# Agent Runtime v2 Current Runbook

本仓库已经完成 408 考研 Agent MVP 的 Runtime v2 硬切换。`POST /api/v1/threads/{thread_id}/messages` 只有一条日常 Agent 主路径：onboarding 未完成的 home thread 进入 onboarding 子流程；onboarding 完成后进入 Runtime v2；非 home inline 线程保留为卡片内追问流。

本文档是 Runtime v2 硬切换后的历史 runbook，只记录切换口径和验证方式，不作为当前施工计划。后续迭代顺序与完成状态统一以 [408 Agent MVP Next Plan](./mvp_next_plan.md) 为准。

## 当前口径

- 不再提供 runtime feature flag 分流。
- 不再把旧 orchestrated turn 作为日常回退路径。
- `/healthz` 报告当前 `agent_runtime: "v2"`。
- onboarding 是 Agent 的子流程，不是旧架构回退。

## 验证命令

```bash
npm run test:agent
npm run build:web
npm --workspace apps/web run test:unit
```

## 历史检查点

- 卡片 canvas 对话是否稳定回接主 Agent timeline。
- origin chip 的可点击语义是否明确。
- 划选问 AI 是否需要直接沉淀为讲解卡。
- 模考类任务暂不打开旧学习端页面，后续应做成 Agent-native 任务流。

以上检查点来自 Runtime v2 切换阶段，不再单独作为待办清单维护。若仍需推进，必须进入 `mvp_next_plan.md` 的当前阶段或 MVP2 迭代表。
