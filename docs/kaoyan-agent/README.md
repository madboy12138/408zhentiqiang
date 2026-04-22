# 考试通用学习 Agent 文档入口

> 面向考试备考用户的学习 Agent 底座：Core 原生学习循环 + Learning Plugin 扩展 + 多数据入口。

> **2026-04-22 形态决策：** MVP 走 Web-first，详见 [Web-first pivot](./decisions/web_first_pivot.md)。桌面客户端不做、浏览器插件延后、本地课程包移除。

> **2026-04-22 实现进度：** commit `fa6bbbc` 已完成 `/agent` onboarding → 14 天计划采纳 → 次日 greeting 链路，Slice 3 详细实现见 [Slice 3 详细设计](./architecture/walking_skeleton_slice_3.md)。

## 推荐阅读顺序

| **顺序** | **文档** | **用途** |
| --- | --- | --- |
| 1 | [Web-first pivot](./decisions/web_first_pivot.md) | 最近一次产品形态调整的锚决策，理解所有 MVP 文档的前提。 |
| 2 | [产品决策摘要](./product/product_brief.md) | 快速理解产品定位、核心学习循环、架构边界、商业化与风险。 |
| 3 | [MVP 路线图](./product/mvp_roadmap.md) | 明确第一版做什么、不做什么、怎么验证。 |
| 4 | [MVP 工程形态](./decisions/mvp_scope.md) | Web-first 下的工程形态、考试绑定、冷启动与数据入口。 |
| 5 | [产品形态：对话内卡片](./decisions/product_form.md) | Agent-first 气质、多卡片并置（web portal 实现）、冷启动首屏。 |
| 6 | [技术栈](./decisions/tech_stack.md) | Vue 3 + FastAPI + PostgreSQL + DeepSeek + 认证/SSE/部署。 |
| 7 | [仓库结构](./decisions/repo_structure.md) | `apps/web` 就地改造；`apps/agent` 新增；`apps/desktop` 删除；`apps/extension` 延后。 |
| 8 | [kaoyan-agent Slice 推进计划](./decisions/kaoyan_agent_slice_plan.md) | 全 slice 进度总表（Walking Skeleton = Slice 1–3，已闭环）+ Slice 4/5 现状 + Slice 6 候选 + 已落地 vs 延后项。 |
| 9 | [Slice 1 详细设计](./architecture/walking_skeleton_slice_1.md) | 管道打通：登录+SSE+空 thread 端到端。 |
| 10 | [Slice 2 详细设计](./architecture/walking_skeleton_slice_2.md) | 单卡片往返：welcome + self_assessment 提交 + card.update。 |
| 11 | [Slice 3 详细设计](./architecture/walking_skeleton_slice_3.md) | 完整 onboarding：四科自评、8 题诊断、DeepSeek 14 天计划、adopt、次日 greeting。 |
| 12 | [Core 与插件架构](./architecture/core_plugin_architecture.md) | 理解 Core、Learning Plugin、Adapter、Pack、Connector 的职责。 |
| 13 | [数据模型与映射](./architecture/data_model_and_mapping.md) | 理解学习证据、SubjectResourcePlan、CourseMap 和 ConnectorEvent。 |
| 14 | [Web 学习连接器（MVP 延后）](./connectors/web_learning_connector.md) | 浏览器插件、网页学习证据、权限和事件协议。MVP 不做，合入 main 后启动。 |
| 15 | [术语表](./reference/glossary.md) | 统一核心术语和边界。 |

## 当前推荐路线

| **问题** | **推荐判断** |
| --- | --- |
| 产品本体 | 考试通用学习 Agent，不是单一考试工具。|
| 工程形态 | **Web 应用**，浏览器内访问，无需下载。|
| 第一版重点 | 一个可配置考试目标下的计划、学习证据、检测、训练、复盘流程。|
| Core 边界 | Core 原生提供用户画像、LearningActivity、学习收据、计划、复盘、基础掌握度、默认卡片和连接器运行时。|
| 插件边界 | Learning Plugin 管考试目标；Subject Adapter 管学科判断；Content Pack 管内容资产；Data Connector 管数据来源。|
| 资源映射 | 先确认 SubjectResourcePlan，再渐进补全 ResourceMap / CourseMap。|
| 数据入口（MVP）| 手动补录 + 文件导入；本地课程包已移除，浏览器插件延后。|

## 文档维护规则

- 主产品判断放在 `product/`，实现边界放在 `architecture/`，具体数据入口放在 `connectors/`，快照式决策放在 `decisions/`。
- 不在产品摘要里展开完整字段、权限、事件协议或验收细节。
- 不把某个连接器写成主产品本体。
- 术语变化先更新 [术语表](./reference/glossary.md)，再同步其他文档。
- 产品形态级变更先写一份新的 ADR（例如 [Web-first pivot](./decisions/web_first_pivot.md)），再统一修订受影响的 ADR，避免部分文档过时。
