# Walking Skeleton — Slice 11：复盘双栏融合 + Agent 主动推 replan_suggestion_card（Journey #12 A7 + 复盘融合 / Journey #8 闭环）

**锚决策：** [kaoyan_agent_slice_plan.md](../kaoyan_agent_slice_plan.md)；[journey_12_ad_hoc_learning.md](../../journeys/journey_12_ad_hoc_learning.md)（A7 5 次 `ad_hoc_far` 阈值 + "日终复盘融合" 段落）；[journey_8_daily_retrospective.md](../../journeys/journey_8_daily_retrospective.md)；[./walking_skeleton_slice_7.md](./walking_skeleton_slice_7.md)（daily_retrospective 主链路 + 7 段证据聚合）；[./walking_skeleton_slice_9.md](./walking_skeleton_slice_9.md)（learning_activities.alignment 三档判定就位）；[./walking_skeleton_slice_10.md](./walking_skeleton_slice_10.md)（ad-hoc practice 也写 alignment）

**目标：** Journey #12 与 Journey #8 在日终汇流——把 Slice 7 的复盘卡升级为"计划内 / 计划外"双栏（满足 Journey #12 "复盘卡分两段"），引入 **`ad_hoc_far_counter_service`** 在累计连续 5 次 `ad_hoc_far` 时（Journey #12 A7 阈值）**主动推**新卡 `replan_suggestion_card` 到 home thread（Slice 11 是产品里**首张**"AI 主动推卡 + 不需用户先发话"的实例，为 Slice 20 L1-L4 框架做先例）。replan_suggestion_card 的 `accept` handler 在本切片**只占位**（按下后弹 toast "进入永久换计划流程，下个版本接通"）—— `accept` 真正接 Slice 12 `propose_plan_regenerate` 工具；`dismiss` handler 本切片闭合（清零计数器 + 7 天内不再推）。同时把 Slice 9 起始的"偏离率"指标接进复盘 LLM prompt：偏离率 ≤ 20% → 鼓励；> 50% → 询问是否调整长期计划。

**前置：** `feature/kaoyan-agent` 含 Slice 1–10。Slice 7 commit 已就绪 `daily_retrospective:1` schema + `retrospective_service` 7 段聚合 + LLM 评价 + 未完成滚入；Slice 9 已让 `learning_activities.alignment` 字段以三档落地；Slice 10 已让 ad-hoc practice 也写正确 alignment。Slice 11 **不动 Slice 7 主流程顺序**（retrospective → greeting → wrong_book → home_ask_agent_card），只在 retrospective 后追加可选的 replan_suggestion_card（条件触发）。

---

## 1. 产品口径（Journey #12 A7 + 复盘融合 + 本地 S11-A ~ S11-G）

Journey #12 与 #8 在 Slice 11 的合流点：

| 决策 | Slice 11 落地 |
|---|---|
| Journey #12 A7：连续 5 次 `ad_hoc_far` → 主动推 replan | `ad_hoc_far_counter_service` 在每次 `learning_activities` insert 后异步累加；阈值触达即写 `suggestion_event_seed` 并推卡 |
| Journey #12"复盘卡分两段：计划内 / 计划外" | `daily_retrospective:2` schema 升级，segments 增 `off_plan_activities[]` + 顶层加 `deviation_rate_day` / `deviation_rate_week` |
| Journey #12"偏离 ≤ 20% → 鼓励 / > 50% → 询问调整长期计划" | 走 LLM prompt 内显式分支（`prompts/retrospective_eval.md` v2.0），不在代码硬判 |

Slice 11 本地决策（S11-A ~ S11-G）：

