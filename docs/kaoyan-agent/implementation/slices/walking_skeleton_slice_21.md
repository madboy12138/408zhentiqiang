# Walking Skeleton — Slice 21：承诺兑现表 + 未完成追踪（v2.1 §8.2 / §8.3）

**锚决策：** [kaoyan_agent_slice_plan.md](../kaoyan_agent_slice_plan.md)；[../../学习Agent产品设计文档_v2.1.docx](../../学习Agent产品设计文档_v2.1.docx) §8.1（三种记忆类型）、§8.2（承诺兑现）、§8.3（未完成追踪）、§8.5（三条底线：不压迫 / 可遗忘 / 透明）、§9.2（紫色左边框 + 🔖）；[./walking_skeleton_slice_20.md](./walking_skeleton_slice_20.md)（suggestion 框架可复用紫色气泡通道）

**目标：** 落地 v2.1 §8.2 "**承诺兑现**" 与 §8.3 "**未完成追踪**"两件事——AI 每次在对话里说"下次/完成 X 后我提醒你"，后台自动登记承诺（带触发条件 + 过期）；触发条件满足时以**紫色左边框 + 🔖**气泡主动兑现。新会话开启时按颜色分紧急度显示"忘了的事"列表。核心原则：给用户"跳过所有历史直接开始"的兜底（§8.5 ① 不压迫）、7 天自动过期（② 可遗忘）、兑现时明确标注"来自 X 月 X 日的约定"（③ 透明）。

**前置：** Slice 20（紫色气泡组件可能复用）；Slice 9（tool-calling runtime 用于解析 LLM 输出中的承诺语义）。

---

## 1. 产品口径（v2.1 §8 + 本地 S21-A ~ S21-E）

v2.1 §8.1 三种记忆类型：

| 类型 | 本质 | Slice 21 | 延后 |
|---|---|---|---|
| 承诺兑现 | 显式、带触发条件 | ✓ | — |
| 未完成追踪 | 悬而未决的线头 | ✓（最小骨架）| 复杂分类 Post-MVP |
| 轨迹沉淀（用户画像）| 长期行为模式 | — | 独立 slice（尚未排期，排到 Post-MVP）|

Slice 21 本地决策（S21-A ~ S21-E）：

| # | 决策 | 含义 |
|---|---|---|
| **S21-A** | 承诺登记 = LLM 副作用工具 `register_commitment` | 不做 NLP 后处理抽取；让 LLM 在回复包含"下次/完成 X 后/明天"时显式调 tool 落库。`home_orchestrator.md` v1.5 prompt 增"用户提出或你承诺时序类行动时调用 register_commitment"|
| **S21-B** | 触发条件 = 事件型 + 时间型混合 | `trigger_type ∈ {time, event}`，`trigger_spec` JSON：time 类型 `{at: '2026-05-01T09:00Z'}`、event 类型 `{event: 'quiz_completed', filter: {plan_task_id: 123}}`。事件型由 `trigger_service.dispatch`（Slice 20 已有）扫描承诺表匹配 |
| **S21-C** | 兑现 UI = 复用 Slice 20 `L2Hint` 结构 + 紫色调色 | 新建 `CommitmentFulfillCard.vue`（紫色左边框 + 🔖 书签图标 + 原承诺文案 + "来自 X 月 X 日的约定"）；进入对话流；用户可"执行 / 稍后 / 不用了"|
| **S21-D** | 未完成追踪 = 新会话启动时 inject 进 greeting 上下文 | home thread `ensure_initial_home_messages` 新增 `commitments + open_loops` 检查：查承诺表 `status='pending' AND expires_at > now()` + 开放循环（当前用 `plan_tasks.rolled_count >= 2` 作为"过期风险"信号），合并后在 greeting 内额外渲染一张 `open_loops_card`（最多 5 条、琥珀 / 紫 / 红三色分类）|
| **S21-E** | 7 天自动过期 + 一键全部忽略 | 承诺过期 `expires_at = created_at + 7d`（LLM 可传 override，但代码 clamp 上限 30d）；未完成卡底部固定一行"或者，直接告诉我今天想学什么，这些都可以放一边"（§8.3 最后一句原话），点击即 mark 全部 `dismissed` |

---

## 2. 数据模型

### 2.1 新表：`kaoyan_agent.commitments`

- `id BIGSERIAL PK`
- `user_id BIGINT FK NOT NULL`
- `thread_id UUID FK threads NULL`（登记时的上下文 thread）
- `content TEXT NOT NULL`（承诺内容原文，LLM 自然语言）
- `trigger_type VARCHAR(16) NOT NULL CHECK (trigger_type IN ('time','event'))`
- `trigger_spec JSONB NOT NULL`
- `status VARCHAR(16) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','fulfilled','dismissed','expired'))`
- `created_at / expires_at / fulfilled_at`

索引：`(user_id, status, expires_at)` / `(trigger_type, status)`（后台轮询用）

### 2.2 新表：`kaoyan_agent.open_loops`（可选 · 最小骨架先不建独立表）

