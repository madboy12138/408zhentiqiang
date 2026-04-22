---
name: MVP Agent 协议集成模式（Phase 3）
description: Pinned Cards、推荐气泡、Journey #7 内联子对话、证据回写映射、乐观 UI、通知通道 6 项决策
type: project
originSessionId: 119638de-ebfc-49f8-b735-becd1e146a2f
---
**确认日期：** 2026-04-21

## 决策范围

对话协议 + 卡片协议的集成点。MVP #3 Phase 3 产出。

## I1. Pinned Cards（置顶卡片）

| 项 | 决定 |
|---|------|
| 生成来源 | 规则引擎主导；LLM 可通过工具 `pin_card(card_id, priority, expires_at)` 触发 |
| 容量 | 默认 3 张；满则淘汰 `priority` 最低（并列取最旧）|
| 排序 | `priority (0-100) DESC, created_at DESC` |
| 生命周期 | `expires_at` 自动过期；完成主动作→ auto unpin；用户 dismiss 永久归档 |
| 刷新 | SSE `pinned.update`；断线 > 5s 降级 `/api/v1/pinned?since=<ts>` 30s 轮询 |
| 点击 | 展开到主线 Thread 末尾为 active 卡；pin 状态保留至完成 |
| 持久化 | `pinned_cards` 表 + 冗余 `card_snapshot_json` |

优先级（与 Journey #2 一致）：

| 优先级 | 范围 | 例 |
|--------|------|---|
| P1 临界 | 90-100 | 昨日未复盘且有活动 / 冷启动 Onboarding 未完 |
| P2 高 | 70-89 | 今日计划 / 到期复习 |
| P3 中 | 50-69 | 待看网课 |
| P4 低 | 30-49 | 建议刷题 |
| P5 提示 | 0-29 | 新功能 / 统计看板 |

## I2. 推荐气泡（Suggestion Bubbles）

| 项 | 决定 |
|---|------|
| 位置 | 对话输入框**上方**，横向滚动 |
| 数量 | 首屏 3 + "更多"展开至 5 |
| 生成 | 规则引擎（状态 + 最近活动 + 时段 + streak）|
| 刷新 | 首页加载时 + 主 Thread 新消息后 |
| 分类 | 询问型→注入输入框（不发送）/ 动作型→直接触发 server action |
| 差异化 | 动作型按钮加"→"后缀或不同颜色 |
| 埋点 | `suggestion_bubble_interactions` 表（`shown/clicked/ignored`）|

## I3. Journey #7 内联子对话

| 项 | 决定 |
|---|------|
| 展开位置 | 上下文卡片下方**内联**（不新页、不浮层）|
| 上下文传递 | `inline_thread_trigger` 卡 → 创建子 Thread → 首条 system message 含 `context_snapshot`（视频位置/题号/pointIds/卡片类型）|
| 子 Thread | `threads.kind='inline'`；`parent_thread_id` 指主线；`context_ref_type` + `context_ref_id` 定位 |
| 结束判定 | 用户点"回到主线" / 关闭 / 24h 无互动 → `archived_at` |
| 主线回显 | 折叠式"你在 X 上问了 Y，N 轮对话"卡（可点重进）|
| 跨 Session | 历史可按上下文卡反查；不自动重开 |
| 工具限制 | 子 Thread 内 `render_card` 限 `concept_explanation / question_sheet / answer_review`；禁止递归 `inline_thread_trigger` |
| 证据写入 | 子 Thread 动作同写 `learning_activities`，`alignment` 按主线规则计算 |

## I4. 证据回写映射

所有 server action → 业务表 + `learning_activities` + 掌握度更新（如适用）。

| card_type | action_id | 业务表 | activity.type | 掌握度 | pointIds 来源 |
|-----------|-----------|-------|--------------|--------|--------------|
| `diagnostic_test` | `submit` | `diagnostic_tests` + `diagnostic_answers` | `diagnostic` | 初始化 | 题目 `point_ids` |
| `question_sheet` | `submit_answers` | `question_attempts` | `practice` | 是 | 题目 `point_ids` |
| `answer_review` | `add_to_wrong_book` | `wrong_book_items` insert/revive | — | — | — |
| `wrong_review` | `submit_review` | `review_attempts` | `review` | 是 | wrong_book item |
| `wrong_review` | `mark_mastered` | `wrong_book_items.removed_at=now` + `knowledge_states` | — | 是 | — |
| `watch_receipt` | `commit` | `watch_sessions` | `lecture` | 是（弱权重）| 章节映射 `point_ids` |
| `concept_explanation` | `generate` | `concept_explanations` | `concept_explained` | 弱权重 | payload `point_id` |
| `plan_card` | `adopt` | `study_plans` + `plan_tasks` | — | — | — |
| `plan_card` | `adjust` | 更新 `plan_tasks` | — | — | — |
| `plan_override` | `confirm_today` | `study_plans.manual_override=TRUE` + `plan_tasks` 替换 | — | — | — |
| `plan_override` | `confirm_permanent` | 触发重新规划（重算 `study_plans`）| — | — | — |
| `daily_retrospective` | `generate_next_day_plan` | `daily_retrospectives` + 调 `generate_next_day_plan` | — | — | — |
| `self_assessment` | `save` | `self_assessments` | — | 初始化（subject 粒度）| — |
| `inline_thread_trigger` | `expand` | 创建子 `threads` | — | — | — |

