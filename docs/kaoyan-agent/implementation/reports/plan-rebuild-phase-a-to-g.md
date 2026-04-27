# Plan Rebuild Phase A-G 实施报告

> 历史实施报告，仅用于追溯当时的改造与验证结果，不作为当前施工计划依据。当前迭代计划以 [408 Agent MVP Next Plan](../mvp_next_plan.md) 为准。

## Phase A · 领域基础

- 主要文件: `apps/agent/app/services/plan/phases.py`, `apps/agent/app/services/plan/arc.py`, `apps/agent/app/data/exam_dates_408.json`, `apps/agent/app/data/demo_plan.json`, `apps/agent/alembic/versions/0013_plan_rebuild_phase_a.py`
- 关键设计: 阶段、配比、冷启动、自然周窗口都保持纯函数; `exam_year` 不设置隐式 408 默认考期; `PlanTask.status` 使用 `pending` server default。
- 测试覆盖: `tests/plan/test_phases.py`, `tests/plan/test_arc.py`
- 非预期问题: SQLite 与 PostgreSQL 对 enum/check 的表达不同,迁移用现有项目风格保持兼容。

## Phase B · plan 模块化 + LLM 升级

- 主要文件: `apps/agent/app/services/plan/orchestrator.py`, `apps/agent/app/services/plan/llm.py`, `apps/agent/app/services/plan/repair.py`, `apps/agent/app/prompts/plan_generate.md`, `apps/agent/app/core/config.py`
- 关键设计: 保持 `app.services.plan` 对外 re-export,内部拆成 orchestrator/llm/repair; DeepSeek 改为 tool calling + thinking; 首次校验失败只修补重试 1 次。
- 测试覆盖: `tests/test_llm_plan.py`, `tests/test_plan_service_helpers.py`
- 非预期问题: 旧 `request_plan_json` 的 schema violation 路径与 tool calling 不一致,统一改为 `request_tool_completion` 后移除该类失败分支。

## Phase C · 周任务单位切换

- 主要文件: `apps/agent/app/services/plan/llm.py`, `apps/agent/app/services/plan/template.py`, `apps/agent/app/prompts/plan_generate.md`
- 关键设计: 生成窗口改为自然周; 首周剩余 <=3 天跳到下周; 短周任务下限由 application-level 校验处理; 模板计划仅作为规则 fallback。
- 测试覆盖: `tests/plan/test_weekly_llm_rules.py`, `tests/plan/test_template.py`, plan 子集测试。
- 非预期问题: Pydantic schema 不适合动态表达短周下限,因此用静态 schema 加应用层校验。

## Phase D · Conversational Onboarding

- 主要文件: `apps/agent/app/services/onboarding_dialog_service.py`, `apps/agent/app/prompts/onboarding_dialog.md`, `apps/agent/app/services/thread_service.py`
- 关键设计: slot 扩展为 weekday/weekend minutes、learning mode、primary subject、exam year; 删除非 408 考试 chip; 学习模式与主攻科合并询问。
- 测试覆盖: `tests/test_onboarding_dialog_turn.py`, `tests/test_onboarding_stage_machine.py`
- 非预期问题: 用户一句话给齐多个 slot 时,LLM 抽取与规则补全需要合并处理,避免覆盖已填字段。

## Phase E · 状态机 + 补做决策

- 主要文件: `apps/agent/app/services/plan/auto_done.py`, `apps/agent/app/services/mock_exam_bridge.py`, `apps/agent/app/services/practice_service.py`, `apps/agent/app/services/review_service.py`, `apps/agent/app/services/diagnostic_service.py`, `apps/agent/app/services/handlers/plan_card.py`, `apps/web/src/components/agent/PlanCard.vue`
- 关键设计: `LearningActivity` 写入后的任务完成判定集中到 `auto_done.check_and_complete`; `mock_exam_bridge` 只保留活动写入职责; PlanCard 支持 task status 与 rollover actions。
- 测试覆盖: `tests/plan/test_auto_done.py`, `tests/test_mock_exam_bridge.py`, `tests/test_plan_service_helpers.py`, `apps/web` unit, 浏览器验证。
- 非预期问题: API 与 agent 同名 `app` 包不能互相污染,`mock_exam_bridge` 继续沿用 file-path shim 模式。

## Phase F · Autopilot + 异步重试

- 主要文件: `apps/agent/app/scheduler/jobs.py`, `apps/agent/app/scheduler/runtime.py`, `apps/agent/app/services/plan/orchestrator.py`, `apps/agent/app/services/plan/autopilot.py`, `apps/agent/app/services/home_context_service.py`
- 关键设计: 周日 22:00 北京时间生成 autopilot draft/active plan; pending generation 走 5min/30min/2h 三档重试; 首次 adopt 写 `plan_autopilot_adopted_at`; home context 暴露“AI 生成中”状态。
- 测试覆盖: `tests/test_phase8_scheduler.py`, `tests/test_plan_service_helpers.py`, `tests/plan/test_autopilot.py`
- 非预期问题: autopilot active 计划需要允许 `pending -> completed` 卡片状态转换,guard 增加了对应合法路径。

## Phase G · Prompt 对话引导

- 主要文件: `apps/agent/app/prompts/plan_dialog_hooks.md`, `apps/agent/app/services/plan/dialog_hooks.py`, `apps/agent/app/services/plan/autopilot.py`, `apps/agent/app/services/onboarding_dialog_service.py`, `apps/agent/app/services/practice_service.py`, `apps/agent/app/services/thread_service.py`
- 关键设计: 7 个 plan 对话场景全部通过 `plan_dialog_hooks.md` + `speak_plan_dialog_hook` tool 生成; 代码只负责触发、上下文与状态变化; 关闭 autopilot 改为先澄清,确认后再清字段。
- 测试覆盖: `tests/plan/test_dialog_hooks.py`, `tests/plan/test_autopilot.py`, onboarding/practice/thread/card action 相邻模块测试。
- 非预期问题: 部分 hook 在同步 handler 内触发,实现时用同步包装调用 tool completion; 若 LLM 不可用则不写死文案,让原对话路径继续处理或静默跳过非关键提示。

## 最终验证

- Agent plan 子集: `45 passed`
- Agent 相邻模块: `35 passed`
- Agent 全量: `307 passed, 13 skipped, 2 deselected`
- Web unit: `407 passed`
- API integration: `31 passed`

## 仍需评审关注

- Prompt hook 在没有 DeepSeek API key 时不会生成主动文案,这是为了遵守“不在代码里写死对话内容”的约束。
- Phase F 的异步重试失败提示仍属于 §6.4 系统降级消息,不在 Phase G 七个 hook 场景内。
- `tests/test_orchestrator_phase4.py` 的非 Redis 场景已隔离沉浸锁读取,避免本地没有 Redis 时误失败; Redis 行为仍由专门的 phase5/phase6 测试覆盖。
