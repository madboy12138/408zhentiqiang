# Agent Runtime v2 切换 Runbook

Phase 9b 产出，给未来上线那天的自己看的 checklist；当前 A 语境下的轻量验收已完成。
关联：[rebuild_plan v1.5 §7 切换与回滚](agent_runtime_rebuild_plan.md) · [§10 验收标准](agent_runtime_rebuild_plan.md)

## 0. 适用语境

当前处于 **A 语境（pivot + 未上线）**：

- 仓库 `feature/kaoyan-agent` 分支 Phase 0-9a 全部完成
- 新 Runtime 本地轻量验收已通过
- 尚无生产环境、无真实用户流量
- 本 runbook 是为"未来决定上线那天"准备的操作手册，非当下执行

真上线日（设为 T-0）之前，**本文档不触发任何破坏性动作**。

### 0.1 当前 A 语境验收状态

- [x] Playwright E2E 当前套件全绿：11/11
- [x] 账号恢复 known-fail 已恢复：`account-recovery.edge.spec.js` 不再跳过
- [x] AgentHome auth-refresh 已补：`auth-refresh.edge.spec.js`
- [x] 核心 pytest 已跑：onboarding 路由、health、orchestrator phase4、ConversationAgent
- [x] deterministic LangGraph load smoke 已通过
- [x] 真 LLM + 本机 Postgres smoke 已通过：`deepseek-v4-pro` 1 用户链路；ConversationAgent 强制 tool_call 时显式关闭 thinking mode
- [x] `agent_runtime_v2_enabled` 已接入消息入口分流，`/healthz` 可查看 flag 状态

### 0.2 当前不再阻塞 Phase 9 的事项

- 10-20 并发真 LLM 压测：有明确上线决定后再跑
- 生产快照迁移演练：依赖 staging / 生产数据
- Grafana + Prometheus 面板：依赖生产部署
- 正式切换与 48h 值守：只在有真实流量时执行

---

## 1. 上线前准备清单

### 1.1 环境依赖（每次上线前重新确认）

| 依赖 | 本机事实 | 上线需要 |
| --- | --- | --- |
| **Postgres 17** | 原生 Windows 服务（见 memory `project_phase0_env.md`） | 生产 Postgres 实例 + 跑完 `alembic upgrade head`（Phase 1 的 0008-0011 migration 全部 apply） |
| **Memurai / Redis** | 裸进程 `D:\Tools\MemuraiDeveloper\Memurai\memurai.exe`，监听 127.0.0.1:6379，Developer Edition 10 天上限 | 生产 Redis（非 Memurai Dev，走 Redis Cloud / Upstash / 自管 Linux redis-server） |
| **Python venv** | repo root `.venv`（Python 3.14.3） | 生产部署独立 venv，依赖锁 `pyproject.toml`（含 `langgraph` / `langchain-deepseek` / `redis` / `apscheduler` / `psycopg[binary]`） |
| **DeepSeek API key** | `DEEPSEEK_API_KEY` env 35 chars | 生产 key（与 dev key 分离）+ 充足配额 |
| **LangGraph checkpointer** | `langgraph_checkpoints` schema 自建 | 生产库首次连上时 `PostgresSaver.setup()` 幂等执行 |

### 1.2 9a known-fail 恢复状态

Phase 9a 的 2 个 `account-recovery.edge.spec.js` skipped case 已恢复：

- [apps/web/tests/account-recovery.edge.spec.js](../../../apps/web/tests/account-recovery.edge.spec.js) 已移除 `test.fixme()`
- [apps/web/src/components/ForgotPasswordDialog.vue](../../../apps/web/src/components/ForgotPasswordDialog.vue) 已恢复 `.dev-code-tip` 渲染，dev mode 下可直接读取后端返回的 `devCode`
- `auth-refresh` 已按 AgentHome 新路径重写：[apps/web/tests/auth-refresh.edge.spec.js](../../../apps/web/tests/auth-refresh.edge.spec.js)

