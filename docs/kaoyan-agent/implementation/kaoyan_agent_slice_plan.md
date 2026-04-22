---
name: kaoyan-agent Slice 实施计划
description: 从 Walking Skeleton（Slice 1-3 onboarding 主链路）起步按旅程逐 slice 扩展；当前 Slice 1-9 已完成、Slice 10-12 规划中、Slice 13-22 为 v2.1 文档对齐 track
type: project
---

**锚决策：** [web_first_pivot.md](../decisions/web_first_pivot.md)（2026-04-22 pivot）；[tech_stack.md](../decisions/tech_stack.md)；[repo_structure.md](../decisions/repo_structure.md)；[../学习Agent产品设计文档_v2.2.docx](../学习Agent产品设计文档_v2.2.docx)（v2.2 对齐目标）

**最近更新：** 2026-04-23（Slice 9 落地：Journey #12 `learn_concept` 分支、首个副作用工具 `write_learning_activity` + `classify_ad_hoc_intent` / `fetch_concept_explanation` + `concept_explanation_card` + 0007 迁移 `ad_hoc_intents` / `concept_explanations` + Slice 8 §13.1 副作用工具硬前置 4 条；inline_service 拆分为 `inline/{context,events,prompts,thread_io,tool_runner}.py`；Slice 10 由骨架升级为实施级草稿）
**原始范围（Walking Skeleton）：** MVP 旅程 #1 完整 + #2 最薄（仅次日 greeting 模板），分 Slice 1-3
**当前实际范围：** Walking Skeleton 主链路已于 Slice 3 完成；Slice 4-12 按旅程继续扩（Slice 9 `learn_concept` 分支已落地）；Slice 13-22 为独立 track，面向 v2.1 产品文档对齐（架构层、信息架构、主动性框架）
**实施模式：** 每个 slice 一个 sub-branch `feature/kaoyan-agent-slice-{n}` → 合回 `feature/kaoyan-agent`；每 slice 以验收脚本作为 PR merge gate；超出当前 slice 的功能 MUST 推到下一 slice（避免 scope creep）

## Slice 状态总览

