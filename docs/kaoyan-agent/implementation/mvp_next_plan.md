# 408 Agent MVP Next Plan

本轮硬切后，仓库已经可以按 408 考研学习 Agent MVP 继续迭代。后续优先级不再围绕恢复旧学习端页面，而是补齐 Agent 卡片、thread、学习证据和复盘闭环。

## 当前复盘

- Web 主入口只剩 `/`、`/agent` 与必要的 `/agent/*`。
- Runtime v2 是唯一日常对话路径；onboarding 是 Agent 子流程。
- 传统学习端视图、旧 shell、旧 router helper、旧前端 stores/repositories/tests 已退役。
- API 的题库、作答、错题、批改能力仍作为内部学习数据底座保留。
- Admin 保留为内容运营后台；主观题录题 E2E 已改成验证 Agent 数据底座可读取，不再打开旧学习端。

## 下一阶段优先级

1. 卡片 canvas 对话回接主 Agent timeline：确保卡片内追问、草稿、总结能沉淀回 home thread。
2. origin chip 语义定稿：可点击则跳到对应卡片/消息；不可点击则改成纯来源标签。
3. 划选问 AI 产物升级：从临时回答升级为可保存的 concept explanation 或 note-like 卡片。
4. 练习与复盘闭环：practice/review thread 完成后稳定生成 summary，并回写 plan task 与 learning activity。
5. `mock_exam` Agent-native 设计：当前只保留模型任务类型，不打开旧页面；后续用卡片或专门 thread 承接整卷训练。
6. 真实链路 smoke：`RUN_REAL_AGENT_E2E=1 npm --workspace apps/web run test:e2e`，在真实 Agent 服务与 PostgreSQL 就绪时跑 cutover smoke。

## 暂不做

- 不恢复选科页、传统模考页、专项训练页、错题中心页。
- 不把多考试能力包装成当前产品卖点。
- 不为旧 URL 和旧前端状态做兼容。
