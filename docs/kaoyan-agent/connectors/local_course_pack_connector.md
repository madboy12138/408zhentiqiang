# 本地课程包连接器设计

> Local Course Pack Connector / Desktop Entry / Private Content Pack

| **文档类型：** | 连接器设计指南 |
| --- | --- |
| **关联文档：** | [产品决策摘要](../product/product_brief.md)、[Core 与插件架构](../architecture/core_plugin_architecture.md)、[数据模型与映射](../architecture/data_model_and_mapping.md) |
| **核心目标：** | 指导本地课程包作为默认 Data Connector Adapter 接入学习 Agent，稳定记录私有看课数据，并在不上传原始课程内容的前提下生成学习任务、检测和复习安排 |

> **核心结论：** 本地课程包不是“上传网课到平台”，而是“用户导入本地课程文件夹，在桌面客户端的本地播放器中学习”。插件只提供扫描、播放、记录、标记、映射、检测和计划能力，不提供课程资源搜索、下载、破解、传播或公开分享。

# 1. 插件定位

本地课程包用于覆盖用户已经合法拥有或有权使用的课程文件、讲义、字幕和笔记。它可以作为第一版优先候选数据入口之一，因为本地播放器由产品控制，能稳定记录播放行为，且隐私边界比外部平台插件更清晰。

| **维度** | **定位** |
| --- | --- |
| 插件类型 | 官方默认 Data Connector Adapter |
| 产品入口 | 桌面客户端 + 本地播放器 |
| 内容归属 | 用户私有内容包 |
| 数据输出 | Connector Event、LearningActivity、LessonProgress、LearningReceipt、CardInstance |
| 默认同步 | 仅同步学习元数据 |
| 默认不上传 | 原视频、完整字幕、完整讲义、完整转写稿 |

推荐产品文案：

> 把你的本地课程文件夹导入学习副驾驶。不用上传视频，直接在本地播放；Agent 会自动记录进度，并在看完后安排检测和复习。

# 2. 插件职责边界

| **应该做** | **不应该做** |
| --- | --- |
| 扫描用户选择的本地课程文件夹。 | 搜索、推荐、下载任何课程资源。 |
| 识别视频、字幕、讲义、笔记文件。 | 破解、去水印、绕过 DRM 或平台限制。 |
| 在本地播放器中记录播放进度。 | 上传、公开或分享用户本地课程文件。 |
| 记录 watched_ranges、rewatch_ranges、skipped_ranges。 | 默认上传完整字幕、讲义或转写稿。 |
| 支持时间点标记、没懂点、加入复习。 | 把用户私有内容混入公共题库或公共内容包。 |
| 输出 Connector Event 并映射为学习证据。 | 直接判断掌握状态而绕过 Core/Adapter。 |

一句话规则：

> 本地课程包插件只负责“在用户授权的本地范围内采集和标准化学习现场数据”，掌握判断交给 Core + Learning Plugin + Subject Adapter。

# 3. 用户流程

1. 用户在桌面客户端选择本地课程文件夹。

2. 插件扫描视频、字幕、讲义和笔记文件，生成私有课程包。

3. 用户手动或半自动设置课程名称、考试方向、科目、章节顺序、关联知识点和讲义文件。

4. 用户在本地播放器中看课，插件记录播放进度、有效观看时长、观看区间、跳过区间和重复观看区间。

5. 用户在任意时间点点击“这里没懂”“生成笔记”“稍后考我这里”“加入复习”。

6. 看课完成度达到阈值后，Agent 生成学习收据、3 分钟小测、错因记录和明日复习任务。

7. 云端只同步学习元数据，原视频和完整资料默认留在本地。

# 4. 插件 Manifest

```text
PluginManifest
id: local_course_pack_connector
name: Local Course Pack
version
type: connector_adapter
provider: official
required_core_version
permissions:
  - access_local_file_metadata
  - emit_connector_event
  - write_private_content
  - emit_card_instance
dependencies:
  - connector_runtime
  - card_runtime
  - local_player
entrypoints:
  - desktop_folder_picker
  - local_player_panel
  - course_pack_manager
capabilities:
  - scan_local_folder
  - play_local_video
  - record_watch_progress
  - mark_timestamp
  - bind_handout
  - emit_learning_events
default_enabled: true
```

# 5. 权限设计