| Slice | 主题 | 旅程 | 状态 | 关键 commit / 文档 |
|---|---|---|---|---|
| 1 | 管道打通（登录接入 apps/api + fetch+ReadableStream SSE + thread + 4 表） | 基础设施 | 已完成 | `3b3c518` / `ae636d9` / `964d7ff` / `5060b27` / `c869dd6`；[slice_1 文档](./slices/walking_skeleton_slice_1.md) |
| 2 | 单卡往返（`self_assessment` + `cards/action` + idempotency） | #1 薄片 | 已完成 | `bf2e245` / `17f6a11` / `38d6703` / `4a9d9b6`；[slice_2 文档](./slices/walking_skeleton_slice_2.md) |
| 3 | LLM + 完整 Onboarding + Greeting（8 题诊断 → DeepSeek 14 天计划 → adopt → 次日 greeting） | #1 / #2 | 已完成 | `b46899d` / `fa6bbbc` / `f165f43`；[slice_3 文档](./slices/walking_skeleton_slice_3.md) |
| 4 | Plan-Driven Practice（plan_task 点击 → 练习 thread → 10 题单选 → 错题入本 → plan_card 打勾） | #5 | 已完成 | `12068bd` / `4675507`；[slice_4 文档](./slices/walking_skeleton_slice_4.md) |
| 5 | Wrong Book Review（SRS 到期选题 → 10 题复习 → `mastered` 判定 → plan_card + `wrong_book_card` 同步） | #6 | 已完成 | [slice_5 文档](./slices/walking_skeleton_slice_5.md) |
| 6 | Inline Concept Explainer（题卡下"问 Agent" + 真流式 SSE + Markdown/KaTeX + `concept_explained` 写入） | #7 | 已完成 | `466c759`；[slice_6 文档](./slices/walking_skeleton_slice_6.md) |
| 7 | Daily Retrospective + Streak 面板（D+1 首开自动复盘卡 + 7 段证据聚合 + LLM 结构化评价 + 生成明日计划 + 未完成滚入 ≤3 次） | #8 | 已完成 | [slice_7 文档](./slices/walking_skeleton_slice_7.md) |
| 8 | LLM Tool-Calling 编排地基（home-origin inline + DeepSeek `tools` + registry + 3 轮循环 + 2 个只读烟雾工具 `get_today_plan` / `get_mastery_summary`） | #7 Q12 / #12 前置 | 已完成 | [slice_8 文档](./slices/walking_skeleton_slice_8.md) |
| 9 | Ad-hoc 概念学习（`classify_ad_hoc_intent` + `fetch_concept_explanation` + 首个副作用工具 `write_learning_activity` + 新卡 `concept_explanation_card` + 0007 迁移 `ad_hoc_intents` / `concept_explanations` / `learning_activities.alignment` CHECK + Slice 8 §13.1 副作用工具硬前置 4 条） | #12（`learn_concept` 分支；`practice_topic` / `switch_plan` / `watch_lecture` 等分支延后） | 已完成 | `33c6fe4` / `e727249` / `35792fb` / `7967272`；[slice_9 文档](./slices/walking_skeleton_slice_9.md) + [journey_12 文档](../journeys/journey_12_ad_hoc_learning.md) |
| 10 | Ad-hoc 刷题（`search_questions_by_point` + 首个跨 thread 副作用工具 `create_ad_hoc_practice_session` + 新卡 `ad_hoc_practice_launch_card` + concept 卡 `practice_with_concept` 接通；practice thread 起点后全链路复用 Slice 4；`practice_sessions` 加 `origin` / `ad_hoc_intent_id` 列） | #12（`practice_topic` 分支 + A8 + A11；`switch_plan` / 复盘双栏融合 延后） | 规划中 | [slice_10 文档](./slices/walking_skeleton_slice_10.md) |
| 11 | 复盘双栏融合 + Agent 主动推 replan_suggestion_card（`daily_retrospective:2` 扩 `off_plan_activities[]` / `deviation_rate_day` / `deviation_rate_week`；首个"主动推卡"：`replan_suggestion_card` 在连续 ≥5 次 `ad_hoc_far` 时自动推；`ad_hoc_far_counter_service` + `replan_suggestion_decisions` 表；accept handler 占位待 Slice 12 接 `propose_plan_regenerate`） | #8 + #12 闭环（A7 阈值 + 复盘融合；`switch_plan` 永久版延后 Slice 12） | 规划中 | [slice_11 文档](./slices/walking_skeleton_slice_11.md) |
| 12 | `switch_plan` 全链路（今日 swap + 永久 regenerate + 24h 撤销；新工具 `propose_plan_swap` / `apply_plan_swap` / `propose_plan_regenerate` / `apply_plan_regenerate` / `undo_plan_revision`；新卡 `plan_swap_confirm_card` / `plan_regenerate_preview_card`；迁移 `0010_slice12_plan_override_and_revisions`：`study_plans.manual_override / override_until_date / override_reason` + `plan_revisions` 表 + `replan_suggestion_decisions.resulted_in_revision_id`；闭合 Slice 11 accept handler） | #12（A5 + A6 + `switch_plan` 分支）+ 闭合 Slice 11 `replan_suggestion_card`；`watch_lecture` 因数据连接器未建延后 | 规划中 | [slice_12 文档](./slices/walking_skeleton_slice_12.md) |
| 13 | **v2.1 对齐** · User / Goal / Subject 三层数据模型地基（新表 `goals` / `subjects`；现有表加 `goal_id` / `subject_id` nullable FK；onboarding 自动建默认 Goal "考研 408" + 4 Subject + `group_tag='408'`；历史数据按 point_id 回填；alignment 服务升级但不改 Slice 9 口径） | v2.1 §4.6 | 规划中 | [slice_13 文档](./slices/walking_skeleton_slice_13.md) |
| 14 | **v2.1 对齐** · 左栏时间线卡片库（`AgentHomeView` 升级两栏 240px + flex-1；时间线按时间倒序 + 日期分组 + 色点 + 竖线；类型筛选 tab；搜索；跳转对话 `highlight-flash` 2s；新 API `GET /timeline`） | v2.1 §2.2 / §2.2.1 / §3.4 | 规划中 | [slice_14 文档](./slices/walking_skeleton_slice_14.md) |
| 15 | **v2.1 对齐** · 面包屑导航 + Goal/Subject 切换（§2.2.2 状态矩阵 · 渐进式暴露；单 Goal 单 Subject 完全隐藏；MVP 默认 2 级面包屑；Subject 切换 popover；Goal 视图 stub；URL query 驱动） | v2.1 §2.2.2 / §4.6.5 | 规划中 | [slice_15 文档](./slices/walking_skeleton_slice_15.md) |
| 16 | **v2.1 对齐** · 钉住区三层归属 + 408 `group_tag` 聚合（新表 `pinned_cards(scope)`；📌 → PinScopePicker 三选一；钉住区 3 tab；Goal 视图按 group_tag 聚合 4 科紫色竖线 + 加权合计进度） | v2.1 §2.2.3 / §4.6.2 / §4.7.3 | 规划中 | [slice_16 文档](./slices/walking_skeleton_slice_16.md) |
| 17 | **v2.1 对齐** · Goal 阶段计划（三种计划分层 L1）（硬模板 `goal_phase_templates.json` 基础/强化/冲刺期；复用 `study_plans(scope='goal')`；`GoalPhaseTimeline` 横向甘特；`home_orchestrator.md` v1.3 注入阶段上下文） | v2.1 §4.7 / §4.7.1 | 规划中 | [slice_17 文档](./slices/walking_skeleton_slice_17.md) |
| 18 | **v2.1 对齐** · Subject 执行计划裂解（三种计划分层 L2）（原 14 天 plan 升级为按 4 Subject 并列；`subject_plan_allocator` 按 Goal 阶段 emphasis + 自评 gap 加权；`plan_generate.md` v1.2；Subject 视图 plan_card 过滤；Goal 视图本周任务热力图） | v2.1 §4.7.1 / §4.7.2 | 规划中 | [slice_18 文档](./slices/walking_skeleton_slice_18.md) |
| 19 | **v2.1 对齐** · 笔记卡（Core 四大核心卡最后一张）（新表 `notes`；新工具 `create_note`；概念卡 / 复盘卡 "📝 收藏为笔记" handler；`NoteCard` / `NoteDrawer` Markdown + KaTeX 编辑；时间线新增"笔记"筛选；可钉住） | v2.1 §1.4 / 附录 B.4 | 规划中 | [slice_19 文档](./slices/walking_skeleton_slice_19.md) |
| 20 | **v2.1 对齐** · AI 主动建议 L1-L4 强度框架（新表 `suggestion_events` / `user_preferences`；`suggestion_service` + `trigger_service`；L1 卡片角标 / L2 琥珀左边框 / L3 `/agent/inbox` 骨架 / L4 红色气泡；Slice 11 `replan_suggestion_card` 接入为首个 L4 实例；主动性档位 4 档可调；自证原则强制带 reasoning） | v2.1 §7 / §9.2 | 规划中 | [slice_20 文档](./slices/walking_skeleton_slice_20.md) |
| 21 | **v2.1 对齐** · 承诺兑现 + 未完成追踪（新表 `commitments`；副作用工具 `register_commitment`；事件型 / 时间型两档；紫色左边框 + 🔖 兑现卡；`open_loops_card` 合并 in_progress session / pending commitments / rolled plan_tasks 三色显示；7 天自动过期；§8.5 三条底线强制） | v2.1 §8.1 / §8.2 / §8.3 / §8.5 | 规划中 | [slice_21 文档](./slices/walking_skeleton_slice_21.md) |
| 22 | **v2.1 对齐** · 用户主动关联 · @ 引用 + 选区生成（新表 `card_relations`；`@` composer popover 引用卡片进 system prompt；选区 4 按钮 toolbar → 出题 / 笔记 / 提问 / 关联；新工具 `link_cards`；"关联不等于生成"兜底；拖拽 / 多选延后 Slice 23+） | v2.1 §6.1 / §6.3 / §6.4 / §6.6 | 规划中 | [slice_22 文档](./slices/walking_skeleton_slice_22.md) |

