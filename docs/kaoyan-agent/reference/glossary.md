# 术语表

本表是 Agent 产品的统一用词参考。新术语先进入本表，再扩散到其他文档。

## 产品与交互

| 术语 | 含义 |
| --- | --- |
| 考试通用学习 Agent | 面向考试备考用户，能**自主编排**学习流程、生成卡片、主动推送、协商用户决策的学习 Agent |
| 卡片（Card / CardPart） | 交互的基本单元。每张卡在消息流里以 `part` 对象存在，含 `card_id / card_type / card_version / payload / state / origin` |
| card_type | 卡片类型。当前核心类型包括 PlanCard / QuestionCard / SessionSummaryCard / ConceptExplanationCard / WrongBookCard / DailyRetrospectiveCard / SelfAssessmentCard / PlanAdjustmentCard（MockExam 作为 QuestionCard mode 预留，Diagnostic 并入 QuestionCard 的 mode）|
| Variant | 同一 card_type 的多种渲染形态（如 WrongBookCard 有 digest / overview / session_entry / list 四种）|
| Attention Mode | 卡片的用户注意力档位：`canvas`（讨论型，卡 + 对话并排）/ `immersive`（沉浸型，全屏聚焦）/ `modal`（浏览型，居中浮层）|
| 溯源线（Origin Trail） | 卡片的生成来源面包屑。用户可点击跳回触发这张卡的原上下文 |
| 对话-结构同步（Dialogue-Structure Sync） | Agent 从对话推断出结构化字段，自动填入卡片表单（带"✨Agent 推断"标记），用户可随手覆盖 |
| 批注与追加 | ConceptExplanationCard 专属能力。用户可对讲解正文划线高亮 + 评论，或在底部"我的补充"区域追加自己的笔记 |
| useSelectionAskAI | Immersive 模式下的 AI 逃生口。用户划选任意文本 → 浮层弹"问 AI 这段"的简短对话 |
| 教练人格（Coach Persona） | 用户级偏好，影响 Agent 的对话语气和坚持度。三种：温和 / 陪练 / 折中自适应 |

## 权力架构

| 术语 | 含义 |
| --- | --- |
| 三层权力架构 | 把"谁决定什么"分成硬栏 / 模型领地 / 用户权威三层 |
| 硬栏（Hard Rails） | 代码 + schema 强制执行的系统宪法（state 转换、沉浸期不可打断、schema 校验、承诺不可撤销等）|
| 模型领地（Model Domain） | 模型默认拥有决策权的空间（下一张卡、variant、payload 内容、措辞、节奏）|
| 用户权威（User Authority） | 破坏性和承诺性动作必须经过用户（提交 / 采纳 / 永久踢出错题）|
| 对话缓冲区（Dialogue Buffer） | 模型和用户想法冲突时，既不静默妥协也不硬顶，走**明示的短对话**协商 |
| 承诺不可撤销 | 一旦用户 submitted / adopted，历史状态不可改写的硬栏规则 |
| 向后必硬栏，向前归模型 | 溯源线等"回头路"是用户永远可走的硬 UI；"下一步去哪"由模型或对话驱动 |

## 架构组件