| **权限** | **用途** | **默认策略** |
| --- | --- | --- |
| access_local_file_metadata | 读取文件名、路径、大小、时长、文件指纹。 | 必需，用户选择文件夹后生效。 |
| access_local_media_playback | 在本地播放器播放视频并读取播放状态。 | 必需，仅限导入课程包。 |
| access_subtitle_metadata | 读取字幕文件名、时间轴、可选片段。 | 可选，默认本地处理。 |
| access_handout_metadata | 读取讲义标题、目录、页码、绑定关系。 | 可选，默认本地处理。 |
| emit_connector_event | 写入标准 Connector Event。 | 必需。 |
| write_private_content | 写入用户私有 SubjectResourcePlan、CourseMap 和私有内容包。 | 必需。 |
| access_full_local_content | 读取完整字幕、讲义或转写稿内容。 | 默认关闭，需要明确授权。 |
| cloud_process_full_content | 云端处理完整内容。 | 默认关闭，需要单独授权和删除策略。 |

# 6. 数据采集范围

只要用户在本地播放器里看课，插件可以稳定记录当前播放时间、总时长、播放/暂停、倍速、跳转行为、窗口活跃状态、有效观看时长、时间点标记和完成度。

建议记录区间，而不是只记录总时长：

| **数据项** | **用途** | **默认同步策略** |
| --- | --- | --- |
| 文件名、文件指纹、课节顺序 | 识别同一课节，避免路径变化导致进度丢失。 | 可同步元数据。 |
| current_time、duration、completion_rate | 恢复播放和生成学习收据。 | 可同步元数据。 |
| watched_ranges | 判断真实观看范围。 | 可同步统计结果。 |
| rewatch_ranges | 判断疑似难点和重复学习片段。 | 可同步统计结果。 |
| skipped_ranges | 判断跳过内容和补看建议。 | 可同步统计结果。 |
| 时间点标记、没懂点、自评 | 生成笔记、检测题和复习任务。 | 可同步学习记录。 |
| 原视频、完整字幕、完整讲义、完整转写稿 | 原始课程内容。 | 默认不同步。 |

# 7. 内容解析层级

| **层级** | **能力** | **适合阶段** | **边界** |
| --- | --- | --- | --- |
| 第一层：播放行为记录 | 文件名、播放时长、完成度、区间、时间点标记、自评。 | MVP | 最安全，不理解课程内容也能生成学习收据和复习计划。 |
| 第二层：读取本地字幕 | 读取 .srt、.vtt、.ass 等字幕，在本地生成摘要、笔记和检测题。 | MVP 后增强 | 默认不上传完整字幕。 |
| 第三层：关联讲义或 PDF | 用户把视频和讲义绑定，Agent 根据标题、目录、知识点和标记生成任务。 | 第二阶段 | 默认不上传完整讲义。 |
| 第四层：本地语音转写 | 无字幕时使用本地 ASR 转写。 | 后期 | 默认本地保存；云端转写必须单独授权。 |

# 8. 数据模型

```text
LocalCoursePack
id
user_id
name
learning_plugin
subject_adapter
local_root_path
storage_mode: local_only / metadata_sync
created_at
updated_at

LocalLesson
id
local_course_pack_id
title
local_file_path
file_fingerprint
duration
order_index
chapter
section
knowledge_points
subtitle_path
handout_path

LocalWatchProgress
user_id
local_lesson_id
last_position
effective_watched_seconds
completion_rate
watched_ranges
rewatch_ranges
skipped_ranges
marked_confusions
post_quiz_score
mastery_status
```

与 Core 模型的关系：

| **本地模型** | **映射到 Core** |
| --- | --- |
| LocalCoursePack | Private Content Pack / Data Connector Resource |
| LocalLesson | LessonProgress / CourseMap lesson |
| LocalWatchProgress | LearningActivity / LessonProgress |
| marked_confusions | Note / CardInstance / ReviewTask |
| post_quiz_score | UserKnowledgeState / LearningReceipt |

# 9. Connector Event

本地课程包插件不直接写业务判断结果，而是输出标准事件。

```text
ConnectorEvent
id
connector_id: local_course_pack_connector
source_platform: local_file
event_type: video_progress / local_lesson_imported / timestamp_marked / handout_bound / quiz_completed
user_id
resource_ref
occurred_at
payload
privacy_level
evidence_level
mapping_status
```

