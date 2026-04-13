# AI 能力图谱预留数据字段设计

本文档记录当前仓库为后续 AI 能力图谱预留的关键事实字段，以及后续可能新增的聚合表方向。

当前主实施口径请优先阅读：

- [动态考试时间与 AI 能力图谱落地总计划](动态考试时间与AI能力图谱落地总计划.md)

## 1. 设计原则

当前项目对能力图谱的设计原则是：

1. 业务事实表先做真相源
2. 无法回溯的关键计算结果必须落快照
3. 真正适合缓存的画像再单独建聚合表

因此，当前不建议为了“能力图谱”单独复制一套平行业务表，而是优先扩展已有真相表。

## 2. 当前可直接复用的真相源

### 2.1 题目主数据

来源：`questions`

关键字段：

- `question_uid`
- `year`
- `question_id`
- `subject`
- `type`
- `point_ids`
- `sub_questions`
- `grading_rubric`

### 2.2 练习态事实

来源：`user_answer_submissions`、`user_question_tags`

可复用信息：

- 用户对某题的作答内容
- 客观题对错
- 基础时间信息
- 错题标签

### 2.3 模考态事实

来源：`exam_sessions`、`exam_session_items`、`exam_session_answers`

当前 `V2` 已补齐整卷训练画像的核心字段：

| 字段 | 当前意义 |
| --- | --- |
| `duration_minutes` | 本场实际训练时长 |
| `standard_duration_minutes` | 标准时长 |
| `round_no` | 同年份第几轮训练 |
| `duration_source` | 当前固定为 `dynamic_v2` |
| `duration_version` | 当前固定为 `v2` |
| `duration_snapshot` | 推荐原因与引用指标 |
| `previous_session_id` | 上一轮同年份会话 |
| `completion_rate_snapshot` | 本场交卷完成率 |
| `final_accuracy_snapshot` | 本场最终正确率 |
| `speed_ratio_snapshot` | 本场节奏比 |

这批字段已经足够作为整卷画像与训练节奏分析的第一层真相源。

## 3. 当前最重要的预留方向

### 3.1 整卷画像

当前最适合继续沉淀的是整卷层画像，而不是立刻做复杂知识点图谱。

建议后续聚合出的整卷画像至少包含：

- 最近若干轮标准时长与实际时长
- 轮次推进情况
- 完成率趋势
- 最终正确率趋势
- 节奏比趋势
- 弱表现放宽触发次数
- 最近 3 轮平均总用时

### 3.2 题级事实层

若要继续推进 `V2 / V3`，建议未来新增统一题级事实表，例如 `user_question_attempt_facts`，承接：

- 练习态作答
- 模考态作答
- 题型快照
- 知识点快照
- 得分结果
- 主观题评分证据

### 3.3 主观题能力证据层

当前 `subjective_grading_result` 已经是可用原始证据，但还偏原始 JSON。

如果未来要做更细的能力分析，建议从中抽取：

- 小问级命中情况
- 评分点级命中情况
- 常见失分原因
- 证据引用片段

## 4. 当前已经冻结的关键快照

当前 `V2` 已经把后续画像最容易丢失的整卷事实固定下来：

### 4.1 时长快照

`duration_snapshot` 固定记录：

- 当前轮次
- 标准时长
- 推荐时长
- 轮次系数
- 表现系数
- 表现分层
- 引用的上一轮会话
- 引用的上一轮整卷指标
- 最近 3 轮平均总用时

### 4.2 表现快照

当前会话结束后会分阶段写入：

- `completion_rate_snapshot`
- `speed_ratio_snapshot`
- `final_accuracy_snapshot`

这意味着后续能力图谱不需要反向扫整条历史也能拿到整卷关键事实。

## 5. 当前不建议新增的表

当前阶段不建议新增以下“名字很大但收益不高”的表：

- `user_exam_attempt`
  - `exam_sessions` 已经承担该角色
- `dynamic_duration_recommendations`
  - 当前推荐结果已经写入 `exam_sessions.duration_snapshot`
- 只存最终标签、不存证据来源的画像表
  - 会让系统失去可解释性

## 6. 后续可新增的聚合表

当数据规模和功能复杂度继续上升时，再考虑新增：

### 6.1 `user_exam_profile`

作用：

- 聚合整卷层训练画像
- 给首页、教练文案、训练建议提供快速读取入口

### 6.2 `user_ability_profile`

作用：

- 聚合知识点或能力标签层面的表现
- 为 `V3` 和 AI 教练输出提供依据

### 6.3 `user_ability_evidence`

作用：

- 留存具体证据片段
- 支撑“为什么得出这个画像”的追溯能力

## 7. 当前结论

当前仓库已经不是“没有能力图谱数据”，而是：

- 整卷层关键事实已经具备
- 题级事实层仍需统一
- 画像聚合层可以后置

因此当前最合理的推进顺序是：

1. 以 `exam_sessions` 为整卷真相源继续跑 `V2`
2. 逐步沉淀统一题级事实
3. 在事实足够稳定后再新增画像缓存表
