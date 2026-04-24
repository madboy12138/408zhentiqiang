---
name: 产品形态 pivot：Web-first
description: 2026-04-22 决定彻底把 kaoyan-agent 调整为 Web-first，删除桌面/本地课程包方向，浏览器插件延后
type: project
---

> **⚠️ 历史 ADR（2026-04-22）快照**
>
> 本文档记录 Web-first pivot 当时的决策。此后产品又经历了 Agent Runtime 重构（2026-04-24，引入 LangGraph + Pydantic AI）。当前完整方向以这两份为准：
>
> - [产品契约 · 卡片系统规范](../ui/card-system.md)
> - [实施计划 · Agent Runtime 重构](../implementation/agent_runtime_rebuild_plan.md)
>
> 本 ADR 第 4、6 节引用的部分文档（`architecture/` `protocol/` `connectors/` `journeys/` `implementation/slices/` 及若干 `decisions/*.md`）已因后续清理不存在，仅保留本份作为决策档案。

**决策日期：** 2026-04-22

**背景：** 此前（2026-04-21）的决策链把 kaoyan-agent 定位为"桌面应用优先（Tauri）"，数据入口走"本地课程包 + 浏览器插件"双路，认证方案基于 Tauri 壳内"粘 token"的开发便利形态。进入 Walking Skeleton 设计阶段后，用户重新评估产品形态，确认 Web-first 才是匹配目标用户（考研备考学生）触达成本、分发摩擦、迭代速度的形态。

## 1. 新的产品形态

| 维度 | 决定 |
|------|------|
| 主形态 | **浏览器内访问的 Web 应用**。域名承载，用户无需下载桌面客户端或浏览器插件 |
| MVP 前端载体 | `apps/web`（即原学习端），改造成 Agent 形态，**不新开 `apps/web-agent`** |
| 桌面客户端 | 不做。`apps/desktop`（Tauri scaffold）**彻底删除** |
| 浏览器插件 | MVP 不做，**延后**。`apps/extension` scaffold 暂留，不纳入 Walking Skeleton 验收 |
| 移动端 | 不做 |

## 2. 被连带砍掉的能力

| 能力 | 处理 | 原因 |
|------|------|------|
| 本地课程包连接器（`connectors/local_course_pack_connector.md`、`journey_4`） | **直接删除** | Web 读不到本地文件夹；File System Access API 兼容性差、权限 UX 不如桌面；不值得为一条次要数据入口保留整套 desktop player 设计 |
| B 站王道课 URL 映射 + 学习收据卡（`journey_3`） | **延后**，随 `apps/extension` 一起 | 依赖浏览器插件注入 content script；MVP 不做插件则这条路不成立 |
| 桌面多窗口/浮窗 | **用 Web portal 在主页面内模拟**（见 `product_form.md`） | 保留"多卡片并置"的产品差异化气质，但承载方式改成同页 portal |
| Tauri webview 打包验证、Tauri 文件系统 API、native messaging | **完全删除** | 没有 shell 就没有这些问题 |

## 3. 被连带保留但需要改造的能力

| 能力 | 改造方向 |
|------|---------|
| 认证 | 复用 `apps/api` 的 `/auth/login`（HS256 JWT）。Web 前端统一从那里拿 access token 存 `localStorage`；调 `apps/agent` 走 `Authorization: Bearer` header |
| SSE 传输 | 放弃 `EventSource`（无法带自定义 header）。前端自建 SSE 客户端，基于 `fetch()` + `ReadableStream`，这样 Bearer token 走 header，不再用 query param 传 token |
| 部署拓扑 | 开发态：Vite dev server 代理 `/api/agent/*` → `apps/agent:8100`；`apps/api` 仍独立端口。生产态：同域部署，nginx 按路径分流到 `apps/api`、`apps/agent`、静态前端 |
| 数据入口 | MVP 只留**手动补录** + **文件导入**（PDF/讲义/笔记）；网页学习连接器和本地课程包都从 MVP 剔除。用户看网课在浏览器外自行完成，学习证据靠用户主动汇报（对话 + 收据卡）生成 |

## 4. 受此决策重写/影响的 ADR

| 文件 | 动作 |
|------|------|
| `decisions/mvp_scope.md` | 重写工程形态段、数据入口段 |
| `decisions/product_form.md` | 改写"多卡片并置"实现方式为 web portal |
| `decisions/tech_stack.md` | 删除 Tauri、`@crxjs/vite-plugin`；新增 Web 部署/认证/SSE 传输决策 |
| `decisions/repo_structure.md` | 删除 `apps/desktop`；标记 `apps/extension` 延后；说明 `apps/web` 改造路径 |
| `decisions/monorepo_context.md` | 更新 "kaoyanAgent 替代 apps/web" 的表述为"kaoyanAgent 就地改造 apps/web" |
| `implementation/kaoyan_agent_slice_plan.md`（原 `walking_skeleton_plan.md`）| 认证方案、SSE 方案、前端代码路径更新 |
| `implementation/slices/walking_skeleton_slice_1.md` | 大范围重写：JWT 存储、fetch+ReadableStream、代码路径从 `apps/desktop` 改 `apps/web`，query-param token 取舍移除 |
| `journeys/journey_3_bilibili_lecture.md` | 置顶加延后 banner |
| `journeys/journey_4_local_course_pack.md` | **删除** |
| `connectors/local_course_pack_connector.md` | **删除** |
| `connectors/web_learning_connector.md` | 置顶加延后 banner |
| `architecture/core_plugin_architecture.md` | 默认 Connector 列表更新（本地课程包除名、Web Learning Runtime 标延后） |
| `product/product_brief.md` | 数据入口段与形态段改写 |
| `product/mvp_roadmap.md` | 数据入口段改写 |
| `README.md`、`decisions/README.md` | 阅读顺序与索引同步 |

