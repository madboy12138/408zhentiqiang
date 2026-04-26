# 项目文档总入口

这份索引用于统一收口仓库中的正式说明文档。当前开发说明的实施口径已收束到少数主文档，其余文档只保留仍有约束价值的背景说明。

## 当前项目状态

| 维度 | 当前情况 |
| --- | --- |
| 正式考试实例 | `408 / 396 / 333 / 199 / 301 / 302 / 303` |
| 选科结构 | 学习端已采用 `我的科目 / 专业课 / 公共课` 双层导航框架 |
| 顶栏切换 | 弱上下文页支持从当前考试入口跳转到选科页并保留 redirect |
| 录题链路 | 管理端与后端已按考试配置、Rubric、题图上传拆分职责 |
| 题库源文件 | `408` 覆盖 `2009-2026`；`396` 覆盖 `2011-2020`、`2022-2026`；`333` 覆盖 `2024-2026`；`199` 覆盖 `2026`；`301` 覆盖 `2010`、`2026`；`302 / 303` 已有 smoke 题 |
| 知识点讲解 | 学习端讲解壳、admin 录入、后端读写接口均在；正式录入流程见 `docs/content/知识点讲解录入流程.md` |
| 专项训练三 mode | `guide`（只读讲义）/ `practice`（练题矩阵）/ `notes`（按 pointId 的我的笔记，解析划词一键加入，本阶段不接 AI） |
| 我的笔记接口 | `GET/PUT /api/v1/notes` + `POST /api/v1/notes/upload-image`（服务端持久化，20KB 上限，按 userId × examCode × pointId 隔离） |

## 开始这里

- [项目总览](../README.md)
- [学习端应用说明](../apps/web/README.md)
- [管理端应用说明](../apps/admin/README.md)
- [后端应用说明](../apps/api/README.md)

## Agent 系统

`docs/kaoyan-agent/` 已收束到两份主文档，**开发前请先读这两份**：

- [产品契约 · 卡片系统规范](kaoyan-agent/ui/card-system.md)
- [实施计划 · Agent Runtime 重构](kaoyan-agent/implementation/agent_runtime_rebuild_plan.md)

完整索引见 [kaoyan-agent/README.md](kaoyan-agent/README.md)。

## 当前实施

- [策略文档索引](strategy/README.md)
- [信息架构调整方案](strategy/信息架构调整方案.md)
- [训练中心讲解与我的笔记方案](strategy/训练中心讲解与可编辑笔记改造方案.md)

## 应用说明

- [学习端专属文档入口](../apps/web/docs/README.md)
- [前端架构索引](../apps/web/docs/前端架构索引.md)
- [测试补齐优先级](../apps/web/docs/测试补齐优先级.md)
- [考试复盘主观题待办](../apps/web/docs/考试复盘主观题待办.md)
- [后端数据库与迁移说明](backend/数据库与迁移说明.md)
- [临时外网访问（ngrok）说明](dev/临时外网访问-ngrok.md)
- [Windows-WSL2 开发环境迁移方案](dev/Windows-WSL2-开发环境.md)

## 策略与架构

- [策略文档索引](strategy/README.md)
- [多科目题库长期规划](strategy/多科目题库长期规划.md)
- [学习端专业课与公共课双层导航方案](strategy/学习端专业课与公共课双层导航方案.md)
- [录题工作流双端边界说明](backend/录题工作流双端边界说明.md)
- [考试配置入口（config/exams/index.json）](../config/exams/index.json)
- [动态考试时间与AI能力图谱落地总计划](exam/动态考试时间与AI能力图谱落地总计划.md)
- [模考主观题 AI 批改链路说明](exam/模考主观题AI批改链路说明.md)
- [动态考试时间系统 V1-V3 方案评估与路线依据](exam/动态考试时间系统V1-V3设计方案.md)
- [AI 能力图谱字段设计评估与演进储备](exam/AI能力图谱预留数据字段设计.md)

## 内容生产

- [题目录入流程](content/题目录入流程.md)
- [知识点讲解录入流程](content/知识点讲解录入流程.md)

## 目录约定

| 目录 | 当前约定 |
| --- | --- |
| 根 `README.md` | 只保留项目总览、命令、入口与部署约束 |
| `apps/*/README.md` | 只保留对应应用的启动、边界与入口说明 |
| `docs/` | 放正式说明文档、跨端链路文档和内容生产流程文档 |
| `content/` | 只放题目与讲解源文件 |
| `content/guides/` | 存放讲解 Markdown 源文件；旧链接兼容页仍保留 |
| `assets/*/README.md` | 只放静态资源目录约定 |

当前静态资源目录约定见：

- [题图资源目录约定](../assets/question-assets/README.md)
- [讲解资源目录约定](../assets/guide-assets/README.md)
