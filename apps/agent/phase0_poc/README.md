# Phase 0 POC 脚本

Agent Runtime 重构 Phase 0 的前置验证脚本。
对应 [../../../docs/kaoyan-agent/implementation/agent_runtime_rebuild_plan.md](../../../docs/kaoyan-agent/implementation/agent_runtime_rebuild_plan.md) v1.5 §4 Phase 0。

## 脚本清单

| 脚本 | 用途 | 预期运行时长 |
| --- | --- | --- |
| `langgraph_deepseek_poc.py` | LangGraph + DeepSeek V4 + PostgresSaver 冒烟 | < 1 分钟 |

v1.4 曾存在的 `anthropic_stability_check.py`（24h Anthropic 稳定性打卡）在 v1.5 因确认不走 Anthropic 主力已删除。如未来需要升级至 Anthropic 代理方案，可从 git 历史恢复。

## 环境准备

```bash
python -m venv .venv
source .venv/bin/activate  # Windows PowerShell: .venv\Scripts\Activate.ps1
pip install langgraph langchain-deepseek langgraph-checkpoint-postgres pydantic "psycopg[binary]"
```

需要的环境变量：

```bash
export LLM_AGENT_DEFAULT_API_KEY=sk-...
export POC_POSTGRES_URL=postgresql://user:pass@localhost:5432/kaoyan_agent_poc
```

`POC_POSTGRES_URL` 指向的库**必须是空库**，PostgresSaver 会自动建 checkpoints 表。不要指向生产库。

本地 Postgres 起盘最简单的方式（docker）：

```bash
docker run --name kaoyan-agent-poc-pg \
  -e POSTGRES_USER=poc \
  -e POSTGRES_PASSWORD=poc \
  -e POSTGRES_DB=kaoyan_agent_poc \
  -p 5432:5432 -d postgres:16

# 对应的 POC_POSTGRES_URL:
# postgresql://poc:poc@localhost:5432/kaoyan_agent_poc
```

## 注册 LLM API Key

1. 访问 https://platform.deepseek.com
2. 注册账号 → 充值（几块钱够整个 POC）
3. 在控制台创建 API Key
4. 导出到环境变量 `LLM_AGENT_DEFAULT_API_KEY`

## 运行

```bash
python apps/agent/phase0_poc/langgraph_deepseek_poc.py
```

预期输出顺序：

1. **Provider 冒烟**：deepseek-v4-flash 和 deepseek-v4-pro 各调用一次，都返回 ✅
2. **Test 1**：输入"我要考研 408，给我做 30 天计划" → router 判 generate_plan → v4-pro 用 JSON mode 生成 MinimalPlanPayload → persist
3. **Test 2**：输入"你觉得考研数据结构难吗" → router 判 chat → v4-pro 回复 → persist
4. **Test 3**：Checkpoint 持久化验证（从 Postgres 读刚才存的 state）

## 验收标准

- [x] 两次 Provider 冒烟通过
- [x] Test 1 生成合法 payload（通过 Pydantic 校验）
- [x] Test 2 chat_response 非空
- [x] Test 3 checkpoint 能读出正确 user_id 和 router_decision

四项全过即 Phase 0 技术验证完成，Phase 1 可以启动。

## 常见问题

**Q: `langchain-deepseek` 包提示不认识 `deepseek-v4-flash` 或 `deepseek-v4-pro` 模型名怎么办？**

A: 说明 `langchain-deepseek` 包版本落后于 DeepSeek 官方 API。两种处理：

1. 升级包到最新版：`pip install --upgrade langchain-deepseek`
2. 换用 `langchain-openai`（DeepSeek 兼容 OpenAI 接口）：脚本底部有注释的 fallback 代码，把 `ChatDeepSeek` 整体换成 `ChatOpenAI(base_url="https://api.deepseek.com", ...)` 即可

**Q: Postgres 连不上？**

A: 先确认 docker 容器起了（`docker ps`）、端口没被占用。`POC_POSTGRES_URL` 格式要完全正确：`postgresql://USER:PASSWORD@HOST:PORT/DB`。

**Q: POC 完后文件要删吗？**

A: 不删。Phase 0 结束归档到 git 历史，未来升级 provider 或迁移架构时作为参考。
