# 模考主观题 AI 批改链路说明（2026-04）

本文档说明当前“真题模考”中的主观题 AI 批改链路。

适用范围：

- 模考进行中
- 模考结果页
- 模考复盘页
- 管理端主观题评分依据发布

不包含：

- 题库练习态主观题自动批改
- 错题本中的主观题自动批改
- 主观题自动进错题本

## 1. 当前结论

当前模考主观题已经具备完整的 AI 批改闭环：

1. 管理端为主观题生成并发布正式 `gradingRubric`
2. 模考交卷后为主观题准备批改状态
3. 结果页或复盘页首次读取已结束会话时，后端会触发异步批改
4. 批改结果会回写到 `ExamSessionAnswer`
5. 结果页和复盘页根据批改状态、分数和总结自动刷新展示
6. 当全部主观题批改完成且没有失败项时，`finalScoreReady=true`，总分包含主观题得分

## 2. 关键数据落点

### 2.1 题目侧

主观题评分依据挂在题目本身：

- `Question.grading_rubric`
- `Question.grading_rubric_draft`

其中：

- `grading_rubric_draft` 是 AI 生成后的草稿
- `grading_rubric` 是正式发布后的评分依据
- 模考自动批改只依赖正式发布的 `grading_rubric`

相关文件：

- [admin_authoring.py](d:/StudyProgram/408zhentiqiang/apps/api/app/api/v1/endpoints/admin_authoring.py)
- [subjective_grading_service.py](d:/StudyProgram/408zhentiqiang/apps/api/app/services/subjective_grading_service.py)

### 2.2 会话作答侧

主观题批改结果落在 `ExamSessionAnswer` 上，核心字段包括：

- `subjective_answer`
- `subjective_grading_status`
- `subjective_grading_summary`
- `subjective_grading_result`
- `subjective_graded_at`
- `subjective_grading_error`
- `score_awarded`

状态集合定义见：

