---
name: kaoyanAgent 仓库结构与迁移方案（Web-first 版）
description: MVP 仓库归属：就地改造 apps/web 承载 Agent，apps/desktop 删除，apps/extension 保留但延后
type: project
---

**锚决策：** [web_first_pivot.md](./web_first_pivot.md)（2026-04-22 pivot）

**2026-04-21 基础：** kaoyanAgent 并入 `D:/StudyProgram/408zhentiqiang/` monorepo，不维护独立 repo。

**2026-04-22 调整：** 原计划新建 `apps/desktop` / `apps/extension` 承载前端；pivot 后改为就地改造 `apps/web`。

## 目标目录结构

```
408zhentiqiang/
├── apps/
│   ├── api/              # 保留：原 FastAPI 后端（题库/批改/展示 + /auth/login + /auth/refresh）
│   ├── agent/            # 新增：kaoyanAgent 后端（FastAPI，Agent 能力）
│   ├── web/              # 改造：就地替换为 Agent 前端（Vue 3）
│   ├── admin/            # 过渡：原管理端，MVP 跑通后删除
│   └── extension/        # 延后：浏览器插件 scaffold 保留，不纳入 MVP
├── packages/
│   └── frontend-shared/  # 继续使用
├── config/               # 考试定义、知识点树（syllabus.json）继续使用
├── content/              # 题目 Markdown 源继续使用
├── assets/               # 题图继续使用
└── docs/
    ├── kaoyan-agent/     # 本目录
    └── ...               # 保留原有文档
```

**已删除目录：** `apps/desktop`（Tauri scaffold）。commit `d9ea2f1` 创建，本 pivot 后下次改到该目录时清空。

## `apps/web` 改造策略

原 `apps/web` 是考研真题的学习端（路由：`/exam-select`、`/wrong-book`、`/mock-exam`、`/special-practice` 等）。最终目标是**把主入口换成 Agent**，但 Walking Skeleton 三切片期间采用"**纯增量**"策略：只新增 `/agent` 路径，不动任何现有路由，避免 feature 分支上原学习端被破坏。

| 路由 | Slice 1–3 期间 | 合入 main 时 |
|------|---------------|-------------|
| `/` | 保留为 `ExamSelectionView`，不动 | 另起独立 PR：把 `/` 指向 `AgentHomeView`，原考试选择挂到 `/exam-select` 或由 Agent 的"考试切换卡片"承接 |
| `/agent` | **新增**，指向 `AgentHomeView`（Slice 1 起点）| 保留 |
| `/login` | 复用现用登录页，不动 | 不动 |
| `/exam-select` | 不动 | 保留为"切换考试目标"的 fallback |
| `/wrong-book` | 不动 | 数据能力复用，UI 渐进迁到 Agent 错题本卡片（跟随 journey 6）|
| `/mock-exam` / `/special-practice` | 不动 | 同上，跟随 journey 5 推进 |
| `/training-center` 等其他 | 不动 | Walking Skeleton 合入 main 后统一评估 |

> **主入口翻转 PR** 不属于 Walking Skeleton 任何切片，单独评审 + 上线。Slice 1–3 的合并目标是 `feature/kaoyan-agent`，不是 main。

前端代码物理组织（**JavaScript + JSDoc**，对齐现用 `apps/web` 技术栈）：

```
apps/web/src/
├── main.js                     # 不动
├── App.vue                     # Slice 1 不动；Slice 2 起在 router-view 外层加卡片 portal 容器
├── router/
│   └── index.js                # 改：新增 /agent 路由；其它路由不动
├── views/
│   ├── AgentHomeView.vue       # 新增：Agent 对话主页（Slice 1：Thread；Slice 3：+ Pinned + 气泡）
│   └── ...                     # 旧 views 全保留
├── adapters/
│   └── authSessionStorage.js   # 复用现用 session channel，不改
├── components/
│   ├── agent/                  # 新增：MessageList / MessageItem / PromptBubbles / MiniDock
│   └── cards/                  # Slice 2 起新增：卡片 registry + 各 card renderer
├── stores/
│   ├── thread.js               # 新增（Slice 1）：主 Thread + messages[]
│   └── cards.js                # 新增（Slice 2）：卡片状态机（含 minimized / pinned）
├── services/
│   ├── apiClient.js            # 复用现用：已含 401 自动 refresh + 单飞 Promise
│   └── sseClient.js            # 新增（Slice 1）：自建 fetch+ReadableStream SSE 客户端
└── composables/
    └── agent/                  # 新增：useAgentThread / useCardAction 等
```

