# tests/api_onboarding/ — API-only onboarding 端到端验证

这个目录是 408 学习 Agent 的"模拟用户跑 onboarding"测试链路。它不起浏览器、不做 UI 自动化,只通过 HTTP API + SSE 模拟一个 persona 从注册到 plan 采纳的完整流程。

## 用途

- **手动冒烟**:重大改动后跑一次,看 onboarding 链路是否端到端通(注册 → home thread → 多轮对话 → 双卡生成 → plan adoption)
- **回归基线**:接入 CI 前的本地 live smoke,定期跑捕捉协议层 / LLM 提供商切换的回退
- **多 persona 扩展**:`profiles/` 下新增 JSON 即可加新 persona,主脚本不动

## 目录结构

```
tests/api_onboarding/
├── README.md                          ← 本文件
├── sse_client.py                      ← SSE 解析与 Last-Event-ID 续读工具
├── onboarding_walkthrough.py          ← 主脚本,可直接运行也可 import
├── test_onboarding_api_smoke.py       ← pytest wrapper(需 LIVE_ONBOARDING=1)
├── profiles/
│   └── xiaoli_2027.json               ← persona 数据(facts + 阶段回复策略)
└── artifacts/                         ← 本地 transcript 输出目录(gitkeep 占位)
```

## 前置条件

1. **dev stack 已启动**:`node scripts/dev-stack.mjs start` 让 API(8000)与 Agent(8100)都健康
2. **PostgreSQL 可连**:agent 用 `postgresql+psycopg://postgres:postgres@127.0.0.1:5432/zhentiqiang`,migration 已 apply 到 head
3. **LLM 配置可用**:`apps/agent/.env` 里 `LLM_AGENT_DEFAULT_API_KEY` 等 `LLM_AGENT_*` 是有效的 OpenRouter 配置,模型默认 `qwen/qwen-plus-2025-07-28`
4. **网络对 OpenRouter 可达**:沙箱 / 容器环境下大概率不可达,需要在主机原生 shell 里跑

## 运行

### 直接跑主脚本(产出 transcript)

```bash
python tests/api_onboarding/onboarding_walkthrough.py \
  --profile xiaoli_2027 \
  --json-output tests/api_onboarding/artifacts/run-$(date +%s).json
```

成功输出:`status=PASS`、`adopted_plan_id` 非空、`weekly_plan_card_id` + `long_term_plan_card_id` 都填上、`elapsed_seconds` 通常 30-50s。

失败时也会写 transcript(含失败前的所有 cards / 已交换的 SSE 帧 / assistant 文本),便于事后定位。

### 通过 pytest 跑(回归 / live smoke)

```bash
LIVE_ONBOARDING=1 pytest tests/api_onboarding/test_onboarding_api_smoke.py -s
```

不带 `LIVE_ONBOARDING=1` 时,该测试自动 skip(避免 CI 默认拉外网 LLM)。

## 防护参数(写死在主脚本)

| 参数 | 值 | 作用 |
|---|---|---|
| `RUN_TIMEOUT_SECONDS` | 600 | 总耗时上限,超过即 FAIL |
| `MAX_TURNS` | 18 | 对话轮次上限 |
| `PLAN_WAIT_SECONDS` | 240 | 看到 pending plan 后等 active 的最大时长 |
| 连续 2 轮无进展 | 退出 | (stage hint / new card / weekly plan card 都无变化) |

这些参数可以在 CLI(`--timeout-seconds`、`--max-turns`)或 env(`ONBOARDING_TIMEOUT`、`ONBOARDING_MAX_TURNS`)覆盖。

## 验收点(Y 方案 dual-card layout)

成功跑完应观察到:
- weekly plan_card:`mode=weekly`、`state=completed/active`、`tasks` 非空、无 `error`
- long_term plan_card:`mode=long_term`、`state=active`、3 个 `phases`(foundation/intensive/sprint)、覆盖到考期年份的 12 月

`test_onboarding_api_smoke.py` 把这些点编码成断言。

## 加新 persona

1. 在 `profiles/` 下复制 `xiaoli_2027.json`,改 `name`、`account_prefix`、`all_facts`、`stage_replies`、`stage_hint_keywords`
2. 跑 `--profile <new_name>` 验证一遍
3. 不需要改主脚本

`stage_hint_keywords` 是用来识别 Agent 当前问到哪一步的——主脚本根据 Agent 输出的关键词决定下一轮回什么。

## 设计原则

- **API-only**:不起浏览器,不依赖 UI 渲染,聚焦协议层与 Agent 行为
- **persona 数据外置**:同一脚本能跑多 persona,加 persona 不动代码
- **fail-safe transcript**:任何失败都保留对话/卡片/事件流,便于事后诊断
- **稳定的成功判据**:不依赖 `payload.plan_id` 这种可能漂移的字段,以"weekly mode + 无 error + 有 tasks"为成功信号

## 常见失败 & 排查

| 现象 | 可能原因 |
|---|---|
| 注册 409 / 401 | 同账户已存在但密码不一致;清掉 db 或换 `--account` |
| `connect refused` 8000/8100 | dev stack 没起或被 dump;`tail npm run dev 输出` 找原因 |
| `plan generation did not produce active weekly plan_card within 240s` | LLM 真的慢 / API key 失效 / 模型名错;看 dev stack 日志 |
| `stuck: two consecutive rounds without ... progress` | persona 回复无法推进 onboarding stage;可能 stage_hint_keywords 没匹配上 |
| `weekly plan_card.payload.error.code=plan_validation_failed` | LLM 出 plan 不合 schema;切到更稳的模型(如 qwen-plus 而非 flash) |

历史背景与 phase 4 探路记录:`artifacts/phase4-explore/`(早期版本脚本与诊断报告)。
