# FastAPI Backend (MVP)

本目录是给 `my-vue-app` 配套的 FastAPI 后端。

## 1) 安装依赖

```bash
cd backend
python -m venv .venv
# Windows PowerShell
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 2) 环境变量

复制 `.env.example` 为 `.env` 并按需修改。

关键启动项：

- `HOST`：监听地址（默认 `127.0.0.1`）
- `PORT`：监听端口（默认 `8000`）
- `RELOAD`：开发热更新（默认 `true`）
- `UPLOAD_ROOT`：本地上传资源根目录（默认 `uploads`）
- `AVATAR_UPLOAD_DIR`：头像上传子目录（默认 `avatars`）
- `AVATAR_UPLOAD_MAX_BYTES`：头像上传大小限制（默认 `2097152`，约 2MB）
- `ADMIN_SEED_*`：本地开发默认管理员账号（默认 `admin / admin123456`）

## 3) 启动开发服务

```bash
uvicorn app.main:app --reload --port 8000
```

或直接运行：

```bash
python app/main.py
```

- 健康检查: `GET http://localhost:8000/api/v1/health`
- 接口文档: `http://localhost:8000/docs`
- 管理员登录: `POST http://localhost:8000/api/v1/admin/auth/login`
- 上传资源静态访问前缀: `http://localhost:8000/uploads/...`
- 题目资源静态访问前缀: `http://localhost:8000/question-assets/...`

## 4) 当前已提供的路由

- `auth` 注册 / 登录 / 找回密码 / 个人资料更新 / 头像上传 / 账号注销（`refresh` 仍为 mock）
- `admin-auth` 管理员登录 / 当前管理员信息
- `admin-authoring` 录题读取 / 校验预览 / 保存 Markdown / 上传题图 / 同步发布
- `admin-questions` 题库管理列表 / 题目详情 / 编辑保存 / 迁移关联数据
- `questions` 题目列表/详情（已接数据库）
- `answers` 题目标记、提交作答、读取最新作答记录
- `comments` 评论、回复、点赞、删除
- `wrong-book` 错题本增删查
- `stats` 累计总览与分科统计

## 5) 数据库说明（当前）

- 使用 `DATABASE_URL` 指定数据库，默认 SQLite：`sqlite:///./backend.db`
- 服务启动会自动创建这些核心表：
  - `users`
  - `questions`
  - `user_question_tags`
  - `user_answer_submissions`
  - `wrong_book_items`
  - `comments`
  - `comment_likes`
- SQLite 启动时会开启外键约束，并清理历史孤儿数据
- SQLite 启动时也会自动移除已废弃的 `exam_review_items` 旧表
- 本地上传头像会存放在 `backend/uploads/avatars/`
- 服务启动时会挂载 `/uploads` 静态目录，供前端直接访问头像
- 服务启动时会挂载 `/question-assets` 静态目录，供前端直接访问题图

## 6) 当前业务状态

当前后端已能支撑以下 MVP 能力：

- 用户注册、登录、找回密码、昵称修改、头像上传/恢复默认、账号注销
- 管理员登录与后台鉴权
- 录题预览、Markdown 写入、题图上传、同步发布、题库详情编辑与迁移保存
- 题目年份、题目列表、题目详情读取
- 用户题目标记（未做 / 熟练 / 模糊 / 不会）
- 客观题判题与作答记录持久化
- 主观题文本作答记录持久化（暂不自动判分）
- 最新作答记录回放（用于前端恢复已提交状态）
- 错题本增删查
- 评论、回复、点赞、删除
- 累计总览与分科统计

当前仍未完成的核心业务闭环：

- 主观题评改闭环
  - 当前主观题会保存 `subjective_answer`，但仍未定义自评 / rubric / AI 辅助评改。
- 更完整的统计维度
  - 当前 `stats.overview` 已支持累计总览与分科统计，但还没有时间趋势、知识点维度和学习报告。
- 正式 refresh token 机制
  - 当前登录返回的 refresh token 仍是 mock。
- 更细粒度的会话状态持久化
  - 当前已持久化作答记录与标签，但 `是否展开解析` 这类纯前端会话状态仍未落库。

如果后续继续补业务，建议优先顺序如下：

1. 主观题评改与复盘闭环
2. 统计趋势 / 知识点维度
3. 正式账号会话体系
4. 模拟考试 / 套卷模式支持

## 7) 题库导入（前端 Markdown -> 后端数据库）

题库源文件仍位于前端目录：`my-vue-app/content/questions`。

执行导入：

```bash
cd backend
python scripts/import_questions.py
```

可选参数：

```bash
python scripts/import_questions.py --source ../my-vue-app/content/questions --replace
```

- `--source`：题库根目录
- `--replace`：清空 `questions` 表后重导

## 8) 清理已废弃的考试复盘旧表

如果本地数据库里还残留旧的 `exam_review_items` 表，可以单独执行：

```bash
cd backend
python scripts/cleanup_legacy_exam_review_items.py
```

正常情况下，开发服务启动时也会自动做这一步。
