# Web 学习连接器开发说明【MVP 延后】

> ⚠️ **本连接器不在 MVP 范围内。**
>
> 2026-04-22 产品形态 pivot 到 Web-first（见 [../decisions/web_first_pivot.md](../decisions/web_first_pivot.md)、[../decisions/mvp_scope.md](../decisions/mvp_scope.md)）后，浏览器插件从 MVP 剔除，对应的 `apps/extension` 保留 scaffold 但不合入 main、不纳入 Walking Skeleton 任何切片。本文档的设计仍然有效，Walking Skeleton 合入 main 后启动浏览器插件 track 时直接复活。
>
> 同时配合 [../decisions/journey_3_bilibili_lecture.md](../decisions/journey_3_bilibili_lecture.md) 一起延后。

> Browser Extension / Web Learning Connector / Data Connector Adapter

| **文档类型：** | 开发说明 |
| --- | --- |
| **关联文档：** | [产品决策摘要](../product/product_brief.md)、[Core 与插件架构](../architecture/core_plugin_architecture.md)、[数据模型与映射](../architecture/data_model_and_mapping.md) |
| **核心目标：** | 指导浏览器插件作为 Web 学习连接器接入考试通用学习 Agent，在用户授权的网页学习场景中采集最小必要学习证据 |

> **核心结论：** 浏览器插件不是单一视频进度工具，也不是浏览器监控工具，而是 Web Learning Connector。它只在用户授权的学习页面运行，将视频进度、网页阅读、主动标记、高亮、笔记、题目作答和模考结果等网页学习行为标准化为 ConnectorEvent，再由 Core 映射为 LearningActivity、学习收据、复习任务和掌握度更新。

# 1. 产品定位

Web 学习连接器用于覆盖用户已经习惯的网页学习路径。用户可能在 B 站、YouTube、网课平台、公开资料页、在线题库、模考系统、Notion、Obsidian Web 或其他网页里学习。插件的职责不是替代这些平台，而是在用户明确授权后，把关键学习行为转化为 Agent 可理解的学习证据。

| **维度** | **定位** |
| --- | --- |
| 插件类型 | Data Connector Adapter |
| 产品入口 | PC 浏览器插件，后续可扩展为网页内嵌连接器 |
| 数据输出 | ConnectorEvent、LearningActivity、LearningReceipt、ReviewTask、CardInstance |
| 核心价值 | 减少手动汇报成本，把网页学习行为接入考试备考闭环 |
| 默认策略 | 最小必要采集，用户可暂停、删除和关闭同步 |
| 默认不采集 | 账号密码、cookie、完整浏览历史、私信、评论、关注、无关页面内容 |

一句话规则：

> 浏览器插件只负责在用户授权的网页范围内采集和标准化学习现场数据，学习判断交给 Core + Learning Plugin + Subject Adapter。

# 2. 应该做与不应该做

| **应该做** | **不应该做** |
| --- | --- |
| 只在用户授权的学习页面运行。 | 全量监控浏览历史。 |
| 明确显示插件正在采集。 | 静默后台采集用户无关网页。 |
| 采集标题、URL、资源类型、进度、主动标记和必要学习结果。 | 采集账号密码、cookie、私信、评论、关注等无关信息。 |
| 允许用户一键暂停、删除记录、关闭某站点采集。 | 默认长期保存敏感页面正文。 |
| 支持用户手动绑定考试、科目、章节和知识点。 | 自动推断后不允许用户校正。 |
| 对题目和解析做最小必要结构化。 | 大规模爬取平台题库或绕过付费/权限限制。 |
| 用事件协议输出学习证据。 | 直接绕过 Core 写入掌握度结论。 |

# 3. 数据采集范围

## 3.1 第一阶段必须支持

第一阶段只做高价值、低风险、用户感知清楚的数据。

| **数据类型** | **采集内容** | **输出事件** | **说明** |
| --- | --- | --- | --- |
| 页面资源信息 | 标题、URL、站点、资源类型、页面语言、可选 favicon。 | `resource_detected` | 用于建立 ResourceMap。 |
| 视频进度 | currentTime、duration、播放/暂停/结束、倍速、观看区间。 | `video_progress_updated`、`video_range_committed` | 不下载、不转存视频内容。 |
| 主动标记 | 这里没懂、稍后考我、加入复习、生成笔记。 | `confusion_marked`、`review_marked`、`note_requested` | 高质量学习证据，优先级高于被动行为。 |
| 资源绑定 | Learning Plugin、科目、章节、知识点、内容包。 | `resource_bound` | 允许用户手动校正。 |
| 学习收据触发 | 完成阈值、主动结束、用户确认完成。 | `learning_receipt_requested` | 由 Core 生成学习收据。 |

