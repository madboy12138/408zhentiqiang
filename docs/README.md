# 项目文档总入口

这份索引用来统一收口仓库中的正式说明文档。建议先从这里进入，再按场景跳到应用说明、架构链路或内容生产文档。

当前多考试正式口径已覆盖 `408 / 396 / 333 / 199`。

## 开始这里

- [项目总览](../README.md)
- [学习端应用说明](../apps/web/README.md)
- [管理端应用说明](../apps/admin/README.md)
- [后端应用说明](../apps/api/README.md)

## 应用说明

- [学习端专属文档入口](../apps/web/docs/README.md)
- [前端架构索引](../apps/web/docs/前端架构索引.md)
- [测试补齐优先级](../apps/web/docs/测试补齐优先级.md)
- [考试复盘主观题待办](../apps/web/docs/考试复盘主观题待办.md)
- [后端数据库与迁移说明](backend/数据库与迁移说明.md)
- [临时外网访问（ngrok）说明](dev/临时外网访问-ngrok.md)

## 架构与链路

- [多科目题库长期规划](strategy/多科目题库长期规划.md)
- [学习端专业课与公共课双层导航方案](strategy/学习端专业课与公共课双层导航方案.md)
- [396 经综适配改造计划](strategy/396经综适配改造计划.md)
- [录题工作流双端边界说明](backend/录题工作流双端边界说明.md)
- [考试配置源（config/exams/index.json）](../config/exams/index.json)
- [动态考试时间与AI能力图谱落地总计划](exam/动态考试时间与AI能力图谱落地总计划.md)
- [模考主观题 AI 批改链路说明](exam/模考主观题AI批改链路说明.md)
- [动态考试时间系统 V1-V3 方案评估与路线依据](exam/动态考试时间系统V1-V3设计方案.md)
- [AI 能力图谱字段设计评估与演进储备](exam/AI能力图谱预留数据字段设计.md)

## 内容生产

- [题目录入流程](content/题目录入流程.md)
- [知识点讲解录入流程](content/知识点讲解录入流程.md)

## 目录约定

- 根 [README.md](../README.md)
  - 只保留项目总览、常用命令和总入口链接。
- `apps/*/README.md`
  - 只放对应应用的启动、构建和边界约束。
- `docs/`
  - 放正式说明文档、跨目录链路文档和内容生产流程文档。
- `content/`
  - 只放题目与讲解源文件，不再承载正式流程说明。
- `assets/*/README.md`
  - 只放静态资源目录约定。

当前静态资源目录约定见：

- [题图资源目录约定](../assets/question-assets/README.md)
- [讲解资源目录约定](../assets/guide-assets/README.md)
