# 动态考试时间与 AI 能力图谱落地总计划

本文档是“动态考试时间系统”与“AI 能力图谱”在当前仓库中的一期实施主文档。

文档定位：

- 面向产品、后端、前端共同阅读
- 以 `V1 可落地上线` 为一期范围
- `V2 / V3` 仅保留为后续阶段，不混入一期执行面
- 对一期内的字段、接口、口径、页面行为做最终决策，不给实现方留下二次决策空间

背景评估与后续储备请参考：

- [动态考试时间系统V1-V3设计方案](动态考试时间系统V1-V3设计方案.md)
- [AI能力图谱预留数据字段设计](AI能力图谱预留数据字段设计.md)
- [模考主观题AI批改链路说明](模考主观题AI批改链路说明.md)

## 1. 背景与目标

当前仓库已经具备模考主链路、主观题 AI 批改链路、模考首页统计和整卷历史记录，但“动态考试时间”与“AI 能力图谱”仍停留在评估与方向层，缺少一份统一的实施主稿。

本计划书的目标是：

1. 把一期范围锁定为 `V1 动态考试时间可上线`
2. 明确后端、前端、数据层在一期分别要改什么
3. 让产品、后端、前端看到的是同一版一期边界
4. 给 `V2 / V3` 保留清晰入口，但不影响一期交付

本计划书的优先级高于相关评估文档；若内容冲突，以本计划书为准。

## 2. 一期范围与非目标

### 2.1 一期范围

一期只做 `V1`，并明确包含以下内容：

- 后端成为模考时长的唯一计算来源
- 模考建会话时按“年份历史轮次 + 保护机制”计算推荐时长
- `exam_sessions` 落动态时长相关快照字段
- 模考首页显示当前年份推荐时长、轮次和解释文案
- 开卷后考试页显示本场实际分配时长
- 历史记录页与结果页可回看本场采用时长与基础解释信息

### 2.2 一期非目标

一期明确不做：

- `V2` 整卷表现修正正式上线
- `V3` 题型 / 知识点微调
- 统一题级事实表落库
- `user_exam_profile / user_ability_profile` 正式建表
- 基于主观题能力证据的动态压时
- 手工覆盖模考时长
- 知识点级时长解释 UI
- AI 教练文案生成

## 3. 当前依赖现状

一期方案基于当前仓库已有能力推进，不从零重做：

| 现状能力 | 当前实现 |
| --- | --- |
| 模考会话模型 | `exam_sessions / exam_session_items / exam_session_answers` |
| 创建模考 | `POST /api/v1/exams/sessions` |
| 模考首页统计 | `GET /api/v1/exams/stats/yearly` |
| 历史记录 | `GET /api/v1/exams/history` |
| 结果页 | `GET /api/v1/exams/sessions/{id}/result` |
| 考试页会话详情 | `GET /api/v1/exams/sessions/{id}` |
| 同年份下一轮准入控制 | 上一轮 `finalScoreReady=true` 且 `reviewed_at` 不为空 |
| 主观题最终得分计算 | 依赖异步 AI 批改完成 |

当前已经存在的关键业务事实：

- 标准整卷时间默认是 `180` 分钟
- 系统已阻止同一用户同时开启多场模考
- 系统已要求同年份上一轮必须完成主观题判分并复盘，才能开启下一轮

这意味着一期可以直接利用“上一轮已完成且可读”的前提来计算 `V1` 推荐时长。

## 4. 一期最终方案

### 4.1 控制原则

一期采用以下最终决策：

- 动态时长由后端统一计算，前端不再作为权威来源
- 一期不新增独立推荐接口，直接扩展 `GET /api/v1/exams/stats/yearly`
- 一期不支持手工覆盖模考时长
- 一期不设置额外最小 / 最大边界，只按 `V1` 系数计算
- 一期动态时长按“四舍五入到整数分钟”取整

### 4.2 指标口径

一期统一采用以下指标定义：

| 指标 | 一期最终口径 |
| --- | --- |
| `standard_duration_minutes` | 固定为 `180` |
| `round_no` | 同用户、同年份、已结束模考场次数 `+ 1` |
| `used_minutes` | `started_at -> submitted_at` 的实际用时，沿用现有 `calculate_used_minutes(...)` |
| `completion_rate` | 已作答题数 / 全卷题数 × 100，保留 1 位小数 |
| `final_accuracy` | `final_total_score / final_total_possible × 100`，保留 1 位小数 |
| `speed_ratio` | `used_minutes / assigned_duration_minutes`，保留 2 位小数 |

一期“已作答题数”口径写死为：

- 客观题：`selected_option` 非空
- 主观题：`subjective_answer` 非空，或 `subjective_answer_attachment.url` 非空

一期“上一轮会话”口径写死为：

