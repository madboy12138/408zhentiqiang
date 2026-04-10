# AI 能力图谱字段设计评估与演进储备

本文档定位为“字段设计评估与演进储备”，用于说明当前项目为什么建议复用现有事实表、哪些字段值得提前预留，以及后续 `V2 / V3` 和 AI 教练能力应如何演进。

如果你要看一期实施主文档，请优先阅读：

- [动态考试时间与AI能力图谱落地总计划](动态考试时间与AI能力图谱落地总计划.md)

本文档不是脱离代码库另起炉灶的数据草图，而是结合当前项目现状，回答下面几个更重要的问题：

1. 现有数据库里哪些字段已经能直接支撑能力图谱？
2. 哪些新字段属于“现在不加，未来一定补作业”的类型？
3. 哪些概念适合扩展现有表，哪些概念更适合新增缓存表或事实表？

关联文档：

- [动态考试时间系统 V1-V3 设计方案](动态考试时间系统V1-V3设计方案.md)
- [模考主观题 AI 批改链路说明](模考主观题AI批改链路说明.md)
- [后端数据库与迁移说明](../backend/数据库与迁移说明.md)

## 1. 先给结论

基于当前项目，最推荐的数据设计不是“重新造一套和业务表平行的 AI 表”，而是：

1. 复用现有业务事实表作为真相来源
2. 只在关键位置补充无法回溯的快照字段
3. 对真正适合聚合缓存的部分，再增加画像表

更具体一点：

| 目标概念 | 当前项目建议 |
| --- | --- |
| `user_exam_attempt` | 不建议新建同名表，直接扩展 `exam_sessions` |
| `user_question_attempt` | 建议新增统一事实表，承接练习态和模考态的题级行为 |
| `user_exam_profile` | 建议新增，作为整卷聚合缓存 |
| `user_ability_profile` | 建议新增，作为知识点 / 能力标签画像缓存 |
| `user_ability_evidence` | 可选新增，用于沉淀主观题评分点证据和细粒度能力事件 |

## 2. 当前项目已经可复用的数据

当前仓库中，AI 能力图谱相关的数据不是空白状态，已有不少可直接复用的基础。

### 2.1 题目主数据层

来源：

- `questions`
- 对应模型 [`question.py`](../../apps/api/app/models/question.py)

当前已有字段：

| 字段 | 价值 |
| --- | --- |
| `question_uid` | 稳定题目标识，适合做能力证据归因 |
| `year` / `question_id` | 年份维度和原始题号维度 |
| `subject` | 学科维度 |
| `type` | 当前只有 `choice / subjective`，是最粗题型维度 |
| `point_ids` | 已有知识点标签，是能力图谱最重要的现成维度 |
| `sub_questions` | 主观题小问结构 |
| `grading_rubric` | 主观题正式评分依据，可映射采分点 |

### 2.2 练习态行为层

来源：

- `user_answer_submissions`
- `user_question_tags`
- 对应模型 [`user_answer_submission.py`](../../apps/api/app/models/user_answer_submission.py)
- 对应模型 [`user_question_tag.py`](../../apps/api/app/models/user_question_tag.py)

当前已有字段：

| 字段 | 价值 |
| --- | --- |
| `user_id` | 用户维度 |
| `question_uid` | 与题目主数据稳定关联 |
| `question_type` | 练习态当前题型快照 |
| `selected_option` / `subjective_answer` | 作答内容 |
| `is_correct` | 客观题是否正确 |
| `submitted_at` | 作答时间 |
| `tag` | 当前标签态，如 `correct / wrong / answered` |

### 2.3 模考态行为层

来源：

- `exam_sessions`
- `exam_session_items`
- `exam_session_answers`
- 对应模型 [`exam_session.py`](../../apps/api/app/models/exam_session.py)

当前已有字段：

| 字段 | 价值 |
| --- | --- |
| `mode` / `year` / `status` | 模考场景和会话状态 |
| `duration_minutes` | 当前分配时长 |
| `started_at` / `submitted_at` / `reviewed_at` | 可推导用时与复盘闭环 |
| `objective_score` / `objective_total_score` | 客观题层得分 |
| `question_uid` / `subject` / `question_type` / `score` | 模考题项快照 |
| `selected_option` / `subjective_answer` | 题级作答结果 |
| `score_awarded` | 题级得分 |
| `subjective_grading_status` | 主观题 AI 批改状态 |
| `subjective_grading_result` | 主观题结构化评分结果 |

## 3. 当前最关键的缺口

虽然现有基础已经不少，但要支撑“能力图谱 + AI 教练 + 动态考试时间 V3”，仍缺少几类关键事实。

### 3.1 缺少逐题时间事实

当前无论练习态还是模考态，都缺：

