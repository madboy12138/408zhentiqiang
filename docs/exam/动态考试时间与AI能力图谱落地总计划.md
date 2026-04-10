# 动态考试时间与 AI 能力图谱落地总计划

本文档是当前仓库中“动态考试时间系统 V1”与“AI 能力图谱储备字段”的正式实现口径。

本项目尚未正式上线，因此本次按硬切换实施：

- 动态考试时间 V1 已替代固定 `180` 分钟开卷逻辑
- `POST /api/v1/exams/sessions` 只接收 `mode` 与 `year`
- 后端是模考时长的唯一权威来源
- 旧兼容逻辑、旧请求参数、旧兜底展示不再保留

关联文档：

- [动态考试时间系统 V1-V3 设计方案](动态考试时间系统V1-V3设计方案.md)
- [AI 能力图谱预留数据字段设计](AI能力图谱预留数据字段设计.md)
- [模考主观题 AI 批改链路说明](模考主观题AI批改链路说明.md)

## 1. 一期结论

动态考试时间系统当前只启用 `V1`。

V1 的目标不是做“智能微调”，而是先把整卷训练节奏收束成一个稳定、可解释、可复盘的后端规则：

1. 同年份第几轮训练，决定压时档位
2. 上一轮正确率或完成率不达标时，触发保护机制
3. 本轮采用时长、触发原因、上一轮指标一并写入会话快照
4. 首页、考试页、结果页、历史页统一展示同一份后端结果

## 2. 当前生效规则

### 2.1 标准时长

- 全卷标准时长固定为 `180` 分钟

### 2.2 轮次系数

| 当前轮次 `round_no` | 推荐时长 |
| --- | --- |
| 1 | `180` |
| 2 | `166` |
| 3 | `153` |
| 4 及以上 | `140` |

对应系数：

| 当前轮次 `round_no` | `round_factor` |
| --- | --- |
| 1 | `1.00` |
| 2 | `0.92` |
| 3 | `0.85` |
| 4 及以上 | `0.78` |

### 2.3 保护机制

若上一轮满足以下任一条件，则本轮不压时，直接恢复 `180` 分钟：

- `final_accuracy < 60`
- `completion_rate < 70`

### 2.4 指标口径

| 指标 | 当前口径 |
| --- | --- |
| `round_no` | 同用户、同年份、已结束会话数 `+ 1` |
| `used_minutes` | `started_at -> submitted_at` 的有效分钟数 |
| `completion_rate` | 已作答题数 / 全卷题数 × 100，保留 1 位小数 |
| `final_accuracy` | `final_total_score / final_total_possible × 100`，保留 1 位小数 |
| `speed_ratio` | `used_minutes / duration_minutes`，保留 2 位小数 |

“已作答题数”口径：

- 客观题：`selected_option` 非空
- 主观题：`subjective_answer` 非空，或 `subjective_answer_attachment.url` 非空

## 3. 数据模型

`exam_sessions` 当前作为整卷训练真相表，V1 直接在该表扩展时长与快照字段：

| 字段 | 含义 |
| --- | --- |
| `duration_minutes` | 本场实际分配时长 |
| `standard_duration_minutes` | 标准时长，当前固定 `180` |
| `round_no` | 当前为该年份第几轮整卷训练 |
| `duration_source` | 当前固定为 `dynamic_v1` |
| `duration_version` | 当前固定为 `v1` |
| `duration_snapshot` | 本轮推荐依据与解释快照 |
| `previous_session_id` | 上一轮同年份会话 |
| `completion_rate_snapshot` | 本场交卷时的完成率快照 |
| `final_accuracy_snapshot` | 本场最终总分正确率快照 |
| `speed_ratio_snapshot` | 本场节奏快照 |

## 4. 快照结构

`duration_snapshot` 当前固定写入以下结构：

```json
{
  "reasonSummary": "你已完成 2 轮训练，上一轮正确率和完成率达标，本轮进入第 3 轮压时。",
  "reasonCodes": ["ROUND_3"],
  "roundNo": 3,
  "standardDurationMinutes": 180,
  "recommendedDurationMinutes": 153,
  "protectionTriggered": false,
  "roundFactor": 0.85,
  "basedOnSessionId": 123,
  "basedOnMetrics": {
    "finalAccuracy": 78.6,
    "completionRate": 95.7,
    "usedMinutes": 141,
    "speedRatio": 0.78
  }
}
```

一期不保留以下字段：

- `performanceFactor`
- `microAdjustFactor`
- 任意 `V2 / V3` 占位字段
- 任意手工覆盖来源字段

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
    "durationVersion": "v1",
    "reasonSummary": "你已完成 2 轮训练，上一轮正确率和完成率达标，本轮进入第 3 轮压时。",
    "protectionTriggered": false,
    "snapshot": {
      "roundNo": 3
    }
  }
}
```

说明：

- 当前年份无历史时也返回首轮推荐
- 首页不需要单独请求推荐接口

### 5.3 会话序列化

所有 `session` payload 统一增加：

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
- 是否触发保护机制

当 `protectionTriggered=true` 时，页面文案直接表达“本轮不压时”。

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

旧的“历史记录未保留动态推荐信息”文案已经删除。

## 7. 主观题与下一轮推荐的关系

V1 依赖“上一轮结果已定稿”这一前提。

因此当前链路是：

1. 交卷时写入 `completion_rate_snapshot` 与 `speed_ratio_snapshot`
2. 主观题 AI 批改完成后写入 `final_accuracy_snapshot`
3. 同年份下一轮开始前，系统要求上一轮已完成批改且已复盘
4. 新一轮推荐直接读取上一轮快照，不做兼容补算

## 8. AI 能力图谱的当前储备

本次 V1 没有正式上线 `user_exam_profile` 或 `user_ability_profile`，但已经为后续演进保留了整卷层核心事实：

- 标准时长
- 实际分配时长
- 轮次
- 完成率
- 最终正确率
- 节奏比
- 上一轮引用关系
- 可解释快照

这些字段是后续能力画像、训练节奏解释、V2/V3 微调的基础真相源。

## 9. 非目标

当前版本明确不做：

- `V2` 整卷表现系数修正
- `V3` 题型/知识点微调
- 手工覆盖时长
- 独立推荐接口
- 历史旧数据兼容与回填
- 旧参数 `durationMinutes` 兼容
- 旧文案兜底

## 10. 实施结果

当前仓库已经完成以下落地：

1. 后端模型、序列化、统计与建会话链路改为动态时长 V1
2. 前端首页、考试页、结果页、历史页接入新字段
3. 测试覆盖首轮推荐、二三四轮压时、保护机制回退、接口契约收紧
4. Alembic 基线更新为新的 `exam_sessions` 结构

后续如继续推进，请以“在当前 V1 真相上增量演进”为原则，而不是回到旧的固定时长实现。