## 3 切片依赖图（Walking Skeleton 原初架构，保留作历史参考）

```
apps/api U1 迁移（public.users 加 3 列）
       ↓
Slice 1 管道（登录接入 apps/api + fetch+ReadableStream SSE + thread + 4 表）
       ↓
Slice 2 单卡往返（self_assessment + cards/action + idempotency）
       ↓
Slice 3 LLM + Onboarding 全流程（4 卡 + DeepSeek + greeting）
```

Slice 3 收尾即 Walking Skeleton 主链路达成。Slice 4+ 属于 Walking Skeleton 之后的按旅程扩展，沿用相同命名节奏与 sub-branch 工作流。

## Slice 1：管道打通（已完成）

| 项 | 内容 |
|---|------|
| **Step 0**（首个提交）| (a) `apps/api` alembic `0008_user_kaoyan_agent_fields.py`：`public.users` 加 `email` / `auth_mode` / `local_uuid`；(b) `git rm -rf apps/desktop` + 清 `package.json` 里的 `dev:desktop` 等脚本 |
| 新建表 | `kaoyan_agent.sessions` / `threads` / `messages` / `idempotency_keys` |
| 后端 | `apps/agent` Alembic init（`version_table=alembic_version_kaoyan_agent` + schema 隔离）；`/healthz` / `/me`（JWT→BIGINT user_id）/ `POST /threads`（建主线，`kind='home'` 幂等）/ `GET /threads/{id}/stream`（SSE echo，**Authorization header**）|
| Auth | `app/core/security.py` HS256 + 从 `sub` 查 `public.users.account`→`users.id` BIGINT；**只从 Authorization header 取 token**，拒绝 query param/cookie |
| CORS | `apps/agent` dev 允许 `http://localhost:5173` + `allow_credentials: true` + `allow_headers` 含 `Authorization` / `Last-Event-ID` |
| 前端 | `apps/web/src/` 纯增量：新增 `/agent` 路由（**不动默认路由 `/`**）；`services/sseClient.js`（JS，不是 TS）；`stores/thread.js`；AgentHomeView；登录页 + session / refresh **全部复用现用 [authSessionStorage.js](../../../apps/web/src/adapters/authSessionStorage.js) + [apiClient.js](../../../apps/web/src/services/apiClient.js)**，不新写 auth 相关代码 |
| 前端代理 | `apps/web/vite.config.js` 追加 `/api/agent/*` → `http://localhost:8100`（不替换其它配置）|
| 验收 | 现用登录 → 访问 `/agent` → SSE 建联 → 后端 echo `hello, user_id=<bigint>` → 前端渲染；断网 5s 自动续传（`Last-Event-ID` header）；原 `/exam-select` / `/wrong-book` 等路由回归正常 |
| 规模 | 后端 ~400 行；前端 ~250 行（复用现用 auth/refresh 后代码量比原估算低 150 行）|