| # | 决策 | 含义 |
|---|---|---|
| **S11-A** | `ad_hoc_far_counter_service` = 增量计数器，不是查询时聚合 | 新表 `kaoyan_agent.ad_hoc_far_counters(user_id PK, current_streak INT, last_la_id BIGINT, last_reset_at TIMESTAMPTZ, last_pushed_at TIMESTAMPTZ NULL)`；每次 LA insert（type IN ('practice_session','concept_explained','review_session') AND alignment='ad_hoc_far'）触发 `service.increment(user_id, la_id)`；非 `ad_hoc_far` 的 LA 触发 `reset(user_id)`。计数 ≥ 5 且距 last_pushed_at > 7d → 推卡并把 last_pushed_at 置 now |
| **S11-B** | `replan_suggestion_card` 由后端**主动**推送，不依赖用户消息 | 推送路径：retrospective_service `_emit_replan_suggestion_if_needed` 在复盘 active 化后或 LA insert 触发的后台任务里。SSE 通过 home thread 现有连接推 `card.update`；离线用户下次登录在 `ensure_initial_home_messages` 内补推 |
| **S11-C** | `daily_retrospective:2` 协议升级 | 顶层加 `deviation_rate_day: float` / `deviation_rate_week: float`（计划外活动数 / 总活动数；7 天滚动窗口）；segments[].kind 新增 `off_plan_activities`（数组，每元素 `{la_id, type, point_ids, alignment, ad_hoc_intent_id?}`）；schema 文件 v1 → v2，旧版本兼容（前端按 protocol_version 字段切换渲染） |
| **S11-D** | "鼓励 / 询问"分支 = LLM prompt 内判断 | `retrospective_eval.md` v2.0 增 `{deviation_rate_week}` 占位 + 显式指令"≤ 0.20 → 在 agent_summary 末尾加一句肯定；>= 0.50 → 在 next_day_suggestions 第 1 条建议'是否要重新规划方向'"。代码不二次校验，只信 LLM |
| **S11-E** | replan_suggestion_card.accept handler **本切片占位** | 按下后 ① POST 写 `replan_suggestion_decisions(user_id, decision='accepted', source_card_id, decided_at)` 表（用于 Slice 12 接 propose_plan_regenerate 时查上下文）；② 前端弹 toast "进入永久换计划流程，下个版本接通"。**Slice 12 改造**为真正调 `propose_plan_regenerate` 工具 |
| **S11-F** | replan_suggestion_card.dismiss handler 本切片闭合 | ① 写 `replan_suggestion_decisions(decision='dismissed')`；② 调 `ad_hoc_far_counter_service.reset(user_id)`；③ `last_pushed_at` 已被 push 时置，7 天冷却生效；④ 前端淡出动画 |
| **S11-G** | retrospective_service 聚合 off_plan_activities = 复用现有 7 段聚合 | 在 Slice 7 既有 `aggregate_evidence(db, user_id, day)` 函数内增第 8 段：`off_plan_activities = [la for la in las if la.alignment in ('ad_hoc_nearby','ad_hoc_far')]`；`deviation_rate_day = len(off_plan) / max(1, len(all_las))`；`deviation_rate_week` 查最近 7 个完整 UTC 日 |

固定参数：

- `ad_hoc_far_streak_threshold = 5`
- `replan_suggestion_cooldown_days = 7`
- `deviation_rate_low_threshold = 0.20` / `deviation_rate_high_threshold = 0.50`（仅 prompt 用，不在代码硬判）
- LLM 评价 prompt 版本 `prompts/retrospective_eval.md v2.0`

---

## 2. 数据模型

### 2.1 迁移 `0009_slice11_replan_and_deviation.py`

- 新表 `kaoyan_agent.ad_hoc_far_counters`：
  - `user_id BIGINT PK FK public.users`
  - `current_streak INT NOT NULL DEFAULT 0`
  - `last_la_id BIGINT NULL`（用于幂等：同一 LA 不重复 increment）
  - `last_reset_at TIMESTAMPTZ NOT NULL DEFAULT now()`
  - `last_pushed_at TIMESTAMPTZ NULL`
- 新表 `kaoyan_agent.replan_suggestion_decisions`：
  - `id BIGSERIAL PK`、`user_id BIGINT FK`、`source_card_id VARCHAR(64) NOT NULL`、`decision VARCHAR(16) NOT NULL CHECK (decision IN ('accepted','dismissed','expired'))`、`decided_at TIMESTAMPTZ NOT NULL DEFAULT now()`、`expires_at TIMESTAMPTZ NULL`、`note TEXT NULL`
- `daily_retrospectives.payload` JSON 不动结构（已是 JSONB），但代码侧产出物升 `protocol_version='2'`；前端按版本切换渲染
- 卡 schema 新增 `protocol/card_schemas/replan_suggestion_card.schema.json` + `daily_retrospective.schema.json` v2

---

## 3. 后端改动

### 3.1 新服务

- `apps/agent/app/services/ad_hoc_far_counter_service.py`：
  - `increment(db, user_id, la_id) → tuple[int, bool]`（返新 streak + 是否触发推送）；幂等查 `last_la_id` 防重
  - `reset(db, user_id)`
  - `mark_pushed(db, user_id)`
- `apps/agent/app/services/replan_suggestion_service.py`：
  - `should_push(db, user_id) → bool`（streak ≥ 5 且 cooldown 满足）
  - `push_card(db, user_id, source_streak: int) → CardId`（写卡 → emit `card.update` 到 home thread）

### 3.2 retrospective_service 升级

- `aggregate_evidence` 加第 8 段；输出 `EvidenceBundle.off_plan_activities` + `deviation_rate_day` / `deviation_rate_week`
- `_build_eval_prompt_input` 把这两个 deviation 字段塞进 prompt template
- `prompts/retrospective_eval.md` v2.0：增 placeholder + 分支指令
- `daily_retrospective` 卡 payload 写时增 `protocol_version='2'` + 顶层 `deviation_rate_*` + segments 加 `off_plan_activities`

