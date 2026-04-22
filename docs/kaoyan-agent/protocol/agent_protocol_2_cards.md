---
name: MVP Agent 卡片协议（Phase 2）
description: 卡片包络、14 种卡片类型注册表、动作模型、5 态生命周期、更新机制、版本兼容、持久化的 8 项决策
type: project
originSessionId: 119638de-ebfc-49f8-b735-becd1e146a2f
---
**确认日期：** 2026-04-21

## 决策范围

卡片协议核心：Agent 生成的 card 如何声明、渲染、交互、更新、持久化。MVP #3 Phase 2 产出。

## C1. 卡片包络

```json
{
  "card_id": "uuid-v7",
  "card_type": "question_sheet",
  "card_version": "1.0",
  "state": "pending | active | completed | archived | dismissed",
  "created_at": "2026-04-21T10:00:00+08:00",
  "updated_at": "2026-04-21T10:05:00+08:00",
  "payload": { /* 按 card_type 定义，见 card_schemas/*.schema.json */ },
  "actions": [
    {
      "action_id": "submit_answers",
      "label": "交卷",
      "kind": "primary | secondary | ghost | danger",
      "disabled": false,
      "handler": "server | client | hybrid",
      "side_effect_hint": "commit_question_attempts"
    }
  ],
  "meta": {
    "source": "llm | system | user",
    "journey": "journey_5_practice",
    "thread_id": "uuid-v7",
    "ref_type": "question_sheet",
    "ref_id": "<biz_id>"
  }
}
```

## C2. MVP 14 种卡片注册表

| # | card_type | Journey | 主要 payload | 主动作 |
|---|-----------|---------|-------------|--------|
| 1 | `onboarding_welcome` | #1 | `steps[]`, `current_step` | 开始 |
| 2 | `self_assessment` | #1 | `subjects[]`, `entries{subject: level}` | 保存 |
| 3 | `diagnostic_test` | #1 | `questions[]`, `answers{}`, `phase` | 提交 |
| 4 | `plan_card` | #1/#8 | `tasks[]`, `rationale` | 采纳/调整 |
| 5 | `greeting` | #2 | `streak`, `pinned_cards_ref[]`, `bubbles[]` | — |
| 6 | `watch_receipt` | #3/#4 | `source`, `lecture_ref`, `duration_s`, `progress_ratio`, `point_ids[]` | 记录/看真题/刷题 |
| 7 | `question_sheet` | #5 | `strategy`, `questions[]`, `answers{}`, `time_limit_s?` | 交卷 |
| 8 | `answer_review` | #5/#6 | `items[]{qid, correct, explanation, add_to_wrong_book?}` | 加入错题/再练/学概念 |
| 9 | `wrong_review` | #6 | `items[]`, `review_mode`, `error_tags[]` | 判对错/重做/掌握 |
| 10 | `concept_explanation` | #12 | `point_id`, `explanation_md`, `related_questions[]` | 刷 3 题/加入今日计划 |
| 11 | `inline_thread_trigger` | #7 | `context_card_ref`, `question_text`, `followup_buttons[]` | 按钮分流 |
| 12 | `daily_retrospective` | #8 | `status`, `segments{ plan_completion, evidence, deviation, mastery, wrong_book, streak }`, `agent_summary`, `next_day_suggestions`, `next_plan_summary` | 生成明日计划 |
| 13 | `plan_override` | #12 | `mode: today\|permanent`, `from_chapters[]`, `to_chapters[]` | 确认/取消 |
| 14 | `home_ask_agent_card` | #7 Q12（Slice 8 过渡形态）| `title`, `hint` | 问 Agent → 打开 home-origin inline thread |

**扩展规则：** 新增卡片须 PR 更新注册表 + `docs/kaoyan-agent/protocol/card_schemas/<type>.schema.json` + 前端 renderer。

## C3. Action 模型

| 类型 | 执行 | 例 |
|------|------|---|
| `client` | 纯前端 | `dismiss`, `expand_detail`, `navigate_to_lecture` |
| `server` | POST → 写库 + 触发 LLM | `submit_answers`, `mark_mastered`, `generate_next_day_plan` |
| `hybrid` | 乐观 UI + 异步落库 | `toggle_select_question`, `toggle_pin` |

