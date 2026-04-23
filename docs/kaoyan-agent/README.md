# 考试通用学习 Agent 文档入口

> 面向考试备考用户的学习 Agent 底座：Core 原生学习循环 + Learning Plugin 扩展 + 多数据入口。

> **2026-04-22 形态决策：** MVP 走 Web-first，详见 [Web-first pivot](./decisions/web_first_pivot.md)。桌面客户端不做、浏览器插件延后、本地课程包移除。

> **当前实现进度：** Slice 1-9 已完成；Slice 10-12 规划中；Slice 13-22 为 v2.1 / v2.6 文档对齐 track。总表见 [kaoyan-agent Slice 推进计划](./implementation/kaoyan_agent_slice_plan.md)。

## 专题入口

| 目录 | 内容 |
| --- | --- |
| [product/](./product/product_brief.md) | 产品定位、MVP 路线图、范围摘要 |
| [decisions/](./decisions/README.md) | ADR / 决策快照 |
| [journeys/](./journeys/README.md) | 用户旅程与场景决策 |
| [protocol/](./protocol/README.md) | 对话协议、卡片协议、schema 契约 |
| [architecture/](./architecture/core_plugin_architecture.md) | Core / Plugin 架构与数据模型参考 |
| [implementation/](./implementation/README.md) | slice 总计划与详细设计 |
| [connectors/](./connectors/web_learning_connector.md) | 数据入口与连接器设计 |
| [reference/](./reference/glossary.md) | 术语表 |

## 推荐阅读顺序

| 顺序 | 文档 | 用途 |
| --- | --- | --- |
| 1 | [Web-first pivot](./decisions/web_first_pivot.md) | 理解 MVP 产品形态调整。 |
| 2 | [产品决策摘要](./product/product_brief.md) | 快速理解产品定位、学习循环、架构边界和风险。 |
| 3 | [MVP 路线图](./product/mvp_roadmap.md) | 明确第一版做什么、不做什么、怎么验证。 |
| 4 | [MVP 工程形态](./decisions/mvp_scope.md) | Web-first 下的工程形态、考试绑定、冷启动与数据入口。 |
| 5 | [用户旅程索引](./journeys/README.md) | 按 onboarding、日常打开、刷题、错题复习、内联提问等场景查文档。 |
| 6 | [协议契约索引](./protocol/README.md) | 查看对话协议、卡片协议、集成模式和 card schema。 |
| 7 | [kaoyan-agent Slice 推进计划](./implementation/kaoyan_agent_slice_plan.md) | 查看 Slice 1-12 的状态、范围和验证口径。 |
| 8 | [Slice 1 详细设计](./implementation/slices/walking_skeleton_slice_1.md) | 管道打通：登录 + SSE + 空 thread。 |
| 9 | [Slice 2 详细设计](./implementation/slices/walking_skeleton_slice_2.md) | 单卡片往返：welcome + self_assessment + card.update。 |
| 10 | [Slice 3 详细设计](./implementation/slices/walking_skeleton_slice_3.md) | 完整 onboarding：自评、诊断、14 天计划、次日 greeting。 |
| 11 | [Slice 8 详细设计](./implementation/slices/walking_skeleton_slice_8.md) | 理解 LLM Tool-Calling 编排地基、home-origin inline 和工具调用事件。 |
| 12 | [Slice 9 详细设计](./implementation/slices/walking_skeleton_slice_9.md) | 理解 Ad-hoc 概念学习、`LearningActivity.alignment` 和 `concept_explanation_card`。 |
| 13 | [Core 与插件架构](./architecture/core_plugin_architecture.md) | 理解 Core、Learning Plugin、Adapter、Pack、Connector 的职责。 |
| 14 | [数据模型与映射](./architecture/data_model_and_mapping.md) | 理解学习证据、SubjectResourcePlan、CourseMap 和 ConnectorEvent。 |

## 当前推荐路线

| 问题 | 推荐判断 |
| --- | --- |
| 产品本体 | 考试通用学习 Agent，不是单一考试工具。 |
| 工程形态 | Web 应用，浏览器内访问，无需下载。 |
| 第一版重点 | 一个可配置考试目标下的计划、学习证据、检测、训练、复盘流程。 |
| Core 边界 | Core 原生提供用户画像、LearningActivity、学习收据、计划、复盘、基础掌握度、默认卡片和连接器运行时。 |
| 插件边界 | Learning Plugin 管考试目标；Subject Adapter 管学科判断；Content Pack 管内容资产；Data Connector 管数据来源。 |
| 资源映射 | 先确认 SubjectResourcePlan，再渐进补全 ResourceMap / CourseMap。 |
| 数据入口（MVP） | 手动补录 + 文件导入；本地课程包已移除，浏览器插件延后。 |

## 文档维护规则

- 主产品判断放在 `product/`。
- ADR / 决策快照放在 `decisions/`，不再混放 journey、protocol、slice 设计。
- 用户旅程放在 `journeys/`。
- 协议契约与 card schema 放在 `protocol/`。
- 稳定架构与数据参考放在 `architecture/`。
- slice 总计划和详细实现设计放在 `implementation/`。
- 具体数据入口放在 `connectors/`。
- 术语变化先更新 [术语表](./reference/glossary.md)，再同步其他文档。