### 3.3 LA insert 钩子

- 在 `learning_activity_service.create(db, ...)` 内末尾追加：
  - if `alignment == 'ad_hoc_far'` → `ad_hoc_far_counter_service.increment(...)` → 若返 `(streak, should_push=True)` → `background_tasks.submit(replan_suggestion_service.push_card, user_id, streak)`
  - else → `ad_hoc_far_counter_service.reset(...)`

### 3.4 新 handler

- `ReplanSuggestionCardAcceptHandler`（占位）：仅写 `replan_suggestion_decisions(decision='accepted')`；返回 `{toast: '进入永久换计划流程，下个版本接通'}`
- `ReplanSuggestionCardDismissHandler`：写 `decisions(decision='dismissed')` + `counter_service.reset` + `mark_pushed`

### 3.5 离线补推

- `thread_service.ensure_initial_home_messages` 末尾插入 `_inject_pending_replan_suggestion_if_any`：查 `should_push(user_id)` + 24h 内未推过 → 推卡入 home thread

---

## 4. 前端改动

### 4.1 组件

- `apps/web/src/components/agent/cards/ReplanSuggestionCard.vue`：黄色调卡（Slice 20 后改为 L4 红色，本切片先黄色避免和 L4 视觉冲突）；标题 "你近期偏离计划较多" + 副标题 "近 X 次学习是计划外的，要不要调整长期计划？" + 两按钮 "重新规划" / "暂时不用"
- `DailyRetrospectiveCard.vue` 升级：
  - 检测 `payload.protocol_version === '2'` → 切到双栏渲染（左：计划内 / 右：计划外）
  - 顶部 chip 显示 `本日偏离 X% · 本周偏离 Y%`
  - off_plan_activities 显示为简化卡片 list

### 4.2 卡 registry

- `replan_suggestion_card` 注册到 [registry.js](../../../../apps/web/src/components/agent/cards/registry.js)

### 4.3 Store

- `useAgentHomeStore` SSE reducer 已能处理新 `card.update`（无需改）；只需 ReplanSuggestionCard 组件挂上 `submitAction({action:'accept'|'dismiss'})`

---

## 5. 验收

1. **复盘双栏：** 测试账号 day-1 跑 6 次练习其中 4 次 `ad_hoc_far` → day-2 首开 `/agent` → 复盘卡左栏显示 2 条计划内 / 右栏显示 4 条计划外；顶部 chip "本日偏离 67%"；agent_summary 末尾出现"是否要重新规划方向"建议
2. **5 次累计触发：** 连续 5 次 `ad_hoc_far` LA insert 后（不含 reset）→ home thread 出现 `replan_suggestion_card`；`ad_hoc_far_counters.last_pushed_at` 更新
3. **冷却生效：** 推一次后再连续 5 次 ad_hoc_far → 7 天内不再推（`should_push` 返 False）
4. **dismiss 重置：** 点"暂时不用" → counter reset + decisions 写入；再连续 5 次 ad_hoc_far 重新触发推送（如已过冷却）
5. **accept 占位：** 点"重新规划" → toast 弹"进入永久换计划流程，下个版本接通"；DB decisions 写入 accepted；不发起 propose_plan_regenerate（Slice 12 才接）
6. **幂等：** 同一 la_id 不会被 increment 两次（`last_la_id` 防重）
7. **离线场景：** 关掉浏览器 → 后台触发 push → 用户重开 `/agent` → 在 retrospective 之后看到 replan_suggestion_card
8. **回归：** Slice 7 既有 daily_retrospective 主链路全绿（旧 protocol_version='1' 兼容渲染）；Slice 9 / Slice 10 alignment 写入正常；新增 `tests/test_replan_suggestion_slice11.py`

---

## 6. 明确不做 / 延后

| 功能 | 延后到 |
|---|---|
| `replan_suggestion_card.accept` 真正接 propose_plan_regenerate | Slice 12 |
| 周 / 月复盘 | v1.1 |
| `concept_explained` 是否计入偏离的口径调整（当前与 practice 同列）| 看 Slice 11 上线后真实分布再评估 |
| L4 强度框架（Slice 20）下 replan_suggestion_card 改为红色 + 全部撤销按钮 | Slice 20 |
| 多 Goal 用户的复盘隔离（每 Goal 一份）| Post-MVP |
| accept / dismiss 的 LLM 反思反馈（"你拒绝了 5 次重新规划，是不是计划本身有问题"）| Post-MVP（先收数据）|
