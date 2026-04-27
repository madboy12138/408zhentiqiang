# 408 Agent Plan Domain Rules

计划域服务当前服务于 408 考研 Agent MVP。它的职责是把 onboarding、自评、知识点掌握、练习与复盘证据组织成 Agent 可展示和可执行的计划卡。

## 当前任务类型

- `lecture`：讲解或概念学习任务。
- `practice`：由 Agent 打开 practice thread。
- `review`：由 Agent 打开 review thread。
- `diagnostic`：诊断或自评任务。
- `mock_exam`：保留在计划模型里的未来任务类型；当前 Web 不再打开传统页面，计划卡只展示并等待 Agent-native 流程补齐。

## 产品边界

- 当前 MVP 只承诺 408。
- 计划卡动作只应进入 Agent 路由或提交 card action。
- 传统学习端页面、旧模考入口、旧错题中心入口不再是计划任务的执行目标。
- 题库、错题、批改、模考结果等数据仍可作为计划生成与自动完成的内部证据。

## 下一步

- 为 `mock_exam` 设计 Agent-native card/thread 流程。
- 将 plan task 的完成证据统一沉淀为 learning activity。
- 完成 practice/review summary 回写计划状态的稳定闭环。
