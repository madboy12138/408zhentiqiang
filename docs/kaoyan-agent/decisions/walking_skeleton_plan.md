---
name: MVP Walking Skeleton 切片方案（Web-first 版）
description: Onboarding→Diagnostic→Plan→Greeting 端到端最小链路，分 3 slice；Web 登录接入 apps/api，SSE 自建 fetch+ReadableStream
type: project
---

**锚决策：** [web_first_pivot.md](./web_first_pivot.md)（2026-04-22 pivot）；[tech_stack.md](./tech_stack.md)；[repo_structure.md](./repo_structure.md)

**确认日期：** 2026-04-22（Web-first 版）
**覆盖：** MVP 旅程 #1 完整 + #2 最薄（仅次日 greeting 模板）
**不覆盖：** #3（延后，随 apps/extension）/ #4（**删除**）/ #5 / #6 / #7 / #8 / #12（Walking Skeleton 完成后逐步补）

**当前实现状态：** Slice 1 / Slice 2 / Slice 3 已在 `feature/kaoyan-agent` 提交为 commit `fa6bbbc`；当前 `/agent` 已完成四科基础自评 → 8 题诊断 → DeepSeek 14 天计划 → adopt → 次日 greeting 链路。

## 3 切片依赖图

```
apps/api U1 迁移（public.users 加 3 列）
       ↓
Slice 1 管道（登录接入 apps/api + fetch+ReadableStream SSE + thread + 4 表）
       ↓
Slice 2 单卡往返（self_assessment + cards/action + idempotency）
       ↓
Slice 3 LLM + Onboarding 全流程（4 卡 + DeepSeek + greeting）
```

每片结束独立演示；`feature/kaoyan-agent-slice-{1,2,3}` sub-branch 从 `feature/kaoyan-agent` 分出。

## Slice 1：管道打通

| 项 | 内容 |
|---|------|
| **Step 0**（首个提交）| (a) `apps/api` alembic `0008_user_kaoyan_agent_fields.py`：`public.users` 加 `email` / `auth_mode` / `local_uuid`；(b) `git rm -rf apps/desktop` + 清 `package.json` 里的 `dev:desktop` 等脚本 |
| 新建表 | `kaoyan_agent.sessions` / `threads` / `messages` / `idempotency_keys` |
| 后端 | `apps/agent` Alembic init（`version_table=alembic_version_kaoyan_agent` + schema 隔离）；`/healthz` / `/me`（JWT→BIGINT user_id）/ `POST /threads`（建主线，`kind='home'` 幂等）/ `GET /threads/{id}/stream`（SSE echo，**Authorization header**）|
| Auth | `app/core/security.py` HS256 + 从 `sub` 查 `public.users.account`→`users.id` BIGINT；**只从 Authorization header 取 token**，拒绝 query param/cookie |
| CORS | `apps/agent` dev 允许 `http://localhost:5173` + `allow_credentials: true` + `allow_headers` 含 `Authorization` / `Last-Event-ID` |
| 前端 | `apps/web/src/` 纯增量：新增 `/agent` 路由（**不动默认路由 `/`**）；`services/sseClient.js`（JS，不是 TS）；`stores/thread.js`；AgentHomeView；登录页 + session / refresh **全部复用现用 [authSessionStorage.js](../../apps/web/src/adapters/authSessionStorage.js) + [apiClient.js](../../apps/web/src/services/apiClient.js)**，不新写 auth 相关代码 |
| 前端代理 | `apps/web/vite.config.js` 追加 `/api/agent/*` → `http://localhost:8100`（不替换其它配置）|
| 验收 | 现用登录 → 访问 `/agent` → SSE 建联 → 后端 echo `hello, user_id=<bigint>` → 前端渲染；断网 5s 自动续传（`Last-Event-ID` header）；原 `/exam-select` / `/wrong-book` 等路由回归正常 |
| 规模 | 后端 ~400 行；前端 ~250 行（复用现用 auth/refresh 后代码量比原估算低 150 行）|

## Slice 2：单卡片往返

| 项 | 内容 |
|---|------|
| 新建表 | `self_assessments` / `learning_activities`（最小字段，`alignment` 先留空）|
| 后端 | `POST /cards/action` 统一入口 + `idempotency_key` 5min 缓存；`self_assessment` handler：写 2 表事务 → SSE `card.update state=completed` |
| 推卡触发 | 硬编码：登录后首 Thread 无 `self_assessment` 记录 → 自动推（Slice 3 改由 LLM 决定）|
| Schema 校验 | 后端 `jsonschema` 按 `card_schemas/self_assessment.schema.json` 校验 |
| 前端 | `apps/web/src/components/cards/registry.ts` + `cards/SelfAssessment.vue` + `services/actions.ts`（idempotency_key 生成 uuid v4）|
| 验收 | 首次登录见卡 → 填 4 科 → 提交 → DB 2 表各 1 条；同 idempotency_key 重复 POST 返缓存；故意 5xx 验回滚 |
| SSE 策略 | 整包一次发（state pending→active），真流式延后 |
| 规模 | 后端 ~600 行；前端 ~500 行 |

## Slice 3：LLM + 完整 Onboarding