典型事件：

| **事件** | **触发时机** | **后续映射** |
| --- | --- | --- |
| local_course_pack_created | 用户完成文件夹导入。 | Private Content Pack、SubjectResourcePlan 候选项、CourseMap 草稿。 |
| local_lesson_imported | 扫描到一节视频。 | LocalLesson、学习进度卡。 |
| video_progress | 播放、暂停、心跳、跳转。 | LessonProgress、学习收据。 |
| timestamp_marked | 用户标记没懂、稍后考我、加入复习。 | 时间点标记卡、复习任务卡。 |
| handout_bound | 用户绑定讲义或 PDF。 | 文件/资料卡、SubjectResourcePlan / CourseMap。 |
| quiz_completed | 学习后检测完成。 | UserKnowledgeState、错题卡、复习任务卡。 |

# 10. 卡片联动

本地课程包插件主要触发 Core Card，不应自行重写通用卡片。

| **卡片** | **来源** | **触发条件** |
| --- | --- | --- |
| 文件/资料卡 | Core Card | 导入课程包、绑定字幕或讲义。 |
| 学习进度卡 | Core Card | 扫描到视频或恢复播放。 |
| 时间点标记卡 | Core Card | 用户标记没懂、稍后考我、加入复习。 |
| 学习收据卡 | Core Card | 完成度达到阈值或用户手动结束学习。 |
| 学习后小测卡 | Core Card / Subject Adapter | 看课完成后生成检测任务。 |
| 错题卡 | Core Card | 小测或训练提交后出现错误。 |
| 复习任务卡 | Core Card | 没懂点、错题或间隔复习触发。 |

插件可以提供的专属卡片应保持少量：

| **插件卡片** | **用途** |
| --- | --- |
| 本地课程包设置卡 | 课程包名称、科目、章节顺序、同步策略。 |
| 本地文件权限卡 | 解释文件夹授权、元数据同步和隐私边界。 |
| 课程映射确认卡 | 让用户确认课节与章节、知识点、讲义绑定关系。 |

# 11. 隐私与合规

本地课程包应明确支持用户合法拥有或有权使用的本地课程文件、讲义、笔记和资料。

必须明确：

- 产品仅提供本地学习进度管理、学习计划和个人学习辅助功能。
- 用户应确保导入的课程、讲义、试卷等资料拥有合法使用权。
- 产品默认不上传、不公开、不分享用户本地课程文件。
- 不提供资源搜索、下载、破解、去水印、绕过 DRM 或课程包公开分享。
- 如需云端处理完整字幕、讲义或转写稿，必须单独授权，并说明处理范围、保存期限和删除策略。

# 12. MVP 范围

第一版只做：

1. 选择本地课程文件夹。

2. 扫描常见视频文件。

3. 手动设置考试方向、科目、章节和顺序。

4. 内置播放器播放本地视频。

5. 自动记录播放进度、完成度、watched_ranges、rewatch_ranges、skipped_ranges。

6. 支持“这里没懂”“稍后考我这里”“加入复习”时间点标记。

7. 看完生成学习收据。

8. 安排 3 道检测题或等价检测任务。

9. 云端只同步学习元数据。

暂时不做：

- 自动识别所有课程内容。
- 自动转写所有视频。
- 复杂字幕分析。
- 多人共享课程包。
- 课程资源下载。
- 绕过平台限制。
- 公开传播用户课程内容。

# 13. 验收标准

| **场景** | **验收标准** |
| --- | --- |
| 导入课程包 | 用户能选择文件夹，系统能识别视频文件并生成课程包。 |
| 播放记录 | 关闭后重新打开能恢复最近播放位置。 |
| 区间记录 | 正常播放、跳转、重复观看能生成 watched_ranges、skipped_ranges、rewatch_ranges。 |
| 时间点标记 | 标记能绑定课节和时间点，并进入复习任务。 |
| 学习收据 | 看课完成后能生成包含完成度、难点和下一步的收据。 |
| 看后检测 | 能基于课节或手动配置知识点生成 3 道检测题。 |
| 隐私默认值 | 未授权时不上传原视频、完整字幕、完整讲义或完整转写稿。 |
| 合规边界 | 产品界面不出现资源搜索、下载、破解、分享课程包入口。 |
