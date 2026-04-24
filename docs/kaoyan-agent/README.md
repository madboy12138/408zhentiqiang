# 考试通用学习 Agent · 文档

本目录所有开发文档已收束到以下几份。**请以这几份为准**，不要参考散落的旧文档（已清理）。

## 必读（按顺序）

| 顺序 | 文档 | 用途 |
| --- | --- | --- |
| 1 | [产品契约 · 卡片系统规范](./ui/card-system.md) | 产品形态、交互契约、12 种 card_type 调色盘、三层权力架构、对话缓冲区 |
| 2 | [实施计划 · Agent Runtime 重构](./implementation/agent_runtime_rebuild_plan.md) | LangGraph + Pydantic AI 技术栈、10 个 Phase 分期、切换与回滚预案 |

新开发者入职后，按顺序通读这两份，即可理解当前全部开发约束。

## 辅助

- [术语表](./reference/glossary.md) — 统一用词
- [Web-first Pivot ADR](./decisions/web_first_pivot.md) — 2026-04-22 产品形态决策历史记录

## 文档维护规则

1. **产品形态 / UI / 交互规则**的任何新决策 → 写入 `ui/card-system.md`
2. **技术实施 / 迁移步骤 / 架构演进**的任何新决策 → 写入 `implementation/agent_runtime_rebuild_plan.md`
3. 新术语先入 `reference/glossary.md`，再扩散到其他文档
4. 历史决策（ADR）归档到 `decisions/`，只增不删、不修改已确立的决策记录
5. **禁止新建散落的小文档**。如果需要某类专题，用新章节加入上述主文档而非另起文件

## 历史清理说明

2026-04-24 清理前的 `architecture/ protocol/ connectors/ journeys/ product/ implementation/slices/` 及 decisions 下多份 ADR 均已因产品形态 pivot + LangGraph 重构而过时，一次性删除。如需查阅历史，走 `git log` 追溯。