### 1.3 Playwright 当前覆盖范围（上线阈值参考）

上线前必须保证以下 E2E 全绿：

| Spec | 覆盖 |
| --- | --- |
| `agent-home-layout.edge.spec.js` + `.mobile.spec.js` | AgentHome 长对话输入栏不被挤出视口 |
| `agent-card-surface.edge.spec.js` + `.mobile.spec.js` | canvas/immersive/modal 三态切换 + 窄屏降级 + 延迟首句取消 + 划选问 AI |
| `auth-errors.edge.spec.js` | 4 个认证错误态（mock 后端） |
| `account-recovery.edge.spec.js` | 忘记密码 + 头像上传（上线前必须从 fixme 恢复） |
| `auth-refresh.edge.spec.js` | AgentHome 上的 token 自动 refresh |

---

## 2. 压测数据解读

Phase 9a 的 [9a_langgraph_load.json](reports/phase9/9a_langgraph_load.json) 是**架构基线**，不是**端到端基线**。

### 2.1 架构基线已测（可用）

- 50 并发下 LangGraph 编排 + 节点函数 + persist 吞吐
- `conversation_push_chat_message` p95 = 805ms（阈值 2000ms）
- `generator_wrong_book_card` p95 = 750ms（阈值 5000ms）

### 2.2 架构基线 **未覆盖** 的关键事实

压测 mode 是 `deterministic_local_langgraph`：
- `llm_calls: false` —— 没打 DeepSeek，LLM 延迟未计入
- `database: temp_sqlite` —— 没用真 Postgres，DB 锁竞争未模拟
- 没模拟 Redis cooldown 竞态、SSE 推送阻塞、deferred queue drain 并发

### 2.3 上线前补充压测

**真 LLM 小流量压测**（修 `phase9_langgraph_load.py` 或新建）：

- A 语境已完成 1 用户 smoke；真正上线前再跑 10-20 并发（DeepSeek 账单可控），每用户 1-2 次 conversation + 1 次卡生成
- `llm_calls: true`、`database: prod_postgres_mirror`
- 脚本入口：`apps/agent/scripts/phase9_langgraph_load.py --users 10 --llm-calls --conversation-rounds 1 --database-label prod_postgres_mirror`
- 如 DeepSeek 环境未配置 v4-pro，可临时加 `--conversation-model deepseek-chat` 验证脚本链路；正式压测仍以目标上线模型为准
- 目标：v4-pro conversation p95 ≤ 12s、v4-pro generator p95 ≤ 12s（DeepSeek 国内典型延迟 + 结构化输出 + thinking 关的观察值，可按实测调整阈值）
- 失败时不要盲目加并发 —— 看是 DeepSeek rate limit 还是自身代码 hot path

---

## 3. 切换时间线

### T-24h

- [ ] 冻结所有后端 schema 变更（本次重构后 `message` / `user_profile` / `thread_events` / `session_state` / `langgraph_checkpoints` 已稳定）
- [ ] 最终数据快照（pg_dump 生产主库 + Redis SAVE）
- [ ] 确认 `agent_runtime_v2_enabled = True`（当前默认；现阶段仅切 onboarding 已完成后的 `home` 日常对话，见 `apps/agent/app/core/config.py` 与 `apps/agent/app/api/v1/threads.py`）
- [ ] 确认以下都已通过：
  - [ ] `node scripts/phase9-agent-9a.mjs --with-playwright` 全绿（当前覆盖为 11/11，含恢复的 account-recovery 与新增 auth-refresh）
  - [ ] 9a known-fail 清单全部清零
  - [ ] 真 LLM 补充压测产出报告

### T-0（切换时点）

