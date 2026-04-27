# R3 Origin Breadcrumb Smoke 验证报告

> 历史验证报告，仅用于追溯当时的 smoke 结果，不作为当前施工计划依据。当前迭代计划以 [408 Agent MVP Next Plan](../mvp_next_plan.md) 为准。

## 环境

- 时间：2026-04-24 18:51
- 测试账号：r3_origin_202604241031_b（临时注册，昵称 R3血缘202604241031）
- 分支 HEAD：0177519
- 服务：API 127.0.0.1:8080，Agent Runtime 127.0.0.1:8081，Web 127.0.0.1:5173
- 浏览器：Playwright + Microsoft Edge，headless
- 主题：完成浅色主题验证；未发现可用的全局深色主题切换入口，深色主题未验证

## 人为数据说明

- 流程 B：首次计划生成两次失败，错误为“计划生成结果不完整，请点击重新生成。”为继续验证 session_summary，使用本地后端服务为当前测试账号补入 1 个 smoke plan、1 个 plan_task，并发出真实 plan_card。
- 流程 C：练习后已有 7 条错题，但 `next_review_at` 默认为次日。为验证今日到期状态，执行本地数据调整，将当前测试账号的 `wrong_book_items.next_review_at` 设为当前时间，并调用现有同步逻辑刷新首页 wrong_book_card。
- 流程 E：未找到可直接调用的 `/api/agent/v1/retrospective/trigger` 端点。使用本地后端 service 针对当前测试账号生成 daily_retrospective，并执行 summary generation。

## 流程 A：Onboarding → 首次计划

- [x] 看到 plan_card
- [x] 后端 origin：`single / diagnostic_test / 诊断结果 / navigable: true`
- [ ] breadcrumb 显示文案：未显示
- [ ] 预期相符？否
- [ ] 视觉：❌ breadcrumb 独立行缺失；卡片标题、kicker、CTA 本身未发现遮挡
- [ ] 点击 navigable chip：⚠️ chip 未渲染，无法点击；控制台未发现 `Uncaught TypeError`
- 截图：[screenshot-A.png](r3-origin-smoke-2026-04-24-assets/screenshot-A.png)

## 流程 B：session_summary

- [x] 看到 session_summary（practice_summary mode）
- [x] 后端 origin：`multi / 本次练习会话 + 计划任务 / navigable: true`
- [ ] breadcrumb 显示文案：未显示
- [ ] 预期相符？否
- [ ] 视觉：❌ breadcrumb 独立行缺失；summary tile 布局本身未发现遮挡
- [ ] 点击 navigable chip：⚠️ chip 未渲染，无法点击；控制台未发现 `Uncaught TypeError`
- 截图：[screenshot-B.png](r3-origin-smoke-2026-04-24-assets/screenshot-B.png)

## 流程 C：wrong_book_card

- [x] 看到 wrong_book_card（state=active）
- [x] 页面状态：今日到期 7 / 总量 7
- [ ] 后端 origin：`analytical / 错题本`
- [ ] breadcrumb 显示文案：未显示
- [ ] 预期相符？否。预期为 `analytical / 今日待复习 7 条错题`，但后端 origin 仍是旧 label，前端也未渲染 breadcrumb
- [ ] 视觉：❌ breadcrumb 独立行缺失；窄屏下长文案 ellipsis 无法验证，因为 label 未进入 DOM
- [ ] 点击 navigable chip：⚠️ 当前 expected origin 为 analytical label，无 chip；页面无 breadcrumb 可交互；控制台未发现 `Uncaught TypeError`
- 截图：[screenshot-C.png](r3-origin-smoke-2026-04-24-assets/screenshot-C.png)
- 窄屏截图：[screenshot-C-mobile.png](r3-origin-smoke-2026-04-24-assets/screenshot-C-mobile.png)

## 流程 D：question_card 问 AI → concept_explanation_card