| 项 | 内容 |
|---|------|
| 新建表 | `diagnostic_tests` / `diagnostic_answers` / `study_plans` / `plan_tasks` / `user_knowledge_states` / `user_activity_streaks` / `plan_generations`（LLM 日志）|
| LLM 封装 | `services/deepseek.py`（httpx async）；`services/llm_plan.py`（`response_format=json_object` + Pydantic 校验 + `asyncio.to_thread` 后台 DB 写入）；`prompts/plan_generate.md`（frontmatter `version: 1.0`）|
| 8 题诊断 | 固定 curation：`apps/agent/app/data/diagnostic_seed_408.json`（每科 2 题，全 single_choice）；启动时校验 8 题都存在且 `answer_type='single_choice'` |
| 计划生成 | 输入：self_assessment + diagnostic + mastery 摘要；prompt 当前要求 16 个任务，后端 validator 接受 15-30 个任务；后端校验 + 落 `study_plans`(`is_active=FALSE` 预览态)；`adopt` 置 `is_active=TRUE` |
| Greeting | 规则引擎（非 LLM）：`last_active_date` 差值 → 模板填 streak / pinned refs / 固定 3 条 bubbles |
| 新 handlers | `diagnostic_test.submit` / `plan_card.adopt` / `plan_card.regenerate` |
| 前端 | 4 renderer：`OnboardingWelcome` / `DiagnosticTest` / `PlanCard` / `Greeting`；Onboarding 状态机（按卡 state 流转）；主页聚合（未完 Onboarding 只显 Onboarding）|
| 验收 | 新用户 0→Plan 端到端；次日登录 greeting `streak=1` |
| 降级 | DeepSeek 空 API key / timeout / HTTP error / invalid JSON / schema violation → plan_card active + error + regenerate；已覆盖空 key、schema violation 与端到端 degrade 路径 |
| 规模 | 后端 ~1500 行；前端 ~1200 行 |

## P1-P5 已确认项（Slice 3 提交状态）

| # | 项 | 状态 |
|---|---|------|
| P1 | `apps/api` access token claims 格式 | **已确认**：`sub` / `type="access"` / `iat` / `exp` / `jti`（见 [../architecture/walking_skeleton_slice_1.md](../architecture/walking_skeleton_slice_1.md) §1）|
| P2 | `apps/agent` 是否注册自己用户（`email/auth_mode/local_uuid` 使用时机）| Slice 1 **不用**，只读 account→id |
| P3 | 8 题诊断题单 | **已确认并实现**：固定 8 题 seed，位于 `apps/agent/app/data/diagnostic_seed_408.json` |
| P4 | 计划生成范围 | **已确认并实现**：从生成日开始的 14 天计划 |
| P5 | Greeting 模板数 | **已确认并实现**：固定 1 张 greeting 卡 + 3 条 bubbles（plan / review / practice）|

## Walking Skeleton 延后项

| 功能 | 延后到 |
|------|-------|
| Deep 诊断（20+ 题）| Onboarding v1.1 |
| watch_receipt / practice / wrong_book / concept / ad_hoc / retrospective | Walking Skeleton 合并后 |
| **浏览器插件 + B 站王道课看课链路（journey_3）** | **Walking Skeleton 合入 main 后另起 track** |
| **本地课程包（journey_4）** | **删除，不再规划** |
| 推荐气泡规则优化 | 先固定 3 条模板 |
| Pinned Cards 规则引擎 | 静态 1 张（Onboarding 未完则 pin welcome）|
| 真流式 SSE 卡片 | v1.1 |
| pgvector | v1.1 |
| 卡片 `minimized` 态 + mini dock | v1.1（[product_form.md](./product_form.md) 中 portal 方案的归档态，MVP 期间可先只支持 active/completed，归档态 UI 占位即可）|

## Web-first pivot 触发的与旧版差异

| 维度 | 旧版（桌面/Tauri）| 新版（Web-first）|
|------|-----------------|----------------|
| 登录 | Slice 1 粘 access token，Slice 2+ 再做正式登录 | Slice 1 直接复用 `apps/web` 现用登录页 + `apps/api /auth/login` |
| SSE 认证 | Slice 1 用 query param `?token=` | Slice 1 起用 `Authorization: Bearer` + 自建 fetch+ReadableStream |
| 前端目录 | `apps/desktop/src/` | `apps/web/src/`（就地增量，见 [repo_structure.md](./repo_structure.md)）|
| 前端语言 | 预设 TS（Tauri 脚手架带 TS）| **JavaScript + JSDoc**（对齐现用 `apps/web` 技术栈，避免 TS 迁移成本）|
| 主入口路由 | 直接把默认路由指向 Agent | Slice 1 只新增 `/agent` 路径，保留 `/` / `/exam-select` 等原路由；合入 main 时另起独立 PR 翻转主入口 |
| session 存储 | `localStorage.kaoyan_agent_access_token` | 复用现用 `sessionStorage` key `auth.session.v1`（[authSessionStorage.js](../../apps/web/src/adapters/authSessionStorage.js)）|
| Refresh 机制 | httpOnly cookie（不存在，错误假设）| body `{refreshToken}`，复用现用 [apiClient.js](../../apps/web/src/services/apiClient.js) 的 401 自动 refresh + 单飞 Promise |
| 打包验证 | Tauri 打包延到合入 main 前 | **无此任务**，替换为 Vite build + dev server 代理验证 |

**How to apply:**
- Walking Skeleton 分支策略：每 slice 一个 sub-branch `feature/kaoyan-agent-slice-{n}` → 合回 `feature/kaoyan-agent`
- 每 slice 必做 Stop & Evaluate，不跳过
- 每 slice 的验收脚本是 PR merge gate
- 超出本切片范围的功能 MUST 推到 Walking Skeleton 合并后（避免 scope creep）
- 任何插件、桌面、本地文件读取相关代码不接受进入任何 slice
