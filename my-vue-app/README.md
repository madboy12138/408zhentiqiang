# 408 真题墙（Vue 3 + Vite）

## 当前状态

这是一个以 408 真题训练为核心的学习端 + 管理端项目。

- 学习端已经切到 `vue-router` 驱动：
  - `/practice`
  - `/wrong-book`
  - `/mock-exam`
  - `/mock-exam/session/:sessionId`
  - `/mock-exam/result/:sessionId`
  - `/mock-exam/review/:sessionId`
- 管理端已并入同一个 SPA/router：
  - `/admin/login`
  - `/admin/authoring`
  - `/admin/guides`
  - `/admin/questions`
- 学习端当前主干分层已经稳定为：
  - `router -> app chrome -> route feature view -> stores -> repositories/adapters`
- 普通学习端与管理端都依赖 `backend/` 提供 API、鉴权、题库和上传资源。

## 快速开始

### 1. 启动后端

后端说明见：

- `../backend/README.md`

本地开发通常先启动后端：

```bash
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python scripts/import_questions.py
uvicorn app.main:app --reload --port 8000
```

说明：

- `backend/backend.db` 不再作为仓库文件提交
- 本地数据库 schema 变更后，不保留旧库兼容；请删除 `backend/backend.db` 后重新执行 `python scripts/import_questions.py`
- 首次拉代码后，需要先执行 `python scripts/import_questions.py` 用 `content/questions/` 生成本地数据库题库
- 知识点讲解源位于 `content/guides/`，但学习端只读取已发布讲解；如果还没有发布内容，讲解页会显示系统导读占位
- 之后产生的用户、评论、错题本、模考等数据都只保留在本地数据库

### 2. 启动前端

```bash
cd my-vue-app
npm install
npm run dev
```

生产构建：

```bash
npm run build
```

本地预览：

```bash
npm run preview
```

## 当前学习端能力

- 年份真题刷题
- 专项刷题
- 错题本
- 登录 / 注册 / 找回密码 / 个人资料编辑 / 注销
- 评论、回复、点赞、删除
- 题目标记、作答记录、错题本同步
- 主观题草稿保留、提交回放、再次提交
- 整卷模拟：首页、进行中、结果页、复盘页
- 个人资料弹窗中的整卷统计概览

## 当前路由结构

学习端路由定义见：

- `src/router/index.js`

当前固定路由：

- `/practice`
  - 题库主工作区，承载年份真题与专项刷题抽屉
- `/wrong-book`
  - 错题本主工作区，需要登录
- `/mock-exam`
  - 整卷模拟首页，需要登录
- `/mock-exam/session/:sessionId`
  - 考试进行中，需要登录
- `/mock-exam/result/:sessionId`
  - 考试结果页，需要登录
- `/mock-exam/review/:sessionId`
  - 考试复盘页，需要登录

受保护路由会通过路由守卫要求登录，并在登录成功后回跳原目标地址。

## 前端架构概览

### 壳层与路由

- `src/main.js`
  - 挂载 `App.vue` 并注册 `router`
- `src/App.vue`
  - 只保留 Top Bar、登录/找回密码/头像弹窗和 `RouterView`
- `src/stores/useAppChromeState.js`
  - 管理全局壳状态：
    - 顶栏工作区切换
    - 登录弹窗、头像弹窗
    - 登录后回跳
    - 头像弹窗内的整卷统计刷新

### 路由级 feature 入口

- `src/views/PracticeWorkspaceView.vue`
  - 题库主工作区
- `src/views/WrongBookWorkspaceView.vue`
  - 错题本工作区
- `src/views/MockExamView.vue`
  - 模考首页
- `src/views/ExamSessionView.vue`
  - 模考进行中
- `src/views/ExamResultView.vue`
  - 模考结果页
- `src/views/ExamReviewView.vue`
  - 模考复盘页

### 核心 store

- `src/stores/useQuestionBankStore.js`
  - 年份与题库远程缓存
- `src/stores/usePracticeStore.js`
  - 作答状态单一数据源
- `src/stores/useWrongBookStore.js`
  - 错题本单一数据源
- `src/stores/useCommentsStore.js`
  - 评论线程与交互
- `src/stores/useExamStatsStore.js`
  - 整卷年度统计共享状态
- `src/stores/useMockExamLandingStore.js`
  - 模考首页数据
- `src/stores/useMockExamSessionStore.js`
  - 模考进行中
- `src/stores/useExamResultStore.js`
  - 模考结果页数据
- `src/stores/useExamReviewStore.js`
  - 模考复盘页数据

### 数据层

- `src/repositories/*`
  - 学习端与管理端唯一 HTTP 访问入口
- `src/services/apiClient.js`
  - learning-side shared transport client
