# 考试通用学习 Agent 文档入口

> 面向考试备考用户的学习 Agent 底座：Core 原生闭环 + Learning Plugin 扩展 + 多数据入口。

## 推荐阅读顺序

| **顺序** | **文档** | **用途** |
| --- | --- | --- |
| 1 | [产品决策摘要](./product/product_brief.md) | 快速理解产品定位、核心闭环、架构边界、商业化与风险。 |
| 2 | [MVP 路线图](./product/mvp_roadmap.md) | 明确第一版做什么、不做什么、怎么验证。 |
| 3 | [Core 与插件架构](./architecture/core_plugin_architecture.md) | 理解 Core、Learning Plugin、Adapter、Pack、Connector 的职责。 |
| 4 | [数据模型与映射](./architecture/data_model_and_mapping.md) | 理解学习证据、SubjectResourcePlan、CourseMap 和 ConnectorEvent。 |
| 5 | [本地课程包连接器](./connectors/local_course_pack_connector.md) | 本地课程文件夹、播放器、私有看课数据采集。 |
| 6 | [Web 学习连接器](./connectors/web_learning_connector.md) | 浏览器插件、网页学习证据、权限和事件协议。 |
| 7 | [术语表](./reference/glossary.md) | 统一核心术语和边界。 |

## 当前推荐路线

| **问题** | **推荐判断** |
| --- | --- |
| 产品本体 | 考试通用学习 Agent，不是单一考试工具。 |
| 第一版重点 | 一个可配置考试目标下的计划、学习证据、检测、训练、复盘闭环。 |
| Core 边界 | Core 原生提供用户画像、LearningActivity、学习收据、计划、复盘、基础掌握度、默认卡片和连接器运行时。 |
| 插件边界 | Learning Plugin 管考试目标；Subject Adapter 管学科判断；Content Pack 管内容资产；Data Connector 管数据来源。 |
| 资源映射 | 先确认 SubjectResourcePlan，再渐进补全 ResourceMap / CourseMap。 |
| 数据入口 | 本地课程包、Web 学习连接器、文件导入、笔记同步、手动补录都只是 Data Connector。 |

## 文档维护规则

- 主产品判断放在 `product/`，实现边界放在 `architecture/`，具体数据入口放在 `connectors/`。
- 不在产品摘要里展开完整字段、权限、事件协议或验收细节。
- 不把某个连接器写成主产品本体。
- 术语变化先更新 [术语表](./reference/glossary.md)，再同步其他文档。
