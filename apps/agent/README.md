# kaoyan-agent

kaoyanAgent MVP 后端：Agent 编排、LLM 调度、学习证据管理、错题/掌握度算法。

FastAPI + SQLAlchemy + PostgreSQL + DeepSeek。

## 开发

```bash
# 创建虚拟环境
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 安装依赖
pip install -e ".[dev]"

# 运行；默认会先读取 apps/api/.env，再读取 apps/agent/.env 覆盖
uvicorn app.main:app --reload --port 8100
```

`apps/agent/.env` 的值优先级高于当前 shell 环境变量；本地更新 `DEEPSEEK_API_KEY` 后需重启 Agent 进程。

## 目录

```
apps/agent/
├── app/
│   ├── main.py              # FastAPI 入口
│   ├── core/
│   │   └── config.py        # pydantic-settings 配置
│   └── api/v1/
│       ├── health.py        # /healthz
│       ├── sse.py           # SSE 主通道（待实现）
│       └── cards.py         # POST /cards/action（待实现）
├── tests/
└── pyproject.toml
```

## 与 apps/api 的关系

| 资源 | 所在 | 共享方式 |
|------|------|---------|
| `public.users` 表 | apps/api 拥有 | apps/agent 读写（Integer user_id FK） |
| `public.questions` 表 | apps/api 拥有 | apps/agent 只读（按 question_uid JOIN） |
| JWT 签名密钥 | 共享 `secret_key` 环境变量 | HS256，apps/agent 独立验证 access token |
| `kaoyan_agent` schema | apps/agent 独立拥有 | 独立 Alembic 实例管理迁移 |

## 参考

- [MVP Agent 对话协议](../../docs/kaoyan-agent/architecture/mvp_agent_protocol.md)
- [MVP 数据模型参考](../../docs/kaoyan-agent/architecture/mvp_data_model_reference.md)
- [MVP Schema DDL](../../docs/kaoyan-agent/architecture/mvp_schema.sql)
