# Agent Runtime v2 Architecture Notes

当前实现以 Runtime v2 和 Agent 卡片系统为唯一主线。历史 runtime、旧学习端公开路由和传统页面测试已经从主路径移除；保留的题库、作答、错题、批改能力应被视为 Agent 的内部学习数据底座。

## 已落地

- Web 正式入口为 `/` 与 `/agent`，默认 `exam=408`。
- Runtime v2 是 home thread 日常对话主路径。
- onboarding 独立为 Agent onboarding 子流程。
- Web 侧公开产品面只保留 AgentHome、AgentInline、AgentPractice、AgentReview。
- 传统学习端视图、旧 router helper、旧 shell、旧前端 stores/repositories/tests 已退役。

## 后续方向

- 先补齐 408 MVP 学习闭环，而不是恢复旧刷题站页面。
- practice/review 继续以 Agent thread + card surface 迭代。
- mock exam 只保留为计划与数据模型里的未来任务类型；用户入口需要重新设计为 Agent-native 流程。
- 多考试能力只作为配置储备，不作为当前产品承诺。

## 验收口径

新人只看 README、docs 首页和本文件，应能判断本仓库是 408 考研学习 Agent MVP，而不是多考试真题刷题网站。