## Slice 2：单卡片往返（已完成）

| 项 | 内容 |
|---|------|
| 新建表 | `self_assessments` / `learning_activities`（最小字段，`alignment` 先留空）|
| 后端 | `POST /cards/action` 统一入口 + `idempotency_key` 5min 缓存；`self_assessment` handler：写 2 表事务 → SSE `card.update state=completed` |
| 推卡触发 | 硬编码：登录后首 Thread 无 `self_assessment` 记录 → 自动推（Slice 3 改由 LLM 决定）|
| Schema 校验 | 后端 `jsonschema` 按 [self_assessment.schema.json](../protocol/card_schemas/self_assessment.schema.json) 校验 |
| 前端 | `apps/web/src/components/agent/cards/registry.js` + `cards/SelfAssessmentCard.vue` + `services/cardActionClient.js`（idempotency_key 生成 uuid v4）|
| 验收 | 首次登录见卡 → 填 4 科 → 提交 → DB 2 表各 1 条；同 idempotency_key 重复 POST 返缓存；故意 5xx 验回滚 |
| SSE 策略 | 整包一次发（state pending→active），真流式延后 |
| 规模 | 后端 ~600 行；前端 ~500 行 |

## Slice 3：LLM + 完整 Onboarding（已完成）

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

## Slice 4：Plan-Driven Practice（已完成）

| 项 | 内容 |
|---|------|
| 新建表 | `practice_sessions`（含 `strategy_json` + partial unique `uq_ps_user_plan_task_in_progress WHERE status='in_progress'`） / `question_attempts` |
| 迁移 | `0004_slice4_practice.py`：`threads.kind` CHECK 扩 `practice`；`learning_activities.type` 扩 `practice_session`；`ref_type` 扩 `study_plan`；Slice 3 `plan_adoption` 修正 |
| 锚决策 | [journey_5_practice.md](../journeys/journey_5_practice.md) P1–P10 |
| 选题策略 | 三档：`plan_aligned_by_points` → `plan_aligned_by_section` → `plan_aligned_relaxed` |
| 后端 | `practice_service`（`with_for_update` 锁会话 + `begin_nested + IntegrityError` UPSERT）；`PracticeQuestionSubmitHandler` + `PlanCardStartPracticeHandler`；finish 时写 `LearningActivity`、打勾 `plan_card`、错题入 `public.wrong_book_items`（legacy shape） |
| 前端 | `/agent/practice/:threadId` + `useAgentPracticeStore` + `PracticeQuestionCard` + `PracticeSummaryCard`；`PlanCard` 放开 practice task 点击 |
| 测试 | `tests/test_practice_slice4.py` 覆盖 thread 复用 / plan_task_invalid / 三档策略 / 10 题全流程 / 强制错误回滚 / 元数据保留 |
| 文档 | [slice_4 文档](./slices/walking_skeleton_slice_4.md) |

## Slice 5：Wrong Book Review（已完成）

| 项 | 内容 |
|---|------|
| 新建表 | `review_sessions`（partial unique `uq_rs_user_in_progress WHERE status='in_progress'`） / `review_attempts` |
| 迁移 | `0005_slice5_review.py`：`public.wrong_book_items` 扩 7 列 SRS 字段（`next_review_at / consecutive_correct / review_count / mastered / manual_mastered / manual_flag / removed_at`）+ `next_review_at = last_triggered_at + 1 day` 回填；`threads.kind` 扩 `review`；`learning_activities.type` 扩 `review_session` |
| 锚决策 | [journey_6_wrong_review.md](../journeys/journey_6_wrong_review.md) W1–W10 + Slice 5 本地 S5-A~D |
| 选题策略 | 固定 `srs_due_today`：`mastered=FALSE AND removed_at IS NULL AND next_review_at <= today`；按 `manual_flag DESC, next_review_at ASC`；不足 10 条自适应短；不回落未到期 |
| SRS 算法 | 固定艾宾浩斯 `[1,2,4,7,15]`；答对但未 mastered 时按当前 `review_count` 对应 interval 排期且 `review_count` 不变；连续答对 2 次 → `mastered=TRUE, next_review_at=NULL`；答错重置 `consecutive_correct`、`review_count++`、`next_review_at=today+1` |
| Mastery skip | `mastery_score >= 0.9` 覆盖的候选条目推迟 + 剔除，单轮不递归 |
| 后端 | `review_selection` + `review_service`（镜像 practice）；`ReviewQuestionSubmitHandler` + `WrongBookCardStartReviewHandler`；3 张新卡 `wrong_book_card` / `review_question` / `review_summary`；`practice_service._finish_session` 尾部单点挂钩 `maybe_sync_wrong_book_card_on_home` |
| 前端 | `/agent/review/:threadId` + `useAgentReviewStore` + 3 张卡；`PlanCard` 放开 review task 点击 |
| `apps/api` 镜像 | `apps/api/app/models/wrong_book_item.py` 同步加 7 字段（ORM shape 一致，legacy 接口返回不变）|
| 验证 | `apps/agent` 全量测试 46 passed；`apps/web` unit/build 通过；Playwright 覆盖 `wrong_book_card` 与 `plan_card` 两个入口、summary、F5 回放与 DB 状态 |
| 文档 | [slice_5 文档](./slices/walking_skeleton_slice_5.md) |

