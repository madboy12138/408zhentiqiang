# 项目文档总入口

当前仓库的唯一产品主线是 **408 考研学习 Agent MVP**。它从传统真题刷题网站转型而来，旧题库、模考、错题、主观题批改、内容后台等能力继续保留为 Agent 的内部数据与内容底座。

## 当前口径

| 维度 | 当前结论 |
| --- | --- |
| 产品定位 | 408 考研学习 Agent MVP |
| 用户入口 | `/` 与 `/agent` 均进入 Agent 工作台 |
| 主战场 | `apps/agent` + `apps/web/src/views/AgentHomeView.vue` |
| 计划策略 | PlanPolicy + `plan_adjustment_candidates` 候选治理 |
| 数据底座 | `apps/api` 提供认证、题库、作答、模考、错题、笔记、批改、资源 |
| 内容后台 | `apps/admin` 继续承担录题、题图、Rubric、讲义运营 |
| 多考试能力 | 未来泛化储备，不作为当前对外产品承诺 |
| 旧学习端 | 历史产品形态，不再作为正式路由和开发目标 |

## 必读顺序

1. [项目总览](../README.md)
2. [Agent 后端说明](../apps/agent/README.md)
3. [学习端说明](../apps/web/README.md)
4. [API 数据底座说明](../apps/api/README.md)
5. [管理端说明](../apps/admin/README.md)

## Agent 系统

`docs/kaoyan-agent/` 是当前产品与技术主线。开发前优先阅读：

- [408 Agent MVP 后续计划](kaoyan-agent/implementation/mvp_next_plan.md) —— 唯一施工计划与 MVP2 迭代总表
- [产品契约 · 卡片系统规范](kaoyan-agent/ui/card-system.md)
- [学习计划 · 领域规则](kaoyan-agent/implementation/plan_domain_rules.md)
- [Runtime 架构口径](kaoyan-agent/implementation/agent_runtime_rebuild_plan.md)
- [Agent Runtime v2 切换 Runbook](kaoyan-agent/implementation/cutover_plan.md) —— 历史 runbook，不作为当前施工计划

当前计划域已经进入候选治理阶段：学习结果先进入 PlanPolicy，策略信号落到 `plan_adjustment_candidates`，再由 `plan_adjustment_card` 和日报卡展示给用户确认。开发计划调整能力时，优先阅读“学习计划 · 领域规则”，不要绕过候选队列直接改计划。

## 内部底座文档

以下文档仍有工程价值，但阅读时要理解为“Agent 内部能力底座”，不是旧学习端产品路线：

- [后端数据库与迁移说明](backend/数据库与迁移说明.md)
- [录题工作流双端边界说明](backend/录题工作流双端边界说明.md)
- [题目录入流程](content/题目录入流程.md)
- [知识点讲解录入流程](content/知识点讲解录入流程.md)
- [动态考试时间与 AI 能力图谱落地总计划](exam/动态考试时间与AI能力图谱落地总计划.md)
- [模考主观题 AI 批改链路说明](exam/模考主观题AI批改链路说明.md)

## 历史/储备文档

`docs/strategy/` 仅保留退役说明。多考试、选科、专项训练、错题中心等旧产品规划不再作为当前 408 Agent MVP 的实施依据。

## 目录约定

| 目录 | 当前约定 |
| --- | --- |
| `apps/agent` | 408 Agent Runtime 与学习编排 |
| `apps/web` | Agent-first 学习端 |
| `apps/api` | 内部学习数据底座 |
| `apps/admin` | 内容运营后台 |
| `content` | 题目与讲义源文件 |
| `assets` | 题图、讲义图片与上传资源 |
| `config` | 考试、题型、Rubric、知识点配置 |
| `docs` | 当前 Agent 主线文档与底座说明 |
