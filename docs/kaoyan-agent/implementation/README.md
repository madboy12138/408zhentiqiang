# 实施设计索引

本目录收纳 kaoyan-agent 的 slice 总计划与详细实现设计。

## Slice 总计划

| 文件 | 内容 |
| --- | --- |
| [kaoyan_agent_slice_plan.md](./kaoyan_agent_slice_plan.md) | Slice 1-6 状态、范围、验证口径、延后项 |

## Slice 详细设计

| Slice | 文件 | 主题 | 状态 |
| --- | --- | --- | --- |
| 1 | [walking_skeleton_slice_1.md](./slices/walking_skeleton_slice_1.md) | 登录接入、SSE、thread 基础设施 | 已完成 |
| 2 | [walking_skeleton_slice_2.md](./slices/walking_skeleton_slice_2.md) | welcome + self_assessment 单卡往返 | 已完成 |
| 3 | [walking_skeleton_slice_3.md](./slices/walking_skeleton_slice_3.md) | Onboarding、诊断、DeepSeek 计划、greeting | 已完成 |
| 4 | [walking_skeleton_slice_4.md](./slices/walking_skeleton_slice_4.md) | Plan-Driven Practice | 已完成 |
| 5 | [walking_skeleton_slice_5.md](./slices/walking_skeleton_slice_5.md) | Wrong Book Review | 已完成 |
| 6 | [walking_skeleton_slice_6.md](./slices/walking_skeleton_slice_6.md) | Inline Concept Explainer | 设计完成，待实施 |

## 关联架构参考

| 文件 | 内容 |
| --- | --- |
| [mvp_schema.sql](../architecture/mvp_schema.sql) | MVP PostgreSQL DDL 参考 |
| [mvp_data_model_reference.md](../architecture/mvp_data_model_reference.md) | MVP 数据模型参考 |
| [mvp_agent_protocol.md](../protocol/mvp_agent_protocol.md) | MVP 对话协议 + 卡片协议参考 |
