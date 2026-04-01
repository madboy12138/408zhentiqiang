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

`backend.db` 是本地运行时数据库，不再作为仓库内容提交。新环境拉取代码后，请通过题库 Markdown 重新生成数据库内容。当前开发环境不保留旧 SQLite schema/backfill 兼容；如果后端 schema 更新，请先删除 `backend.db` 再重新导入。

```bash
cd backend
python scripts/import_questions.py
```

这个命令会：

- 初始化数据库表
- 从 `../my-vue-app/content/questions` 导入题库
- 保留后续本地运行产生的用户、评论、错题本、模考等数据在本机数据库中

如果想重新生成一份纯净题库库表，可以执行：

```bash
python scripts/import_questions.py --replace
```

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
  - 数据库连接，默认 SQLite：`sqlite:///./backend.db`
- `UPLOAD_ROOT`
  - 上传资源根目录，默认 `uploads`
- `AVATAR_UPLOAD_DIR`
  - 头像上传子目录，默认 `avatars`
- `AVATAR_UPLOAD_MAX_BYTES`
  - 头像上传大小限制，默认 `2097152`
- `ADMIN_SEED_*`
  - 本地开发默认管理员账号，默认 `admin / admin123456`

## 4. 启动开发服务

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

默认数据库为 SQLite：`backend.db`。

注意：

- `backend.db` 是本地运行时数据文件，已被 `.gitignore` 忽略
- schema 更新后请直接删除 `backend.db` 并重新执行 `python scripts/import_questions.py`
- 题目源不在 `backend.db` 里维护，而在前端 Markdown：`../my-vue-app/content/questions`
- 个人测试账号、评论、错题本、模考记录等都只应保留在本地数据库，不应进入 Git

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

启动时会自动：

- 初始化数据库表
- 打开 SQLite 外键约束
- 清理历史孤儿数据
- 删除已废弃的 `exam_review_items` 旧表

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
python scripts/import_questions.py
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
