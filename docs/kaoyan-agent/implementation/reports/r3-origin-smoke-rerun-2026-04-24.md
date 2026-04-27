# R3 Origin Breadcrumb Smoke 复测报告

> 历史验证报告，仅用于追溯当时的 smoke 结果，不作为当前施工计划依据。当前迭代计划以 [408 Agent MVP Next Plan](../mvp_next_plan.md) 为准。

## 环境

- 时间：2026-04-24 19:29
- 测试账号：r3_origin_202604241031_b（临时注册，昵称 R3血缘202604241031）
- 分支 HEAD：8e5d35b
- 服务：API 127.0.0.1:8080，Agent Runtime 127.0.0.1:8081，Web 127.0.0.1:5173
- 浏览器：Playwright + Microsoft Edge，headless
- 主题：完成浅色主题验证；未发现全局深色主题切换入口，深色主题未验证

## 复测结论摘要

- 第一次验证中的主问题“前端完全不显示 origin breadcrumb”已修复。
- plan_card、session_summary、daily_retrospective 已能在真实页面显示 breadcrumb。
- wrong_book_card 在今日到期 7 条时仍未走预期 analytical label，而是显示 3 个 wrong_book_item chip。
- question_card 问 Agent 路径仍未产出 concept_explanation_card；现有 inline 页面返回文本回答。
- navigable chip 点击后无跳转、无 tooltip、无明显反馈；控制台未出现 `Uncaught TypeError`。

## 流程 A：Onboarding → 首次计划

- [x] 看到 plan_card
- [x] 后端 origin：`single / diagnostic_test / 诊断结果 / navigable: true`
- [x] breadcrumb 显示文案：`来源 / 来自一处上下文 / 诊断结果`
- [ ] 预期相符？否。结构正确，有 1 个 `诊断结果` chip；文案不是预期的“来自诊断结果”
- [x] 视觉：✅ 位于卡片标题下方独立行；桌面与 390px 窄屏均未发现溢出或遮挡
- [ ] 点击 navigable chip：⚠️ 无跳转、无 tooltip、无明显反馈；控制台未发现 `Uncaught TypeError`
- 截图：[screenshot-home-desktop.png](r3-origin-smoke-rerun-2026-04-24-assets/screenshot-home-desktop.png)

## 流程 B：session_summary

- [x] 看到 session_summary（practice_summary mode）
- [x] 后端 origin：`multi / 本次练习会话 + 计划任务 / navigable: true`
- [x] breadcrumb 显示文案：`来源 / 来自多处上下文 / 本次练习会话 / 计划任务`
- [x] 预期相符？是。2 个 chip 使用分隔符隔开
- [x] 视觉：✅ 位于卡片标题下方独立行；未发现溢出或遮挡
- [ ] 点击 navigable chip：⚠️ 无跳转、无 tooltip、无明显反馈；控制台未发现 `Uncaught TypeError`
- 截图：[screenshot-B.png](r3-origin-smoke-rerun-2026-04-24-assets/screenshot-B.png)

## 流程 C：wrong_book_card

- [x] 看到 wrong_book_card（state=active）
- [x] 页面状态：今日到期 7 / 总量 7
- [x] breadcrumb 显示文案：`来源 / 来自多处上下文 / 错题 / 错题 / 错题`
- [ ] 预期相符？否。到期数 >3 时预期为 `analytical / 今日待复习 7 条错题`
- [x] 视觉：✅ 当前实际渲染的 3 个 chip 在桌面与 390px 窄屏均未溢出；但预期长 label 未出现，无法验证 ellipsis
- [ ] 点击 navigable chip：⚠️ 无跳转、无 tooltip、无明显反馈；控制台未发现 `Uncaught TypeError`
- 截图：[screenshot-home-desktop.png](r3-origin-smoke-rerun-2026-04-24-assets/screenshot-home-desktop.png)
- 窄屏截图：[screenshot-home-mobile.png](r3-origin-smoke-rerun-2026-04-24-assets/screenshot-home-mobile.png)

## 流程 D：question_card 问 AI → concept_explanation_card

