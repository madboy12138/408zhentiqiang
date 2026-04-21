---
name: kaoyanAgent 仓库结构与迁移方案
description: MVP 代码仓库归属决策：并入 408zhentiqiang monorepo
type: project
originSessionId: 119638de-ebfc-49f8-b735-becd1e146a2f
---
**决策日期：** 2026-04-21

**方案：** 将 kaoyanAgent 并入 `D:/StudyProgram/408zhentiqiang/` monorepo 作为新的 `apps/*`，不再维护独立 repo。

## 目标目录结构

```
408zhentiqiang/
├── apps/
│   ├── api/            # 保留：原 FastAPI 后端（题库/批改/展示）
│   ├── agent/          # 新增：kaoyanAgent 后端（FastAPI，Agent 能力）
│   ├── desktop/        # 新增：Tauri 桌面应用（前端层 Vue 3）
│   ├── extension/      # 新增：浏览器插件（MV3 + Vue 3 + @crxjs/vite-plugin）
│   ├── web/            # 过渡：原学习端，MVP 跑通后删除
│   └── admin/          # 过渡：原管理端，MVP 跑通后删除
├── packages/
│   └── frontend-shared/    # 继续使用
├── config/                  # 考试定义、知识点树（syllabus.json）继续使用
├── content/                 # 题目 Markdown 源继续使用
├── assets/                  # 题图继续使用
└── docs/
    ├── kaoyan-agent/        # 新增：迁入当前 d:/StudyProgram/kaoyanAgent/docs/ 下全部设计文档
    └── ...                  # 保留原有文档
```

## 迁移执行细则

| 项 | 做法 |
|---|------|
| docs 迁入目录 | `408zhentiqiang/docs/kaoyan-agent/`（保持 product/architecture/connectors/reference 子目录） |
| docs 迁移方式 | 直接复制文件，不保留独立 git 历史（因 kaoyanAgent 仍未 commit） |
| 当前 `d:/StudyProgram/kaoyanAgent/` 目录处置 | 保留为 archive 约一周，无副作用后删除 |
| 开发分支策略 | 在 408zhentiqiang 开 `feature/kaoyan-agent` 长期 feature 分支，MVP 跑通后合入 main |
| 主分支 | 保持旧 `apps/web` 与 `apps/admin` 可运行，不被 kaoyanAgent 工作干扰 |
| `apps/web` 与 `apps/admin` 删除时机 | `apps/desktop` 跑通完整 MVP 用户旅程后在 feature 分支删除 |

## 执行状态

- [ ] docs 物理迁移：尚未执行（待 MVP 架构和数据模型进一步确定后统一进行）
- [ ] `apps/agent` / `apps/desktop` / `apps/extension` 脚手架：尚未创建
- [ ] `feature/kaoyan-agent` 分支：尚未创建

**How to apply:**
- 所有 kaoyanAgent 新代码默认以 `408zhentiqiang/apps/{agent,desktop,extension}` 为根写入。
- 所有 kaoyanAgent 设计文档新版本直接写入 `408zhentiqiang/docs/kaoyan-agent/`；`d:/StudyProgram/kaoyanAgent/docs/` 视为只读归档。
- 新增 npm script 统一写入 `408zhentiqiang/package.json`（如 `dev:desktop`、`dev:agent`、`dev:extension`）。
- 新后端 Python 项目独立 `apps/agent/` 管理 requirements.txt 和 venv，但测试和 lint 工具配置尽量复用 `apps/api` 的约定。
