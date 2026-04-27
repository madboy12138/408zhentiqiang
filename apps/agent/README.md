# 408 考研学习 Agent 后端

`apps/agent` 是当前仓库的主战场：408 考研学习 Agent MVP 的运行时、对话编排、卡片生成、学习计划、错题复习、每日复盘和主动触发都在这里落地。

本应用默认面向 `408` 打磨完整学习闭环。未来可抽象成更通用的考试学习 Agent 底座，但当前不把多考试 Agent 作为产品承诺。

## 架构定位

| 层 | 当前职责 |
| --- | --- |
| LangGraph Runtime | 日常 Agent 对话与卡片生成主路径 |
| Onboarding 子流程 | 收集 408 基础、时间、节奏和自评，写入用户画像 |
| Card Generators | 生成计划卡、题卡、总结卡、错题卡、讲解卡、复盘卡、自评卡 |
| Guard | 校验卡片 schema、action 白名单和状态转换 |
| Scheduler / Proactive | 每日复盘、错题到期、计划推进和主动触发 |
| API 数据底座 | 通过共享数据库和内部接口读取题库、用户、模考、错题等事实 |

## 开发

```bash
cd apps/agent
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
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

`apps/agent/.env` 的值优先级高于当前 shell 环境变量；本地更新 `DEEPSEEK_API_KEY` 后需重启 Agent 进程。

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
- 旧 service 只允许作为内部 adapter 临时存在，不再作为产品架构方向描述。
- 不为旧学习端产品做兼容性设计。

## 必读文档

- [产品契约 · 卡片系统规范](../../docs/kaoyan-agent/ui/card-system.md)
- [Agent Runtime 重构计划](../../docs/kaoyan-agent/implementation/agent_runtime_rebuild_plan.md)
- [学习计划 · 领域规则](../../docs/kaoyan-agent/implementation/plan_domain_rules.md)
- [Agent Runtime v2 切换 Runbook](../../docs/kaoyan-agent/implementation/cutover_plan.md)
