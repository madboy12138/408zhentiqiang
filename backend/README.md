# FastAPI Backend (MVP)

本目录是给 `my-vue-app` 配套的后端骨架。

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

## 4) 当前已提供的路由

- `auth` 注册/登录/刷新（登录已接数据库 users 表）
- `questions` 题目列表/详情（已接数据库）
- `answers` 提交作答（占位）
- `wrong-book` 错题本增删查（占位）
- `stats` 统计（占位）

## 5) 数据库说明（当前）

- 使用 `DATABASE_URL` 指定数据库，默认 SQLite：`sqlite:///./backend.db`
- 服务启动会自动创建 `users`、`questions` 表

## 6) 题库导入（前端 Markdown -> 后端数据库）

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