## Slice 6：Inline Concept Explainer（已完成）

| 项 | 内容 |
|---|------|
| 目标 | practice/review 题卡 submitted 态挂 "问 Agent" → inline thread → DeepSeek 真流式回答 → Markdown + KaTeX 渲染 → 10 轮滚动；每轮写 `LearningActivity(type='concept_explained')` 留证据 |
| 旅程 | #7 MVP |
| 锚决策 | [journey_7_inline_question.md](../journeys/journey_7_inline_question.md) Q1–Q12 + Slice 6 本地 S6-A~G |
| 数据模型 | 无新增迁移；沿用 `threads.kind='inline'` / `learning_activities.type='concept_explained'` / `ref_type='concept_explanation'` — 均已在 0001 allowlist |
| 协议 | 已启用 `content.delta text_delta` 分片推 + `content.delta followup_actions`；新端点 `POST /api/v1/threads/{id}/messages`（Idempotency-Key） |
| 后端 | 已实现 `stream_chat_completion`（DeepSeek `stream=true`）+ `inline_service.run_inline_streaming_turn`（后台 asyncio + `background_tasks.submit`）；2 个新 handler `practice_question.ask_agent` / `review_question.ask_agent`（submitted-only）；context snapshot 以 `role='system'` message 持久化 |
| 前端 | 已实现 `/agent/inline/:threadId` + `AgentInlineView` + `useAgentInlineStore` + `useAgentInlinePage` + `agentInlineClient`；`MarkdownPart`（markdown-it + KaTeX）+ `FollowupActionsBar`（硬编码模板，仅 `copy_answer` / `close_inline` 本 slice 可点击） |
| 验证 | `apps/agent/tests/test_inline_slice6.py`；`apps/web/tests/unit/components/agent/PracticeQuestionCard.slice6.spec.js`；`apps/web/tests/unit/components/agent/FollowupActionsBar.spec.js` |
| 明确不做 | 首页 `@` 提问、Tool-calling、👍👎 埋点、长会话记忆 / pgvector / RAG、多 inline 并行、inline 内启动 practice/review、图片/音频、回答溯源、`view_analysis` 等 5 个 followup 的真 handler |
| 文档 | [slice_6 文档](./slices/walking_skeleton_slice_6.md) |

## Slice 7：Daily Retrospective + Streak 面板（已完成）

| 项 | 内容 |
|---|------|
| 目标 | D+1 首开 `/agent` 时，若前一 UTC 自然日有 `LearningActivity` 且未生成复盘，则在 greeting 前推 `daily_retrospective` pending 卡；零活动日不生成 |
| 旅程 | #8 MVP |
| 数据模型 | 新增 `daily_retrospectives`；复用 `plan_tasks.completed_at / skipped_at / manual_completed_at / rolled_to_date / rolled_from_task_id / rolled_count` |
| 协议 | `daily_retrospective:1`；`agent_summary / next_day_suggestions / next_plan_summary` 位于 payload 顶层；`segments` 只保存一次性聚合数据；`card.update` 走顶层 + `payload` 一级浅合并 |
| 后端 | `retrospective_service` 聚合 UTC 日窗口、创建 pending 行、后台 DeepSeek JSON 评价、fallback、反思更新、明日计划生成；`ensure_initial_home_messages` 顺序为 retrospective → greeting → wrong_book |
| 前端 | `DailyRetrospectiveCard.vue` + registry；直接复用 `CardPart.submitAction`，不新增 REST endpoint 或 action client；覆盖 pending / active / fallback / completed 四态 |
| 验证 | `apps/agent/tests/test_retrospective_slice7.py`；`DailyRetrospectiveCard.spec.js`；`useAgentHomeStore.spec.js`；`slice7-retrospective.edge.spec.js` |
| 明确不做 | 关闭时询问、复盘历史页、周/月复盘、情感专用 prompt、manual per-task 滚入选择、lecture 证据判定 |
| 文档 | [slice_7 文档](./slices/walking_skeleton_slice_7.md) |

## Slice 8：LLM Tool-Calling 编排地基（已完成）