```bash
# 1. Agent Runtime 服务热重启到含 v2_enabled=True 的配置
# 方式：改 .env / settings 覆盖源，systemctl restart kaoyan-agent
export AGENT_RUNTIME_V2_ENABLED=true
systemctl restart kaoyan-agent

# 2. 立即验证服务起来
curl -sf http://agent.internal/api/v1/scheduler/healthz | jq
# 期望：enabled=true, running=true, timezone=Asia/Shanghai, jobs 数 ≥ 4
```

### T+5m（冒烟）

用 1 个测试账号按以下顺序走一遍：

1. 登录 → AgentHome 正常加载（非 blank 页）
2. 首次对话 → Agent 首句出现（2.5s 延迟符合预期）
3. 触发一次 PlanCard 生成 → canvas 模式出现 + origin breadcrumb 有值
4. QuestionCard immersive → 划选问 AI 浮层可用
5. submit 一道题 → SessionSummaryCard 出现 + 22:30 兜底 job 在 `/scheduler/healthz` 的 `last_runs` 里有最近一次的时间戳

**冒烟失败 → 立即回滚**（见 §4）。

### T+15m

- [ ] 观察后端 log 无 `Guard rejected` 异常
- [ ] `/scheduler/healthz` 的 `jobs[].next_run_time` 都在合理未来时间
- [ ] Redis `immersion_lock:*` key 数量 < 活跃用户数（没泄漏）
- [ ] DeepSeek API 错误率 < 5%

### T+48h

- [ ] LangGraph checkpoint 单用户数据量 < 1MB（见 §10 验收第 10 条）
- [ ] Guard 拒绝率 < 10%
- [ ] 用户反馈无"卡片凭空出现 / 消失"类异常
- [ ] 对话 golden 在生产环境跑一遍手动抽样（10 个样本），通过率感觉 ≥ 85%

---

## 4. 回滚预案

### 4.1 触发条件（任一命中即回滚）

- 核心流程（登录 / 做题 / 复盘）大面积失败（错误率 > 20% 持续 10 分钟）
- LangGraph p95 > 10s 持续 15 分钟
- DeepSeek 错误率 > 20% 持续 10 分钟
- 新老数据混流导致卡片错乱
- checkpoint 异常增长（单用户 > 10MB）

### 4.2 回滚动作

```bash
# 1. feature flag 置 false
export AGENT_RUNTIME_V2_ENABLED=false
systemctl restart kaoyan-agent

# 2. 清 Redis 里 v2 写入的 immersion_lock 和延迟队列
redis-cli --scan --pattern 'immersion_lock:*' | xargs redis-cli del
redis-cli --scan --pattern 'deferred:*' | xargs redis-cli del

# 3. 老 service 保留时自动接管

# 4. LangGraph checkpoints 保留（事后分析用，不删）

# 5. 事故报告
# - 哪个 Phase 引入的缺陷 / 哪个节点 / 哪条 prompt
# - 修复 → 重新走 T-24h → T+48h 流程
```

回滚不损失用户数据：schema additive，新字段老代码视而不见。

---

## 5. Feature Flag 使用

### 5.1 当前状态

[apps/agent/app/core/config.py](../../../apps/agent/app/core/config.py)：

```python
agent_runtime_v2_enabled: bool | str = True
```

当前已接入读取点：

- [apps/agent/app/api/v1/threads.py](../../../apps/agent/app/api/v1/threads.py)：`POST /threads/{thread_id}/messages` 会先判定 onboarding stage；未完成 onboarding 的 `home` 继续走 `run_onboarding_turn`，已完成 onboarding 且 `agent_runtime_v2_enabled = true` 才走 `run_agent_runtime_v2_turn`；其余入口暂保留旧 `run_orchestrated_turn` / `run_inline_streaming_turn`
- [apps/agent/app/api/v1/health.py](../../../apps/agent/app/api/v1/health.py)：`/healthz` 返回当前 flag 状态，方便切换前后确认

`cards/action`、`onboarding/skip-to-plan`、`snippet-question` 等非通用对话入口仍保持原业务路径；未来决定删除旧 service 前，再按实际保留能力逐项清理。

