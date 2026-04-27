# FastAPI Backend

本目录是 monorepo 下的后端应用，统一为学习端与管理端提供：

- 学习侧 API
- 管理侧 API
- 鉴权、SSE 与上传
- 题图、作答附件、头像等静态资源服务
- 模考动态时长、主观题 OCR / AI 批改与评分 metadata

补充文档：

- [后端数据库与迁移说明](../../docs/backend/数据库与迁移说明.md)
- [录题工作流双端边界说明](../../docs/backend/录题工作流双端边界说明.md)

> Windows 用户请通过 WSL2 进入仓库执行下面的命令；本仓库不再维护原生 Windows 入口与 `.ps1` 脚本。

## 1. 安装依赖

```bash
cd apps/api
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 2. 首次初始化

推荐先创建空的 PostgreSQL 数据库，再执行迁移和导题：

```bash
cd apps/api
alembic upgrade head
python scripts/import_questions.py --replace
```

这个流程会：

- 通过 Alembic 创建或升级数据库 schema
- 从仓库根 `content/questions` 导入题库
- 保持 schema 迁移与题库导入解耦

补充说明：

- 如果本地数据库还停留在多考试改造前，请直接重建为空库后再执行上面的命令。
- 当前迁移链路不再支持把旧单科开发库原位升级并自动回填固定默认 `examCode`。

## 3. 环境变量

复制 `.env.example` 为 `.env` 并按需修改。

常用配置：

- `HOST`
  - 监听地址，默认 `127.0.0.1`
- `PORT`
  - 监听端口，默认 `8000`
- `RELOAD`
  - 开发热更新，默认 `true`
- `DATABASE_URL`
  - 默认 PostgreSQL：`postgresql+psycopg://postgres:postgres@127.0.0.1:5432/zhentiqiang`
- `QUESTION_CONTENT_ROOT`
  - 题目 Markdown 根目录，默认指向仓库根 `content/questions`
- `QUESTION_ASSET_ROOT`
  - 题图资源根目录，默认指向仓库根 `assets/question-assets`
- `UPLOAD_ROOT`
  - 上传资源根目录，默认 `uploads`
- `ADMIN_SEED_*`
  - 本地开发默认管理员账号，默认 `admin / admin123456`
- `LLM_API_*`
  - 主观题 OCR、AI 判分与 Rubric 生成的 OpenAI-compatible 模型配置

## 4. 启动开发服务

推荐直接在仓库根执行：

```bash
npm run dev
```

这个命令会固定启动：

- API 后端 `http://127.0.0.1:8000`
- Agent 后端 `http://127.0.0.1:8100`
- 学习端 `http://127.0.0.1:5173`
- 管理端 `http://127.0.0.1:5174/admin/`
- `env=dev` 且数据库为 PostgreSQL 时，后端启动阶段会自动补跑待执行的 Alembic 迁移

如果只想单独启动 API 后端，推荐从仓库根执行：

```bash
npm run dev:api:start
```

如果正在 `apps/api` 目录中做底层调试，也可以直接运行：

```bash
cd apps/api
alembic upgrade head
uvicorn app.main:app --host 127.0.0.1 --reload --port 8000
```

如果希望把日志统一收纳到仓库根目录的 `artifacts/logs/`，可以在仓库根执行：

```bash
npm run dev:api:logs
```

这个命令会后台启动后端，并将输出写入：

- `artifacts/logs/api-8000.out.log`
- `artifacts/logs/api-8000.err.log`

停止单独启动的 API 后端：

```bash
npm run dev:api:stop
```

也可以直接运行：

```bash
python app/main.py
```

常用地址：

- 健康检查：`GET http://127.0.0.1:8000/api/v1/health`
- OpenAPI 文档：`http://127.0.0.1:8000/docs`
- 上传资源静态前缀：`http://127.0.0.1:8000/uploads/...`
- 题图静态前缀：`http://127.0.0.1:8000/question-assets/...`

## 5. 运行测试与结构检查

优先从仓库根执行完整后端校验：

```bash
npm run test:api
```

如果后端 Python 不在默认的 `apps/api/.venv` 下，可先通过 `API_PYTHON` 指向实际解释器路径。

如果你正在 `apps/api` 目录里做单步调试，仍然可以分别执行：

```bash
cd apps/api
.venv/bin/python scripts/check_backend_boundaries.py
.venv/bin/python -m pytest tests -q
.venv/bin/python -m compileall app
```

可选 PostgreSQL smoke tests：

```bash
# export TEST_POSTGRES_URL=postgresql+psycopg://postgres:postgres@127.0.0.1:5432/zhentiqiang_test
pytest apps/api/tests/test_migration_smoke.py -q
pytest apps/api/tests/test_postgresql_smoke.py -q
```

- `tests/test_migration_smoke.py`
  - 只验证 Alembic 升级和题库导入流程
- `tests/test_postgresql_smoke.py`
  - 在迁移和导题后继续做 API 级 smoke 验证
- 这些 smoke tests 需要在仓库根执行，并确保当前 Python 环境已经安装 `apps/api/requirements.txt` 中的依赖。

当前分层检查会约束：

- endpoint 不直接 import `app.models`
- endpoint 不直接执行 `db.commit / db.execute / db.scalar / db.scalars`
- service 层不直接依赖 `HTTPException`
- 题源 front matter 继续只接受 camelCase 字段，不回退旧 snake_case 口径

## 6. 内容与资源目录

运行时统一使用以下仓库根目录：

- 题目源：`/content/questions`
- 题图资源：`/assets/question-assets`
- 考试配置入口：`/config/exams/index.json`

导题脚本默认读取 `QUESTION_CONTENT_ROOT`，采集脚本默认读取 `QUESTION_CONTENT_ROOT` 与 `QUESTION_ASSET_ROOT`，管理端上传接口默认写入对应 asset root。

## 7. 题库导入与采集

导入数据库：

```bash
cd apps/api
alembic upgrade head
python scripts/import_questions.py --replace
```

显式指定题库根目录：

```bash
python scripts/import_questions.py --source ../../content/questions --replace
```

抓取并生成某一年题库（以下命令是当前保留的 `408` 专项采集示例，不代表项目只支持单一考试）：

```bash
python scripts/scrape_csgraduates_408.py --year 2009 --overwrite
```

实验性脚本位于：

- `experiments/subjective_grading_demo.py`

## 8. 路由与托管约束

后端继续暴露以下外部接口：

- `/api/v1/*`
- `/question-assets/*`
- `/uploads/*`

同源部署时：

- 这些后端与静态资源路径不能参与前端 SPA rewrite
- `/admin/*` 需要回退到 admin 前端
- `/`、`/agent*` 需要回退到学习端前端

仓库当前只记录必须满足的路由行为，不绑定具体的网关或服务器实现。