### 事务边界

| 项 | 决定 |
|---|------|
| 同事务 | 业务表 + `learning_activities` + `knowledge_states` |
| 事务外 | LLM 调用 / SSE 推送 / 日志埋点 |
| 事务失败 | 整个 action 失败 5xx；乐观 UI 回滚 |
| `alignment` 计算 | 与 `PlanTask.point_ids` 交集非空→`aligned`；同科不同章→`ad_hoc_nearby`；跨科→`ad_hoc_far` |
| 幂等 | `idempotency_key` 5 分钟缓存 |

## I5. 乐观 UI + 错误处理

| 动作类 | 策略 | 例 |
|--------|------|---|
| 纯视觉 | 全乐观 | 展开/折叠、选中题、dismiss |
| 轻副作用 | 乐观 + 异步落库 | toggle pin、标已读 |
| 重副作用 | 阻塞 + loading | submit_answers、adopt plan、generate_next_day_plan |
| 离线 | IndexedDB 队列 → 恢复后重放，同 `idempotency_key` |

失败反馈：

| 失败 | 处理 |
|------|------|
| 4xx | Toast `error.message`；卡片状态不变 |
| 5xx | Toast "网络抖动，已保存草稿"；加重试队列 |
| LLM 超时 | 卡片显示"Agent 思考超时，点此重试" |
| 卡片已 completed 冲突 | 展示当前服务端状态，不回滚用户输入 |

## I6. 通知与跨组件刷新

MVP 不做 Web Push / 系统通知 / 邮件。

| SSE 事件 | 触发 | 接收组件 |
|---------|------|--------|
| `pinned.update` | `pinned_cards` 变更 | Pinned Cards 区 |
| `card.update` | 卡片 state/payload 变更 | 具体卡片 |
| `activity.created` | 新学习活动 | 首页统计 / streak |
| `mastery.changed` | `knowledge_states` 变更 | 复盘/计划卡 |
| `suggestion.refresh` | 规则引擎重算 | 推荐气泡区 |

| 项 | 决定 |
|---|------|
| 降级 | SSE 断开 > 5s → `/api/v1/notifications?since=<ts>` 30s 轮询 |
| 多设备 | 单设备单 SSE；`Last-Event-ID` 续传；最终一致即可 |

## 6 项 sub-decisions 汇总

| # | 项 | 决定 |
|---|---|------|
| I1 | Pinned Cards | 规则主导 + LLM 可 pin；容量 3；P1-P5 优先级；SSE 推 + 轮询降级 |
| I2 | 推荐气泡 | 3+2 张；询问型注入输入框/动作型直接触发；埋点 `suggestion_bubble_interactions` |
| I3 | 内联子对话 | 卡片下内联；`context_snapshot` 传入；24h 无互动归档；主线折叠回显；禁止递归 |
| I4 | 证据回写 | 动作→业务表+`learning_activities`+掌握度同事务；LLM 在事务外；`idempotency_key` 5min 缓存 |
| I5 | 乐观 UI | 三档（纯视觉全乐观/轻副作用异步/重副作用阻塞）；离线队列 + 重放 |
| I6 | 通知通道 | 5 种 SSE 事件；断线 > 5s 降级 30s 轮询；多设备最终一致 |

**How to apply:**
- `/api/v1/cards/action` 后端 handler 必须实现事务边界（业务表+activity+knowledge_state 同事务）。
- `alignment` 字段计算在 server 端完成，前端不传值。
- Pinned Cards 淘汰策略在 server 侧；LLM 调 `pin_card` 若超容量，后端自动淘汰最低优先级并返回实际结果。
- 子 Thread 禁止递归创建 `inline_thread_trigger`（后端 guard）。
- 所有 server action 响应 MUST 为 202 Accepted + SSE 推后续（不做同步长阻塞）。
