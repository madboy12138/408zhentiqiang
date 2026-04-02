# FastAPI Backend

本目录是 `my-vue-app` 的配套后端，当前同时服务：

- 学习端
- 管理端 `/admin/`

后端职责已经不只是题库读取，还包括鉴权、评论、错题本、整卷模拟、题库管理与上传资源。

## 1. 安装依赖

```bash
cd backend
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 2. 首次初始化

当前后端以 `PostgreSQL + Alembic` 为主运行路径。推荐先创建一个空数据库，再执行迁移和导题。

```bash
cd backend
alembic upgrade head
python scripts/import_questions.py --replace
```

这个流程会：

- 通过 Alembic 创建或升级数据库 schema
- 从 `../my-vue-app/content/questions` 导入题库
- 保持 schema 迁移与题库导入解耦

说明：

- `scripts/import_questions.py` 不再负责建表；如果 schema 未初始化，会直接提示先执行 `alembic upgrade head`
- 当前不再推荐“删 SQLite 文件后重建”的方式来演进 schema
- SQLite 仍可用于测试或临时验证，但不是主开发数据库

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
  - 数据库连接，默认 PostgreSQL：`postgresql+psycopg://postgres:postgres@127.0.0.1:5432/zhentiqiang`
- `UPLOAD_ROOT`
  - 上传资源根目录，默认 `uploads`
- `AVATAR_UPLOAD_DIR`
  - 头像上传子目录，默认 `avatars`
- `AVATAR_UPLOAD_MAX_BYTES`
  - 头像上传大小限制，默认 `2097152`
- `ADMIN_SEED_*`
  - 本地开发默认管理员账号，默认 `admin / admin123456`
- `TEST_POSTGRES_URL`
  - 可选，仅用于 `tests/test_postgresql_smoke.py`
  - 需要指向一个可清空的独立 PostgreSQL 测试库

## 4. 启动开发服务

启动前请先保证数据库已经升级到最新 schema：

```bash
alembic upgrade head
```

```bash
uvicorn app.main:app --reload --port 8000
```

或直接运行：

```bash
python app/main.py
```

常用地址：

- 健康检查：`GET http://localhost:8000/api/v1/health`
- OpenAPI 文档：`http://localhost:8000/docs`
- 上传资源静态前缀：`http://localhost:8000/uploads/...`
- 题图静态前缀：`http://localhost:8000/question-assets/...`
- 讲解配图静态前缀：`http://localhost:8000/guide-assets/...`

## 4.1 运行测试与结构检查

```bash
# 运行后端测试
.\.venv\Scripts\python.exe -m pytest tests -q

# 仅运行迁移 smoke test
.\.venv\Scripts\python.exe -m pytest tests/test_migration_smoke.py -q

# 可选：运行 PostgreSQL smoke test（需要可清空的独立测试库）
# $env:TEST_POSTGRES_URL="postgresql+psycopg://postgres:postgres@127.0.0.1:5432/zhentiqiang_test"
# .\.venv\Scripts\python.exe -m pytest tests/test_postgresql_smoke.py -q

# 检查后端分层边界
.\.venv\Scripts\python.exe scripts/check_learning_boundaries.py

# 检查模块是否可正常编译导入
.\.venv\Scripts\python.exe -m compileall app
```

推荐按下面顺序做一轮最小验收：

```bash
cd backend
.\.venv\Scripts\python.exe scripts/check_learning_boundaries.py
.\.venv\Scripts\python.exe -m pytest tests -q
.\.venv\Scripts\python.exe -m compileall app
```

说明：

- 这些命令默认在 `backend/` 目录下执行
- 优先使用 `backend/.venv` 里的 Python，避免系统解释器找不到依赖或 `app` 包路径
- 当前边界检查同时覆盖 learning-side 与 admin-side endpoint

当前分层检查会约束：

- learning-side 与 admin-side endpoint 都不直接 import `app.models`
- learning-side 与 admin-side endpoint 都不直接做 `db.commit / db.execute / db.scalar / db.scalars`
- service 层不允许引用 `HTTPException`

当前领域包：

- `app/services/exams/`
  - 模考会话 shared / lifecycle / queries / answers
- `app/services/authoring/`
  - 录题 / 讲解 / 管理端题库工作流

## 5. 当前已提供的 API 模块

### 学习端

- `auth`
  - 注册 / 登录 / 找回密码 / 资料更新 / 头像上传 / 注销
- `questions`
  - 年份目录、题目列表、题目详情
- `guides`
  - 按学科 / 章节 / 考点解析知识点讲解内容
- `answers`
  - 题目标记
  - 最新作答记录读取
  - 学习端答案提交
