# 实施设计索引

本目录收纳 kaoyan-agent 的 slice 总计划与详细实现设计。

## Slice 总计划

| 文件 | 内容 |
| --- | --- |
| [kaoyan_agent_slice_plan.md](./kaoyan_agent_slice_plan.md) | Slice 1-12 状态、范围、验证口径、延后项 |

## Slice 详细设计

| Slice | 文件 | 主题 | 状态 |
| --- | --- | --- | --- |
| 1 | [walking_skeleton_slice_1.md](./slices/walking_skeleton_slice_1.md) | 登录接入、SSE、thread 基础设施 | 已完成 |
| 2 | [walking_skeleton_slice_2.md](./slices/walking_skeleton_slice_2.md) | welcome + self_assessment 单卡往返 | 已完成 |
| 3 | [walking_skeleton_slice_3.md](./slices/walking_skeleton_slice_3.md) | Onboarding、诊断、DeepSeek 计划、greeting | 已完成 |
| 4 | [walking_skeleton_slice_4.md](./slices/walking_skeleton_slice_4.md) | Plan-Driven Practice | 已完成 |
| 5 | [walking_skeleton_slice_5.md](./slices/walking_skeleton_slice_5.md) | Wrong Book Review | 已完成 |
| 6 | [walking_skeleton_slice_6.md](./slices/walking_skeleton_slice_6.md) | Inline Concept Explainer | 已完成 |
| 7 | [walking_skeleton_slice_7.md](./slices/walking_skeleton_slice_7.md) | Daily Retrospective + Streak 面板 | 已完成 |
| 8 | [walking_skeleton_slice_8.md](./slices/walking_skeleton_slice_8.md) | LLM Tool-Calling 编排地基（home-origin inline + registry + 2 只读工具） | 已完成 |
| 9 | [walking_skeleton_slice_9.md](./slices/walking_skeleton_slice_9.md) | Ad-hoc 概念学习（意图分类 + 概念讲解卡 + 学习证据写入） | 已完成 |

## 验证基线

| 命令 | 用途 |
| --- | --- |
| `npm run test:agent` | Agent 后端 pytest + compileall，已纳入根 `npm test` |
| `npm test` | API、Agent、学习端、管理端默认交付验证 |
| `npm --workspace apps/web run test:e2e` | 学习端 Playwright E2E，需要定位 UI 回归时单独执行 |

当前 Playwright 历史红灯仍作为待修测试项记录，不视为已通过：Slice 7 / Slice 8 的 heading 断言、Slice 9 的 strict selector、Web smoke 中“错题复盘”按钮口径。

## 关联架构参考

| 文件 | 内容 |
| --- | --- |
| [mvp_schema.sql](../architecture/mvp_schema.sql) | MVP PostgreSQL DDL 参考 |
| [mvp_data_model_reference.md](../architecture/mvp_data_model_reference.md) | MVP 数据模型参考 |
| [mvp_agent_protocol.md](../protocol/mvp_agent_protocol.md) | MVP 对话协议 + 卡片协议参考 |