| 项 | 内容 |
|---|------|
| 目标 | 首页 pinned `home_ask_agent_card` 单按钮 → 打开 home-origin inline thread；建立 DeepSeek `tools` + `tool_choice` 编排循环 + Tool Registry；落地 2 个只读 smoke tool，验证 tool.call / tool.result SSE 链路 |
| 旅程 | #7 Q12（首页自由提问最小可用入口）/ #12（ad-hoc learning 的 tool-calling 前置基座，主链路延后至 Slice 9） |
| 数据模型 | 无新增迁移；alembic head 保持 `0006_slice7_retrospective`；沿用 Slice 6 的 `role='system' context_snapshot` 消息存储 |
| 协议 | 新增 `home_ask_agent_card:1`（第 14 张卡，payload: `title / hint`）；新增 SSE 事件 `tool.call {message_id, round, tool_call_id, name, arguments}` 与 `tool.result {message_id, tool_call_id, result, error, duration_ms}`；`create_or_get_inline_thread` parent allowlist 扩容支持 `home` |
| 后端 | `apps/agent/app/services/tools/` 新目录：`registry.py`（`ToolSpec` + `register_tool` + Pydantic→JSONSchema）、`base.py`、`get_today_plan.py`、`get_mastery_summary.py`；`deepseek.py::ToolCallAssembler` 组装 OpenAI-compatible `tool_calls` delta；`inline_service.run_orchestrated_turn` 实现 JWT `user_id` 强制覆写 + 3 轮循环 + 第 4 轮 `tools=None` / `tool_choice='none'` 兜底；`HomeAskAgentCardAskAgentHandler` + `build_home_context_snapshot` |
| 前端 | `HomeAskAgentCard.vue` + registry；`ToolCallPart.vue`（渲染 tool.call / tool.result 折叠块）；`useAgentInlineStore` 扩 `toolCalls` 状态 + SSE reducer；`ensure_initial_home_messages` 追加 pinned 卡；路由 `/agent/inline/:threadId` 支持 `parentKind=home` |
| 验证 | `apps/agent/tests/test_tool_calling_slice8.py`（registry schema / assembler / 3 轮上限 / JWT 覆写 / 兜底 / tool 参数错误 / 错误路径 `tool_rounds`）；`HomeAskAgentCard.spec.js`；`ToolCallPart.spec.js`；`slice8-tool-calling.edge.spec.js`；后端全量、前端 unit/build、Playwright Edge 已通过 |
| 明确不做 | 意图分类 / 路由 LLM、任何写副作用 tool（wrong_book / plan mutate / retrospective）、首页常驻 composer、`@` mention、RAG / 向量检索、tool 流式输出中途渲染、parallel tool calls、tool 结果缓存、👍👎 / trace UI |
| 文档 | [slice_8 文档](./slices/walking_skeleton_slice_8.md) |

## P1-P5 已确认项（Slice 3 完成时的锁定）

| # | 项 | 状态 |
|---|---|------|
| P1 | `apps/api` access token claims 格式 | **已确认**：`sub` / `type="access"` / `iat` / `exp` / `jti`（见 [walking_skeleton_slice_1.md](./slices/walking_skeleton_slice_1.md) §1）|
| P2 | `apps/agent` 是否注册自己用户（`email/auth_mode/local_uuid` 使用时机）| Slice 1 **不用**，只读 account→id |
| P3 | 8 题诊断题单 | **已确认并实现**：固定 8 题 seed，位于 `apps/agent/app/data/diagnostic_seed_408.json` |
| P4 | 计划生成范围 | **已确认并实现**：从生成日开始的 14 天计划 |
| P5 | Greeting 模板数 | **已确认并实现**：固定 1 张 greeting 卡 + 3 条 bubbles（plan / review / practice）|

## P6–P10（Slice 4, journey_5）与 W1–W10 + S5-A~D（Slice 5, journey_6）

回链详细决策文档：

- [journey_5_practice.md](../journeys/journey_5_practice.md)：P1–P10（主动刷题触发方式、选题范围、策略回退、题数、会话粒度、错题入本口径、SRS 触发、完成回路、进度展示、错误模式）
- [journey_6_wrong_review.md](../journeys/journey_6_wrong_review.md)：W1–W10（SRS 间隔、错因标签、自动掌握阈值、手动掌握、会话与 practice 关系、提交粒度、上次错答展示、主观题、scope 选择、自定义标签）
- [walking_skeleton_slice_5.md](./slices/walking_skeleton_slice_5.md) §1：S5-A~D（选题 100% SRS 到期、只做 single_choice、mastery skip 兜底、home 错题卡同步口径）

## 已完成项 vs 仍延后项（持续更新）

### 已完成（从原 "Walking Skeleton 延后项" 表迁出）

