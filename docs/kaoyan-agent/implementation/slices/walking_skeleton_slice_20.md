# Walking Skeleton — Slice 20：AI 主动建议 L1-L4 强度框架（v2.1 §7）

**锚决策：** [kaoyan_agent_slice_plan.md](../kaoyan_agent_slice_plan.md)；[../../学习Agent产品设计文档_v2.1.docx](../../学习Agent产品设计文档_v2.1.docx) §7（四层强度设计）、§7.2-7.5（各层实现要点）、§7.6（可调节主动性）、§7.7（自证原则）、§9.2（AI 消息视觉分层）；Slice 11（`replan_suggestion_card` 作为首个 L4 案例）

**目标：** 把 v2.1 §7 描述的 **L1-L4 四层主动建议强度**建成统一框架，让后续所有"AI 主动说话"的能力都插在同一套运行时下。现有散落能力（greeting 规则引擎、Slice 11 的 replan_suggestion_card）收敛到此框架。Slice 20 完整落地 L1（后台角标）+ L2（轻提示）+ L4（红色警示）；L3 整理页（周整理）做一个最小骨架（inbox 列表 + "全部忽略"）。同时开用户可调节的"主动性档位"（安静 / 温和 / 主动 / 自主）。

**前置：** Slice 11（replan_suggestion_card + `ad_hoc_far_counter_service`）；Slice 13（goal/subject）；Slice 14（左栏能挂 L3 入口）。

---

## 1. 产品口径（v2.1 §7 映射 + 本地 S20-A ~ S20-F）

v2.1 §7.1 四层强度：

| 层级 | 形式 | Slice 20 | 触发示例 |
|---|---|---|---|
| **L1** 无感 | 卡片上 🔗 角标 + 色点 hover 展开 | ✓ 骨架 | 后台计算相关度 ≥ 50% 才显示 |
| **L2** 轻提示 | 琥珀色左边框 · 无气泡 | ✓ 完整 | 完成测试 / 创建新卡 |
| **L3** 周整理 | "收件箱"批量确认 | ✓ 最小骨架 | 周触发 · MVP 手动入口；自动调度 Post-MVP |
| **L4** 主动介入 | 红色完整气泡 + ⚠ | ✓ 完整（复用 Slice 11）| 3+ 次错误模式 / 时间敏感 / 1-2 次/天 |

Slice 20 本地决策（S20-A ~ S20-F）：

| # | 决策 | 含义 |
|---|---|---|
| **S20-A** | 建议事件统一表 `suggestion_events` | 所有 L1/L2/L3/L4 建议都写一行；字段 `strength / kind / title / body / reasoning / target_card_id / target_subject_id / state`（`pending / shown / accepted / dismissed / expired`）|
| **S20-B** | L1 = 后台计算，不单独推送 | 每次 `card.update` 事件后，异步任务计算"本卡相关度≥50%的其他卡"→ 写 suggestion_events(strength=L1, state='shown')；前端渲染卡片 footer 读 L1 集合展示角标 |
| **S20-C** | L2 触发点 = 事件驱动 | 明确 3 类触发器起步：①`practice_session.finish` 得分 < 70 → "同类题目推荐"；②`concept_explanation_card.emitted` → "刷 3 题巩固"（已由 Slice 9/10 占位）；③`note_card.created` → "关联到相关计划"。用统一 `trigger_service.dispatch(event)` 注册触发器 |
| **S20-D** | L4 复用 Slice 11 的 `replan_suggestion_card` 作为**首个 L4 实例** | Slice 11 已具"5 次 ad_hoc_far → 推 replan"；Slice 20 把它改写为 `strength=L4` 的 suggestion_event，用户可选 `accepted / dismissed`；dismissed 后"先斩后奏 + 一键撤销"机制启用（Slice 12 的 undo_plan_revision 已就位）|
| **S20-E** | 用户可调主动性档位 | 新增 `user_preferences.suggestion_mode`（`quiet / mild / active / autonomous`，默认 `mild`）；各档位决定 strength 阈值：`quiet` 只开 L1；`mild` 开 L1-L3；`active` 开 L1-L4；`autonomous` L4 不需用户确认直接执行（但必须带"撤销"）|
| **S20-F** | "自证"原则统一落地 | 每条建议必须带 `reasoning: {reason_type, evidence}`，字段如 `{semantic_overlap: 0.92, shared_knowledge_points: ['kp_btree']}` / `{behavior: 'paused_3_times_at_this_point'}`；前端强制展示"为什么推荐"展开区 |

---

## 2. 数据模型

### 2.1 新表：`kaoyan_agent.suggestion_events`

- `id BIGSERIAL PK`
- `user_id BIGINT FK NOT NULL`
- `strength VARCHAR(4) NOT NULL CHECK (strength IN ('L1','L2','L3','L4'))`
- `kind VARCHAR(32) NOT NULL`（`related_card / weak_point_reinforce / replan / save_as_note / ...`）
- `title VARCHAR(128)`
- `body TEXT`
- `reasoning JSONB NOT NULL`
- `target_card_id VARCHAR(64) NULL`
- `target_subject_id BIGINT FK subjects NULL`
- `state VARCHAR(16) NOT NULL DEFAULT 'pending'` CHECK `pending / shown / accepted / dismissed / expired`
- `created_at / shown_at / acted_at / expires_at`

### 2.2 新表：`kaoyan_agent.user_preferences`

