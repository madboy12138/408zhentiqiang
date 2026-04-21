# 术语表

| **术语** | **含义** |
| --- | --- |
| 考试通用学习 Agent | 面向多考试目标，能够记录证据、判断掌握状态并推动下一步行动的学习 Agent。 |
| Learning Agent Core | 通用学习底座，负责学习行为、证据等级、计划、复盘、记忆、掌握度更新、Card Runtime、Connector Runtime 和默认 Core Card。 |
| Learning Plugin | 学习插件，定义某类考试目标的科目结构、阶段节奏、计划规则、商业入口和 Plugin Card Pack。 |
| Subject Adapter | 学科适配器，封装某类学科能力的知识图谱、题型、错因、批改规则和掌握度规则。 |
| SubjectResourcePlan | 科目资源计划，定义某个用户学习某科目时使用的主课程、辅助资料、训练入口和推进策略。 |
| Content Pack | 内容包，提供题库、课程映射、讲义、检测题、模考卷和专项训练。 |
| Data Connector | 数据连接器，负责接入本地课程包、Web 学习连接器、Notion、Obsidian、PDF、图片等来源的学习证据。 |
| Connector Runtime | Core 自带的连接器运行时，负责授权、同步、去重、错误重试、隐私策略和连接器状态管理。 |
| Connector Adapter | 某个平台或来源的具体采集适配器，例如本地课程包、Web 学习连接器、笔记工具、文件导入、日历或 LMS。 |
| ConnectorEvent | Data Connector 的标准输出事件，用于把本地或外部行为转成统一学习证据。 |
| Evidence Mapper | Core 中负责把 ConnectorEvent 转成 LearningActivity、LessonProgress、LearningReceipt 和 CardInstance 的映射层。 |
| LearningActivity | Core 统一的学习行为记录，覆盖看课、阅读、笔记、背诵、刷题、模考、复盘等活动。 |
| UserKnowledgeState | 用户在某个知识点上的掌握状态，由接触、练习、检测、复测等证据共同更新。 |
| LessonProgress | 课程或视频类资源的进度记录，不直接代表掌握。 |
| ResourceMap | 将某个资源归属到考试、科目、章节或资料集合的映射。 |
| CourseMap | 把视频、课程分节、资料页或题目页映射到 Learning Plugin、科目、章节、知识点、题型和推荐任务的数据库；通常由 SubjectResourcePlan 生成草稿后渐进补全。 |
| Card Runtime | Core 自带的卡片运行时，负责卡片协议、渲染框架、状态流转、权限、埋点和动作分发。 |
| Core Card | Core 默认自带的通用学习卡片，例如今日计划卡、学习收据卡、学习进度卡、学习后小测卡、错题卡和复盘卡。 |
| Plugin Card Pack | Learning Plugin 提供的专属卡片包，例如专项训练卡、模考卡、主观题批改卡、背诵检测卡和阶段冲刺卡。 |
| 课程学习 Agent | 在用户看课、阅读讲义、查看解析和学习资料时参与目标提示、难点标记、学习收据、学习后检测和复习安排的 Agent。 |
| ~~本地课程包~~ | **已从 MVP 移除**（2026-04-22 Web-first pivot）。术语保留便于理解历史文档。 |
| Web 学习连接器 | 浏览器插件形态的 Data Connector，在用户授权的网页学习场景中采集最小必要学习证据。**MVP 延后**，随 `apps/extension` 复活。 |
| 学习证据 | 用于判断用户学习状态的数据，例如看课进度、阅读进度、笔记、错题、小测、复述、真题结果。 |
| 学习收据 | 每次学习行为后生成的结构化记录，包含行为、知识点、完成度、检测结果和下一步。 |