**先不建独立表。** MVP 的"未完成"信号统一从现有表派生：
- 琥珀（可继续）= `practice_session.status='in_progress'` / `review_session.status='in_progress'`
- 紫（未回答）= `commitments.status='pending' AND trigger_type='event'`
- 红（过期风险）= `plan_tasks.rolled_count >= 2 AND completed_at IS NULL`

仅在发现现有派生信号不够用时再建表。

**迁移：** `0013_slice21_commitments.py`

---

## 3. 后端改动

### 3.1 新服务

- `apps/agent/app/services/commitment_service.py`：
  - `register(db, user_id, thread_id, content, trigger_type, trigger_spec, expires_in_days=7) → Commitment`
  - `list_pending(db, user_id)`
  - `fulfill(db, commitment_id) → Commitment`
  - `dismiss(db, commitment_id)`
  - `expire_stale(db)` —— 定时调度（MVP 放 `/healthz` 里带 `if-check`，避免引入 cron；Post-MVP 再做）

### 3.2 新 tool（LLM 调用）

- `apps/agent/app/services/tools/register_commitment.py`：副作用工具
  - 参数：`{content, trigger_type, trigger_spec, expires_in_days?}`
  - 返回：`{commitment_id}`
- `home_orchestrator.md` v1.5 prompt 加示例

### 3.3 事件型承诺兑现调度

- `trigger_service.dispatch`（Slice 20）事件到达时调 `commitment_service.scan_events(event_type, payload)`
- 匹配的 pending commitment → 走 `suggestion_service.create(strength='L2', kind='commitment_fulfill', ...)`（复用 Slice 20 通道，仅是视觉色为紫）
- 同时把该 commitment status 改 `fulfilled`

### 3.4 时间型承诺

- MVP 采用 **pull 模式**：每次用户打开 home thread `ensure_initial_home_messages` 时扫描 `trigger_type='time' AND trigger_spec.at <= now() AND status='pending'`
- 匹配到则同上写 suggestion_event + inject 承诺卡
- 不做后台 cron（避免新基础设施）

### 3.5 open_loops 聚合

- `open_loops_service.list_for_user(db, user_id)`：查三类派生信号 → 合并 → 按 urgency 排序（红 > 紫 > 琥珀）→ 限 5 条返回

### 3.6 home 初始消息扩展

- `thread_service.ensure_initial_home_messages` 顺序升级为：retrospective → open_loops_card → greeting → wrong_book → home_ask_agent_card

---

## 4. 前端改动

### 4.1 组件

- `apps/web/src/components/agent/commitment/CommitmentFulfillCard.vue`：紫色左边框 + 🔖 + 原承诺文案
- `apps/web/src/components/agent/commitment/OpenLoopsCard.vue`：三色标签（琥珀 / 紫 / 红）+ 最多 5 条 + 底部固定一行"或者，直接告诉我今天想学什么"

### 4.2 Store

- `apps/web/src/stores/agent/useCommitmentStore.js`：commitments 列表 + `fulfill / dismiss` actions

### 4.3 样式

- 复用 v2.1 §9.1 颜色：紫 `#534AB7` 左边框、琥珀 `#EF9F27`、红 `#E24B4A`

---

## 5. 验收

1. **登记：** 用户在 home inline 说"明天提醒我做计组 30 题" → LLM 调 `register_commitment(content=..., trigger_type='time', trigger_spec={at:'+1d 09:00'})` → DB 多 1 行
2. **时间型兑现：** 第二天打开 `/agent` → greeting 前出现紫色承诺卡 "🔖 来自昨晚的约定：做计组 30 题"
3. **事件型兑现：** 先说"完成下一次练习后提醒我复习 B+ 树"→ DB 落 `trigger_type='event'`；再完成 practice → `trigger_service.dispatch('practice_session.finish')` 匹配 → 紫色承诺卡推送
4. **未完成卡：** 有 in_progress practice + 过期的 plan_task + 事件型 commitment → `open_loops_card` 显示三色 3 行
5. **自由兜底：** 未完成卡底部"直接告诉我今天想学什么" → 点击后所有未完成项 dismissed，卡消失
6. **7 天过期：** 登记后第 8 天 → 承诺 status='expired'，不再推送
7. **透明：** 兑现卡显式显示"来自 X 月 X 日的约定"，不是黑盒推

---

## 6. 明确不做 / 延后

| 功能 | 延后到 |
|---|---|
| 用户画像（§8.4 四维度推断）| Post-MVP；需要 1-2 个 slice 专门做 |
| 承诺的"稍后提醒" | Post-MVP |
| 承诺撤销 | Post-MVP |
| NLP 后处理自动抽取承诺（不依赖 LLM 调 tool）| 永不做（§8.1 要求"显式、带触发条件"）|
| open_loops 独立表 / 复杂分类 | 看 MVP 反馈 |
| 周 / 月复盘内的承诺履约率 | Post-MVP |
| 多 Goal 用户的跨 Goal 承诺隔离 | Post-MVP |
| 承诺冲突检测 | Post-MVP |