- `user_id BIGINT PK FK`
- `suggestion_mode VARCHAR(16) NOT NULL DEFAULT 'mild'`
- `l4_daily_cap SMALLINT NOT NULL DEFAULT 2`
- `updated_at`

**迁移：** `0012_slice20_suggestions.py`

---

## 3. 后端改动

### 3.1 新服务

- `apps/agent/app/services/suggestion_service.py`：
  - `create(db, user_id, strength, kind, title, body, reasoning, target_card_id=None, target_subject_id=None, expires_in_days=7) → SuggestionEvent`
  - `list_pending(db, user_id, strength=None)`
  - `mark(db, user_id, event_id, action: 'accepted'|'dismissed')`
  - `enforce_cap(db, user_id, strength)`（L4 一天 ≤ `l4_daily_cap` 条）
  - `respect_user_mode(db, user_id, strength) → bool`（按档位过滤）
- `apps/agent/app/services/trigger_service.py`：
  - 事件 → 建议生成器注册表
  - `dispatch(db, event_type, payload)`：查注册的生成器 → 调用 → 写 suggestion_events

### 3.2 L1 相关度计算（异步）

- `relatedness_service.py`：以 `learning_activities.meta.point_ids` 交集 + subject 相同度为核心的简单相关度分数（0-1）
- 每次 `card.update` 事件 emit 后，走 `background_tasks.submit(compute_related_and_write_l1_suggestions)`（Slice 6 `background_tasks` 框架已存在）

### 3.3 L4 统一接入

- Slice 11 `replan_suggestion_card` 推送路径改造：生成卡前调 `suggestion_service.create(strength='L4', ...)` + `enforce_cap` + `respect_user_mode`；通过才真正推卡

### 3.4 API

- `GET /api/v1/suggestions?strength=L2&state=pending`
- `POST /api/v1/suggestions/{id}:accept` / `:dismiss`
- `PATCH /api/v1/preferences`（主动性档位调整）

---

## 4. 前端改动

### 4.1 组件（按 §9.2 视觉分层）

- `apps/web/src/components/agent/suggestion/L1Badge.vue`：卡片 footer 右下角 🔗 角标 + 色点 + hover 展开相关卡列表
- `apps/web/src/components/agent/suggestion/L2Hint.vue`：琥珀色左边框 · 无气泡；3 按钮 `[接受][其他建议][不用了]` + 右上角 ✕
- `apps/web/src/components/agent/suggestion/L3InboxView.vue`：新路由 `/agent/inbox`（左栏"类型筛选"加"建议"入口 → 跳路由）；列表式，可批量"接受 / 不再建议这类"
- `apps/web/src/components/agent/suggestion/L4Alert.vue`：红色完整气泡 + ⚠；顶栏必有"全部撤销"按钮
- `apps/web/src/components/agent/suggestion/ReasoningChip.vue`：每条建议底部"为什么推荐"展开（§7.7 自证）
- `apps/web/src/components/agent/settings/SuggestionModeToggle.vue`：4 档单选（安静 / 温和 / 主动 / 自主）放在用户偏好页

### 4.2 Store

- `apps/web/src/stores/agent/useSuggestionStore.js`：fetch + accept/dismiss + mode
- `useAgentHomeStore` 订阅 SSE 新事件 `suggestion.push`（后端推 L2/L4 实时到气泡流）

### 4.3 SSE 事件

- 新增 `suggestion.push { event_id, strength, kind, title, body, reasoning, target_card_id }`
- 前端 reducer 按 strength 分发到 L2Hint / L4Alert

---

## 5. 验收

1. **L2 端到端：** 练习 5 题得分 60 → 对话区出现琥珀色左边框"同类题目推荐"提示 → "接受" → 跳到 practice；"不用了" → 提示消失
2. **L4 复用：** 连续 5 次 ad_hoc_far（Slice 11 场景）→ 出现红色 `replan_suggestion_card` → 顶部有"全部撤销"；suggestion_events 写入 strength='L4'
3. **档位切换：** 把 mode 改为 `quiet` → L2 / L4 均不触发；改为 `autonomous` → L4 不弹确认直接写入（但卡上仍显示"撤销"）
4. **每日上限：** L4 连推 3 次到 `l4_daily_cap=2` → 第 3 次被 `enforce_cap` 截停，不入库
5. **自证：** 每条建议底部能展开"为什么推荐"，显示证据字段
6. **L3 Inbox：** `/agent/inbox` 能看到过去 7 天未 acted 的 L2 集合 + 批量 dismiss
7. **回归：** Slice 1-19 主链路全绿；greeting 规则引擎仍跑（greeting 本身不走此框架，Slice 20 不动）

---

## 6. 明确不做 / 延后

| 功能 | 延后到 |
|---|---|
| L1 相关度算法升级（pgvector / 嵌入）| Post-MVP |
| L3 自动周调度（cron）| Post-MVP；MVP 仅入口可用 |
| 多 channel 推送（系统通知 / 邮件）| Post-MVP（§13 移动端通知 ADR 已删除） |
| 建议的 A/B 实验框架 | Post-MVP |
| L4"先斩后奏"的更多场景（非 replan）| 逐 slice 接入 |
| 建议事件 trace UI / 调试视图 | Post-MVP |
| RLHF 式"不再建议这类"的反馈再训练 | Post-MVP（数据先收起来）|
