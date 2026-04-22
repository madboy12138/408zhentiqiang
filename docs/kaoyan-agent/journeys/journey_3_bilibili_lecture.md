---
name: MVP 用户旅程 #3：看网课（B 站王道）【延后】
description: 依赖浏览器插件；2026-04-22 Web-first pivot 后延后到 Walking Skeleton 合入 main 后另起 track
type: project
originSessionId: 119638de-ebfc-49f8-b735-becd1e146a2f
---

> ⚠️ **本 journey 已延后，不在 MVP 范围内。**
>
> 2026-04-22 产品形态 pivot 到 Web-first（见 [web_first_pivot.md](../decisions/web_first_pivot.md)、[mvp_scope.md](../decisions/mvp_scope.md)）后，浏览器插件从 MVP 剔除，`apps/extension` 虽保留 scaffold 但不合入 main、不纳入 Walking Skeleton 任何切片。
>
> 本文档的设计仍然有效，在 Walking Skeleton 合入 main 后启动浏览器插件 track 时直接复活。届时可能需要按 Web-first 架构（已有 `apps/web` 前端 + `apps/agent` 后端 + JWT 认证）调整：
> - 插件与 `apps/agent` 的通信仍走 HTTPS Bearer，而不是 localhost HTTP（插件鉴权需要用户在 `apps/web` 登录后共享 token，或插件独立登录 popup）
> - "学习收据卡触发时机：用户切回桌面端时弹"改为"用户切回 `apps/web` 标签页时弹"
> - 其他细节（URL 映射、观看事件、四种标记）保持

**确认日期：** 2026-04-21（延后日期：2026-04-22）

## 触发入口

| 入口 | 处理 |
|------|------|
| 对话框（"我要看今日网课"、"看王道数据结构第 3 章"） | LLM 解析 → 查映射表拿 B 站 URL → 调系统浏览器打开 |
| 今日计划 lecture 任务条 | 按任务 pointIds 查映射表打开 |
| 推荐气泡 P0 指向 lecture 任务 | 等同任务条 |
| 用户自己在浏览器打开 | 插件被动识别 |

## 核心链路

1. 桌面端调系统默认浏览器打开 B 站 URL
2. 插件 `content_script` 匹配 URL 命中王道映射表，激活监听
3. 插件监听 `play`/`pause`/`timeupdate`/`ended`，每 15 秒上报 `WatchProgressEvent`
4. 视频 ≥ 90% 进度触发 `WatchCompleted`，写入 `LearningActivity`
5. 用户切回桌面端 → 首页对话区弹"学习收据卡"
6. 用户点击四种标记 → `Mark` 写入并触发相应后续

## 王道 URL 映射表

- 存储：`config/b-station-mapping/408.json`
- 结构：`{ videoId, partNumber, section, chapterNumber, pointIds[], canonicalTitle, durationSeconds }`
- 维护：MVP 人工；v1.1 半自动（爬王道 B 站账号 + LLM 识别章节）
- 命中：插件从 URL 解析 `BVid` 和 `p=N`，匹配 `videoId + partNumber`

## 插件架构

| 项 | 决定 |
|---|------|
| 通信方式 | localhost HTTP（`POST /api/agent/v1/watch-events`）|
| 鉴权 | 插件独立登录 popup → JWT 存 `chrome.storage.local`（MVP）；桌面端共享 JWT 做可选升级 |
| 地址配置 | options 页配置 `agentApiBase` |
| 离线 buffer | 断网事件暂存 `chrome.storage.local`，联网重放 |
| `host_permissions` | 仅 `*.bilibili.com` |
| 支持浏览器 | Chrome/Edge（Chromium 内核）；Firefox 延后 |

## 观看事件

| 事件 | 字段 | 触发 |
|------|------|------|
| `WatchStarted` | `video_id`、`part_number`、`started_at` | play 首次 |
| `WatchProgressEvent` | `video_id`、`part_number`、`position_seconds`、`effective_seconds_since_last`、`page_visible` | 每 15 秒 |
| `WatchPaused` | `video_id`、`paused_at`、`position_seconds` | pause |
| `WatchCompleted` | `video_id`、`part_number`、`total_effective_seconds`、`progress_ratio` | `progress_ratio ≥ 0.90` 或 `ended`，仅一次 |
| `WatchAbandoned` | `video_id`、`position_seconds`、`total_effective_seconds` | 关闭 tab / 跳转且 `progress_ratio < 0.9` |

