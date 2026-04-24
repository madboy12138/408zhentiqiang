# Phase 0 POC 脚本

Agent Runtime 重构 Phase 0 的前置验证脚本。
对应 [../../../docs/kaoyan-agent/implementation/agent_runtime_rebuild_plan.md](../../../docs/kaoyan-agent/implementation/agent_runtime_rebuild_plan.md) §4 Phase 0。

## 脚本清单

| 脚本 | 用途 | 预期运行时长 |
| --- | --- | --- |
| `langgraph_three_provider_poc.py` | LangGraph + Anthropic + DeepSeek + PostgresSaver 最小骨架冒烟 | < 1 分钟 |
| `anthropic_stability_check.py` | Anthropic API 中国访问稳定性 24 小时打卡 | 24 小时 |

## 环境准备

```bash
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install langgraph langchain-anthropic langchain-deepseek pydantic "psycopg[binary]"
```

需要的环境变量：

```bash
export ANTHROPIC_API_KEY=sk-ant-...
export DEEPSEEK_API_KEY=sk-...
export POC_POSTGRES_URL=postgresql://user:pass@localhost:5432/kaoyan_agent_poc
```

`POC_POSTGRES_URL` 指向的库**必须是空库**，PostgresSaver 会自动建 checkpoints 表。不要指向生产库。

## 运行

### 1. LangGraph 三方冒烟

```bash
python apps/agent/phase0_poc/langgraph_three_provider_poc.py
```

预期输出：

- DeepSeek provider 冒烟通过
- Test 1：用户想要学习计划 → Router 判 generate_plan → Sonnet 生成 MinimalPlanPayload → persist
- Test 2：纯对话 → Router 判 chat → Opus 回复 → persist
- Test 3：Checkpoint 持久化验证

三个 Test 全部 ✅ 视为 LangGraph + Anthropic + DeepSeek + PostgresSaver 连通。

### 2. Anthropic 稳定性打卡

```bash
# 24 小时打卡（每小时一次）
python apps/agent/phase0_poc/anthropic_stability_check.py --duration 24 --interval 3600

# 快速验证（10 分钟内每分钟一次）
python apps/agent/phase0_poc/anthropic_stability_check.py --duration 0.17 --interval 60
```

输出 CSV 文件记录每次打卡的时间戳、是否成功、延迟、错误信息。结束时打印汇总。

## 验收标准

**LangGraph POC**：
- [x] 三个 Test 全部通过
- [x] checkpoints 表在 Postgres 中存在且有数据
- [x] Structured output 通过 Pydantic 校验

**Anthropic 稳定性**：
- [ ] 成功率 ≥ 95%
- [ ] P95 延迟 < 5s

两项同时达标，Phase 0 技术验证项完成。如果 Anthropic 稳定性不达标，则启用 DeepSeek 主力方案，Generator Eval 门槛下调至 85%。

## 注意事项

- 两个脚本都不得指向生产数据或生产 API 账号
- Anthropic 稳定性打卡脚本长时间运行，建议用 `tmux` / `screen` / Windows 任务计划托管
- POC 完成后，本目录 `phase0_poc/` 可以随 Phase 0 结束一起归档或删除