- `active_seconds`
- `elapsed_seconds`
- `first_answered_at`
- `last_changed_at`
- `save_count`

这意味着当前系统可以判断：

- 做对了没
- 得了多少分
- 主观题漏了哪些采分点

但还不能稳定判断：

- 这题到底慢不慢
- 慢在犹豫、重做还是不会
- 哪个知识点是“速度短板”

### 3.2 缺少尝试时快照

当前题目主数据会持续演进，例如：

- `point_ids` 后续可能调整
- `grading_rubric` 可能迭代
- 题型标签可能更细化

如果不在“用户作答发生当下”冻结一份快照，后续能力图谱会被内容维护反向污染。

### 3.3 缺少统一题级事实层

当前项目题级行为分散在两套表：

- 练习态：`user_answer_submissions`
- 模考态：`exam_session_answers`

两者都很有价值，但都更偏业务事务表，不适合直接承担复杂 AI 聚合分析。

因此最推荐新增一张统一的题级事实表，而不是直接把两套事务表都改成“万能分析表”。

### 3.4 缺少主观题能力证据抽取层

当前 `subjective_grading_result` 已经很丰富，但它仍是“原始评分结果 JSON”。

如果未来要做：

- 哪个知识点的得分长期不稳定
- 哪类评分点经常漏
- 哪些主观题是“结果对但理由弱”

仅靠前端读取原始 JSON 不够，建议把关键能力证据抽出来。

## 4. 数据层设计原则

### 4.1 真相表与画像表分离

建议分成三层：

| 层级 | 作用 |
| --- | --- |
| 事务真相层 | 保留真实业务事实，如 `exam_sessions`、`exam_session_answers` |
| 分析事实层 | 统一沉淀题级作答事实，如 `user_question_attempt_facts` |
| 聚合画像层 | 缓存整卷画像和能力画像，如 `user_exam_profile`、`user_ability_profile` |

### 4.2 先保留原始事实，再做聚合解释

能力画像一旦和原始事实脱节，就会变成“只剩结论，没有证据”。

建议原则：

- 原始作答事实永远可追溯
- 画像分数永远可重算
- AI 教练结论永远能回指到证据

### 4.3 尝试时快照必须冻结

建议在题级事实层冻结以下维度：

- `subject_snapshot`
- `question_type_snapshot`
- `point_ids_snapshot`
- `question_category_snapshot`
- `grading_version_snapshot`

否则未来维护题目标签时，历史能力画像会被动漂移。

## 5. 推荐的数据模型

### 5.1 不建议新建 `user_exam_attempt`

原因很简单：

- 当前 `exam_sessions` 本质上已经是“用户整卷尝试表”
- 再新建一张几乎等价的 `user_exam_attempt`，只会带来双写和口径漂移

推荐做法：

- 直接扩展 `exam_sessions`
- 把动态时长、整卷表现、解释快照挂在这张表上

建议新增字段：

| 字段 | 类型建议 | 含义 |
| --- | --- | --- |
| `standard_duration_minutes` | `Integer` | 标准时长，当前默认 180 |
| `round_no` | `Integer` | 第几轮整卷训练 |
| `duration_source` | `String(32)` | `fixed/manual/dynamic_v1/dynamic_v2/dynamic_v3` |
| `duration_version` | `String(16)` | 当前时长策略版本 |
| `duration_snapshot` | `JSON` | 本场动态时长计算快照 |
| `previous_session_id` | `Integer nullable` | 上一轮同年份会话 |
| `completion_rate_snapshot` | `Numeric/Float` | 本场完成率快照 |
| `final_accuracy_snapshot` | `Numeric/Float` | 本场最终正确率快照 |
| `speed_ratio_snapshot` | `Numeric/Float` | 本场用时 / 分配时长 |

说明：

- 这些字段不是为了取代实时计算
- 而是为了让“动态时长解释”和“历史复盘”可追溯

### 5.2 建议新增统一题级事实表 `user_question_attempt_facts`

这是整个 AI 能力图谱最值得新增的一张表。

建议职责：

- 统一承接练习态与模考态题级行为
- 冻结题目维度快照
- 沉淀速度、正确率、得分率、超时、AI 批改等事实

建议字段：

