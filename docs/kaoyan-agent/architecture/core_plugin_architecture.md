# Core 与插件架构设计

> 支撑考试通用学习 Agent 的插件、卡片、连接器、适配器与内容包机制

| **文档类型：** | 架构设计说明 |
| --- | --- |
| **关联产品文档：** | [产品决策摘要](../product/product_brief.md)、[MVP 路线图](../product/mvp_roadmap.md)、[Web-first pivot](../decisions/web_first_pivot.md) |
| **关联指南：** | [Web 学习连接器（MVP 延后）](../connectors/web_learning_connector.md) |
| **核心目标：** | 将考试目标、学科判断、内容资产、卡片交互和数据采集统一抽象为可注册、可启停、可权限控制、可版本管理的热插拔能力 |

> **核心结论：** 热插拔能力不是简单的前端组件复用，而是一套运行时机制。Core 提供协议、注册表、权限、事件、降级和观测；插件只提供被允许的能力声明、业务规则、卡片定义、连接器适配器或内容资产。

# 1. 总体分层

| **层级** | **归属** | **负责内容** | **是否默认自带** |
| --- | --- | --- | --- |
| Plugin Runtime | Learning Agent Core | 插件注册、启停、版本、权限、依赖、隔离、降级。 | 必须 |
| Learning Plugin | 插件层 | 考试目标、科目结构、阶段节奏、计划规则、商业入口。 | 至少自带自定义考试插件 |
| Subject Adapter | 插件层 | 知识图谱、题型、错因、评分、掌握度规则。 | 自带基础通用适配器 |
| Content Pack | 内容层 | 题库、课程映射、讲义、检测题、模考卷、专项训练。 | 自带私有内容包能力 |
| Card Runtime | Learning Agent Core | 卡片协议、渲染、状态、动作、权限、埋点。 | 必须 |
| Plugin Card Pack | 插件层 | 某类考试或学科的专属卡片类型和动作规则。 | 可选 |
| Connector Runtime | Learning Agent Core | 授权、同步、去重、错误重试、隐私策略、状态管理。 | 必须 |
| Connector Adapter | 连接器层 | 本地、网页、笔记、文件、日历、LMS 等采集逻辑。 | MVP 自带手动补录和一个优先数据入口 |

核心关系：

```text
Data Connector -> Connector Event -> Evidence Mapper -> LearningActivity / LessonProgress
SubjectResourcePlan + CourseMap / ResourceMap -> Evidence Mapper -> 学习含义解释
Learning Plugin + Subject Adapter + Content Pack -> Agent Context
Agent Runtime -> Card Instance -> Card Runtime -> 用户动作
用户动作 -> CardAction / LearningActivity / ConnectorEvent
```

# 2. Plugin Runtime

Plugin Runtime 负责所有热插拔能力的公共生命周期，不直接实现考试业务。

| **能力** | **说明** |
| --- | --- |
| 注册 | 读取插件 manifest，登记能力、版本、权限、依赖和入口。 |
| 启停 | 支持按用户、组织、考试目标启用或禁用插件。 |
| 权限 | 控制插件可访问的数据范围、连接器、卡片动作和内容包。 |
| 版本 | 记录插件版本、内容包版本、迁移策略和兼容范围。 |
| 隔离 | 插件不能直接改 Core 数据，只能通过标准 API 或事件协议写入。 |
| 降级 | 插件不可用时回退到 Core 默认计划、默认卡片和手动补录。 |
| 观测 | 记录插件调用、错误、耗时、转化和卡片动作。 |

推荐 manifest：

```text
PluginManifest
id
name
version
type: learning_plugin / subject_adapter / content_pack / connector_adapter / card_pack
provider
required_core_version
permissions
dependencies
entrypoints
default_enabled
capabilities
```

# 3. Learning Plugin

Learning Plugin 管“学习目标是什么”，不负责具体平台采集，也不直接存放大规模题库。

```text
LearningPlugin
id
name
target_type
target_profile_fields
subject_adapters
stage_rules
plan_rules
scoring_rules
default_content_packs
plugin_card_packs
```

默认自带：

| **插件** | **作用** |
| --- | --- |
| Custom Learning Plugin | 支持用户自定义考试方向、科目、章节、考试日期和阶段。 |
| Generic Course Goal | 支持还没有明确考试插件时，用一个可控数据入口先跑通计划、检测、复习。 |

后续可接入：

| **插件** | **重点能力** |
| --- | --- |
| 公务员考试 | 行测限时、申论批改、时政、模考节奏。 |
| 法律职业资格 | 部门法、案例题、法条关联、客观题训练。 |
| 教师资格 | 综合素质、教育知识、材料分析、教学设计。 |
| 研究生考试 | 公共课、专业课、真题年份、院校/方向字段。 |

# 4. Subject Adapter

Subject Adapter 管“这个学科怎么判断”。它给 Core 和卡片提供专业判断，不处理会员、权限和通用画像。