- `comments`
  - 评论、回复、点赞、删除
- `wrong-book`
  - 错题本增删查
- `stats`
  - 累计总览与分科统计
- `exams`
  - 创建整卷模拟
  - 读取未完成考试
  - 进行中考试详情
  - 单题作答保存
  - 交卷
  - 结果页
  - 复盘页
  - 历史记录
  - 年度统计

### 管理端

- `admin-auth`
  - 管理员登录 / 当前管理员信息
- `admin-authoring`
  - 录题读取 / 校验预览 / 保存 Markdown / 上传题图 / 同步发布
- `admin-guides`
  - 讲解读取 / 校验预览 / 保存 Markdown / 上传讲解配图 / 同步发布
- `admin-questions`
  - 题库列表 / 题目详情 / 编辑保存 / 关联数据查看

## 6. 当前学习端可用业务能力

- 用户注册、登录、找回密码、昵称修改、头像上传/恢复默认、账号注销
- 题目年份、题目列表、题目详情读取
- 用户题目标记：`correct / answered / wrong`（`unanswered` 表示清空标记）
- 学习端作答记录持久化
  - 选择题自动判对错
  - 主观题保存文本答案
- 最新作答记录回放
- 错题本增删查
- 评论、回复、点赞、删除
- 累计总览与分科统计
- 整卷模拟：
  - 按年份创建整卷
  - 恢复未完成考试
  - 进行中答案保存
  - 交卷
  - 超时过期
  - 结果页 payload
  - 复盘页 payload
  - 历史记录
  - 年度统计

## 7. 当前整卷模拟的后端边界

当前整卷模拟只支持：

- `mode = year_full`
- 客观题自动判分
- 主观题保存文本但不自动评分
- 一名用户同一时间仅允许一场 `in_progress` 考试
- 已过期考试会在读取时自动清理为 `expired`

这意味着当前结果页 / 复盘页中：

- 客观题有对错与得分语义
- 主观题只有“是否作答”的语义，没有正式判分

## 8. 数据库说明

默认数据库建议使用 PostgreSQL。

注意：

- schema 演进统一通过 `alembic upgrade head`
- 题目源不在运行数据库里维护，而在前端 Markdown：`../my-vue-app/content/questions`
- `scripts/import_questions.py` 只负责写入 `questions` 表，不负责创建表结构
- 个人测试账号、评论、错题本、模考记录等都只应保留在本地数据库，不应进入 Git
- SQLite 仅保留给测试和少量临时验证场景

当前核心表包括：

- `users`
- `questions`
- `knowledge_guides`
- `user_question_tags`
- `user_answer_submissions`
- `wrong_book_items`
- `comments`
- `comment_likes`
- `exam_sessions`
- `exam_session_items`
- `exam_session_answers`

开发服务启动时只会尝试补齐本地开发管理员账号，不会再自动建表。

静态目录：

- `/uploads`
  - 用户上传资源
- `/question-assets`
  - 题目图片资源
- `/guide-assets`
  - 知识点讲解图片资源

## 9. 题库导入

题库 Markdown 源位于前端目录：

- `../my-vue-app/content/questions`

知识点讲解 Markdown 源位于前端目录：

- `../my-vue-app/content/guides`

导入数据库：

```bash
cd backend
alembic upgrade head
python scripts/import_questions.py --replace
```

可选参数：

```bash
python scripts/import_questions.py --source ../my-vue-app/content/questions --replace
```

- `--source`
  - 题库根目录
- `--replace`
  - 清空 `questions` 表后重导

> 当前 `import_questions.py` 只导入题目，不导入知识点讲解。讲解内容通过 `/admin/` 下的“讲解工作台”保存和发布。
>
> 后续 schema 变更的标准流程是：
>
> 1. 修改 SQLAlchemy models
> 2. `alembic revision --autogenerate -m "..."`
> 3. 人工检查 migration
> 4. `alembic upgrade head`

## 10. 当前仍未完成的后端闭环

- 主观题正式批改能力
  - 当前保存了主观题答案，但没有 rubric / 评分 / AI 点评
- 更完整的统计维度
  - 当前已支持累计总览、分科统计、模考年度统计
  - 仍缺趋势、知识点维度、学习报告
- 正式 refresh token 机制
  - 已支持 access token + refresh token 续期
- 更细的运营能力
  - 录题草稿流转
  - 审核 / 发布记录
  - 版本 diff / 回滚
  - 更细权限分层

## 11. 本地开发默认管理员

- 账号：`admin`
- 密码：`admin123456`

可通过 `.env` 中的 `ADMIN_SEED_*` 覆盖。

管理员补齐只会在 schema 已经存在时执行，不会隐式建表。