统一接口：

```
POST /api/v1/cards/action
{
  "card_id": "uuid-v7",
  "action_id": "submit_answers",
  "payload": {},
  "idempotency_key": "uuid-v7"
}
→ 202 Accepted + SSE 推后续消息
```

`idempotency_key` 5 分钟内同 key 返回同结果。

## C4. 5 态生命周期

| 状态 | 进入条件 | 允许动作 |
|------|---------|---------|
| `pending` | SSE 流式接收中 | 仅展示 skeleton |
| `active` | 完整接收 + 未完成主动作 | 全部 actions |
| `completed` | 主动作成功 | 只读 + 次动作（"再练"）|
| `archived` | completed 超 24h 或用户归档 | 只读、折叠到历史 |
| `dismissed` | 用户主动关闭（非完成）| 不显示 |

状态转换由后端权威决定，前端仅上报动作。

## C5. 卡片更新机制

| 项 | 决定 |
|---|------|
| SSE 事件 | `card.update { card_id, patch, updated_at }` |
| patch 语义 | 顶层浅合并；`payload` 做一级浅合并；`payload` 内更深对象整体替换 |
| 定位 | `card_id` |
| 冲突 | 以服务端 `updated_at` 为准 |
| 同类型多卡 | 允许（不去重）|

## C6. 版本兼容

| 项 | 决定 |
|---|------|
| 版本格式 | `MAJOR.MINOR`（`1.0`, `1.1`）|
| 同 MAJOR | 前端 MUST 向后兼容；MINOR 增字段可忽略 |
| 跨 MAJOR | 注册新旧两套 renderer，逐步迁移 |
| 未知 type/MAJOR | 降级为 `unknown_card`（展示 type + 时间 + 提示更新）|

## C7. 卡-消息关系

| 项 | 决定 |
|---|------|
| 声明 | 一条消息 0–N 个 `CardPart`；1 个 card 只"首次声明"于 1 条消息 |
| 更新 | 走 `card.update` 事件，不再嵌入消息 |
| 锚定 | `CardPart.card_id` 持久化到 `messages.content` JSONB |
| 业务证据 | 核心动作（答题/观看/复习/刷题）MUST 额外落结构化表 |

## C8. 持久化与恢复

| 场景 | 来源 |
|------|------|
| 重开 Thread | `messages` 按时间还原 initial state + 关联表补 server-authoritative state |
| Pinned Cards | `pinned_cards` 表引用 `card_id` + 冗余 `card_snapshot_json` |
| 历史检索 | `messages.content` GIN 索引 on JSONB |
| 跨设备 | 后端为真相源；本地缓存；恢复时重放 |

## 8 项 sub-decisions 汇总

| # | 项 | 决定 |
|---|---|------|
| C1 | 卡片包络 | `card_id / card_type / card_version / state / payload / actions / meta`；`MAJOR.MINOR` |
| C2 | 类型注册表 | 13 种 MVP 卡片；扩展须 PR 更新三处（注册表+schema+renderer）|
| C3 | 动作模型 | `client / server / hybrid`；server 统一 `/api/v1/cards/action` + `idempotency_key` |
| C4 | 生命周期 | `pending / active / completed / archived / dismissed`；后端权威 |
| C5 | 更新机制 | `card.update` SSE + 顶层 / `payload` 一级浅合并；服务端 updated_at 优先 |
| C6 | 版本兼容 | 同 MAJOR 向后兼容；未知降级 `unknown_card` |
| C7 | 卡-消息关系 | 声明内嵌 messages，更新走 event；业务证据必须落结构化表 |
| C8 | 持久化恢复 | messages 还原 + 关联表补权威状态；Pinned Cards 冗余快照 |

**How to apply:**
- 前端卡片 renderer 按 `(card_type, card_version_MAJOR)` 注册到 registry。
- 新增卡片前先写 JSON Schema 到 `docs/kaoyan-agent/protocol/card_schemas/<type>.schema.json`，Agent 和前端都按 schema 校验。
- `/api/v1/cards/action` 必须校验 `idempotency_key` 唯一性（5min 缓存）。
- 卡片 `state` 转换只由后端触发，前端做乐观 UI 但以服务端为准。