```text
SubjectAdapter
id
learning_plugin_id
subject_name
knowledge_graph
question_types
mistake_taxonomy
grading_rules
mastery_rules
supported_cards
```

推荐先做通用能力型适配器，而不是按考试品牌硬编码：

| **Adapter** | **适用方向** |
| --- | --- |
| Objective Question Adapter | 选择题、判断题、客观题训练。 |
| Writing Adapter | 申论、作文、论述题、主观题框架。 |
| Case Analysis Adapter | 法律案例、材料分析、专业课案例题。 |
| Math Reasoning Adapter | 数理推导、步骤批改、公式错误。 |
| Memorization Adapter | 法条、概念、定义、框架默写。 |
| Professional Concept Adapter | 专业课概念、应用场景、易错边界。 |

# 5. Content Pack

Content Pack 管“卡片和训练里放什么内容”。它可以是官方内容、合作内容，也可以是用户私有内容。

```text
ContentPack
id
learning_plugin_id
subject_adapter_id
provider
content_type: question_bank / course_map / handout / mock_exam / flashcards
version
license_status
visibility: public / organization / private
source_policy
```

边界：

- 公共内容包必须记录授权和版本。
- 用户本地课程、字幕、讲义默认进入私有内容包，不进入公共题库。
- Content Pack 不承担 Agent 决策逻辑，只提供可检索、可映射、可引用的内容素材。

# 6. Card Runtime 与 Card Pack

卡片流是 Agent 推动学习动作的标准输出协议，不只是 UI 组件。

| **模块** | **归属** | **职责** |
| --- | --- | --- |
| Card Runtime | Core | 渲染、状态流转、权限、动作分发、埋点、失败提示。 |
| Core Card | Core | 默认通用卡片。 |
| Plugin Card Pack | Learning Plugin / Subject Adapter | 专属卡片定义、字段和动作规则。 |
| Card Instance | Agent Runtime | 根据用户上下文生成的具体卡片。 |

默认 Core Card：

| **卡片** | **用途** |
| --- | --- |
| 今日计划卡 | 展示任务、时长、优先级和开始入口。 |
| 学习收据卡 | 记录学习证据、检测结果和下一步。 |
| 学习进度卡 | 展示课程、资料或训练进度，以及继续学习入口。 |
| 时间点标记卡 | 展示没懂点、稍后考我、加入复习。 |
| 学习后小测卡 | 生成 3 道检测题或等价检测任务。 |
| 错题卡 | 保存错题、错因和重做入口。 |
| 复习任务卡 | 安排明日复习和间隔复习。 |
| 每日复盘卡 | 汇总完成情况、薄弱点和明日建议。 |
| 权限提示卡 | 统一处理会员和插件包解锁。 |

插件卡片示例：

| **卡片** | **来源** |
| --- | --- |
| 考试目标卡 | Learning Plugin |
| 专项训练卡 | Subject Adapter |
| 模考卡 | Learning Plugin |
| 主观题批改卡 | Subject Adapter |
| 背诵检测卡 | Subject Adapter |
| 阶段冲刺卡 | Learning Plugin |
| 分数预测卡 | Learning Plugin |
| 学科错因诊断卡 | Subject Adapter |

卡片协议：

```text
CardDefinition
card_type
owner: core / learning_plugin / subject_adapter
plugin_id
subject_adapter_id
required_permissions
supported_actions
payload_schema

CardInstance
id
card_type
source: core / plugin / agent
plugin_id
subject_adapter_id
title
status: pending / active / completed / dismissed / locked
evidence_level
primary_action
secondary_actions
data_payload
next_action
created_at
expires_at

CardAction
action_id
card_id
action_type: start / submit / retry / mark_confused / add_to_review / unlock / dismiss
payload
result
timestamp
```

# 7. Connector Runtime 与 Connector Adapter

Data Connector 管“学习证据从哪里来”。它只负责采集和标准化，不负责判断掌握。

| **模块** | **归属** | **职责** |
| --- | --- | --- |
| Connector Runtime | Core | 授权、同步、去重、错误重试、隐私策略、状态管理。 |
| Connector Registry | Core | 注册连接器能力、权限范围、事件类型和启停状态。 |
| Connector Adapter | Data Connector | 某个平台或来源的具体采集逻辑。 |
| Connector Event | Connector / Core | 标准化后的学习证据事件。 |
| Evidence Mapper | Core | 将事件映射为 LearningActivity、LessonProgress、学习收据和卡片。 |

默认连接器（2026-04-22 Web-first pivot 后的 MVP 范围，见 [Web-first pivot](../decisions/web_first_pivot.md)）：

