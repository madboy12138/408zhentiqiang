# 数据模型与映射

> 用统一学习证据支撑计划、检测、复盘和多考试扩展。

> **2026-04-22 Web-first pivot 影响：** `primary_resource_type` 中的 `local_course_pack` **已从 MVP 移除**；`ConnectorEvent` 相关事件中涉及"本地课程包 / Web 学习连接器"的来源在 MVP 内只由手动补录/文件导入触发，Web 学习连接器延后。详见 [../decisions/web_first_pivot.md](../decisions/web_first_pivot.md)。

## 1. 核心关系

```text
Data Connector -> ConnectorEvent
ConnectorEvent + SubjectResourcePlan + ResourceMap / CourseMap -> Evidence Mapper
Evidence Mapper -> LearningActivity / LessonProgress / Note / MistakeRecord
LearningActivity + UserKnowledgeState -> 计划、检测、复盘、下一步任务
```

核心原则：

- `ConnectorEvent` 是数据入口的标准输出，不直接代表掌握。
- `SubjectResourcePlan` 先回答“这门科目主要怎么学”。
- `ResourceMap / CourseMap` 渐进补全资源与章节、知识点、题型、检测任务的关系。
- `LearningActivity` 是 Core 统一理解用户学习行为的核心模型。

## 2. SubjectResourcePlan

用户创建考试目标后，应尽早为每个科目确认主学习资源，避免 Agent 在不知道学习路线的情况下生成计划。

```text
SubjectResourcePlan
id
user_id
learning_plugin_id
subject_adapter_id
subject_name
primary_resource_type: web_course / pdf_handout / question_bank / manual  # local_course_pack 已从 MVP 移除（Web-first pivot）
primary_resource_id
secondary_resources
practice_source
progress_strategy: by_course_chapter / by_textbook_chapter / by_question_module / manual
mapping_status: draft / partially_mapped / mapped
confidence
```

## 3. ResourceMap / CourseMap

`ResourceMap` 解决资源归属，`CourseMap` 解决精细知识映射。两者不要求用户一次填完，应在导入、学习、标记、检测和人工校正中渐进补全。

```text
CourseMap / ResourceMap
id
subject_resource_plan_id
resource_type: video / article / pdf / question / mock_exam / note
resource_id
source_platform
subject
chapter
section
knowledge_points
question_types
recommended_after_activity
mapping_status
mapping_confidence
```

## 4. ConnectorEvent

连接器不直接写业务判断结果，只输出标准事件。

```text
ConnectorEvent
id
user_id
connector_type
connector_instance_id
event_type
source_url
source_title
platform
resource_type
resource_id
occurred_at
captured_at
session_id
payload
privacy_level
user_confirmed
sync_status
```

典型事件：

| **事件类型** | **来源** | **后续映射** |
| --- | --- | --- |
| `video_progress_updated` | Web 学习连接器（MVP 延后；本地课程包已从 MVP 移除）| LessonProgress、LearningActivity。 |
| `reading_progress_updated` | Web 学习连接器 / 文件导入 | LearningActivity。 |
| `highlight_created` | Web 学习连接器 / 笔记工具 | Note、ReviewTask。 |
| `confusion_marked` | 课程学习 Agent / 连接器 | ReviewTask、QuizRequest。 |
| `question_answered` | 题库 / Web 学习连接器 | MistakeRecord、UserKnowledgeState。 |
| `mock_result_detected` | 模考平台 / 手动补录 | ReviewReport、PlanAdjustment。 |
| `manual_entry` | 手动补录 | LearningActivity。 |

## 5. LearningActivity

所有学习行为都应抽象成统一活动。

```text
LearningActivity
id
user_id
learning_plugin_id
subject_adapter_id
subject
module
knowledge_points
activity_type: watch_course / read_textbook / take_notes / recite / practice_questions / mock_exam / review_mistakes / self_explain / daily_review
duration
source
content_summary
user_feedback
evidence_level
mastery_change
next_action
```

## 6. LessonProgress

`LessonProgress` 只描述课程或视频类资源进度，不承担总体掌握判断。

```text
LessonProgress
user_id
lesson_id
learning_plugin_id
subject_adapter_id
first_started_at
last_watched_at
total_active_seconds
effective_watched_seconds
completion_rate
rewatch_ranges
skipped_ranges
marked_confusions
post_quiz_score
mastery_status
```

## 7. UserKnowledgeState

掌握度由多类证据共同更新，不由单个连接器直接判断。

```text
UserKnowledgeState
user_id
learning_plugin_id
subject_adapter_id
subject
knowledge_point
exposure_count
practice_count
correct_rate
last_studied_at
last_practiced_at
self_rating
mastery_level
confidence
weakness_reason
next_review_at
```

## 8. Evidence Mapping

```text
EvidenceMapping
connector_event_id
subject_resource_plan_id
course_map_id
learning_activity_id
lesson_progress_id
card_instance_ids
mapping_confidence
mapping_notes
```

映射规则：

- 有 `SubjectResourcePlan` 时，优先按科目主资源解释事件。
- 没有 CourseMap 时，先生成 ResourceMap 草稿和待确认卡片。
- 用户确认优先于系统推断。
- 不确定时不更新掌握度，只生成检测或补充确认任务。

## 9. 关联文档

- [产品决策摘要](../product/product_brief.md)
- [MVP 路线图](../product/mvp_roadmap.md)
- [Core 与插件架构](./core_plugin_architecture.md)