## 5. 不因此次 pivot 改变的内容

| 范畴 | 保持 |
|------|------|
| 学科与考试 | 研究生 408（数据结构 / 计组 / 操作系统 / 计算机网络），四科全做 |
| 冷启动方案 | Onboarding 自评 + 8 题摸底测，保持 A+D 组合 |
| 后端 | FastAPI + SQLAlchemy 2 + Alembic + PostgreSQL（`kaoyan_agent` schema）+ pgvector |
| LLM | DeepSeek 首发 + Provider 抽象 |
| Agent 协议 | 消息/卡片/集成三份协议文档（`agent_protocol_{1,2,3}.md`）；对话内卡片的语义不变，只是承载换成 Web |
| 题库/知识点复用 | `content/questions/`、`config/question-bank/syllabus.json`、`gradingRubric` 等 `apps/api` 已有资产继续复用 |
| Walking Skeleton 三切片划分 | Slice 1 管道 / Slice 2 单卡片 / Slice 3 LLM+Onboarding，切片边界不变 |

## 6. Walking Skeleton 被这次 pivot 推翻的具体取舍

原 [walking_skeleton_slice_1.md](../implementation/slices/walking_skeleton_slice_1.md) 中的这些取舍随 pivot 作废：

| 原取舍 | 新取舍 |
|--------|-------|
| "Slice 1 为开发便利用 query param 传 token" | Slice 1 起就必须用 `Authorization` header；SSE 走 fetch+ReadableStream |
| "Tauri 打包验证延到 Walking Skeleton 合入 main 前" | 无此任务，替换为"`apps/web` 构建 + dev server 代理 `/api/agent/*` 验证" |
| 前端代码落 `apps/desktop/src/` | 前端代码落 `apps/web/src/agent/`（或整体改造 `apps/web`，具体结构在 `repo_structure.md` 定） |
| "粘 access token" 登录 | 复用 `apps/api` `/auth/login`，调用 `POST /auth/login` 拿 JWT；未来 refresh 链路也沿用 `apps/api` 的 `/auth/refresh` |

## 7. 风险与取舍

| 风险 | 应对 |
|------|------|
| 没有本地课程包 / 没有插件，MVP 数据入口只剩"手动汇报"，学习证据密度会下降 | MVP 用"学习收据卡"+"问答触发"主动引导汇报；数据密度不够是已知妥协，不是 bug。真流式的证据采集等后续引入 Web Learning Connector（插件）时再补 |
| 浏览器没有桌面级多窗口，分屏/浮窗语义弱化 | 用同页 portal + 抽屉 / 半屏 / 拖拽 mini 面板模拟，`product_form.md` 有详细方案 |
| SSE fetch+ReadableStream 自建客户端比 EventSource 代码多，Last-Event-ID 要自己处理 | 后端 event id 用数据库序列保证单调；前端封装一个 SSEClient，断线时取 `lastEventId` 发头重连 |
| `apps/web` 原学习端路由（如 `/exam-select`、`/wrong-book`、`/mock-exam`）与 Agent 形态冲突 | Walking Skeleton 三切片期间采用**纯增量**策略：只新增 `/agent` 路径，原路由不动，确保 feature 分支原学习端回归正常。合入 main 时另起独立 PR 做"主入口翻转"，把 `/` 指向 `AgentHomeView`，原功能按 journey 5/6 进度渐进迁入卡片（具体见 `repo_structure.md` 的"`apps/web` 改造策略"）|
| 未来如果重启桌面方向需要重做 | 接受。当前阶段产品差异化依赖"触达低摩擦 + 对话内卡片交互"，桌面不是必要条件 |

**How to apply:**
- 所有后续代码、文档、PR 以 Web-first 为默认假设。任何"桌面"、"Tauri"、"本地文件读取"相关讨论视为 out-of-scope，除非显式推翻本 ADR。
- `apps/extension` 代码保留但**不合入 main**，也不纳入 Walking Skeleton 任何切片验收；Walking Skeleton 合入 main 后另起 track。
- `apps/desktop` 的物理删除由 Walking Skeleton **Slice 1 的 step 0** 执行（见 [walking_skeleton_slice_1.md](../implementation/slices/walking_skeleton_slice_1.md) §0）；在此之前 `feature/kaoyan-agent` 分支保留空目录，任何涉及该目录的新代码 PR 不接受。