| 字段 | 含义 |
| --- | --- |
| `id` | 主键 |
| `user_id` | 用户 |
| `scene` | `practice / mock_exam` |
| `source_table` | 来源表，如 `user_answer_submissions / exam_session_answers` |
| `source_id` | 来源记录 ID |
| `session_id` | 模考场景关联 `exam_sessions.id`，练习态可为空 |
| `question_uid` | 稳定题目标识 |
| `year_snapshot` | 尝试当时的年份 |
| `question_id_snapshot` | 尝试当时的题号 |
| `subject_snapshot` | 学科快照 |
| `question_type_snapshot` | `choice / subjective` |
| `question_category_snapshot` | 更细粒度题型，V3 推荐新增 |
| `point_ids_snapshot` | 知识点快照 |
| `round_no_snapshot` | 如果来自模考，记录第几轮 |
| `assigned_duration_minutes_snapshot` | 该场分配时长 |
| `started_at` | 开始答题时间 |
| `submitted_at` | 提交时间 |
| `active_seconds` | 有效作答时长 |
| `elapsed_seconds` | 从进入到提交的自然流逝时间 |
| `save_count` | 保存次数 |
| `is_answered` | 是否作答 |
| `is_correct` | 客观题是否正确 |
| `score_awarded` | 实得分 |
| `score_possible` | 满分 |
| `score_rate` | 得分率 |
| `is_timeout` | 是否超建议时长 |
| `used_ocr` | 是否用过 OCR 作答图 |
| `viewed_explanation` | 是否看过解析 |
| `subjective_grading_status` | 主观题批改状态 |
| `evidence_ref_type` | 证据来源类型，如 `subjective_grading_result` |
| `evidence_ref_id` | 证据来源记录 ID |
| `created_at` | 事实写入时间 |

说明：

- 这张表不要求前端一次性补全所有字段
- 可以先写最基础版本，再逐步补 `active_seconds / viewed_explanation / is_timeout`

### 5.3 建议新增整卷画像缓存表 `user_exam_profile`

这张表适合承接动态考试时间 `V2` 以及后续整卷教练建议。

建议主键口径：

- 唯一键可考虑 `user_id + mode + year`

建议字段：

| 字段 | 含义 |
| --- | --- |
| `user_id` | 用户 |
| `mode` | 当前先支持 `year_full` |
| `year` | 年份 |
| `attempt_count` | 已完成整卷次数 |
| `last_session_id` | 最近一场会话 |
| `last_reviewed_session_id` | 最近完成复盘的会话 |
| `last_duration_version` | 最近一次动态时长版本 |
| `avg_final_accuracy` | 平均最终正确率 |
| `avg_completion_rate` | 平均完成率 |
| `avg_used_minutes` | 平均用时 |
| `avg_speed_ratio` | 平均速度比 |
| `best_final_accuracy` | 历史最佳整卷表现 |
| `last_final_accuracy` | 最近一场最终正确率 |
| `last_completion_rate` | 最近一场完成率 |
| `last_speed_ratio` | 最近一场速度比 |
| `recommended_duration_minutes` | 下次推荐时长 |
| `recommended_duration_version` | 下次推荐策略版本 |
| `recommendation_snapshot` | 推荐理由快照 |
| `updated_at` | 更新时间 |

说明：

- 这张表是缓存，不是事实源
- 任何时候都应该可以从 `exam_sessions + exam_session_answers + exam_session_items` 重算

### 5.4 建议新增能力画像缓存表 `user_ability_profile`

这是 AI 能力图谱真正的画像中心。

建议唯一键：

- `user_id + ability_type + ability_key`

其中：

- `ability_type` 可取 `point / subject / question_category / rubric_dimension`
- `ability_key` 如 `DS-5-1`、`cn`、`subjective_algorithm`

建议字段：

| 字段 | 含义 |
| --- | --- |
| `user_id` | 用户 |
| `ability_type` | 能力维度类型 |
| `ability_key` | 能力键 |
| `ability_label` | 展示名称 |
| `evidence_count` | 累计证据数 |
| `recent_evidence_count` | 最近窗口证据数 |
| `avg_score_rate` | 平均得分率 |
| `avg_active_seconds` | 平均有效作答时长 |
| `avg_speed_ratio` | 平均速度比 |
| `correct_rate` | 客观题正确率 |
| `completion_rate` | 对应能力维度完成率 |
| `stability_score` | 稳定性 |
| `mastery_score` | 掌握度 |
| `confidence_score` | 画像置信度 |
| `weakness_level` | 弱项等级 |
| `last_seen_at` | 最近一次证据时间 |
| `last_source_scene` | 最近证据来自练习还是模考 |
| `summary_snapshot` | 用于 AI 教练解释的摘要 |
| `updated_at` | 更新时间 |

说明：

- `mastery_score` 不建议直接等于正确率
- 应综合正确率、得分率、速度、稳定性、最近趋势和证据量

### 5.5 可选新增能力证据表 `user_ability_evidence`

如果未来要做更强的 AI 教练解释能力，这张表会很有价值。

适用场景：

- 记录“哪一个评分点经常漏”
- 记录“某个知识点最近三次都超时”
- 记录“某个主观题维度经常结果对但论证弱”

建议字段：

