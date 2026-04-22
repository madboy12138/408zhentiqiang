# 决策记录（Decisions Log）

从 Claude 会话 memory 系统导出的项目决策快照，按主题组织。每个文件 frontmatter 的 `originSessionId` 指向原会话。

**最后更新：** 2026-04-22（Web-first pivot）

## 0. Pivot

| 文件 | 内容 |
|------|------|
| [web_first_pivot.md](web_first_pivot.md) | **2026-04-22：产品形态 pivot 到 Web-first**；桌面删除、插件延后、本地课程包删除 |

## 1. 产品与范围

| 文件 | 内容 |
|------|------|
| [mvp_scope.md](mvp_scope.md) | MVP 工程形态 = **Web 应用** + 研究生 408 + 冷启动 A+D + 仅手动补录/文件导入 |
| [product_form.md](product_form.md) | Agent-first，对话内渲染可交互卡片；多卡片用 web portal 实现 |
| [mvp_quiz_direction.md](mvp_quiz_direction.md) | 题库是主动刷题入口，不做学完强制小测 |

## 2. 工程基线

| 文件 | 内容 |
|------|------|
| [tech_stack.md](tech_stack.md) | Vue 3 + Vite + FastAPI + PostgreSQL + DeepSeek + fetch+ReadableStream SSE + 复用 apps/api JWT |
| [repo_structure.md](repo_structure.md) | 就地改造 apps/web；新建 apps/agent；删 apps/desktop；apps/extension 延后 |
| [monorepo_context.md](monorepo_context.md) | 408zhentiqiang 已有资产（Vue+FastAPI），题库来源与认证接入方 |

## 3. 用户旅程

每个 journey 包含触发条件、数据对象、sub-decisions。

| # | 文件 | 主题 | 状态 |
|---|------|------|------|
| 1 | [journey_1_onboarding.md](journey_1_onboarding.md) | 新用户 Onboarding | MVP |
| 2 | [journey_2_daily_first_open.md](journey_2_daily_first_open.md) | 日常首次打开 | MVP |
| 3 | [journey_3_bilibili_lecture.md](journey_3_bilibili_lecture.md) | B 站王道看网课 | **延后**（随 apps/extension）|
| ~~4~~ | ~~journey_4_local_course_pack.md~~ | ~~本地课程包~~ | **删除**（Web-first 无此场景）|
| 5 | [journey_5_practice.md](journey_5_practice.md) | 主动刷题 | MVP |
| 6 | [journey_6_wrong_review.md](journey_6_wrong_review.md) | 错题复习 | MVP |
| 7 | [journey_7_inline_question.md](journey_7_inline_question.md) | 中途提问 | MVP |
| 8 | [journey_8_daily_retrospective.md](journey_8_daily_retrospective.md) | 一日复盘 | MVP |
| 12 | [journey_12_ad_hoc_learning.md](journey_12_ad_hoc_learning.md) | 计划外学习 | MVP |

## 4. 数据与协议

| 文件 | 内容 |
|------|------|
| [data_model.md](data_model.md) | Schema/PK/ref 规范、`users` 扩展、JWT 集成、apps/api 调研事实 |
| [agent_protocol_1_dialogue.md](agent_protocol_1_dialogue.md) | D1-D6：消息包络 / SSE / Session-Thread / Tool-calling |
| [agent_protocol_2_cards.md](agent_protocol_2_cards.md) | C1-C8：卡片包络 / 13 类型 / 动作 / 5 态生命周期（Web-first 后需补 minimized 态）|
| [agent_protocol_3_integration.md](agent_protocol_3_integration.md) | I1-I6：Pinned / Bubbles / Inline Thread / 证据回写 / 乐观 UI / 通知 |

参考文档（非决策快照，渲染后的完整手册）：[../architecture/mvp_agent_protocol.md](../architecture/mvp_agent_protocol.md)

## 5. 实施计划

| 文件 | 内容 |
|------|------|
| [kaoyan_agent_slice_plan.md](kaoyan_agent_slice_plan.md) | 全 slice 进度总表（Slice 1–3 Walking Skeleton 闭环 + Slice 4/5/6）+ 已落地 vs 延后项（Web-first 版）|
| [../architecture/walking_skeleton_slice_1.md](../architecture/walking_skeleton_slice_1.md) | Slice 1 详细设计（Web-first 版：apps/web 改造 + fetch+ReadableStream SSE + apps/api 登录复用）|
| [../architecture/walking_skeleton_slice_2.md](../architecture/walking_skeleton_slice_2.md) | Slice 2 详细设计（welcome + self_assessment 卡片提交往返）|
| [../architecture/walking_skeleton_slice_3.md](../architecture/walking_skeleton_slice_3.md) | Slice 3 详细设计（完整 onboarding + DeepSeek 计划 + adopt + greeting，commit `fa6bbbc` 已提交）|

## 与 memory 系统的关系

- 本目录是 Claude 用户级 memory 的**镜像导出**，首要用途：让决策进入 git 历史，供他人/他机可读。
- memory 是源，本目录可能滞后。Claude 内部推理仍以 memory 为准。
- 决策变更流程：改 memory → 对应 `docs/kaoyan-agent/decisions/*.md` 同步更新 → commit。
- 产品形态级变更先写一份新的 ADR（例如 [web_first_pivot.md](web_first_pivot.md)），再统一修订受影响的 ADR，避免部分文档过时。