- 同用户、同年份、状态为已结束
- 按 `submitted_at DESC, id DESC` 取最近一场
- 若最近一场未满足当前系统准入条件，仍由现有准入逻辑阻止新一轮开始，不做额外绕过

### 4.3 V1 规则

一期 `V1` 规则写死如下：

标准时间：

`standard_duration_minutes = 180`

轮次系数：

| `round_no` | 系数 |
| --- | --- |
| 1 | `1.00` |
| 2 | `0.92` |
| 3 | `0.85` |
| >= 4 | `0.78` |

保护机制：

- 若上一轮 `final_accuracy < 60%`
- 或上一轮 `completion_rate < 70%`
- 则本轮回退到 `1.00`

最终公式：

`assigned_duration_minutes = round(180 × round_factor)`

一期示例结果：

| 场景 | 结果 |
| --- | --- |
| 第 1 次开卷 | `180` |
| 第 2 次且保护机制未触发 | `166` |
| 第 3 次且保护机制未触发 | `153` |
| 第 4 次及以上且保护机制未触发 | `140` |
| 任一轮次但保护机制触发 | `180` |

### 4.4 一期快照结构

一期会在 `exam_sessions.duration_snapshot` 中写入结构化快照，字段口径锁定如下：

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

一期内：

- `performanceFactor` 不写入
- `microAdjustFactor` 不写入
- 不保留 `V2 / V3` 占位字段

## 5. 数据与接口变更

### 5.1 `exam_sessions` 字段变更

一期字段变更统一锁定为扩展 `exam_sessions`，不新增画像表。

| 字段 | 类型 | 必填 | 写入时机 | 只读 | 前端是否依赖 |
| --- | --- | --- | --- | --- | --- |
| `standard_duration_minutes` | `Integer` | 是 | 建会话时 | 是 | 是 |
| `round_no` | `Integer` | 是 | 建会话时 | 是 | 是 |
| `duration_source` | `String(32)` | 是 | 建会话时 | 是 | 是 |
| `duration_version` | `String(16)` | 是 | 建会话时 | 是 | 是 |
| `duration_snapshot` | `JSON` | 是 | 建会话时 | 是 | 是 |
| `previous_session_id` | `Integer nullable` | 否 | 建会话时 | 是 | 否 |
| `completion_rate_snapshot` | `Float` | 否 | 交卷时 | 是 | 否 |
| `final_accuracy_snapshot` | `Float` | 否 | 主观题最终判分完成后 | 是 | 否 |
| `speed_ratio_snapshot` | `Float` | 否 | 交卷时 | 是 | 否 |

一期字段默认值写死如下：

- `standard_duration_minutes = 180`
- `duration_source = "dynamic_v1"`
- `duration_version = "v1"`
- `duration_snapshot = {}`

### 5.2 旧数据与兼容策略

一期兼容策略写死如下：

- 历史旧会话没有新增字段时，前端按“无动态时长信息”展示，不做伪回填
- 新一轮推荐计算时，优先读上一轮快照字段
- 如果上一轮快照字段为空，但上一轮 `finalScoreReady=true`，允许在服务层用现有会话事实实时补算
- 一期不做批量历史数据迁移回填脚本

### 5.3 接口变更

一期接口方案统一锁定如下。

#### 5.3.1 `GET /api/v1/exams/stats/yearly`

不新增独立推荐接口，直接扩展现有年度统计接口。

每个 `years[]` 项新增：

```json
{
  "durationRecommendation": {
    "standardDurationMinutes": 180,
    "recommendedDurationMinutes": 153,
    "durationVersion": "v1",
    "reasonSummary": "你已完成 2 轮训练，上一轮正确率和完成率达标，本轮进入第 3 轮压时。",
    "protectionTriggered": false,
    "snapshot": {}
  }
}
```

一期额外要求：

- `durationRecommendation` 必须始终返回
- 首轮场景也必须返回推荐结果
- 当前年份无历史记录时，推荐值为 `180`

#### 5.3.2 `POST /api/v1/exams/sessions`

一期保持现有路径不变。

请求体最终决策：

- 前端只传 `mode` 和 `year`
- 即使请求体仍带 `durationMinutes`，后端也忽略该值
- 一期不支持手工覆盖时长

会话创建时由后端调用统一推荐服务，计算并写入：

- `duration_minutes`
- `standard_duration_minutes`
- `round_no`
- `duration_source`
- `duration_version`
- `duration_snapshot`
- `previous_session_id`

#### 5.3.3 所有 `session` 序列化返回

凡是返回 `session` 的接口，一期统一补齐以下只读字段：

- `standardDurationMinutes`
- `roundNo`
- `durationSource`
- `durationVersion`
- `durationSnapshot`

适用范围：

- 当前会话
- 会话详情
- 历史记录
- 结果页
- 复盘页

## 6. 页面与交互变更

### 6.1 模考首页