- [ ] 按“划选题干 / 问 Agent”路径生成 concept_explanation_card
- [x] 已打开 question_card 的 inline 问 Agent 页面
- [ ] breadcrumb 显示文案：不适用，inline 页面未产出 concept_explanation_card
- [ ] 预期相符？否。inline 页面返回文本回答，没有生成带 `source_card + concept_point` origin 的 concept_explanation_card
- [x] 直接请求生成的 concept_explanation_card 仍可显示 breadcrumb：`来源 / 用户直接请求：请生成一张树与二叉树转换的概念讲解卡，包含知识点讲解和例子。`
- [x] 视觉：✅ 直接请求卡片的长 label 在桌面与窄屏下换行显示，未发现溢出或遮挡
- 点击 navigable chip：不适用，直接请求卡片无 refs；inline 页面无 concept_explanation_card
- 截图：[screenshot-D-inline.png](r3-origin-smoke-rerun-2026-04-24-assets/screenshot-D-inline.png)

## 流程 E：daily_retrospective

- [x] 看到 daily_retrospective
- [x] 后端 origin：`analytical / 每日复盘`
- [x] breadcrumb 显示文案：`来源 / 每日复盘`
- [x] 预期相符？是
- [x] 视觉：✅ 位于卡片标题下方独立行；未发现溢出或遮挡
- 点击 navigable chip：不适用，预期为 analytical label，无 navigable chip
- 截图：[screenshot-home-desktop.png](r3-origin-smoke-rerun-2026-04-24-assets/screenshot-home-desktop.png)

## 定向检查结果

- 长文案截断：未通过完整验证。wrong_book_card 在 7 条到期时未生成预期 `今日待复习 7 条错题` label；直接请求 concept card 的长 label 会换行，未溢出，但不是 ellipsis。
- 点击 handler：⚠️ navigable chip 可见，但点击无跳转、无 tooltip、无明显反馈；控制台无 `Uncaught TypeError`。
- slot 位置：✅ 已修复。页面 DOM 中存在 `.origin-trail`，breadcrumb 显示在卡片标题下方独立行。

## 发现的 bug 清单

| # | 严重度 | 描述 | 复现步骤 | 涉及文件（猜测） |
|---|---|---|---|---|
| 1 | 🟡 | wrong_book_card 今日到期 7 条时仍显示 3 个 wrong_book_item chip，没有显示预期 analytical label `今日待复习 7 条错题`。原因看起来是 due item ids 默认只取 3 个，OriginAssembler 根据 3 个 ids 判断为 multi。 | 让当前用户有 7 条今日到期错题，刷新首页 wrong_book_card。 | `apps/agent/app/services/review_selection.py:77`、`apps/agent/app/services/review_service.py:313`、`apps/agent/app/orchestrator/origin_assembler.py:132` |
| 2 | 🟡 | question_card 的“问 Agent”路径返回 inline text answer，没有生成 concept_explanation_card，因此无法验证 `source_card + concept_point` 或 `划选问 AI` origin。 | 在 practice question 中点击“问 Agent”，要求生成概念讲解卡。 | `apps/web/src/components/agent/cards/PracticeQuestionCard.vue:68`、`apps/web/src/composables/agent/useSelectionAskAI.js:95`、Agent inline service |
| 3 | 🟢 | navigable chip 没有绑定可见交互。点击后无跳转、无 tooltip、无明显反馈；无控制台异常。 | 点击 plan_card 的 `诊断结果` chip 或 session_summary 的 `本次练习会话` chip。 | `apps/web/src/components/agent/cards/_shared/OriginTrail.vue:27` |
| 4 | 🟢 | single 类型的 plan_card 文案为 `来自一处上下文 / 诊断结果`，不是原验证预期中的“来自诊断结果”。结构正确，但文案不完全一致。 | 打开首次计划卡片。 | `apps/web/src/components/agent/cards/_shared/cardSummary.js:412` |

## 结论

- 可以合并 feature/agent-origin-injection 到 main？否，按原 R3 smoke 标准仍未全部通过。
- 已修复：前端 breadcrumb 完全不显示的问题。
- 合并前必修：bug #1。wrong_book_card 的 >3 到期场景与预期 origin 结构不一致。
- 合并前建议确认：bug #2 是否属于本轮 R3 范围；如果 D 流程必须产出 concept_explanation_card，则需要修。
- 合并后待办：bug #3、bug #4。它们不影响 breadcrumb 可见性，但影响交互完整性与文案一致性。