- `src/repositories/adminApiClient.js`
  - admin-side shared transport client
- `src/normalizers/*`
  - 题目与考试数据标准化
- `src/adapters/*`
  - 浏览器持久化适配层
  - 当前已显式抽出：
    - `authSessionStorage`
    - `practiceDraftStorage`
- `src/question-types/*`
  - 题型注册表与题型定义

### 结构约束

- `npm run check:cycles`
  - 检查学习端是否出现循环依赖
- `npm run check:structure`
  - 检查学习端分层边界
  - `views/components` 不允许直连 `repositories/services`
  - 非 store composable 不允许内部调用 `useXxxStore()`
  - 除 shared transport client 外，任何前端模块都不允许直接调用 `fetch()`

说明：

- 这里的 `services` 不再承担 HTTP 语义
- 前端网络访问统一收口到 `repositories/*`
- feature / store / composable 只允许依赖 repository，不应绕过 repository 直连 transport client

更完整的索引见：

- `docs/前端架构索引.md`

## 测试与质量保障

### 命令

```bash
npm run build
npm run check:cycles
npm run check:structure
npm run test:unit
npm run test:e2e
npm run test:all
```

### 推荐验收清单

前端改动提交前，至少按下面顺序跑一遍：

```bash
cd my-vue-app
npm run check:structure
npm run test:unit
npm run build
```

如果改动涉及路由主链路、模考闭环、评论、错题本或管理端工作流，再补：

```bash
npm run test:e2e
```

联调或做整轮重构验收时，建议再切到后端目录执行：

```bash
cd ../backend
.\.venv\Scripts\python.exe scripts/check_learning_boundaries.py
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe -m compileall app
```

说明：

- 后端测试建议在 `backend/` 目录下运行
- 优先使用虚拟环境里的 Python，避免系统 `python` 的解释器和模块路径不一致
- `check:structure + test:unit + build` 可以作为前端最小验收集
- `pytest + backend boundary check + compileall` 可以作为后端最小验收集

### 当前测试形态

- 单元测试：Vitest
  - `tests/unit/stores/*`
  - `tests/unit/normalizers/*`
  - `tests/unit/question-types/*`
  - `tests/unit/composables/*`
  - `tests/unit/utils/*`
- E2E：Playwright
  - 当前聚焦最小冒烟集：学习端主链路、模考闭环、主观题、评论核心交互、找回密码、错题本关键回归，以及管理端两条主工作流

测试补齐优先级见：

- `docs/测试补齐优先级.md`

## 题库来源与导入

前端运行时统一通过后端 API 获取题库：

- `GET /api/v1/questions/years`
- `GET /api/v1/questions`
- `GET /api/v1/questions/{question_id}?year=2025`

题目录题源仍维护在：

- `content/questions/`
- `content/questions/录题流程.md`

知识点讲解源维护在：

- `content/guides/`
- `content/guides/讲解录入流程.md`

学习端讲解读取接口：

- `GET /api/v1/guides/resolve`

当前支持两种同步方式：

- 在 `/admin/` 后台直接写入 Markdown 并同步发布到数据库
- 在后端目录执行：

```bash
python scripts/import_questions.py
```

> 注意：这里的导入脚本只负责题目，不负责知识点讲解。讲解内容需要在 `/admin/` 的“讲解工作台”里保存并发布。

## 管理端说明

管理端入口：

- `/admin/`
  - 未登录时跳转到 `/admin/login`
  - 已登录时跳转到 `/admin/authoring`
- `/admin/login`
- `/admin/authoring`
- `/admin/guides`
- `/admin/questions`

当前支持：

- 管理员登录
- 录题工作台：读取、预览、校验、保存 Markdown、上传题图、同步发布
- 讲解工作台：选择学科 / 章节 / 考点，读取、预览、保存 Markdown、上传配图、同步发布
- 题库管理台：检索、详情编辑、关联数据查看

本地开发默认管理员：

- 账号：`admin`
- 密码：`admin123456`

可在后端 `.env` 中通过 `ADMIN_SEED_*` 覆盖。

## 当前仍待继续补的业务点

- 主观题批改 / rubric / 自评 / AI 辅助点评
- 更完整的统计维度：趋势、知识点短板、学习报告
- 正式 refresh token 续期机制
  - 学习端已支持 access token 过期后的自动 refresh 与重试
- 更强的错题复习系统：计划、提醒、排序策略

主观题复盘策略说明见：

- `docs/考试复盘主观题待办.md`

## 资源目录说明

- 题目源：`content/questions/`
- 讲解源：`content/guides/`
- 运行时静态资源：`public/question-assets/`
- 讲解图片资源：`public/guide-assets/`
- 用户上传头像：由后端提供 `/uploads/avatars/...` 静态访问