一期首页改动写死如下：

- 在年份卡片或主推荐区显示 `recommendedDurationMinutes`
- 显示“当前为第几轮训练”
- 显示 `reasonSummary`
- 若 `protectionTriggered=true`，文案明确写“本轮不压时”

一期首页不做：

- 知识点级解释
- 题型级解释
- AI 教练话术

### 6.2 开卷动作

一期开卷行为写死如下：

- 点击开始后，前端不再传固定 `180`
- 前端直接调用建会话接口
- 以后端返回的 `session.durationMinutes` 作为本场实际时长

### 6.3 考试页

一期考试页显示写死如下：

- 显示本场实际分配时长 `durationMinutes`
- 显示标准时长 `standardDurationMinutes`
- 可选展示形态为 `180 -> 166 分钟`

一期不要求考试页显示详细规则拆解。

### 6.4 结果页与历史记录页

一期结果页和历史记录页写死如下：

- 能看到本场采用的动态时长
- 能看到基础解释信息
- 历史旧场次无快照时，显示为“标准时长 / 历史记录未保留动态推荐信息”

## 7. 实施步骤

### 7.1 后端

1. 为 `exam_sessions` 增加一期字段并补迁移
2. 新增统一推荐服务，负责：
   - 计算 `round_no`
   - 读取上一轮会话
   - 计算 `completion_rate / final_accuracy / speed_ratio`
   - 生成推荐结果和 `duration_snapshot`
3. 改造建会话流程，使后端写入动态时长快照
4. 改造交卷与主观题判分完成后的快照字段更新逻辑
5. 扩展 `stats/yearly` 和各类 `session` 序列化返回

### 7.2 前端

1. 模考首页接入 `durationRecommendation`
2. 前端移除固定 `180` 作为开卷权威值
3. 考试页展示本场实际时长与标准时长
4. 历史记录页和结果页展示时长与基础解释

### 7.3 文档

1. 本计划书作为一期实施主文档
2. 评估文档保留，但明确降级为依据文档
3. 文档总入口以本计划书为首要入口

## 8. 验收标准

### 8.1 后端验收

至少满足以下场景：

1. 同年份首轮开卷，推荐时长为 `180`
2. 上一轮达标时，第 2 轮推荐 `166`
3. 上一轮达标时，第 3 轮推荐 `153`
4. 上一轮达标时，第 4 轮及以上推荐 `140`
5. 上一轮 `final_accuracy < 60%` 时，本轮回退 `180`
6. 上一轮 `completion_rate < 70%` 时，本轮回退 `180`
7. `POST /sessions` 即使传入 `durationMinutes`，也不影响最终会话时长
8. `GET /stats/yearly` 能返回每个年份的 `durationRecommendation`
9. 各类 `session` 返回都包含新增只读字段

### 8.2 前端验收

至少满足以下场景：

1. 模考首页可见当前年份推荐时长
2. 模考首页可见轮次与解释文案
3. 点击开始后，以后端返回时长进入考试页
4. 考试页可见本场实际时长
5. 结果页可见本场采用时长与基础解释
6. 历史记录页可回看本场采用时长与基础解释

### 8.3 文档验收

这份计划书完成后，应满足：

- 能明确回答“一期做什么、不做什么”
- 后端无需再决定动态时长由谁计算
- 前端无需再决定首页展示哪些推荐信息
- 文档中所有一期字段、接口、口径、页面行为均为最终决策语气
- `V2 / V3` 被明确降级为后续阶段，不与一期任务混写

## 9. 二期三期路线

### 9.1 V2

启动前提：

- `final_accuracy / completion_rate / speed_ratio` 口径稳定沉淀
- 一期 V1 已完成验证并获得用户接受度反馈

目标：

- 在轮次系数基础上增加整卷表现修正
- 引入整卷速度与完成质量的联合判断

### 9.2 V3

启动前提：

- 补齐题级时间事实
- 冻结题目快照字段
- 建立能力证据抽取与画像缓存

目标：

- 将知识点 / 题型 / 主观题能力证据引入动态时长微调
- 形成与 AI 能力图谱联动的个性化压时体系

## 10. 风险与依赖

一期主要风险与依赖写死如下：

- `final_accuracy_snapshot` 依赖主观题最终判分完成
  - 因当前系统已阻止上一轮未完成判分时开启下一轮，这一依赖可接受
- 历史旧数据没有新增字段
  - 一期通过“实时补算 + 新场次落快照”兼容，不做历史批量回填
- `completion_rate` 口径必须在前后端保持一致
  - 一期以本计划书定义为唯一口径
- 首页推荐信息与建会话结果必须来自同一套后端服务
  - 禁止前端自行重算

一句话总结一期交付：

```text
一期只把 V1 做成可上线能力：
后端统一推荐，前端统一展示，会话统一留痕。
```