有效播放时长：倍速 ≥ 3× / 后台 / 暂停 均不计。

## 学习收据卡

- 视频名 + 观看时长 + 进度 + 识别的 pointIds
- 观看轨迹时间线
- 四种标记（多选）：`没懂` / `稍后考我` / `加入复习` / `错因复盘`
- 备注输入
- Next Step：「刷几道这章的题」「看下一集」「先结束」

## 四种标记行为

| 标记 | 数据 | 后续触发 |
|------|------|---------|
| 没懂 | `Mark(type="confused")` | 进入今日计划优先复习队列 |
| 稍后考我 | `Mark(type="quiz_later")` | 下次首次打开时触发 3 题 micro-quiz |
| 加入复习 | `WrongBookItem(manual_flag=true, no wrong_answer)` | 进入错题复习队列 |
| 错因复盘 | `Mark(type="post_mortem")` | MVP 仅记录；v1.1 弹错因复盘卡 |

## 非白名单视频

| 情况 | 处理 |
|------|------|
| URL 在 B 站但不在映射表 | 插件浮层"这个视频我没识别为王道课程，要手动关联章节吗？"；用户选"关联"进入关联表单，结果存 `UserVideoMapping` |
| URL 不在 B 站 | 插件不激活 |
| 已手动关联过 | 下次自动识别 |

## 多 tab 处理

仅最活跃 tab（`document.visibilityState='visible'`）计时。

## 数据对象

| 对象 | 关键字段 |
|------|---------|
| `WatchSession` | `id`、`user_id`、`video_id`、`part_number`、`started_at`、`completed_at`、`total_effective_seconds`、`progress_ratio`、`source="bilibili_wangdao"` |
| `WatchSegment` | `id`、`session_id`、`from_position`、`to_position`、`effective_seconds`、`speed`、`reported_at` |
| `Mark` | `id`、`user_id`、`type`、`ref_type`、`ref_id`、`note`、`video_position?`、`created_at` |
| `UserVideoMapping` | `id`、`user_id`、`video_id`、`part_number`、`pointIds[]`、`note`、`created_at` |
| `LearningActivity` | `type="lecture"`、`ref_id=watch_session.id`、`point_ids[]` |

## 已确认的 12 项 sub-decisions

| # | 项 | 决定 |
|---|----|------|
| B1 | 映射表维护 | 纯人工录入；v1.1 引入爬虫 + LLM |
| B2 | 插件通信 | localhost HTTP |
| B3 | 插件鉴权 | 插件独立登录 popup |
| B4 | 学习收据卡触发时机 | 用户切回桌面端时弹（不打扰浏览） |
| B5 | 非白名单视频 | 浮层引导手动关联 |
| B6 | 完成阈值 | ≥ 90% 进度 |
| B7 | 有效播放时长 | 倍速 ≥ 3×/后台/暂停 均不计 |
| B8 | 非王道 B 站视频 | 插件激活但仅提示关联 |
| B9 | 多 tab | 仅最活跃 tab 计时 |
| B10 | 错因复盘标记深度 | MVP 仅记录，v1.1 深化 |
| B11 | B 站登录态 | 不要求用户登录 B 站 |
| B12 | 支持浏览器 | Chrome/Edge MVP；Firefox 延后 |

**How to apply:**
- 所有 B 站看网课逻辑以本脚本为准。
- 插件独立 Vue 3 + Vite + `@crxjs/vite-plugin` 项目，位于 `apps/extension/`。
- `apps/agent` 提供 `POST /api/agent/v1/watch-events` 批处理接口；事件按 session 聚合写入。
- 王道 URL 映射表第一版由用户或内容团队手动录入，优先覆盖数据结构科目（验证端到端链路）。
