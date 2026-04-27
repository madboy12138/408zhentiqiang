# Agent Runtime v2 Architecture Notes

当前实现以 Runtime v2 和 Agent 卡片系统为唯一主线。历史 runtime、旧学习端公开路由和传统页面测试已经从主路径移除；保留的题库、作答、错题、批改能力应被视为 Agent 的内部学习数据底座。

本文档只维护 Runtime v2 的当前架构口径和边界，不维护施工优先级。后续做什么、做到哪一步、MVP2 哪项完成，统一以 [408 Agent MVP Next Plan](./mvp_next_plan.md) 为准。

## 已落地

- Web 正式入口为 `/` 与 `/agent`，默认 `exam=408`。
- Runtime v2 是 home thread 日常对话主路径。
- onboarding 独立为 Agent onboarding 子流程。
- Web 侧公开产品面只保留 AgentHome、AgentInline、AgentPractice、AgentReview。
- 传统学习端视图、旧 router helper、旧 shell、旧前端 stores/repositories/tests 已退役。
- PlanPolicy 已成为学习结果进入计划域的统一策略入口。
- `plan_adjustment_candidates` 已从低分复习建议扩展为多信号计划调整候选队列。
- `plan_adjustment_card` 已成为 Agent Home 上的计划调整候选中心。
- Phase 2G 已落地 review 候选治理：同主知识点复习候选聚合为 `review_group`，并产出 `governance_summary`。

## 架构口径

- 先补齐 408 MVP 学习闭环，而不是恢复旧刷题站页面。
- practice/review 继续以 Agent thread + card surface 迭代。
- Phase 2H 先固化测试基线，重点覆盖 PlanPolicy/candidate governance、408 Agent 最小学习闭环和 Scripted LLM 回放。
- Phase 3A 再让 LangGraph 只读接入 `governance_summary`，把计划策略状态纳入 turn 编排上下文。
- Phase 3B 完成后，以“408 学习 Agent 的计划策略闭环 MVP 阶段性完成”为产品验收点；之后进入体验打磨、内容覆盖和通用底座泛化。
- onboarding 子系统采用「渐进画像 + 教练策略」分层：`profile_beliefs`（持久化在 `onboarding_meta`）是 Policy 决策视图，记录每字段的 `value/confidence/source/evidence_span`；`UserProfile / SelfAssessment` 列是已确信事实的最终结构化视图（已采纳的 belief 同步写入），Plan 服务读这里。Harvest 做 evidence-backed 抽取、Guard 是 belief updater、Coaching Policy 是 deterministic 决策层（输出固定 `next_action` 枚举）、Master 只生成自然回复并顺带产出 `user_intent + last_question_topic`。最终编排载体是 LangGraph，与 runtime v2 共享 checkpoint。施工分阶段见 `mvp_next_plan.md` Phase 4 Onboarding 重构子方案。
- mock exam 只保留为计划与数据模型里的未来任务类型；用户入口需要重新设计为 Agent-native 流程。
- 多考试能力只作为配置储备，不作为当前产品承诺。

以上是架构方向说明，不是施工清单。具体阶段和状态只看 `mvp_next_plan.md`。

## 验收口径

新人只看 README、docs 首页和本文件，应能判断本仓库是 408 考研学习 Agent MVP，而不是多考试真题刷题网站。
