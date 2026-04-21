---
name: MVP Walking Skeleton 切片方案
description: Onboarding→Diagnostic→Plan→Greeting 端到端最小链路，分 3 slice + P1-P5 待确认项
type: project
originSessionId: 119638de-ebfc-49f8-b735-becd1e146a2f
---
**确认日期：** 2026-04-22
**覆盖：** MVP 旅程 #1 完整 + #2 最薄（仅次日 greeting 模板）
**不覆盖：** #3/#4/#5/#6/#7/#8/#12（Walking Skeleton 完成后逐步补）

## 3 切片依赖图

```
apps/api U1 迁移（public.users 加 3 列）
       ↓
Slice 1 管道（auth + SSE + thread + 4 表）
       ↓
Slice 2 单卡往返（self_assessment + cards/action + idempotency）
       ↓
Slice 3 LLM + Onboarding 全流程（4 卡 + DeepSeek + greeting）
```

每片结束独立演示；`feature/kaoyan-agent-slice-{1,2,3}` sub-branch 从 `feature/kaoyan-agent` 分出。

## Slice 1：管道打通

| 项 | 内容 |
|---|------|
| 新建表 | `sessions` / `threads` / `messages` / `idempotency_keys` |
| 后端 | Alembic init（独立指向 `kaoyan_agent` schema）；`/healthz`（已存）/ `/me`（JWT→bigint user_id）/ `POST /threads`（建主线）/ `GET /threads/{id}/stream`（SSE echo）|
| Auth | `app/core/security.py` HS256 + 从 `sub` 查 `public.users.account`→`users.id` BIGINT；`Depends(get_current_user)` |
| 前端 | 登录页（粘贴 apps/api access token）；主线 Thread UI；`services/sse.ts`（EventSource+断线重连）；pinia `auth` / `thread` |
| 验收 | SSE 建联 → 后端 echo `hello, user_id=<bigint>` → 前端渲染；断网 5s 自动续传（`Last-Event-ID`）|
| 规模 | 后端 ~400 行；前端 ~300 行 |

## Slice 2：单卡片往返

| 项 | 内容 |
|---|------|
| 新建表 | `self_assessments` / `learning_activities`（最小字段，`alignment` 先留空）|
| 后端 | `POST /cards/action` 统一入口 + `idempotency_key` 5min 缓存；`self_assessment` handler：写 2 表事务 → SSE `card.update state=completed` |
| 推卡触发 | 硬编码：登录后首 Thread 无 `self_assessment` 记录 → 自动推（Slice 3 改由 LLM 决定）|
| Schema 校验 | 后端 `jsonschema` 按 `card_schemas/self_assessment.schema.json` 校验 |
| 前端 | `cards/registry.ts` + `cards/SelfAssessment.vue` + `services/actions.ts`（idempotency_key 生成 uuid v4）|
| 验收 | 首次登录见卡 → 填 4 科 → 提交 → DB 2 表各 1 条；同 idempotency_key 重复 POST 返缓存；故意 5xx 验回滚 |
| SSE 策略 | 整包一次发（state pending→active），真流式延后 |
| 规模 | 后端 ~600 行；前端 ~400 行 |

## Slice 3：LLM + 完整 Onboarding

| 项 | 内容 |
|---|------|
| 新建表 | `diagnostic_tests` / `diagnostic_answers` / `study_plans` / `plan_tasks` / `knowledge_states` / `user_activity_streaks` / `plan_generations`（LLM 日志）|
| LLM 封装 | `services/deepseek.py`（httpx async）；`services/llm_plan.py`（function calling，schema = `plan_card.schema.json` tasks 子集）；`prompts/plan_generate.md`（frontmatter `version: 1.0`）|
| 8 题诊断 | 固定 curation：`config/kaoyan-agent/diagnostic_seed_408.json`（每科 2 题，覆盖易/中/难）；JOIN `public.questions` 取题面 |
| 计划生成 | 输入：self_assessment + diagnostic + syllabus.json；LLM function call `propose_plan(tasks[])`；后端校验 + 落 `study_plans`(`is_active=FALSE` 预览态)；`adopt` 置 `is_active=TRUE` |
| Greeting | 规则引擎（非 LLM）：`last_active_date` 差值 → 模板填 streak / pinned refs / 3 条 bubbles |
| 新 handlers | `diagnostic_test/submit` / `plan_card/adopt` |
| 前端 | 4 renderer：`OnboardingWelcome` / `DiagnosticTest` / `PlanCard` / `Greeting`；Onboarding 状态机（按卡 state 流转）；主页聚合（未完 Onboarding 只显 Onboarding）|
| 验收 | 新用户 0→Plan 端到端；次日登录 greeting `streak=1` |
| 降级 | DeepSeek 返回非 schema → 重试 2 次，失败纯文本降级（MUST 有测试）|
| 规模 | 后端 ~1500 行；前端 ~1200 行 |

## P1-P5 待确认项（进 Slice 1 前决定）

| # | 项 | 状态 |
|---|---|------|
| P1 | apps/api access token claims 格式 | 待读 apps/api 代码确认（`sub/type/iat/exp/jti` 实际值）|
| P2 | apps/agent 是否注册自己用户（`email/auth_mode/local_uuid` 使用时机）| Slice 1 **不用**，只读 account→id |
| P3 | 8 题诊断题单 | 待定：用户 curate / 基于题库随机挑后 review |
| P4 | 计划生成范围 | 待定：7 天 / 14 天 / 到考试日 |
| P5 | Greeting 模板数 | 待定：固定 1 条 / 按时段 3 条（早中晚）|

## Walking Skeleton 延后项

| 功能 | 延后到 |
|------|-------|
| Deep 诊断（20+ 题）| Onboarding v1.1 |
| watch_receipt / practice / wrong_book / concept / ad_hoc / retrospective | Walking Skeleton 合并后 |
| 推荐气泡规则优化 | 先固定 3 条模板 |
| Pinned Cards 规则引擎 | 静态 1 张（Onboarding 未完则 pin welcome）|
| 真流式 SSE 卡片 | v1.1 |
| pgvector | v1.1 |

**How to apply:**
- Walking Skeleton 分支策略：每 slice 一个 sub-branch `feature/kaoyan-agent-slice-{n}` → 合回 `feature/kaoyan-agent`
- 每 slice 必做 Stop & Evaluate，不跳过
- 每 slice 的验收脚本是 PR merge gate
- 超出本切片范围的功能 MUST 推到 Walking Skeleton 合并后（避免 scope creep）
