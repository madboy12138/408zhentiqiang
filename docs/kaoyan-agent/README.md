# 考试通用学习 Agent · 文档

本目录所有开发文档已收束到以下几份。**请以这几份为准**，不要参考散落的旧文档（已清理）。

## 必读（按顺序）

| 顺序 | 文档 | 用途 |
| --- | --- | --- |
| 1 | [408 Agent MVP 后续计划](./implementation/mvp_next_plan.md) | 唯一施工计划与 MVP2 迭代总表；后续做什么、做完没有，以此为准 |
| 2 | [产品契约 · 卡片系统规范](./ui/card-system.md) | 产品形态、交互契约、核心 card_type 调色盘、三层权力架构、对话缓冲区 |
| 3 | [学习计划 · 领域规则](./implementation/plan_domain_rules.md) | PlanPolicy、计划调整候选、候选治理和用户确认边界 |
| 4 | [Runtime 架构口径](./implementation/agent_runtime_rebuild_plan.md) | Runtime v2 当前架构说明；不维护施工优先级 |

新开发者入职后，按顺序通读这些文档，即可理解当前主要开发约束。若只改 UI，优先读卡片系统规范；若改计划策略或学习闭环，必须读学习计划领域规则。任何施工顺序、阶段完成情况、MVP2 方向变更，都只更新 `mvp_next_plan.md`。

## 辅助

- [术语表](./reference/glossary.md) — 统一用词
- [Web-first Pivot ADR](./decisions/web_first_pivot.md) — 2026-04-22 产品形态决策历史记录
- `implementation/reports/` — 历史实施与验证报告，不作为当前施工计划依据

## 文档维护规则

1. **产品形态 / UI / 交互规则**的任何新决策 → 写入 `ui/card-system.md`
2. **施工计划 / 优先级 / 阶段状态 / MVP2 迭代状态** → 只写入 `implementation/mvp_next_plan.md`
3. **技术架构口径 / Runtime 当前边界** → 写入 `implementation/agent_runtime_rebuild_plan.md`，但不在这里维护施工顺序
4. 新术语先入 `reference/glossary.md`，再扩散到其他文档
5. 历史决策（ADR）归档到 `decisions/`，只增不删、不修改已确立的决策记录
6. **禁止新建散落的小文档**。如果需要某类专题，用新章节加入上述主文档而非另起文件

## 历史清理说明

2026-04-24 清理前的 `architecture/ protocol/ connectors/ journeys/ product/ implementation/slices/` 及 decisions 下多份 ADR 均已因产品形态 pivot + LangGraph 重构而过时，一次性删除。如需查阅历史，走 `git log` 追溯。