## 3.2 第二阶段扩展

第二阶段覆盖网页阅读和资料学习。

| **数据类型** | **采集内容** | **输出事件** | **说明** |
| --- | --- | --- | --- |
| 阅读进度 | 滚动位置、阅读区间、停留时间、页面活跃状态。 | `reading_progress_updated` | 只能辅助判断接触，不等于掌握。 |
| 高亮与摘录 | 用户选中文本、短摘录、标签、所属页面。 | `highlight_created` | 长文本默认本地保存或脱敏摘要。 |
| 网页笔记 | 用户手写笔记、时间点、关联片段。 | `note_created` | 可同步到 Core 笔记层。 |
| 资料页完成 | 用户确认读完、加入复习、小测触发。 | `resource_completed` | 进入学习收据或复习任务。 |

## 3.3 第三阶段谨慎接入

第三阶段只在合规边界清楚、用户授权充分、页面结构稳定或平台合作的场景中接入。

| **数据类型** | **采集内容** | **输出事件** | **限制** |
| --- | --- | --- | --- |
| 题目作答 | 题目 ID、题型、用户答案、提交时间、结果。 | `question_answered` | 不默认抓取完整题干和解析。 |
| 错题识别 | 错误状态、解析页、错因初标记。 | `mistake_detected` | 错因判断交给 Core/Adapter。 |
| 模考结果 | 分数、用时、题型分布、错题数量。 | `mock_result_detected` | 优先用户手动确认。 |
| 资料结构化 | 标题层级、目录、章节、关键概念。 | `resource_structured` | 避免复制受版权保护的完整内容。 |

# 4. ConnectorEvent 协议

浏览器插件不直接写 `LearningActivity`，而是输出标准 `ConnectorEvent`。Core 的 Evidence Mapper 再根据用户目标、SubjectResourcePlan、CourseMap / ResourceMap、Learning Plugin 和 Subject Adapter 转换为学习活动。

```text
ConnectorEvent
id
user_id
connector_type: web_learning_connector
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
page_context
payload
privacy_level
user_confirmed
sync_status
```

推荐事件类型：

| **事件类型** | **含义** | **可映射对象** |
| --- | --- | --- |
| `resource_detected` | 插件识别当前页面是学习资源。 | ResourceMap 候选项 |
| `resource_bound` | 用户将网页资源绑定到考试、科目或章节。 | SubjectResourcePlan / CourseMap / ResourceMap |
| `page_session_started` | 用户开始在授权页面学习。 | LearningActivity 草稿 |
| `page_session_ended` | 页面学习会话结束。 | LearningActivity |
| `video_progress_updated` | 视频进度变化。 | LessonProgress |
| `video_range_committed` | 观看区间写入。 | LessonProgress / LearningReceipt |
| `reading_progress_updated` | 阅读进度变化。 | LearningActivity |
| `highlight_created` | 用户创建高亮或摘录。 | Note / ReviewTask |
| `note_created` | 用户创建网页学习笔记。 | Note / LearningReceipt |
| `confusion_marked` | 用户标记没懂点。 | ReviewTask / QuizRequest |
| `review_marked` | 用户加入复习。 | ReviewTask |
| `question_answered` | 用户完成题目作答。 | LearningActivity / MistakeRecord |
| `mock_result_detected` | 检测到模考结果。 | ReviewReport / PlanAdjustment |
| `learning_receipt_requested` | 用户或阈值触发学习收据。 | LearningReceipt |

# 5. 浏览器插件架构

第一版建议基于 Chrome Manifest V3。Edge 可以共用主要实现，Firefox 后置评估。

```text
Content Script
  -> Page Adapter
  -> Event Collector
  -> Local Event Buffer
  -> Background Service Worker
  -> Sync Client
  -> Core Connector API

Popup / Side Panel
  -> 用户授权
  -> 资源绑定
  -> 标记按钮
  -> 暂停/删除/同步状态
```

| **模块** | **职责** |
| --- | --- |
| Content Script | 在授权页面读取最小必要 DOM、video 状态和用户交互。 |
| Page Adapter | 针对 B 站、YouTube、通用文章页、题目页做轻量适配。 |
| Event Collector | 将页面行为标准化为 ConnectorEvent。 |
| Local Event Buffer | 离线缓存、去重、节流、失败重试。 |
| Background Service Worker | 处理授权、同步、队列、跨页面状态。 |
| Popup / Side Panel | 展示采集状态、绑定考试/科目/章节、提供标记动作。 |
| Sync Client | 将允许同步的事件发送到 Core Connector API。 |

