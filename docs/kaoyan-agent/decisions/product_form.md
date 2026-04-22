---
name: 产品形态：对话内卡片（Generative UI / Card-in-Chat，Web-first 版）
description: Web 应用内的对话框 + 可交互卡片；多卡片并置用页面内 portal/浮层模拟桌面多窗口语义
type: project
---

**锚决策：** [web_first_pivot.md](./web_first_pivot.md)（2026-04-22 pivot）；[mvp_scope.md](./mvp_scope.md)

**核心决策（2026-04-21 确认，2026-04-22 调整承载形态）：**产品形态走 Agent-first 对话驱动，放弃传统"底部 Tab + 对话区"的混合形态。Agent 回复中直接渲染功能完整的交互卡片。**承载形态由桌面应用调整为 Web 单页应用**；"多卡片并置/浮窗"用同页 portal 模拟，不再依赖桌面多窗口。

**典型场景：**
1. 用户问"今天该学什么？" → 对话里弹出今日计划卡片
2. 用户说"我要看今日网课" → 对话里弹出视频链接卡片（MVP 期间不内嵌播放器，用户在外部浏览器打开；插件接入后再演进为页内播放 + 进度回写，参见 [web_first_pivot.md](./web_first_pivot.md) §3）
3. 用户说"我要模考" → 对话里弹出考试模拟卡片，直接答题

**Why：** 这是产品差异化的核心气质点。走传统 Tab 导航会稀释 "Agent-first 学习助手"的定位，让产品退化成普通学习 App。对话内渲染功能卡片是新一代 Agent 产品形态（类似 ChatGPT Apps、Claude Artifacts、Generative UI 方向）。Web-first 不改变这个气质，只调整承载方式。

**How to apply：**
- 设计任何新功能时，先想"这个功能在对话里怎么被召唤、怎么渲染成卡片"，而不是"这个功能放在哪个 Tab"。
- 卡片必须是**可交互的微应用**，不是纯展示块——题目要能答、计划要能勾选、文件要能上传。
- 不要在 MVP 里做底部 Tab 栏、侧边菜单栏这类传统 App 导航。
- 不要为了复制桌面多窗口语义而引入独立浏览器标签页作为第二卡片承载（会牺牲 Agent 会话连续性）。

## 2026-04-21 具体形态决策（沿用）

1. **持久化对象回访：Pinned Cards + @提及引用**
   - 对话顶部/侧边有**置顶卡片区**，永久显示常用对象（今日计划、错题本、当前科目）
   - 非置顶对象通过对话内 @提及召唤（如 `@昨天的错题`、`@线代资源计划`）
   - 置顶卡片可由用户自定义，也可以有默认推荐

2. **多卡片并置：允许分屏 / 浮窗**
   - 视频链接、考试模拟这类长时卡片支持全屏 / 半屏 / 最小化浮窗
   - 支持同时存在多个活跃卡片（例如边查资料边做笔记边看错题）
   - 卡片具有"活跃态 / 归档态"，需要设计状态管理

3. **冷启动首屏：空白对话框 + 推荐气泡**
   - 首屏对话框下方显示 3-5 个建议 prompt 气泡
   - 点击气泡等同于发送该 prompt
   - 不做引导按钮阵列式 onboarding，保持 Agent-first 气质

## 2026-04-22 Web 承载调整（覆盖原桌面多窗口假设）

旧方案默认桌面应用"多卡片并置"可以走 OS 级独立窗口；Web-first 后调整为同页 portal：

| 语义 | Web 实现 |
|------|---------|
| 卡片全屏 | 页内覆盖层（fullscreen overlay），遮罩对话区，保留返回对话的关闭按钮 |
| 卡片半屏 | 主对话区 + 右侧/下方分屏面板，拖动分隔条调整比例 |
| 最小化浮窗 | 页面右下角 mini dock，点击恢复到半屏或全屏；多个 mini 卡片叠放 |
| 多卡片并置 | 同页内最多同时 2 张"活跃态"大卡片（分屏）+ N 张"归档态" mini 卡片；超出时旧的自动归档 |
| 卡片之间切换 | Pinned Cards 栏 + mini dock + `@提及`；不依赖 OS 任务栏或多标签页 |
| 会话连续性 | 所有卡片和对话在同一个单页应用的同一个路由内；刷新后按 URL + localStorage 恢复活跃卡片 |

**技术承载：** Vue 3 的 `<Teleport>` 组件承担 portal 职责，把卡片渲染到独立的 DOM 挂载点（full-screen overlay layer / dock layer），避免卡片在消息流 DOM 里被滚动裁切；卡片状态机（pending / active / completed / dismissed / locked / minimized）由 Pinia 管理。

**不做：**
- 独立浏览器标签页 / 独立窗口作为"第二卡片"的承载。会断开 Agent 会话上下文，且无法跨标签页同步。
- PWA 独立窗口模式（`display: standalone` + `launch_handler`）。MVP 期间复杂度高、浏览器支持度参差，延后评估。
- 桌面拖拽到外部 OS 窗口的能力。Web API 不支持，MVP 不模拟。

## 对 Agent 协议的影响

[agent_protocol_2_cards.md](../protocol/agent_protocol_2_cards.md) 中的卡片 5 态生命周期 `pending / active / completed / dismissed / locked` 需要补一个 **`minimized`** 态表达"归档到 mini dock"的语义；具体字段落位由协议文档负责（本 ADR 不决定字段），此处只记录本次 pivot 触发了该需求。