- [subjective_grading_service.py](d:/StudyProgram/408zhentiqiang/apps/api/app/services/subjective_grading_service.py#L17)

## 3. 评分依据来源

管理端支持为主观题生成评分依据草稿：

- 接口：`POST /admin-authoring/generate-grading-rubric`
- 服务：`generate_grading_rubric(...)`

当前流程是：

1. 管理员录入主观题题干、答案、解析
2. 管理端调用 AI 生成 `gradingRubricDraft`
3. 管理员审核草稿
4. 草稿发布为正式 `gradingRubric`
5. 模考批改阶段只消费正式 `gradingRubric`

这意味着：

- 没有正式 rubric 的主观题，模考中不会成功自动判分
- 草稿存在但未发布，不等于批改链路可用

相关文件：

- [admin_authoring.py](d:/StudyProgram/408zhentiqiang/apps/api/app/api/v1/endpoints/admin_authoring.py#L217)
- [grading_rubric_generation.py](d:/StudyProgram/408zhentiqiang/apps/api/app/services/grading_rubric_generation.py)

## 4. 交卷后的状态初始化

模考交卷入口在：

- [lifecycle.py](d:/StudyProgram/408zhentiqiang/apps/api/app/services/exams/lifecycle.py#L15)

`finalize_session(...)` 会做两件事：

1. 先完成客观题判分，写入 `is_correct` 和客观题 `score_awarded`
2. 再调用 `prepare_subjective_grading_for_session(...)` 为主观题创建或重置批改状态

主观题在这一阶段会被统一标成 `pending`：

- 通过 `mark_answer_as_subjective_pending(...)`
- 清空旧的 summary / result / error / graded_at

注意：

- 交卷时不会同步等待 AI 批改完成
- 主观题批改是异步执行的

## 5. 何时真正启动 AI 批改

当前后端不是在交卷瞬间直接阻塞式批改，而是在读取已结束会话结果时触发。

入口：

- [exam_review_service.py](d:/StudyProgram/408zhentiqiang/apps/api/app/services/exam_review_service.py#L199)
- [exam_review_service.py](d:/StudyProgram/408zhentiqiang/apps/api/app/services/exam_review_service.py#L207)

逻辑：

1. 用户打开结果页或复盘页
2. 后端执行 `session_needs_subjective_grading(...)`
3. 如果存在主观题状态为 `not_applicable / pending / processing`
4. 调用 `queue_subjective_grading_for_session(session.id)`

这里有一个去重机制：

- `_running_session_ids` 记录正在批改的 session
- 同一场考试不会重复并发启动多个批改线程

相关文件：

- [subjective_grading_service.py](d:/StudyProgram/408zhentiqiang/apps/api/app/services/subjective_grading_service.py#L458)

## 6. 单题批改状态流转

单题批改核心逻辑在：

- [subjective_grading_service.py](d:/StudyProgram/408zhentiqiang/apps/api/app/services/subjective_grading_service.py#L359)

### 6.1 `pending`

表示：

- 题目已进入待批改队列
- 但尚未开始实际调用模型

来源：

- 交卷后的统一初始化

### 6.2 `processing`

表示：

- 已开始调用模型
- 正在等待或整理模型判分结果

来源：

- `_grade_single_subjective_answer(...)` 内真正发起模型调用之前

系统会在进入 `processing` 后立刻发一次 `session_updated` 事件，方便结果页刷新。

### 6.3 `graded`

表示：

- 模型判分完成
- 结果已经通过后处理并写回数据库

写回内容包括：

- `subjective_grading_summary`
- `subjective_grading_result`
- `score_awarded`
- `subjective_graded_at`

特殊情况：

- 如果学生未作答，也会直接落成 `graded`
- 此时分数为 `0`
- `overallFeedback` 会写成“未作答，主观题记 0 分”

### 6.4 `failed`

表示：

- 本题本轮自动判分失败

典型原因：

- 没有正式评分依据
- 模型接口异常
- 模型返回非法 JSON
- 结果归一化失败

失败后会写入：

- `subjective_grading_summary`
- `subjective_grading_error`
- `subjective_graded_at`

当前不会自动重试。

## 7. 模型调用与结果归一化

模型调用入口：

- [subjective_grading_service.py](d:/StudyProgram/408zhentiqiang/apps/api/app/services/subjective_grading_service.py#L129)

当前行为：

- 读取 `settings.subjective_grading_*` 配置
- 构造 system prompt 和 user prompt
- 要求模型只返回 JSON

模型原始结果不会直接透传给前端，而是先经过 `coerce_grading_output(...)` 二次约束：

- 按 rubric 中的 `subQuestions` 对齐
- 单项分数不能超过 `maxScore`
- 总分不能超过 rubric 总分
- 文本长度会被裁剪
- 无法对齐的多余字段会被丢弃

这一步的作用是：

- 降低模型“格式跑偏”对前端的影响
- 保证总分、分项分和 rubric 一致

相关文件：

- [subjective_grading_service.py](d:/StudyProgram/408zhentiqiang/apps/api/app/services/subjective_grading_service.py#L183)

## 8. 结果页 payload 如何构造

结果页 payload 在：

- [exam_review_service.py](d:/StudyProgram/408zhentiqiang/apps/api/app/services/exam_review_service.py#L68)

后端会产出：

- `subjectiveItems`
- `summary.subjectivePendingCount`
- `summary.subjectiveQueuedCount`
- `summary.subjectiveProcessingCount`
- `summary.subjectiveFailedCount`
- `summary.subjectiveGradedCount`
- `session.subjectiveAwardedScore`
- `session.subjectiveTotalScore`
- `session.finalTotalScore`
- `session.finalTotalPossible`
- `session.finalScoreReady`

关键口径：

- `finalScoreReady = true`
  - 仅当没有 `pending / processing / failed`
- `finalTotalScore`
  - 客观题得分 + 主观题已判得分
- `finalTotalPossible`
  - 客观题满分 + 主观题总分

也就是说：

- 只要还有主观题在批改中或失败，总分就不视为最终完成

## 9. 复盘页 payload 如何构造

复盘项序列化见：

- [exam_serializers.py](d:/StudyProgram/408zhentiqiang/apps/api/app/services/exam_serializers.py#L166)

主观题复盘项会带上：

- `subjectiveAnswer`
- `scoreAwarded`
- `subjectiveGradingStatus`
- `subjectiveGradingSummary`
- `subjectiveGradingResult`
- `subjectiveGradedAt`
- `subjectiveGradingError`
- `referenceAnswer`
- `gradingRubric`

但当前前端复盘页主要消费的是：

- 作答文本
- 参考答案
- 批改状态
- 得分

`subjectiveGradingResult` 虽然已返回，但目前还没有在复盘页深度渲染成“逐评分点讲评 UI”。

## 10. 前端如何展示这些状态

### 10.1 归一化层

前端会先把后端字段归一化到统一结构：

- [examNormalizer.js](d:/StudyProgram/408zhentiqiang/apps/web/src/normalizers/examNormalizer.js)

重点字段：

- `gradingStatus`
- `gradingSummary`
- `gradingError`
- `gradingResult`
- `scoreAwarded`
- `finalScoreReady`

### 10.2 结果页

结果页展示模型入口：

- [useExamResultPage.js](d:/StudyProgram/408zhentiqiang/apps/web/src/composables/pages/useExamResultPage.js)
- [subjective.js](d:/StudyProgram/408zhentiqiang/apps/web/src/question-types/subjective.js)

结果页会根据主观题状态展示：

- `graded`
  - 展示得分和批改摘要
- `pending / processing`
  - 展示“待判分 / 判分中”
- `failed`
  - 展示“判分失败 / 结果暂未生成”

当存在仍在批改中的主观题时：

- 结果页会通过 `useExamEventStream` 订阅会话事件
- 收到 `session_updated` 后重新拉取结果

### 10.3 复盘页

复盘页展示模型入口：

- [useExamReviewPage.js](d:/StudyProgram/408zhentiqiang/apps/web/src/composables/pages/useExamReviewPage.js)
- [subjective.js](d:/StudyProgram/408zhentiqiang/apps/web/src/question-types/subjective.js#L86)

复盘页当前行为：

- 显示“你的作答”
- 显示“参考答案”
- 头部显示批改状态或得分 chip
- 若存在 `pending / processing`，每 4 秒自动刷新一次复盘数据

注意：

- 结果页用的是 SSE 事件驱动刷新
- 复盘页当前是定时轮询式刷新

## 11. 当前明确的产品边界

虽然模考主观题已经接入 AI 批改，但当前仍然保留这些边界：

- 不把主观题强行压成“正确 / 错误”二值语义
- 不根据主观题得分自动加入错题本
- `wrong_only` 复盘范围下不展示主观题
  - 原因是主观题还没有统一的“自动判错”口径
- 统计口径仍需继续明确
  - 当前结果页总分已含主观题
  - 但年度统计、趋势统计、个人统计是否全量纳入，仍需产品确认

`wrong_only` 过滤逻辑见：

- [exam_review_service.py](d:/StudyProgram/408zhentiqiang/apps/api/app/services/exam_review_service.py#L43)

## 12. 已知限制与后续建议

当前链路已经能用，但还有几处值得继续补强：

1. 缺少一份统一的状态口径文档
2. 批改失败后没有显式重试入口
3. `subjectiveGradingResult` 尚未被前端深度利用
4. 主观题是否进入错题本、年度统计、个人统计还没有最终定案
5. 批改线程当前为进程内 `threading.Thread`
   - 后续若吞吐上来，建议迁移到更稳定的后台任务队列

## 13. 快速定位

- “为什么交卷后没有立刻出主观题结果？”
  - 看 [lifecycle.py](d:/StudyProgram/408zhentiqiang/apps/api/app/services/exams/lifecycle.py) 和 [exam_review_service.py](d:/StudyProgram/408zhentiqiang/apps/api/app/services/exam_review_service.py)
- “为什么某题一直显示失败？”
  - 看 [subjective_grading_service.py](d:/StudyProgram/408zhentiqiang/apps/api/app/services/subjective_grading_service.py)
- “为什么总分还没出来？”
  - 看 [exam_review_service.py](d:/StudyProgram/408zhentiqiang/apps/api/app/services/exam_review_service.py#L178)
- “为什么复盘页没有把主观题放进 wrong_only？”
  - 看 [exam_review_service.py](d:/StudyProgram/408zhentiqiang/apps/api/app/services/exam_review_service.py#L48)
- “为什么前端没有展示逐评分点讲评？”
  - 看 [subjective.js](d:/StudyProgram/408zhentiqiang/apps/web/src/question-types/subjective.js) 和 [useExamReviewPage.js](d:/StudyProgram/408zhentiqiang/apps/web/src/composables/pages/useExamReviewPage.js)
