# AI能力图谱预留数据字段设计

本文将原始 Word 方案整理为 Markdown，便于在仓库内查阅和后续迭代。

## 1. 目标

为未来实现以下能力，提前设计数据结构：

- 能力图谱
- AI 教练建议
- 提分路径分析

## 2. 核心数据表

### 2.1 用户试卷记录表 `user_exam_attempt`

| 字段 | 含义 |
| --- | --- |
| `user_id` | 用户 ID |
| `exam_id` | 试卷 ID |
| `attempt_no` | 第几次做 |
| `start_time` | 开始时间 |
| `end_time` | 结束时间 |
| `total_time` | 实际用时 |
| `assigned_time` | 分配时间 |
| `accuracy` | 正确率 |
| `completion_rate` | 完成率 |
| `mode` | 模式（学习 / 限时） |
| `dynamic_level` | 压时档位 |

### 2.2 用户做题记录表 `user_question_attempt`

| 字段 | 含义 |
| --- | --- |
| `user_id` | 用户 |
| `question_id` | 题目 |
| `exam_id` | 试卷 |
| `attempt_no` | 第几次做该题 |
| `time_spent` | 用时 |
| `is_correct` | 是否正确 |
| `is_timeout` | 是否超建议时间 |
| `viewed_explanation` | 是否看解析 |
| `mode` | 训练模式 |
| `submitted_at` | 时间 |

### 2.3 试卷画像表 `user_exam_profile`

说明：缓存用。

| 字段 | 含义 |
| --- | --- |
| `user_id` | 用户 |
| `exam_id` | 试卷 |
| `attempt_count` | 总次数 |
| `avg_accuracy` | 平均正确率 |
| `avg_completion` | 平均完成率 |
| `avg_time` | 平均用时 |
| `last_accuracy` | 最近正确率 |
| `recommended_level` | 推荐压时档位 |

### 2.4 能力画像表 `user_ability_profile`

说明：为 AI 图谱准备。

| 字段 | 含义 |
| --- | --- |
| `user_id` | 用户 |
| `tag_type` | 知识点 / 题型 |
| `tag_name` | 如“图算法” |
| `avg_accuracy` | 平均正确率 |
| `avg_time_ratio` | 用时 / 建议时间 |
| `stability` | 波动 |
| `mastery_score` | 综合分 |

## 3. 关键未来预留字段

这些字段现在不一定会全部用到，但强烈建议保留：

- `attempt_no`：非常重要
- `mode`：区分训练环境
- `is_timeout`：速度分析核心
- `viewed_explanation`：区分“会 / 不会”
- `time_spent`：核心数据
- `tag`：知识点 / 题型标记

## 4. 这些数据未来能做什么

### 4.1 能力图谱

- 哪些知识点弱
- 哪些题型慢
- 哪些能力不稳定

### 4.2 AI 教练判断

- 知识问题还是速度问题
- 稳定性问题
- 决策问题

### 4.3 提分路径分析

- 优先补哪里
- 哪些点提分快
- 哪些点暂时不用管

## 5. 一句话总结整个架构

```text
动态考试时间系统 = 数据采集与训练控制层
AI能力图谱系统 = 数据分析与决策层
```
