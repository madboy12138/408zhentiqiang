# 动态考试时间与 AI 能力图谱落地总计划

本文档是当前仓库中“动态考试时间系统 V2”与“AI 能力图谱储备字段”的正式实现口径。

本项目尚未正式上线，因此本次按硬切换实施：

- 动态考试时间当前正式启用 `V2`
- `POST /api/v1/exams/sessions` 只接收 `mode` 与 `year`
- 后端是模考时长的唯一权威来源
- 旧兼容逻辑、旧请求参数、旧兜底展示不再保留
- 历史 `V1` 会话保留原快照，新建会话写入 `V2`

关联文档：

- [动态考试时间系统 V1-V3 设计方案](动态考试时间系统V1-V3设计方案.md)
- [AI 能力图谱预留数据字段设计](AI能力图谱预留数据字段设计.md)
- [模考主观题 AI 批改链路说明](模考主观题AI批改链路说明.md)

## 1. 当前结论

动态考试时间系统当前启用 `V2`。

`V2` 不是逐题智能调参，而是在 `V1` 轮次压时的基础上，引入整卷表现系数，让推荐结果继续保持：

1. 可解释
2. 低心智负担
3. 可复盘
4. 能直接复用到首页、考试页、结果页、历史页

## 2. 当前生效规则

### 2.1 标准时长

- 全卷标准时长固定为 `180` 分钟

### 2.2 轮次系数

| 当前轮次 `round_no` | 推荐时长基线 | `round_factor` |
| --- | --- | --- |
| 1 | `180` | `1.00` |
| 2 | `166` | `0.92` |
| 3 | `153` | `0.85` |
| 4 及以上 | `140` | `0.78` |

### 2.3 表现系数

上一轮整卷表现固定按以下优先级判断：

| 条件 | `performance_factor` | `performance_level` |
| --- | --- | --- |
| `final_accuracy < 70` 或 `completion_rate < 80` | `1.05` | `weak` |
| `final_accuracy >= 85` 且 `completion_rate >= 95` | `0.95` | `strong` |
| 其余情况 | `1.00` | `neutral` |

字段口径说明：

- `durationRecommendation.protectionTriggered` 仍保留
- 在 `V2` 中，`true` 表示“低表现触发放宽”，不再表示“恢复标准 180 分钟”

### 2.4 推荐公式

```text
动态时间 = 标准时间 × 轮次系数 × 表现系数
```

示例：

- 标准时间：`180`
- 第 3 轮：`0.85`
- 上一轮表现中性：`1.00`
- 推荐时长：`180 × 0.85 × 1.00 = 153`

### 2.5 指标口径

| 指标 | 当前口径 |
| --- | --- |
| `round_no` | 同用户、同年份、已结束会话数 `+ 1` |
| `used_minutes` | `started_at -> submitted_at` 的有效分钟数 |
| `completion_rate` | 已作答题数 / 全卷题数 × 100，保留 1 位小数 |
| `final_accuracy` | `final_total_score / final_total_possible × 100`，保留 1 位小数 |
| `speed_ratio` | `used_minutes / duration_minutes`，保留 2 位小数 |
| `recent_average_used_minutes` | 同用户、同年份最近 `3` 个已结束会话的 `used_minutes` 平均值，保留 1 位小数 |

“已作答题数”口径：

- 客观题：`selected_option` 非空
- 主观题：`subjective_answer` 非空，或 `subjective_answer_attachment.url` 非空

## 3. 数据模型

`exam_sessions` 仍然是整卷训练真相表，`V2` 不新增字段，只升级写入口径：

| 字段 | 含义 |
| --- | --- |
| `duration_minutes` | 本场实际分配时长 |
| `standard_duration_minutes` | 标准时长，当前固定 `180` |
| `round_no` | 当前为该年份第几轮整卷训练 |
| `duration_source` | 当前固定为 `dynamic_v2` |
| `duration_version` | 当前固定为 `v2` |
| `duration_snapshot` | 本轮推荐依据与解释快照 |
| `previous_session_id` | 上一轮同年份会话 |
| `completion_rate_snapshot` | 本场交卷时的完成率快照 |
| `final_accuracy_snapshot` | 本场最终总分正确率快照 |
| `speed_ratio_snapshot` | 本场节奏快照 |

## 4. 快照结构

`duration_snapshot` 当前固定写入以下结构：

