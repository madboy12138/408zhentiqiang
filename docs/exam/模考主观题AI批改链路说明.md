# 模考主观题 AI 批改链路说明

本文档记录当前仓库中模考主观题 AI 批改链路的实际实现口径，以及它与动态考试时间系统 V2 的关系。

当前实现已经具备多科目底座：AI 判分与评分依据生成会按 `examCode`、考试名称、分区和题型提供考试语境，不再把 408 作为隐式固定前提。

关联文档：

- [动态考试时间与 AI 能力图谱落地总计划](动态考试时间与AI能力图谱落地总计划.md)
- [动态考试时间系统 V1-V3 设计方案](动态考试时间系统V1-V3设计方案.md)

## 1. 链路目标

主观题 AI 批改当前承担三件事：

1. 在交卷后补齐主观题得分
2. 生成结果页与复盘页需要的结构化反馈
3. 为动态考试时间系统写入下一轮需要使用的 `final_accuracy_snapshot`

图片作答遵循严格模考口径：考试中只保存原图，不在现场等待 OCR，也不让用户校对识别稿。交卷后系统使用计时内提交的同一张原图完成 OCR，并以 OCR 文本进入自动判分。

## 2. 当前流程

### 2.1 交卷阶段

当用户提交整卷后：

1. 系统先完成客观题判分
2. 系统为主观题准备答案行与待批改状态
3. 会话写入：
   - `objective_score`
   - `objective_total_score`
   - `completion_rate_snapshot`
   - `speed_ratio_snapshot`
4. 会话状态进入 `submitted` 或 `expired`

此时主观题的最终正确率还没有定稿，因此 `final_accuracy_snapshot` 可能仍为空。

### 2.2 异步批改阶段

异步批改 worker 会逐题执行：

1. 读取主观题评分依据 `grading_rubric`
2. 若无正式评分依据，则标记失败
3. 若学生未作答，则直接记 0 分并完成
4. 若为图片作答，则先读取已提交原图并调用 OCR
5. 若 OCR 成功，则把识别稿作为本场判分输入；若 OCR 失败，则标记失败并保留原图
6. 若有可判分文本，则调用主观题判分模型
7. 生成结构化评分结果并写回 `exam_session_answers`

主观题答案当前支持两种输入：

- 文本作答
- 图片作答原图；交卷后异步生成 OCR 识别稿

## 3. 结果写回

主观题批改结果写回以下字段：

- `subjective_answer_mode`
- `subjective_ocr_text`
- `subjective_ocr_status`
- `subjective_ocr_warnings`
- `subjective_ocr_error`
- `subjective_ocr_processed_at`
- `subjective_grading_status`
- `subjective_grading_summary`
- `subjective_grading_result`
- `subjective_graded_at`
- `subjective_grading_error`
- `score_awarded`

当整场主观题批改完成后，系统会刷新整卷统计快照：

- `completion_rate_snapshot`
- `speed_ratio_snapshot`
- `final_accuracy_snapshot`

其中 `final_accuracy_snapshot` 是动态考试时间 `V2` 判断下一轮表现系数的关键依据之一。

## 4. 与动态考试时间 V2 的关系

动态考试时间 `V2` 当前依赖“上一轮主观题最终分数已经确定”。

因此当前业务约束是：

1. 同年份上一轮若主观题仍在批改中，禁止开始下一轮
2. 同年份上一轮结果已生成但未复盘，仍禁止开始下一轮
3. 只有在上一轮最终结果和复盘都完成后，系统才允许创建下一轮会话
4. 创建下一轮会话时直接读取上一轮的：
   - `completion_rate_snapshot`
   - `final_accuracy_snapshot`
   - `speed_ratio_snapshot`

## 5. 结果页与复盘页口径

结果页当前会展示：

- 客观题结果
- 主观题结果
- 主观题当前批改状态
- 整卷训练时长与动态时长原因摘要

复盘页当前会展示：

- 错题
- 主观题
- 评分摘要
- 结构化评分结果

当用户首次打开复盘页时，会写入 `reviewed_at`，这也是允许开始同年份下一轮训练的必要条件之一。

## 6. 当前边界

当前链路仍有以下边界：

- 主观题判分仍依赖外部模型与评分依据质量
- 题级细粒度能力证据还没有独立事实层
- V2 只读取整卷快照，不读取评分点级别能力结论

这意味着当前版本已经足够支撑整卷层动态时长调节，但还没有进入知识点级、题型级的精细调节阶段。

另外，主观题批改结果目前仍主要服务于模考结果、复盘和动态时长判断，尚未扩展到个人统计、年度统计和错题本策略。