# 6. 权限设计

第一版应尽量使用窄权限，避免一开始申请过大范围。

| **权限** | **建议** | **说明** |
| --- | --- | --- |
| `activeTab` | 推荐 | 用户主动点击插件后获取当前页面权限。 |
| `storage` | 推荐 | 存储授权站点、草稿事件、用户设置。 |
| `scripting` | 谨慎使用 | 仅在用户授权页面注入脚本。 |
| host permissions | 按站点申请 | 优先用户显式添加站点，不默认 `<all_urls>`。 |
| `tabs` | 尽量避免或延后 | 如需读取 URL/标题，优先通过 activeTab 或 content script。 |
| cookies | 不申请 | 不读取 cookie，不模拟登录。 |
| webRequest | 不申请 | 不做网络抓包或平台绕过。 |

用户必须能看到并控制：

- 当前页面是否正在采集。
- 本次采集了哪些事件。
- 是否同步到云端。
- 如何暂停、删除、解绑站点。
- 如何关闭某类事件采集。

# 7. 页面适配策略

不要把所有网页都做成强适配。推荐从通用能力开始，再针对高频学习站点补充 Adapter。

| **适配器** | **第一版能力** | **后续能力** |
| --- | --- | --- |
| Generic Video Adapter | HTML5 video 进度、播放状态、观看区间。 | 字幕时间点、章节识别。 |
| Bilibili Adapter | 视频标题、分 P、播放进度、主动标记。 | 合集/课程映射、字幕辅助。 |
| YouTube Adapter | 视频标题、播放进度、主动标记。 | playlist、字幕辅助、章节。 |
| Generic Article Adapter | 标题、URL、阅读进度、用户高亮。 | 目录结构、摘要、概念抽取。 |
| Quiz Page Adapter | 用户主动确认做题结果。 | 合作站点或稳定结构下的题目结果识别。 |

# 8. 数据同步与隐私

默认同步学习元数据，而不是同步完整页面内容。

| **数据** | **默认策略** |
| --- | --- |
| URL、标题、资源类型 | 可同步，用于 ResourceMap。 |
| 视频进度、观看区间 | 可同步，用于 LessonProgress。 |
| 主动标记、复习请求 | 可同步，用于 ReviewTask。 |
| 用户短笔记 | 用户授权后同步。 |
| 长摘录、完整正文、完整解析 | 默认不同步，优先本地保存或生成脱敏摘要。 |
| 题目完整内容 | 默认不同步，除非用户拥有权限且明确授权。 |
| 账号、cookie、完整历史 | 不采集。 |

同步策略：

- 事件先写入本地队列，再按用户设置同步。
- 同一页面高频进度事件需要节流和合并。
- 失败事件进入重试队列，不能阻塞用户继续学习。
- 用户删除某个资源记录时，应删除对应本地缓存和云端事件。
- 所有事件都应保留 `privacy_level` 和 `sync_status`。

# 9. MVP 验收标准

第一版不追求平台覆盖数量，而是验证浏览器插件能否稳定生成高质量学习证据。

| **验收项** | **标准** |
| --- | --- |
| 授权控制 | 用户能对单个页面或站点授权、暂停和删除。 |
| 视频采集 | 能记录标题、URL、时长、当前进度、播放状态、观看区间。 |
| 主动标记 | 能在页面上创建“这里没懂”“加入复习”“稍后考我”。 |
| 资源绑定 | 能手动绑定 Learning Plugin、科目、章节和知识点。 |
| 事件输出 | 能生成标准 ConnectorEvent，并同步到 Core。 |
| 学习收据 | Core 能根据插件事件生成学习收据和下一步任务。 |
| 隐私边界 | 不采集 cookie、账号密码、完整浏览历史和无关页面内容。 |
| 降级能力 | 插件不可用时，用户可以用手动补录继续记录学习证据。 |

# 10. 后续路线

| **阶段** | **目标** | **重点能力** |
| --- | --- | --- |
| 0.1 | 验证插件事件链路 | 授权页面、视频进度、主动标记、ConnectorEvent。 |
| 0.2 | 扩展网页资料学习 | 阅读进度、高亮、笔记、ResourceMap。 |
| 0.3 | 接入训练结果 | 用户确认题目结果、错题、模考成绩。 |
| 1.0 | 形成稳定 Web Learning Connector | 站点适配器、同步队列、权限面板、删除审计、Core 映射。 |

短期重点不是采集更多网页，而是让少量关键学习行为稳定转化为可判断、可复习、可规划的学习证据。