### 5.2 Onboarding 与 Runtime v2 边界

Onboarding 当前不能由通用 `conversation_node` 接管。旧 `run_onboarding_turn` 内含完整 onboarding FSM：LLM 抽取、`apply_extraction` 状态转移、`UserProfile` / `SelfAssessment` 持久化、回复生成，以及诊断/计划入口卡片。当前 runtime v2 的日常对话节点只处理 onboarding 已完成后的对话，不具备这些写库职责。

因此现阶段路由规则固定为：先判定 onboarding stage；未完成 onboarding 的 `home` 继续走 `run_onboarding_turn`；只有 `completed` 后才允许进入 runtime v2。

未来如果要把 onboarding 纳入 LangGraph，正确方式是把 onboarding FSM 迁成独立 subgraph 或专门节点链路，例如：

```text
onboarding_extract -> onboarding_fsm -> persist_profile/self_assessment -> onboarding_reply -> terminal_card
```

不要让通用 `conversation_node` 直接处理 onboarding 输入。

### 5.3 上线后生命周期

- T-0：置 True，新 Runtime 生效
- T+7d：无重大事故 → 维持 True
- T+30d：重新评估是否启动旧代码清理，以及是否移除 flag 本身

### 5.4 env 覆盖

运行期覆盖优先级（高到低）：
1. `AGENT_RUNTIME_V2_ENABLED` 环境变量
2. `.env` 文件
3. `config.py` 默认值

---

## 6. 监控面板（占位，未来上线前实配）

需要的指标（上线前在 Grafana / 内部面板配齐）：

| 指标 | 数据源 | 阈值 |
| --- | --- | --- |
| LangGraph invoke 成功率 | OTel / log 聚合 | > 95% |
| Guard 拒绝率 | `app.orchestrator.nodes.guard` 里 log counter | < 10% |
| DeepSeek API 错误率 | `app.llm` 埋点 | < 5% |
| 延迟队列深度 | Redis `LLEN deferred:*` 采样 | < 20 / user |
| APScheduler 各 job last_run + next_run | `/api/v1/scheduler/healthz` | next_run 为未来时刻 |
| LangGraph checkpoint 增长速率 | Postgres `pg_total_relation_size('langgraph_checkpoints.checkpoints')` | < 1MB/user/day |
| Memurai / Redis 连接数 | Memurai INFO clients | < 100 |

**本 runbook 暂不指定具体监控工具**，上线前选定（大概率 Grafana + Prometheus）。

---

## 7. 相关 commit 索引

- Phase 0 POC：`5911134`
- Phase 1 schema：`a39de07`
- Phase 2 Guard：`7886ef2`
- Phase 3 Generator 拆分：`f6c627f / 4826acd / a181901 / f2d4701 / 8d628e6 / 3b097c5 / 0d8fc3a`
- Phase 4 LangGraph 骨架：`7377d16`
- Phase 5 沉浸期 + defer queue：`d1e91ec / c51229d / 1d569d9`
- Phase 6 ConversationAgent：`bc9f884 / e3e9e91`
- Phase 7 前端 Attention Mode：`26064ac / f919084 / f42678b`
- Phase 8 调度器 + Proactive：`860a462 / 0101410`
- Phase 9 Playwright 老 spec 退役：`4d9d398`
- Phase 9a 质量门槛脚本与报告：`a896a9f`
- Phase 9b runbook + feature flag 占位：（本 commit）

---

## 8. 本文档维护

- **冻结日**：上线 T-0，之后不再为本 runbook 加新条款，所有决策写新的 incident 报告
- **作废日**：未来真正完成上线后清理、老 service 删完、flag 移除完，本文档归档到 `docs/kaoyan-agent/decisions/` 作为 ADR
- **每次环境事实变更**（Memurai → 真 Redis / Python 3.14 → 3.x、等）同步更新 §1.1 表格