| 字段 | 含义 |
| --- | --- |
| `user_id` | 用户 |
| `question_attempt_fact_id` | 关联题级事实 |
| `ability_type` | `point / rubric_dimension / speed_pattern` |
| `ability_key` | 能力键 |
| `evidence_kind` | `hit / miss / timeout / unstable / weak_reasoning` |
| `evidence_score` | 证据强度 |
| `evidence_payload` | 原始摘要 JSON |
| `occurred_at` | 发生时间 |

这张表不是第一阶段必需，但会显著增强 AI 教练的可解释性。

## 6. 主观题 AI 批改结果如何接入能力图谱

当前模考主观题链路已经提供了一个非常珍贵的能力数据源：

- `subjective_grading_summary`
- `subjective_grading_result`
- `score_awarded`
- `subjective_grading_status`

这些字段不应只用于结果页展示，也应服务于能力图谱。

### 6.1 可以直接利用的信号

从 `subjective_grading_result` 可以抽取：

- `totalScore`
- `subQuestionResults[].awardedScore`
- `subQuestionResults[].missingPoints`
- `subQuestionResults[].resultEvaluation.matched`
- `subQuestionResults[].scoringPointResults[].awardedScore`
- `overallFeedback`

### 6.2 推荐抽取方式

建议不要把完整原始 JSON 再复制一份到画像表，而是：

1. 原始 JSON 仍保留在 `exam_session_answers`
2. 异步抽取关键证据写入 `user_ability_evidence`
3. 再由聚合任务更新 `user_ability_profile`

### 6.3 与知识点 `point_ids` 的结合

当前题目级别已有 `point_ids`，这已经足够做第一版映射：

- 一题命中的知识点维度，可先按该题全部 `point_ids` 分摊
- 主观题更细粒度的评分点，如后续需要，可再增加 `rubric_dimension` 级能力键

第一阶段建议：

- 先做到“题目 -> 知识点”
- 不急着第一版就做“评分点 -> 知识点”的复杂映射

## 7. 与动态考试时间系统的对应关系

能力图谱字段设计不只是为了将来的 AI 教练，也直接决定 `V3` 能不能落地。

| 动态时长版本 | 对能力字段的要求 |
| --- | --- |
| `V1` | 只需整卷轮次、最终正确率、完成率 |
| `V2` | 需要整卷速度比、整卷历史趋势 |
| `V3` | 需要题级时间事实、知识点快照、题型快照、主观题能力证据 |

因此建议优先级是：

1. 先补整卷快照字段
2. 再补统一题级事实表
3. 最后再做能力画像缓存和教练逻辑

## 8. 最小可落地字段集

如果要控制首期数据库变更规模，最建议先做下面这一批。

### 8.1 第一批：立刻值得加

- `exam_sessions.standard_duration_minutes`
- `exam_sessions.round_no`
- `exam_sessions.duration_source`
- `exam_sessions.duration_version`
- `exam_sessions.duration_snapshot`
- `exam_sessions.previous_session_id`
- `exam_sessions.completion_rate_snapshot`
- `exam_sessions.final_accuracy_snapshot`
- `exam_sessions.speed_ratio_snapshot`

### 8.2 第二批：能力图谱真正起步时补

- `user_question_attempt_facts`
- `question_category_snapshot`
- `point_ids_snapshot`
- `active_seconds`
- `elapsed_seconds`
- `save_count`
- `is_timeout`
- `viewed_explanation`
- `used_ocr`

### 8.3 第三批：AI 教练深化时补

- `user_exam_profile`
- `user_ability_profile`
- `user_ability_evidence`

## 9. 回填与写入建议

### 9.1 写入时机

推荐写入时机如下：

| 时机 | 动作 |
| --- | --- |
| 练习题提交 | 写 `user_question_attempt_facts(scene=practice)` |
| 模考交卷 | 为本场题目写入或补齐 `scene=mock_exam` 事实 |
| 主观题批改完成 | 抽取能力证据 |
| 模考复盘完成 | 更新整卷画像缓存 |
| 定时任务 / 事件驱动 | 更新能力画像缓存 |

### 9.2 历史数据回填

建议回填顺序：

1. 先从 `exam_sessions / exam_session_items / exam_session_answers` 回填模考题级事实
2. 再从 `user_answer_submissions` 回填练习态事实
3. 最后聚合生成 `user_exam_profile / user_ability_profile`

## 10. 最终建议

如果只保留一句结论：

```text
不要再单独复制一张 user_exam_attempt；
要优先补 exam_sessions 的整卷快照字段，
并新增一张统一的 user_question_attempt_facts 作为 AI 能力图谱的事实底座。
```

对当前项目而言，最重要的不是一次性把所有画像表都建完，而是先把下面三件事做扎实：

1. 整卷动态时长的解释快照落库
2. 题级行为事实统一沉淀
3. 主观题评分结果开始沉淀为能力证据