```json
{
  "reasonSummary": "你已完成 2 轮训练，上一轮表现稳定，本轮按第 3 轮节奏训练。",
  "reasonCodes": ["ROUND_3", "PERFORMANCE_NEUTRAL"],
  "roundNo": 3,
  "standardDurationMinutes": 180,
  "recommendedDurationMinutes": 153,
  "protectionTriggered": false,
  "roundFactor": 0.85,
  "performanceFactor": 1.0,
  "performanceLevel": "neutral",
  "basedOnSessionId": 123,
  "basedOnMetrics": {
    "finalAccuracy": 80.0,
    "completionRate": 95.0,
    "usedMinutes": 141,
    "speedRatio": 0.78
  },
  "recentMetrics": {
    "averageUsedMinutes": 136.0,
    "sampleSize": 3
  }
}
```

当前不保留：

- 逐题级动态时长微调
- 手工覆盖来源字段
- 独立的推荐结果表

## 5. 接口口径

### 5.1 创建模考

接口：`POST /api/v1/exams/sessions`

请求体：

```json
{
  "mode": "year_full",
  "year": 2025
}
```

说明：

- 不再接收 `durationMinutes`
- 后端在创建会话时直接计算本轮推荐时长
- 本场采用时长立即写入 `exam_sessions`

### 5.2 年度统计

接口：`GET /api/v1/exams/stats/yearly`

每个 `years[]` 项固定返回 `durationRecommendation`：

```json
{
  "year": 2025,
  "attemptCount": 2,
  "durationRecommendation": {
    "standardDurationMinutes": 180,
    "recommendedDurationMinutes": 153,
    "durationVersion": "v2",
    "reasonSummary": "你已完成 2 轮训练，上一轮表现稳定，本轮按第 3 轮节奏训练。",
    "protectionTriggered": false,
    "snapshot": {
      "roundNo": 3,
      "performanceFactor": 1.0,
      "performanceLevel": "neutral",
      "recentMetrics": {
        "averageUsedMinutes": 136.0,
        "sampleSize": 3
      }
    }
  }
}
```

说明：

- 当前年份无历史时也返回首轮推荐
- 首页不需要单独请求推荐接口

### 5.3 会话序列化

所有 `session` payload 统一复用：

- `standardDurationMinutes`
- `roundNo`
- `durationSource`
- `durationVersion`
- `durationSnapshot`

这组字段已经在以下场景复用：

- 当前会话
- 会话详情
- 考试结果
- 历史记录
- 复盘页会话信息

## 6. 页面行为

### 6.1 模考首页

首页当前展示：

- 当前年份推荐时长
- 当前为第几轮训练
- `reasonSummary`
- 表现偏弱时的小幅放宽提示

当 `performanceLevel=weak` 时，页面文案表达“本轮小幅放宽时间”，不再使用“本轮不压时”。

### 6.2 考试页

考试页倒计时只使用服务端返回的 `session.durationMinutes`。

页头同时展示：

- 本场训练时长
- 标准时长
- 原因摘要

### 6.3 结果页与历史页

结果页与历史记录页统一展示：

- 本场实际时长
- 标准时长
- 动态时长原因摘要

前端不在本地重算动态时间，只展示服务端快照。

## 7. 主观题与下一轮推荐的关系

`V2` 仍依赖“上一轮结果已定稿”这一前提。

因此当前链路是：

1. 交卷时写入 `completion_rate_snapshot` 与 `speed_ratio_snapshot`
2. 主观题 AI 批改完成后写入 `final_accuracy_snapshot`
3. 同年份下一轮开始前，系统要求上一轮已完成批改且已复盘
4. 新一轮推荐直接读取上一轮快照与最近 3 轮结束记录，不做兼容补算

## 8. AI 能力图谱的当前储备

当前仓库已经为整卷画像保留了稳定事实层：

- 标准时长
- 实际分配时长
- 轮次
- 完成率
- 最终正确率
- 节奏比
- 最近 3 轮平均总用时
- 上一轮引用关系
- 可解释快照

这些字段已经足够支撑：

- 首页训练建议
- 结果页时长解释
- 年份级节奏分析
- 后续 `V3` 的更细粒度微调

## 9. 非目标

当前版本明确不做：

- `V3` 题型 / 知识点微调
- 手工覆盖时长
- 独立推荐接口
- 历史旧数据回填
- 旧参数 `durationMinutes` 兼容层
- 旧文案兜底

## 10. 实施结果

当前仓库已经完成以下落地：

1. 后端建会话与年度推荐升级为 `V2`
2. 推荐公式从单轮次规则升级为“轮次系数 × 表现系数”
3. 首页、考试页、结果页、历史页继续复用同一份服务端快照
4. 测试覆盖首轮、中性、强表现、弱表现、最近 3 轮平均总用时
5. 数据结构保持不变，无需新增迁移

后续继续推进时，请以“在当前 `exam_sessions` 真相上增量演进”为原则，而不是回到固定时长实现。
