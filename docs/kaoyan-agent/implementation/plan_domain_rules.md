# 408 Agent Plan Domain Rules

计划域服务当前服务于 408 考研 Agent MVP。它的职责不是恢复传统刷题站的“计划页”，而是把 onboarding、自评、知识点掌握、练习、错题、复盘和 rollover 证据组织成 Agent 可展示、可确认、可执行的计划卡与计划调整建议。

本文档只维护计划域规则与产品边界，不维护施工顺序。PlanPolicy、候选治理、用户确认等规则以本文档为准；阶段优先级和完成情况统一以 [408 Agent MVP Next Plan](./mvp_next_plan.md) 为准。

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
- 任何计划写入或计划修改，只要会改变用户承诺的学习安排，都必须经过用户确认。

## PlanPolicy 定位

PlanPolicy 是学习结果进入计划域的统一策略入口。

它做：

- 读取学习活动、错题、计划任务和上下文。
- 产出结构化策略决策，例如完成计划任务、patch 计划卡、触发对话 hook、生成计划调整候选。
- 将低分练习、错题积压、连续低分、rollover 减负等信号收口到统一候选队列。

它不做：

- 不直接写 assistant message。
- 不直接生成长期计划或重排周计划。
- 不绕过用户确认自动插入复习任务。
- 不承担 LangGraph turn 路由；当前 LangGraph 仍负责对话编排。

## 计划调整候选

`plan_adjustment_candidates` 是计划调整建议队列。候选是“待确认建议”，不是已存在任务。

当前候选 kind：

| kind | 含义 | 采纳结果 |
| --- | --- | --- |
| `review_task` | 单条复习任务建议 | 创建一条明日 `review` PlanTask |
| `review_group` | 多条同类复习建议的聚合候选 | 创建一条聚合 `review` PlanTask |
| `load_reduction` | rollover 减负建议 | 把候选 payload 指定的低优先级任务标记为 `skipped` |

当前候选 source：

| source | 触发信号 |
| --- | --- |
| `plan_policy_low_practice_score` | 单次 practice 正确率低于 0.5 |
| `plan_policy_wrong_book_backlog` | 错题积压达到保守阈值 |
| `plan_policy_consecutive_low_score` | 最近两次 finished practice 均低于 0.5 |
| `plan_policy_rollover_load_reduction` | rollover 待处理且计划负载过重 |
| `plan_policy_review_point_group` | 候选治理生成的复习聚合组 |

候选生命周期：

```text
pending -> adopted
pending -> dismissed
pending -> expired
```

已经 `adopted`、`dismissed`、`expired` 的候选不会被重新打开。同一信号生命周期通过 `(user_id, kind, source, source_ref_type, source_ref_id)` 去重。

## 候选治理

Phase 2G 后，候选中心不再直接展示所有原始 `review_task` 候选，而是先执行治理：

- 只聚合 `pending` 的 `review_task` 候选。
- `load_reduction` 不参与聚合，保持独立最高优先级展示。
- 分组键优先使用 `point_ids[0]` 作为主知识点；没有知识点时使用 `source` 兜底。
- 同一组 pending 子候选数量不少于 2 时，创建或更新一个 `review_group`。
- 被聚合的子候选保留在数据库中，但默认不展示给用户。
- `list_pending_plan_candidates(...)` 默认只返回可见候选：pending 聚合组、未被聚合的 `review_task`、`load_reduction`。

`review_group` payload 包含：

- `child_candidate_ids`
- `group_key_type`
- `group_key`
- `primary_point_id`
- `point_name`
- `subject`
- `chapter`
- 合并后的 `question_uids` / `wrong_question_uids` / `point_ids`
- `source_breakdown`
- `priority_score`
- `explanation`
- `next_suggestion`

采纳和忽略语义：

- 采纳 `review_group`：只创建一条聚合 review task，父候选与所有 pending 子候选都标记为 `adopted`，写入同一个 `adopted_plan_task_id`。
- 忽略 `review_group`：父候选与所有 pending 子候选都标记为 `dismissed`。
- 旧 summary card 如果提交子候选 id，且该子候选属于 pending 聚合组，后端自动转为采纳父聚合候选。
- 聚合 review task 的 `ref_json` 应保留聚合后的错题、知识点和候选来源，用于定向 review 选题。

## governance_summary

`governance_summary` 是候选治理后的稳定摘要，供卡片展示、日报上下文和后续 LangGraph 读取。

当前字段语义：

- `visible_count`：治理后对用户可见的 pending 候选数量。
- `hidden_child_count`：被聚合隐藏的 pending 子候选数量。
- `review_group_count`：可见的 `review_group` 数量。
- `review_candidate_count`：可见复习类候选数量，包含 `review_task` 和 `review_group`。
- `load_reduction_count`：可见减负候选数量。
- `top_candidate`：当前排序最高的候选摘要。
- `review_focus`：当前最重要复习焦点。
- `load_reduction`：当前最重要减负建议摘要。

约束：

- `governance_summary` 是策略状态，不是用户已确认的计划。
- 明日计划生成可以读取它作为上下文，但不得把 pending 候选当成已加入计划。
- Phase 3A 之前，它不参与 LangGraph 主图路由，只作为后续接入的稳定状态出口。

## 卡片与 action

当前计划调整主入口是 `plan_adjustment_card`。

- payload 包含 `pending_count`、治理后的 `candidates`、`governance_summary`、`updated_at`。
- action 固定为 `adopt_plan_candidate` 和 `dismiss_plan_candidate`。
- `review_task` / `review_group` 的主按钮是加入计划类动作。
- `load_reduction` 的主按钮是采纳减负。
- 日报卡可以展示同一批治理后的候选，但候选中心仍是首页主入口。

## 测试口径

Phase 3A 前应先固化 Phase 2H 测试基线：

- PlanPolicy / candidate governance 契约：生成、去重、聚合、隐藏、采纳、忽略、过期。
- 408 Agent 最小闭环：低分练习、候选中心出现、用户采纳、生成定向 review task。
- Scripted LLM 行为测试：固定 LLM 输出，断言最终消息、卡片 payload、PlanTask 和候选状态。

不要把测试绑定到：

- LangGraph 节点顺序。
- prompt 逐字内容。
- service 内部 helper 调用关系。

## 演进方向参考

- Phase 2H：固化测试基线，尤其是 408 Agent MVP 行为 smoke 和 Scripted LLM 回放。
- Phase 3A：让 LangGraph 读取 `governance_summary`，把计划策略状态纳入 turn 编排上下文。
- Phase 3B：基于策略状态做对话和卡片编排，但仍保持“用户确认后才改计划”的产品边界。

以上只说明计划域的自然演进方向，不作为独立施工清单。实际排期、状态和验收以 `mvp_next_plan.md` 为准。