| 术语 | 含义 |
| --- | --- |
| Agent Runtime | Agent 后端的整体运行时，由 Orchestrator + Generators + State Store + Scheduler 构成 |
| Orchestrator | 编排层，用 LangGraph StateGraph 实现。接收用户 action 或系统触发，决定下一步 |
| Router | 快决策节点（Haiku 4.5），判断某个输入需要什么类型的响应（生成卡 / 对话 / 延后 / 无操作）|
| Generator | 按 card_type 生成 payload 的专项模块，用 Pydantic AI 实现。7 种：Plan / Question / Summary / Explanation / WrongBook / Retrospective / SelfAssessment |
| ConversationAgent | 主对话节点（Opus 4.7），落地 coach_persona 语气、通过 tool-calling 触发卡片生成 |
| Guard 层 | 在卡片生成前后做 schema 校验、action 白名单、state 转换合法性检查，违规一律 reject |
| Event Queue（延迟队列） | 沉浸期阻塞事件的暂存队列（Redis），session 结束后重放回 Orchestrator |
| Scheduler | APScheduler 实现的定时任务（22:30 兜底复盘、错题到期批处理、阶段切换触发）|
| ProactiveEngine | 监测主动推送时机（长时间静默、薄弱点积累等），触发后走标准 Orchestrator 入口 |
| Checkpointer | LangGraph 的状态持久化层，用 PostgresSaver 存到 `langgraph_checkpoints` schema |
| PlanPolicy | 学习结果进入计划域的统一策略入口。它产出结构化决策，不直接写 assistant message，也不绕过用户确认改计划 |
| PlanAdjustmentCandidate | 持久化计划调整候选，表示待用户确认的复习、减负等计划建议 |
| PlanAdjustmentCard | Agent Home 上的计划调整候选中心，展示 pending 候选并承接采纳 / 忽略操作 |
| review_group | 同主知识点的多个 `review_task` 候选聚合后的可见候选；采纳后只创建一条聚合 review task |
| load_reduction | rollover 后的减负候选；采纳后跳过候选 payload 指定的低优先级未开始任务 |
| governance_summary | 候选治理后的稳定摘要，包含可见候选数、隐藏子候选数、最高优先级候选、复习焦点和减负摘要 |

## 学习数据

| 术语 | 含义 |
| --- | --- |
| LearningActivity | 用户学习行为的统一记录，覆盖看课、阅读、笔记、刷题、模考、复盘等 |
| UserKnowledgeState | 用户在某知识点上的掌握状态，由接触 / 练习 / 检测 / 复测等证据共同更新 |
| LessonProgress | 课程或视频资源的进度，不直接等同于掌握 |
| 学习证据 | 用于判断用户学习状态的数据，包括看课进度、阅读、笔记、错题、小测、真题结果等 |
| 学习收据 | 每次学习行为生成的结构化记录，含行为、知识点、完成度、检测结果、下一步 |
| 硬数据（System Data） | 系统采集的客观字段（学习时长、题数、正确率、用时等）。模型**不得编造或改写**，只能读 |
| 用户补录（User Supplement） | 用户线下学习的主观补录（如"今天在纸上学了 30 分钟"），独立字段存储、视觉区分，不并入硬数据 |

## 技术栈

| 术语 | 含义 |
| --- | --- |
| LangGraph | LangChain 出品的 graph-based agent 编排库，本项目用作 Orchestrator 骨架 |
| StateGraph | LangGraph 的核心抽象：状态机 + 节点（LLM 调用 / 工具调用 / 规则判断）+ 条件边 |
| Pydantic AI | 结构化输出 + 类型安全的 LLM 调用库，本项目用于 Generator 层 |
| langchain-anthropic | 主力 Provider 适配（Haiku 4.5 / Sonnet 4.6 / Opus 4.7）|
| langchain-deepseek | Fallback Provider 适配，用于成本敏感场景 |

## 已退役术语

以下术语因产品形态 pivot（2026-04-22）+ Agent Runtime 重构（2026-04-24）不再使用：

- ~~Learning Agent Core / Core Plugin~~ · ~~Learning Plugin~~ · ~~Subject Adapter~~ · ~~SubjectResourcePlan~~ · ~~Content Pack~~ · ~~Plugin Card Pack~~ · ~~Core Card~~ · ~~Card Runtime~~
- ~~Data Connector / Connector Adapter / ConnectorEvent / Connector Runtime~~ · ~~Evidence Mapper~~ · ~~CourseMap / ResourceMap~~
- ~~本地课程包~~ · ~~Web 学习连接器~~ · ~~课程学习 Agent~~

**新开发不应引入以上术语**。历史文档（含 git 历史）中如遇到，按当前术语对照理解。