| 功能 | 完成 slice |
|------|-----------|
| practice / `plan_card` 练习入口 | Slice 4 |
| wrong_book 写入（legacy shape）| Slice 4 |
| wrong_book SRS 复习（Journey #6 主链路）| Slice 5 |
| Mastery update（`consecutive_correct` + `review_count`）| Slice 4 / Slice 5 |
| concept / ad_hoc（Journey #7 MVP）| Slice 6 |
| 真流式 SSE 卡片 | Slice 6 |
| retrospective / streak 可视化面板（Journey #8 MVP）| Slice 7 |
| 未完成任务滚入 `rolled_to_date / rolled_count` 首次真正写入 | Slice 7 |
| 明日单日 plan 生成链路（与 Slice 3 14 天初生成独立）| Slice 7 |
| LLM Tool-Calling 编排地基（Tool Registry + DeepSeek `tools` 适配 + 3 轮循环 + JWT 覆写） | Slice 8 |
| Home-origin inline thread + `home_ask_agent_card` 入口 | Slice 8 |
| `tool.call / tool.result` SSE 事件 + `ToolCallPart` 折叠渲染 | Slice 8 |
| Ad-hoc 概念学习（Journey #12 `learn_concept` 分支）：意图分类 / 讲解缓存 / 偏离判定三档 / 首个副作用工具写 `LearningActivity` + `AdHocIntent` | Slice 9 |
| 副作用工具硬前置（DB `statement_timeout` / httpx read timeout / 线程池监控 / 连接泄漏断言） | Slice 9 |
| `inline_service` 模块拆分（`context` / `events` / `prompts` / `thread_io` / `tool_runner`） | Slice 9 |

### 仍延后

| 功能 | 延后到 |
|------|-------|
| Deep 诊断（20+ 题）| Onboarding v1.1 |
| 错题本独立筛选页 / `removed_at` / `manual_flag` / `manual_mastered` UI | 独立 UI 补丁 slice（Slice 8 已定向为 Tool-Calling 编排地基，不吃 UI 补丁） |
| watch_receipt | 与 journey_3 一起，Walking Skeleton 合入 main 后独立 track |
| **浏览器插件 + B 站王道课看课链路（journey_3）** | **Walking Skeleton 合入 main 后另起 track** |
| **本地课程包（journey_4）** | **删除，不再规划** |
| 错因 LLM 标签（W2）、同类题推荐（W9）、SM-2 自适应、scope=all 主动刷 | Journey #6 扩展 / 独立 issue |
| 主观题错题复习（W8）/ 主观题 practice | Practice 增强 slice（评分方案先做 spike）|
| 推荐气泡规则优化 | 先固定 3 条模板；规则引擎由 Slice 20 L1-L4 框架承接 |
| Pinned Cards 规则引擎 | 静态 1 张；**Slice 16 起由 v2.1 `pinned_cards` 表 + 用户自主钉住承接** |
| pgvector / RAG | v1.1 |
| 卡片 `minimized` 态 + mini dock | v1.1（见 [product_form.md](../decisions/product_form.md)）|
| 复盘 "关闭时询问" / `beforeunload` 上报（R1 前半段）| v1.1 |
| 复盘历史列表页 `/agent/retros` / 日期筛选（R8）| 独立 UI 补丁 slice（Slice 8 已定向为 Tool-Calling 编排地基） |
| 情感连接专用 prompt 分支（R10）| Journey #8 扩展 |
| 周 / 月复盘（R12）| v1.1 |
| mastery 历史快照（`user_knowledge_state_snapshots`，支持真正 delta 对比）| 周月复盘前置 |
| lecture 任务证据判定 | 随 Journey #3 track |

## v2.1 对齐 track 范围外项（Slice 13-22 也不覆盖，明确推后或删除）

| 功能 | v2.1 章节 | 处置 | 理由 |
|------|----------|------|------|
| 五层插件化架构（Core / Plugin / Subject Adapter / Content Pack / Data Connector 的形式化）| §4.1 / §4.2 | **Post-MVP** | MVP 绑死 408，插件抽象层无业务需要；等引入第 2 个 Goal（如雅思）时再落；当前 tool registry 先充当简化版 |
| 声明式联动规则配置（§4.3 YAML 规则引擎）| §4.3 | Post-MVP | 仅 408 Subject Adapter 时硬编码即可；多学科才需抽象 |
| 卡片类型注册机制（`Card Runtime.registerType`）| §4.5.1 | Post-MVP | MVP 所有卡片类型写死在 registry.js / handlers，无动态注册需要 |
| `source_chain` 跨层 ID 追踪 | §4.5.3 | 部分实现后 Post-MVP 扩充 | 现 `learning_activities.ref_* / source` 已有基础；完整跨 5 层 source_chain 等到 Content Pack 引入 |
| L0 User 总调度计划（多 Goal 时间分配）| §4.7 | Post-MVP | MVP 单 Goal，无跨 Goal 调度需求；多 Goal 引入时再做 |
| 知识图谱视图（图谱 / 列表 tab 切换；节点颜色 = 掌握度）| §5.3 | Post-MVP | §5.3 明确"每周打开一次"；优先级低于对话主路径 |
| 用户主动关联之拖拽组合（§6.2）| §6.2 | Slice 23+ | Slice 22 先做 @ 引用 + 选区；拖拽单做一片 |
| 用户主动关联之多选批处理（§6.5）| §6.5 | Slice 23+ | 同上 |
| 用户画像（§8.4 四维度推断）| §8.4 | Post-MVP | 需要 1-2 slice 专做；Slice 21 仅落承诺 + 未完成，画像先收数据 |
| 商业化六档（免费 / Core / Plugin / 专项 / 冲刺 / B2B）| §10 | Post-MVP | MVP 全免费；subscription / billing 表延到有收费场景时再建 |
| 生态与第三方合作（Plugin 开放 SDK / 审核 / 分成）| §11 | Post-MVP | 依赖插件架构形式化 |
| 多租户 / B2B（§10.7 + 租户表）| §10.7 / §12.1 | Post-MVP | 非 C 端 MVP 范围 |
| 移动端适配（§13）| §13 | **永久删除** | ADR [mvp_scope.md](../decisions/mvp_scope.md) 明示"移动端不做" |
| 网课卡（§1.4 / B.3）| §1.4 | 随 journey_3 浏览器插件 track | 依赖 Data Connector 能读到视频源，MVP 无连接器 |
| `Learning Plugin` 的雅思 / CFA / K12 等非 408 Plugin | §4.1 | Post-MVP | 引入第 2 个 Goal 时再评估 |

