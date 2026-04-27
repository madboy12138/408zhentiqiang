# 408 考研 Agent MVP

本仓库当前是一个从传统真题刷题网站硬切换而来的 **408 考研学习 Agent MVP**。后续开发默认围绕 Agent 工作台、卡片系统、学习计划、做题与复盘闭环推进；旧题库站能力只作为 Agent 的内部学习数据底座保留。

当前产品承诺只面向 `408`。仓库里已有的多考试配置、题库内容、模考、错题、主观题批改和管理端能力，暂时不作为对外产品形态维护，只作为未来演进为通用考试学习 Agent 底座的储备。

## 当前主线

- `apps/agent`
  - 408 学习 Agent 后端，负责 LangGraph Runtime、DeepSeek 调用、onboarding、学习计划、PlanPolicy、计划调整候选治理、卡片生成、错题复习、每日复盘和主动触发。
- `apps/web`
  - Agent-first 学习端。正式入口为 `/` 与 `/agent`，默认进入 408 Agent 工作台。
- `apps/api`
  - 内部学习数据底座：认证、题库、模考、作答、错题、笔记、评论、主观题 OCR / AI 批改、静态资源。
- `apps/admin`
  - 内容运营后台：录题、题图、Rubric、讲义录入。
- `content` / `assets` / `config`
  - 题源、资源与考试配置。当前服务 408 MVP，同时保留未来泛化基础。

## 非当前产品目标

- 不继续维护传统“选科页 + 真题模考 + 专项训练 + 错题中心”的公开学习端产品形态。
- 不为旧学习端 URL、旧前端状态、旧测试做兼容。
- 不把多考试题库平台作为当前主叙事；多考试能力只作为未来底座能力。

## 当前架构状态

- Runtime v2 是日常 Agent 对话主路径，onboarding 作为独立子流程保留。
- PlanPolicy 已成为学习结果进入计划域的统一策略入口。
- `plan_adjustment_candidates` 是计划调整建议队列，承接低分复习、错题积压、连续低分和 rollover 减负等信号。
- `plan_adjustment_card` 是 Agent Home 上的候选中心。用户采纳前，候选只作为建议存在；采纳后才写入或修改计划。
- Phase 2G 已引入 review 候选治理：同主知识点的复习建议会聚合为 `review_group`，并产出 `governance_summary`，为后续 LangGraph 读取策略状态做准备。

## 常用命令

常用命令统一从仓库根执行：

```bash
# 安装根工作区依赖
npm install

# 同时启动 API、Agent、学习端、管理端
npm run dev

# 停止仓库占用的固定开发端口进程
npm run dev:stop

# 检查本地开发链路状态与常见问题
npm run dev:doctor

# 启动 / 停止单个后端服务
npm run dev:api:start
npm run dev:api:stop
npm run dev:agent:start
npm run dev:agent:stop

# 后台启动单个后端服务并写入 artifacts/logs/
npm run dev:api:logs
npm run dev:agent:logs

# 启动学习端
npm run dev:web:start

# 启动管理端
npm run dev:admin:start

# 构建学习端生产包
npm run build:web

# 构建管理端生产包
npm run build:admin

# 运行 API 数据底座测试
npm run test:api

# 运行 Agent 测试
npm run test:agent

# 运行学习端测试
npm run test:web

# 运行管理端测试
npm run test:admin

# 依次运行全部测试
npm test
```

`npm run dev` 默认固定启动：

- API 数据底座：`http://127.0.0.1:8000`
- Agent 后端：`http://127.0.0.1:8100`
- Agent 学习端：`http://127.0.0.1:5173/`
- 管理端：`http://127.0.0.1:5174/admin/`

单服务命令统一使用 `dev:<service>:<action>`：

- `service`：`api`、`agent`、`web`、`admin`
- `action`：后端支持 `start`、`stop`、`logs`；前端支持 `start`
- `logs` 会后台启动对应后端，并把 stdout / stderr 写入 `artifacts/logs/`

## 正式入口

### 学习端

- `/`
  - 408 Agent 工作台
- `/agent`
  - 408 Agent 工作台 canonical URL
- `/agent/practice/:threadId`
  - Agent 练习卡沉浸页
- `/agent/inline/:threadId`
  - Agent 卡片内追问页
- `/agent/review/:threadId`
  - Agent 错题 / 复盘页

### 管理端

- `/admin/login`
- `/admin/authoring`

### API 与资源

- `/api/v1/*`
- `/question-assets/*`
- `/guide-assets/*`
- `/uploads/*`

## 托管约束

同源部署时需要满足以下回退规则：

| 路径 | 回退目标 |
| --- | --- |
| `/`、`/agent*` | 学习端 `index.html` |
| `/admin/*` | 管理端 `index.html` |
| `/api/v1/*`、`/question-assets/*`、`/guide-assets/*`、`/uploads/*` | 直接交给后端或静态资源服务 |

仓库当前未上线，没有真实用户数据；后续改造以清晰的新 Agent 架构为先，不做旧产品兼容。

## 文档入口

- [项目文档总入口](docs/README.md)
- [Agent 后端说明](apps/agent/README.md)
- [学习端说明](apps/web/README.md)
- [API 数据底座说明](apps/api/README.md)
- [管理端说明](apps/admin/README.md)