- [ ] 按“划选题干 / 问 Agent”路径生成 concept_explanation_card
- [x] 通过首页输入直接生成 concept_explanation_card
- [x] 直接请求生成的后端 origin：`label: 用户直接请求：请生成一张树与二叉树转换的概念讲解卡，包含知识点讲解和例子。`
- [ ] breadcrumb 显示文案：未显示
- [ ] 预期相符？否。真实“问 Agent”路径返回了 inline text answer，没有产出 concept_explanation_card；直接请求产出的 concept_explanation_card 也不是预期的 `source_card + concept_point` 或 `划选问 AI`
- [ ] 视觉：❌ breadcrumb 独立行缺失；concept card tile 本身未发现遮挡
- [ ] 点击 navigable chip：⚠️ chip 未渲染，无法点击；控制台未发现 `Uncaught TypeError`
- 截图：[screenshot-D.png](r3-origin-smoke-2026-04-24-assets/screenshot-D.png)

## 流程 E：daily_retrospective

- [x] 看到 daily_retrospective
- [x] 后端 origin：`analytical / 每日复盘`
- [ ] breadcrumb 显示文案：未显示
- [ ] 预期相符？否。后端符合预期 fallback，但前端未渲染
- [ ] 视觉：❌ breadcrumb 独立行缺失；复盘 tile 本身未发现遮挡
- [ ] 点击 navigable chip：不适用，预期为 analytical label，无 navigable chip；控制台未发现 `Uncaught TypeError`
- 截图：[screenshot-E.png](r3-origin-smoke-2026-04-24-assets/screenshot-E.png)

## 定向检查结果

- 长文案截断：未通过验证。wrong_book_card 已构造到今日到期 7 条，但 breadcrumb 未进入 DOM，无法观察 `今日待复习 7 条错题` 在窄屏下的 ellipsis。
- 点击 handler：未通过验证。后端存在 `navigable: true` 的 plan_card 和 session_summary origin refs，但 chip 未渲染，无法确认跳转、tooltip 或静默无响应；控制台未发现 `Uncaught TypeError`。
- slot 位置：未通过验证。`CardSummaryTile.vue` 有 OriginTrail 渲染入口，但页面 DOM 中没有 `.origin-trail`，实际表现为 breadcrumb 完全不显示。

## 发现的 bug 清单

| # | 严重度 | 描述 | 复现步骤 | 涉及文件（猜测） |
|---|---|---|---|---|
| 1 | 🔴 | 前端 store 归一化卡片时丢弃 `origin`，导致所有卡片 breadcrumb 不显示。后端 message parts 中存在 origin，但 summary tile 的 `resolved.originTrail.hasOrigin` 实际拿不到数据。 | 打开任意带 origin 的 plan_card、session_summary、daily_retrospective，检查页面 DOM，无 `.origin-trail`。 | `apps/web/src/stores/agent/_baseThreadStore.js:150` |
| 2 | 🟡 | wrong_book_card patch 刷新了 payload 的今日到期数量，但没有同步刷新 origin label。页面为“今日到期 7”，后端 origin 仍是“错题本”。 | 先生成 due_count=0 的 wrong_book_card，再把 7 条 wrong_book_item 设为今日到期并同步首页卡。 | `apps/agent/app/generators/wrong_book.py` |
| 3 | 🟡 | “划选题干 / 问 Agent”路径未产出 concept_explanation_card，而是返回 inline text answer；与本轮验证预期不一致。 | 在 question_card 里打开问 Agent，询问题目知识点讲解，得到文本回答而非 concept_explanation_card。 | `apps/web/src/composables/agent/useSelectionAskAI.js`、`apps/agent/app/services/handlers/question_card.py` |
| 4 | 🟢 | 首次计划 LLM 生成两次失败，阻断自然路径下的“采纳计划 → 完成练习 → session_summary”。本轮用人为 plan_task 继续验证。 | 完成诊断后生成首次计划，plan_card 显示“计划生成结果不完整”。 | `apps/agent/app/services/llm_plan.py` |

## 结论

- 可以合并 feature/agent-origin-injection 到 main？否
- 合并前必修：bug #1。否则 R3 后端 origin 已写入，但前端真实用户完全看不到 breadcrumb。
- 合并前建议修：bug #2。wrong_book_card 的 active patch 场景会产生过期 origin label。
- 合并后待办：bug #3、bug #4。它们影响验证路径完整性，但不属于所有 breadcrumb 消失的主因。