## v2.1 对齐 track 依赖图（Slice 13-22）

```
          Slice 13（Goal/Subject 数据地基）
                      ↓
          ┌───────────┼───────────┐
          ↓           ↓           ↓
      Slice 14    Slice 17    Slice 19
    （时间线左栏） （Goal 阶段计划）（笔记卡）
          ↓           ↓
      Slice 15    Slice 18
  （面包屑+切换）（Subject 执行计划）
          ↓
      Slice 16
   （钉住区三层归属）

     Slice 20（L1-L4 强度框架） ── 可并行，需 Slice 11 先合入
          ↓
     Slice 21（承诺兑现） ── 复用 Slice 20 紫色气泡通道

     Slice 22（@ 引用 + 选区生成） ── 需 Slice 19 笔记卡先合入
```

**关键路径：** Slice 13 → 14 → 15 → 16 是信息架构主链；Slice 13 → 17 → 18 是计划分层链；两条链在 Slice 16（Goal 视图组合 tag 聚合）与 Slice 17（Goal 阶段计划放在 Goal 视图内）交汇。
**独立 track：** Slice 20 / 21 主动性与记忆层、Slice 22 用户主动关联可不阻塞信息架构链，但 Slice 22 最好等 Slice 19 笔记卡 + Slice 14 时间线 cache 就位。
**推荐实施顺序：** 13 → 14 → 15 → 16 → 17 → 18 → 19 → 20 → 21 → 22。若并行需要，可在 13 完成后让 14-16 与 17-18 两个 branch 同时进行。

## Web-first pivot 触发的与旧版（桌面/Tauri）差异

| 维度 | 旧版（桌面/Tauri）| 新版（Web-first）|
|------|-----------------|----------------|
| 登录 | Slice 1 粘 access token，Slice 2+ 再做正式登录 | Slice 1 直接复用 `apps/web` 现用登录页 + `apps/api /auth/login` |
| SSE 认证 | Slice 1 用 query param `?token=` | Slice 1 起用 `Authorization: Bearer` + 自建 fetch+ReadableStream |
| 前端目录 | `apps/desktop/src/` | `apps/web/src/`（就地增量，见 [repo_structure.md](../decisions/repo_structure.md)）|
| 前端语言 | 预设 TS（Tauri 脚手架带 TS）| **JavaScript + JSDoc**（对齐现用 `apps/web` 技术栈，避免 TS 迁移成本）|
| 主入口路由 | 直接把默认路由指向 Agent | Slice 1 只新增 `/agent` 路径，保留 `/` / `/exam-select` 等原路由；合入 main 时另起独立 PR 翻转主入口 |
| session 存储 | `localStorage.kaoyan_agent_access_token` | 复用现用 `sessionStorage` key `auth.session.v1`（[authSessionStorage.js](../../../apps/web/src/adapters/authSessionStorage.js)）|
| Refresh 机制 | httpOnly cookie（不存在，错误假设）| body `{refreshToken}`，复用现用 [apiClient.js](../../../apps/web/src/services/apiClient.js) 的 401 自动 refresh + 单飞 Promise |
| 打包验证 | Tauri 打包延到合入 main 前 | **无此任务**，替换为 Vite build + dev server 代理验证 |

**How to apply:**

- 分支策略：每 slice 一个 sub-branch `feature/kaoyan-agent-slice-{n}` → 合回 `feature/kaoyan-agent`
- 每 slice 必做 Stop & Evaluate，不跳过
- 每 slice 的验收脚本是 PR merge gate
- 超出当前 slice 范围的功能 MUST 推到下一 slice（避免 scope creep）
- 任何插件、桌面、本地文件读取相关代码不接受进入任何 slice