> **原则：**
> - 新增代码默认放 `apps/web/src/{views,components,stores,services,composables}` 下，以 `agent/` 目录或文件命名前缀区分
> - 旧代码不重构、不改名、不删，除非其路由被显式迁移到 Agent 卡片（Walking Skeleton 合入 main 后）
> - **auth / refresh 相关一概复用现用 `authSessionStorage.js` + `apiClient.js`**，不再新写 `apiAgent.js` / `stores/auth.js` 等重复层
> - 语言保持 JavaScript + JSDoc；不在 Walking Skeleton 期间做 TS 迁移

## `apps/extension` 处置

- 保留现有 scaffold（commit `d9ea2f1` 创建）
- **不纳入 Walking Skeleton 任何切片验收**
- **不合入 main**，即使其他部分合入 main 也留在 `feature/kaoyan-agent-extension` 或类似 sub-branch
- Walking Skeleton 合入 main 后独立启动浏览器插件 track，届时连带恢复 [journey_3_bilibili_lecture.md](./journey_3_bilibili_lecture.md) 和 [../connectors/web_learning_connector.md](../connectors/web_learning_connector.md)

## `apps/desktop` 处置

- **彻底删除**
- 物理删除动作由 Walking Skeleton **Slice 1 的 step 0** 在 `feature/kaoyan-agent-slice-1` 分支首个提交完成（见 [../architecture/walking_skeleton_slice_1.md](../architecture/walking_skeleton_slice_1.md) §0）
- 删除后无后续 track

## 执行状态

- [x] docs 物理迁移（commit `d9ea2f1`）
- [x] `apps/agent` / `apps/desktop` / `apps/extension` scaffold 初次创建（commit `d9ea2f1`）
- [ ] `apps/desktop` 删除（Slice 1 step 0 执行）
- [ ] `apps/web` 改造（Walking Skeleton Slice 1 起动工，见 [../architecture/walking_skeleton_slice_1.md](../architecture/walking_skeleton_slice_1.md)）
- [x] `feature/kaoyan-agent` 分支：已建立并在用
- [ ] `feature/kaoyan-agent-slice-{1,2,3}` sub-branch：未建

## 分支策略

- `feature/kaoyan-agent`：长期 feature 分支，MVP 跑通后合入 main
- `feature/kaoyan-agent-slice-{1,2,3}`：从 `feature/kaoyan-agent` 分出，每切片合回主 feature 分支
- `feature/kaoyan-agent-extension`（未来）：Walking Skeleton 合入 main 后开启的插件 track
- main：保持旧 `apps/web` 与 `apps/admin` 可运行，直到 Walking Skeleton 合入；合入时一次性替换主入口

## How to apply

- 所有 kaoyanAgent 新前端代码默认写入 `apps/web/src/` 下，以 `agent/` 相关命名聚合。
- 所有 kaoyanAgent 新后端代码默认写入 `apps/agent/`，独立 requirements.txt 和 venv，但测试和 lint 工具配置复用 `apps/api` 的约定。
- 所有 kaoyanAgent 设计文档新版本写入 `docs/kaoyan-agent/`；`d:/StudyProgram/kaoyanAgent/docs/` 视为只读归档。
- 新增 npm script 统一写入 `408zhentiqiang/package.json`（如 `dev:agent`、`dev:web`；`dev:desktop` 删除；`dev:extension` 保留但不默认跑）。
- 任何涉及 `apps/desktop` 的新代码 PR **不接受**。
- 任何涉及 `apps/extension` 的 PR 不合入 main，但可以在 sub-branch 正常开发。
