# Backend Test Database Guide

`apps/api/tests` 里的数据库相关测试目前分成三类：

## 1. 默认优先：临时 SQLite

适用于：

- API contract 回归
- service / repository 基本读写行为
- 需要快速创建、快速销毁隔离数据库的单测
- 可以接受 `Base.metadata.create_all()` 直接建表，不依赖 Alembic 的场景

典型模式：

- `tempfile.NamedTemporaryFile(..., suffix=".db")`
- `create_engine(f"sqlite:///{...}", connect_args={"check_same_thread": False})`
- `Base.metadata.create_all(bind=engine)`

当前这类测试包括：

- `test_admin_authoring_api.py`
- `test_answers_api.py`
- `test_auth_api.py`
- `test_exam_199_flow.py`
- `test_comment_rate_limit_local.py`
- `test_comments_api.py`
- `test_exam_review.py`
- `test_exam_stats.py`
- `test_exam_streams.py`
- `test_exams.py`
- `test_learning_stats_api.py`
- `test_questions_api.py`
- `test_scoring_metadata_service.py`
- `test_seed_dev_admin.py`
- `test_wrong_book.py`

## 2. 必须使用 PostgreSQL

适用于：

- Alembic 迁移链路
- PostgreSQL 方言或 schema 行为验证
- 需要确认真实运行时数据库兼容性的 smoke test
- 新增字段、默认值、索引、约束、JSON 行为可能受方言影响的场景

当前这类测试包括：

- `test_migration_smoke.py`
- `test_postgresql_smoke.py`

运行要求：

- 必须提供 `TEST_POSTGRES_URL`
- 必须指向专用测试库，不能指向日常开发库
- 测试会重建 `public` schema，默认会清空测试库中的既有数据

## 3. 不依赖数据库或只依赖题源 / 配置

当前这类测试包括：

- `test_blank_formula_scoring.py`
- `test_comment_moderation.py`
- `test_grading_ai_context.py`
- `test_source_contracts.py`

## 4. 新测试怎么选

优先选 SQLite：

- 你要测的是业务行为，不是数据库方言
- 你只需要一个干净、快速、隔离的测试库
- 表结构可以接受直接用 ORM metadata 建出来

直接选 PostgreSQL：

- 你要测 Alembic
- 你要测 PostgreSQL 专有 SQL 或运行时行为
- 你怀疑 SQLite 和 PostgreSQL 的行为会不同
- 这条测试是为了兜底真实部署风险

如果拿不准，默认先问自己一句：

“这条测试失败时，我想发现的是业务逻辑回归，还是 PostgreSQL / 迁移链路回归？”

- 前者优先 SQLite
- 后者直接 PostgreSQL
