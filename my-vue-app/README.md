# 408 真题墙（Vue 3 + Vite）

## 快速开始

```bash
npm install
npm run dev
```

生产构建：

```bash
npm run build
```

## 题库来源（纯后端模式）

- 前端题目与年份均通过后端 API 获取：
	- `GET /api/v1/questions/years`
	- `GET /api/v1/questions`
	- `GET /api/v1/questions/{question_id}`
- 本项目已移除前端本地题库生成链路（`qb:*` 脚本与 `src/data/questionBank/generated/*`）。
- 若需批量导题，请在后端目录执行：`python scripts/import_questions.py`。

## 录题与导入说明

题目源文件与录题规范维护在：

- `content/questions/录题流程.md`

录题后通过后端导入脚本写入数据库，再由前端接口读取。

## 前端架构索引

页面与状态解耦后的职责地图见：

- `docs/前端架构索引.md`

## 资源目录说明

- 题目源：`content/questions/`
- 运行时静态资源（如图片）：`public/question-assets/`
