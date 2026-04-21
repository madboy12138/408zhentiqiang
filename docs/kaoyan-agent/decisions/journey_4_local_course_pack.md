---
name: MVP 用户旅程 #4：看本地课程包
description: 触发、课程包目录约定、章节识别、内嵌播放器、观看事件、学习收据卡与 12 项 sub-decisions
type: project
originSessionId: 119638de-ebfc-49f8-b735-becd1e146a2f
---
**确认日期：** 2026-04-21

## 触发入口

| 入口 | 处理 |
|------|------|
| 对话框（"看本地课的操作系统第 3 章"、"继续看上次的网课"） | LLM 解析 → 查本地课程包索引 → 命中则内嵌播放器打开 |
| 今日计划 lecture 任务条（`task.source="local_pack"`） | 按任务 `videoId` 直接打开播放器 |
| 推荐气泡 P0 指向 local_pack 任务 | 等同任务条 |
| 课程包管理页点击章节 | 直接打开播放器 |

## 核心链路

1. 桌面端在 `~/.kaoyan-agent/course-packs/` 维护本地课程包索引
2. 命中时在主窗口内以卡片/分屏方式挂载 HTML5 播放器（Tauri webview）
3. 播放器监听 `play`/`pause`/`timeupdate`/`ended`/`ratechange`，每 15 秒写一条 `WatchSegment`
4. 视频 ≥ 90% 进度触发 `WatchCompleted`，写入 `LearningActivity`
5. 关闭播放器 → 同一对话流中弹"学习收据卡"
6. 四种标记行为与 Journey #3 完全一致

## 课程包目录约定

```
<pack_root>/
├── course.json           # 元数据（推荐，可自动生成）
├── videos/               # 视频文件（必须）
├── subtitles/            # 字幕（可选）
└── materials/            # PDF/讲义（MVP 不解析）
```

### `course.json` 结构

| 字段 | 说明 |
|------|------|
| `packId` | 全局唯一（UUID 或 `provider_examCode_year`） |
| `title` / `provider` / `version` | 展示元数据 |
| `examCode` / `section` | `"408"` / `"DS"` 等 |
| `chapters[]` | `{chapterNumber, title, pointIds[]}` |
| `videos[]` | `{filePath, chapterNumber, partNumber, title, durationSeconds, pointIds[], subtitleFile?}` |

## 章节识别策略（优先级）

| 优先级 | 方法 | 说明 |
|-------|------|------|
| 1 | `course.json` 显式映射 | 官方包/内容团队整理包 |
| 2 | 文件名启发式 | 正则 `ch(\d+)_p(\d+)` / `第(\d+)章` 提取；模糊匹配章节名 |
| 3 | LLM 基于字幕 | 字幕存在时喂 LLM 识别章节（v1.1） |
| 4 | 用户手动关联 | 都不命中时弹表单，写 `UserVideoMapping` |

## 观看事件

复用 Journey #3 事件模型，差异：

| 事件 | 差异 |
|------|------|
| 所有事件 | `source="local_pack"`，`video_id` 指向 `CoursePackVideo.id` |
| 写入通道 | 本地直写，不走 HTTP |
| 有效播放时长 | 与 Journey #3 一致（倍速 ≥ 3× / 后台 / 暂停 均不计） |

## 学习收据卡 & 四种标记

与 Journey #3 完全一致：`没懂` / `稍后考我` / `加入复习` / `错因复盘`。

## 课程包导入流程

1. 管理页「导入本地课程包」→ 选择根目录
2. 有 `course.json` → 校验 schema；无 → 自动扫描 + 启发式 + 用户确认章节映射
3. 写入 `CoursePack` + `CoursePackVideo` 表
4. 生成预览卡：章节数 / 视频数 / 总时长 / 识别成功率

## 数据对象

| 对象 | 关键字段 |
|------|---------|
| `CoursePack` | `id`、`pack_id`、`title`、`provider`、`exam_code`、`section`、`root_path`、`imported_at`、`import_status` |
| `CoursePackVideo` | `id`、`pack_id`、`file_path`、`chapter_number`、`part_number`、`title`、`duration_seconds`、`point_ids[]`、`subtitle_path?` |
| `WatchSession` / `WatchSegment` / `Mark` / `UserVideoMapping` / `LearningActivity` | 复用 Journey #3，`source="local_pack"` |

## 非预期场景

| 情况 | 处理 |
|------|------|
| 课程包目录被移动/删除 | 打开时检测 → 弹"重新定位根目录"卡 |
| 视频损坏/编码不支持 | 播放器错误事件 → 卡片提示"请重新导入或转码"；不计入观看 |
| 单文件超 4GB | 播放器原生支持，无特殊处理 |
| 多个课程包指向同章节 | 任务条询问"用哪个包播放" |

## 已确认的 12 项 sub-decisions

| # | 项 | 决定 |
|---|---|------|
| L1 | `course.json` 严格度 | 可缺失走自动生成 |
| L2 | 首批样例课程包 | 内置 1 个 408 DS 样例包 + 用户可再导入 |
| L3 | 章节识别主方法 | course.json + 文件名启发式；LLM 字幕识别延后 |
| L4 | 视频格式 | MP4/MKV/WebM |
| L5 | 字幕 | 可选；存在就加载 |
| L6 | 加密视频（DRM）| 不支持 |
| L7 | 导入触发 | 管理页 + 对话框两入口 |
| L8 | 播放器位置 | 默认对话流内卡片；可弹出独立窗口 |
| L9 | 有效观看计时 | 与 Journey #3 一致 |
| L10 | 断点续播 | 自动存 `last_position`；二次打开询问"从 X:XX 继续还是从头" |
| L11 | 课程包版本更新 | `course.json.version` 变化时提示重新导入 |
| L12 | 样例包提供方 | 自制/公有领域；版权敏感内容走 Journey #3 URL 映射 |

**How to apply:**
- 所有本地课程包播放逻辑以本脚本为准。
- `apps/desktop` 需实现课程包管理页 + 内嵌 HTML5 播放器卡片组件。
- `apps/agent` 新增 `CoursePack` / `CoursePackVideo` 表与导入 API。
- 观看事件数据模型与 Journey #3 共享，仅靠 `source` 字段区分来源。