| **连接器** | **是否必需** | **原因** |
| --- | --- | --- |
| Manual Entry | 必须 | 补录看书、纸质笔记、线下学习、外部浏览器看课、手机 App 学习。MVP 主要数据入口。|
| File Import | 必须 | PDF、讲义、截图、字幕、Markdown 笔记上传；浏览器内上传，无需桌面壳。|
| Web Learning Connector Runtime | **MVP 延后** | 依赖浏览器插件，随 `apps/extension` 一起延后到 Walking Skeleton 合入 main 后；详见 [Web 学习连接器（MVP 延后）](../connectors/web_learning_connector.md)。|
| Notes Sync Runtime | 后续 | Notion、Obsidian、Google Docs 等笔记同步可共用授权与同步机制。|
| ~~Local Course Pack~~ | **已移除** | Web-first 下浏览器读不到本地文件夹；原 `connectors/local_course_pack_connector.md` 文档已删除。|

适配器示例：

| **Adapter** | **示例** |
| --- | --- |
| Web Learning Adapter | B 站、YouTube、资料页、题目页、模考页、机构网课平台。 |
| Notes Adapter | Notion、Obsidian、Google Docs、OneNote。 |
| File Adapter | PDF、Markdown、字幕、图片、截图。 |
| Calendar Adapter | Google Calendar、Outlook、本地日历。 |
| LMS Adapter | 学校课程系统、机构平台。 |
| Mobile Share Adapter | 手机端分享链接、截图补录、学习打卡。 |

连接器协议：

```text
ConnectorDefinition
connector_id
connector_type
source_platform
required_permissions
supported_event_types
privacy_policy
sync_mode: local_only / metadata_sync / cloud_sync

ConnectorEvent
id
connector_id
source_platform
event_type: video_progress / note_created / file_imported / manual_entry / quiz_completed / calendar_event
user_id
resource_ref
occurred_at
payload
privacy_level
evidence_level
mapping_status: unmapped / mapped / ignored / needs_user_input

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

# 8. 热插拔生命周期

| **阶段** | **动作** | **检查点** |
| --- | --- | --- |
| 安装 | 读取 manifest，写入 registry。 | 版本、签名、权限、依赖。 |
| 启用 | 用户或组织启用能力。 | 会员权限、目标考试、数据范围。 |
| 授权 | 连接器请求平台或本地权限。 | 最小必要、撤销入口、同步范围。 |
| 运行 | 插件产出规则、卡片、事件或内容。 | 超时、错误、幂等、审计日志。 |
| 映射 | Connector Event 转学习证据。 | SubjectResourcePlan、CourseMap / ResourceMap、用户确认、置信度。 |
| 降级 | 插件不可用时回退。 | Core 默认卡片、手动补录、基础计划。 |
| 卸载 | 禁用能力并保留用户数据。 | 数据归属、删除策略、历史记录可读。 |

# 9. 权限与隐私

热插拔能力必须默认最小权限。

| **权限类型** | **说明** |
| --- | --- |
| read_learning_profile | 读取用户目标、阶段和科目。 |
| read_learning_activity | 读取学习活动和学习收据。 |
| write_learning_activity | 写入学习活动。 |
| read_content_pack | 读取内容包和题库。 |
| write_private_content | 写入用户私有内容。 |
| emit_card_instance | 生成卡片实例。 |
| handle_card_action | 接收卡片动作。 |
| emit_connector_event | 写入连接器事件。 |
| access_local_file_metadata | 读取本地文件元数据。 |
| access_full_local_content | 读取完整本地内容，默认不开放。 |

隐私默认值：

- 原视频、完整字幕、完整讲义、完整转写稿默认不上传。
- ~~本地课程包默认只同步学习元数据。~~（本地课程包已从 MVP 移除，见 [../decisions/web_first_pivot.md](../decisions/web_first_pivot.md)）
- 平台连接器不采集账号密码、cookie、私信、评论、关注、完整浏览历史等无关数据。
- 用户应能按连接器、插件、内容包维度关闭和删除数据。

# 10. MVP 落地顺序

第一版只需要做最小热插拔骨架，不需要做完整插件市场。

| **阶段** | **范围** |
| --- | --- |
| MVP | Plugin Runtime 基础 registry、Custom Learning Plugin、一个优先数据入口、Core Card、Card Instance、Connector Event。 |
| 第二阶段 | Web Learning Connector Runtime、Web Learning Adapter、Notes Sync Runtime、基础 Plugin Card Pack。 |
| 第三阶段 | 标准化考试 Learning Plugin、Subject Adapter 复用、Content Pack 授权与版本管理。 |
| 后期 | 插件市场、第三方开发者、组织级插件治理、远程配置与灰度发布。 |

MVP 不做：

- 第三方插件市场。
- 未审核插件动态执行代码。
- 多人共享课程包。
- 云端默认上传完整课程内容。
- 平台账号抓取、破解、绕过 DRM 或资源下载。

# 11. 实现原则

- Core 负责运行时，不写死考试业务。
- 插件只能声明能力，不直接改 Core 数据。
- 所有外部数据先变成 Connector Event，再进入学习证据模型。
- 所有 Agent 输出先变成 Card Instance，再进入多端卡片流。
- 所有内容资产都必须有来源、授权状态、可见范围和版本。
- 所有热插拔能力都必须可关闭、可降级、可观测。
