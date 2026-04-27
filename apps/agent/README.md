# 408 考研学习 Agent 后端

`apps/agent` 是当前仓库的主战场：408 考研学习 Agent MVP 的运行时、对话编排、卡片生成、学习计划、错题复习、每日复盘和主动触发都在这里落地。

本应用默认面向 `408` 打磨完整学习闭环。未来可抽象成更通用的考试学习 Agent 底座，但当前不把多考试 Agent 作为产品承诺。

## 架构定位

| 层 | 当前职责 |
| --- | --- |
| LangGraph Runtime | 日常 Agent 对话与卡片生成主路径 |
| Onboarding 子流程 | 收集 408 基础、时间、节奏和自评，写入用户画像 |
| PlanPolicy | 学习结果进入计划域的统一策略入口，输出结构化策略决策 |
| Plan Adjustment Candidates | 持久化计划调整候选队列，治理低分复习、错题积压、连续低分、rollover 减负等信号 |
| Card Generators | 生成计划卡、题卡、总结卡、错题卡、讲解卡、复盘卡、自评卡 |
| Guard | 校验卡片 schema、action 白名单和状态转换 |
| Scheduler / Proactive | 每日复盘、错题到期、计划推进和主动触发 |
| API 数据底座 | 通过共享数据库和内部接口读取题库、用户、模考、错题等事实 |

## 开发

```bash
cd apps/agent
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8100
```

本地推荐从仓库根直接运行：

```bash
npm run dev
npm run dev:agent:start
npm run dev:agent:logs
npm run dev:agent:stop
npm run test:agent
```

`npm run dev:agent:start` 会在前台以固定端口 `8100` 启动 Agent；`npm run dev:agent:logs` 会后台启动并写入 `artifacts/logs/agent-8100.*.log`。

`apps/agent/.env` 的值优先级高于当前 shell 环境变量；本地更新 `LLM_AGENT_*` 后需重启 Agent 进程。

## 本地脚本

- `scripts/onboarding_batch_probe.py` —— 批量跑 onboarding 多 case，落地 JSON 报告，用于离线评测 prompt 与策略改动。
- `scripts/onboarding_real_dialog_demo.py` —— 单 case 真实 LLM 链路 demo，复用上面的临时 SQLite，按手写 turn 序列调用 DeepSeek，打印 agent 回复，不写报告。

## 与 apps/api 的关系

| 资源 | 所在 | 关系 |
| --- | --- | --- |
| 用户与 JWT | `apps/api` 拥有 | `apps/agent` 独立验证 access token |
| 题库与作答事实 | `apps/api` 拥有 | `apps/agent` 读取或桥接写入 |
| `kaoyan_agent` schema | `apps/agent` 拥有 | 独立 Alembic 管理 |
| LangGraph checkpoints | `apps/agent` 使用 | 独立 schema 存储 runtime 状态 |

## 当前边界

- Runtime v2 是当前默认 Agent 日常对话路径。
- Onboarding 仍作为专门子流程保留，因为它承担画像和自评写库职责。
- PlanPolicy 不直接改长期计划，也不直接写 assistant message；它产出决策，service/handler/executor 负责落到现有卡片和事件流。
- `plan_adjustment_candidates` 中的候选必须由用户确认后才写入或修改计划。
- `review_group` 只聚合复习类候选；`load_reduction` 保持独立展示和采纳。
- `governance_summary` 已作为 Phase 3A 的 LangGraph 输入预备状态，但当前还未接入主图编排。
- 旧 service 只允许作为内部 adapter 临时存在，不再作为产品架构方向描述。
- 不为旧学习端产品做兼容性设计。

## 计划策略链路

当前计划域的主链路是：

```text
learning activity / wrong-book / rollover signal
  -> PlanPolicy or candidate signal evaluator
  -> plan_adjustment_candidates
  -> review_group governance + governance_summary
  -> plan_adjustment_card / daily_retrospective
  -> user adopts or dismisses
  -> PlanTask created or low-priority tasks skipped
```

关键约束：

- `review_task` 候选来源包括单次低分、错题积压和连续低分。
- 同主知识点的多个 `review_task` pending 候选会聚合为 `review_group`，候选中心默认只展示聚合组，不展示组内子候选。
- 采纳 `review_group` 只创建一条聚合 review task；忽略 `review_group` 等于忽略组内全部 pending 子候选。
- 旧 summary card 如果仍提交子候选 id，后端会自动转到 pending 父聚合候选处理。
- `load_reduction` 候选只跳过低优先级、未开始、可跳过任务；不自动延期或缩短任务。

## 测试基线

Phase 3A 前的测试重点应放在稳定行为契约上：

- PlanPolicy / candidate governance：候选生成、聚合、隐藏子候选、采纳/忽略生命周期。
- 408 Agent MVP smoke：练习低分、候选中心出现、用户采纳、生成定向 review task。
- Scripted LLM：通过 `tests/fakes/scripted_llm.py` 固定 LLM 边界，断言最终消息、卡片和数据库状态。

避免把测试绑定到 LangGraph 节点顺序、prompt 逐字内容或 service 内部 helper 调用关系。

## 必读文档

- [产品契约 · 卡片系统规范](../../docs/kaoyan-agent/ui/card-system.md)
- [Agent Runtime 重构计划](../../docs/kaoyan-agent/implementation/agent_runtime_rebuild_plan.md)
- [学习计划 · 领域规则](../../docs/kaoyan-agent/implementation/plan_domain_rules.md)
- [Agent Runtime v2 切换 Runbook](../../docs/kaoyan-agent/implementation/cutover_plan.md)
