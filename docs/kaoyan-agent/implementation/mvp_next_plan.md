# 408 Agent MVP Next Plan

本轮硬切后，仓库已经可以按 408 考研学习 Agent MVP 继续迭代。后续优先级不再围绕恢复旧学习端页面，而是补齐 Agent 卡片、thread、学习证据、计划策略和复盘闭环。

## 当前复盘

- Web 主入口只剩 `/`、`/agent` 与必要的 `/agent/*`。
- Runtime v2 是唯一日常对话路径；onboarding 是 Agent 子流程。
- 传统学习端视图、旧 shell、旧 router helper、旧前端 stores/repositories/tests 已退役。
- API 的题库、作答、错题、批改能力仍作为内部学习数据底座保留。
- Admin 保留为内容运营后台；主观题录题 E2E 已改成验证 Agent 数据底座可读取，不再打开旧学习端。
- PlanPolicy 已成为学习结果进入计划域的统一入口。
- `plan_adjustment_candidates` 已承接低分复习、错题积压、连续低分和 rollover 减负信号。
- `plan_adjustment_card` 已成为 Agent Home 上的计划调整候选中心。
- Phase 2G 已落地候选治理：同主知识点复习候选聚合为 `review_group`，并产出 `governance_summary`。
- Phase 3A 已让 Agent 在对话时看见候选摘要，并以事实兜底约束自然引用待确认建议。
- Phase 3B 已让 Agent 在 home 回归时主动开口提醒候选、首屏自动展开候选卡、并在候选卡与日报里露出"为什么有这条建议"的来源解释——计划策略闭环 MVP 已达阶段性封板。

## 已完成阶段

| 阶段 | 状态 | 结果 |
| --- | --- | --- |
| 硬切换 | 已完成 | 旧刷题站产品面退役，入口切到 Agent 工作台 |
| PlanPolicy 2A | 已完成 | 策略执行器统一消费 `PlanPolicyResult` |
| PlanPolicy 2B | 已完成 | 低分复习建议与学习焦点信号 |
| PlanPolicy 2C | 已完成 | 可采纳复习任务候选闭环 |
| PlanPolicy 2D | 已完成 | 候选队列持久化 |
| PlanPolicy 2E | 已完成 | 独立 `plan_adjustment_card` 候选中心 |
| PlanPolicy 2F | 已完成 | 错题积压、连续低分、rollover 减负多信号接入 |
| PlanPolicy 2G | 已完成 | review 候选治理、聚合落库、`governance_summary` |
| Phase 2H | 已完成 | scripted LLM 端到端契约、候选治理契约、最小学习闭环烟雾 |
| Phase 3A | 已完成 | Agent 对话同步候选摘要 + 事实兜底，自然引用待确认建议 |
| Phase 3B | 已完成 | home 回归主动提醒（hard template + 24h cooldown）+ 候选卡自动展开 + 日报与候选卡露出来源解释 |

## 下一阶段优先级

### Phase 2H：测试基线固化（已完成）

目标是在 Phase 3A 接入 LangGraph 前，先固化不会因编排方式变化而重写的行为契约。

优先测试：

1. PlanPolicy / candidate governance 契约：候选生成、聚合、隐藏子候选、采纳父候选、忽略整组、`governance_summary` 结构稳定。
2. 408 Agent MVP 最小学习闭环：低分练习、候选中心出现、采纳候选、生成定向 review task、review 命中候选错题。
3. Scripted LLM 回放：用 `apps/agent/tests/fakes/scripted_llm.py` 固定 LLM 边界，只断言最终消息、卡片和数据库状态。

避免测试：

- LangGraph 节点顺序。
- prompt 逐字内容。
- service 内部 helper 调用关系。

### Phase 3A：让 Agent “看见”系统给用户备好的建议（已完成）

#### 目标

让 Agent 在和用户聊天时，能“看见”系统已经替用户备好的复习/减负建议，不再装作不知道。今天 Agent 与“计划调整候选中心”那张卡是脱节的——卡片上摆着建议，但 Agent 在对话里完全不提，给用户“换了个人”的违和感。3A 让对话与卡片同步上下文。

3A 不让 Agent 改计划，也不让 Agent 自动采纳。计划变更动作仍由用户在卡片上点。3A 只让 Agent “懂”。

#### 体感对比

> 用户：“明天就别加任务了行不行”
>
> 现状 Agent：“好，可以帮你减少明天的任务。”（空）
>
> 3A 后 Agent：“明白。其实候选里我已经替你准备了一份减负方案，要不要先打开看一下再决定？”（实）

#### 体验决策

| 决策点 | 决议 |
| --- | --- |
| **时机** | 被动响应——只在用户聊到“明天怎么安排”“我最近怎么样”等关联话题时提到。3A 先建“懂”，主动权留给 3B。 |
| **口吻** | 学习教练口吻 + 事实兜底——可以自然地说“昨天数据结构有点吃力，要不要补一组针对性练习”，但只能转述系统已经判断过的事实，不允许凭空造诊断（如“看见你今天状态不太好”“你最近进步明显”这类无数据支撑的话）。 |
| **信息量** | 让 Agent 看到候选摘要——候选数量、最重要那个的标题、涉及的知识点、是否有减负建议。看得多看得少不改变稳定性，体验稳定的命门是事实兜底，不是信息克制。 |

#### 体验边界

- 不改变“用户确认后才改计划”的产品原则。
- 不让 Agent 自己采纳候选，采纳动作只能从卡片上点。
- 不让 Agent 把“系统备好的建议”说成“已经在你的计划里”——待确认建议不等于已生效任务。
- 先做只读，再考虑主动对话与卡片编排（Phase 3B）。

#### 体验稳定性命门

事实兜底是 3A 体验稳不稳的命门。如果 Agent 拿着候选信息却凭空发挥（如“看见你今天状态不太好”这种没数据支撑的话），用户对 Agent 的事实信任就会断，之后很难重建。时机、信息量错了可以改，事实兜底错了不行。

### Phase 3B：策略状态驱动对话与卡片编排（已完成）

#### 目标

在 Phase 3A 让 Agent "懂"之后，3B 让 Agent 从被动到主动：用户回到 home 时直接打招呼提到 pending 候选、候选卡默认展开、日报与候选卡露出"为什么有这条建议"的来源解释。3B 不让 Agent 自己采纳，计划变更动作仍由用户在卡片上确认。

#### 体感对比

> 用户：离开 home 后再次回来
>
> 现状 Agent：候选卡折叠，用户不主动点开看不到；Agent 对话区一片空
>
> 3B 后 Agent：候选卡默认展开 + 高亮；Agent 第一时间主动开口"你有 1 条建议待确认，主要是关于数组与顺序表的复习。来自一次低分练习：数据结构 2 道错题，正确率 40%。要不要现在看看？"

#### 已落地的三条产品动作

| 动作 | 落地形态 |
| --- | --- |
| **候选来源解释** | 候选卡和日报上多出"为什么有这条建议"段落，内容来自候选数据已有事实（来源类型/科目/知识点/错题数/正确率），不造新文案 |
| **home 优先打开候选卡** | 候选卡协议加 `focus_hint` 字段，有候选时为 true，前端首屏自动展开 + 高亮；候选清空后回到默认折叠 |
| **主动提醒** | home 重连时检查 pending 候选，有则插入一条 Agent 主动消息。文本走硬模板拼接不调 LLM，锁死事实兜底；24h 内同一候选集合不重复触发（用 governance hash 做 cooldown key）；候选采纳/dismiss 后 hash 变化，新候选才会再触发 |

#### 体验边界

- 不改变"用户确认才改计划"的产品原则
- 主动消息只引导用户去看候选卡，不替用户采纳
- 主动消息不调 LLM，模板硬编码以彻底锁死事实兜底——3A 立的"凭空诊断"红线在主动场景同样生效
- 不抽象通用卡片 priority 机制，`focus_hint` 只用在 `plan_adjustment_card` 一处

#### 冒烟验证

2026-04-27 真链路冒烟全 PASS：
- 场景 1 候选来源解释：候选卡上看到含错题数 / 正确率 / 来源标签的真实文案
- 场景 2 home 优先打开：重开 `/agent` 候选卡 `focusHint=true` 自动展开，错题卡保持折叠
- 场景 3 主动提醒：首次进入触发提醒消息，24h 内重开不重复，采纳后底层 hash 变化不再触发同一条
- 红线全未触发：无候选时不出现"你有建议待确认"、无凭空诊断、Agent 未自动采纳、主动消息未把 pending 说成"已经在计划里"

### Phase 4：闭环做硬（MVP2 第一站）

#### 目标

让 408 Agent 主链路从“靠手测兜底”升级到“靠工程回归 + 模型行为评分卡持续保护”。phase4 不动产品形态，**不固化卡片跳转和 Agent 回复顺序**——这是模型领地（见 `ui/card-system.md` 第 0.1 节北极星）。phase4 只解决两件事：链路工程稳、模型行为体验稳。

phase4 横跨 MVP 阶段性封版点，是 MVP2 的第一站。phase4 完成后再进入 MVP2 后续方向（P0/P1 内容、诊断、讲解升级、周计划、教练人格等）。

#### 主战场

phase4 覆盖三条主链路：

1. **Onboarding 闭环**：未登录 → 对话收集 → SelfAssessment → diagnostic session → long_term plan → 采纳。当前实测多次跑不通（重复提问 / 生成计划失败），phase4 优先修通。
2. **日常练习闭环**：今日 plan → 进练习 → 提交 → SessionSummary → Agent 接话引下一步。
3. **候选采纳闭环**：低分 / 错题积压触发候选 → 候选中心 → 用户采纳 → 明日 review task → review 命中候选错题。

phase4 不在范围：

- 22:30 兜底日报与复盘叙事质量（留 phase5）。
- 内容覆盖、知识点诊断更细、讲解卡升级（留 MVP2 P0）。
- 周 / 阶段计划、教练人格行为差异化、复盘体系升级（留 MVP2 P1）。
- 错题节奏资产化、错题反馈闭环（留 MVP2 P2 后续）。
- 通用考试底座泛化（留 MVP2 P3）。

#### 工程硬交付

phase4 范围内的主链路 bug 不再靠手测发现。

具体落地：

- 三条主链路各产出一份 scripted LLM 端到端契约测试，沿用 Phase 2H 已建立的 `apps/agent/tests/fakes/scripted_llm.py` 模式扩展。
- Onboarding 链路优先回放现有批测脚本（参考提交 `65c8510 feat: 新增 Onboarding 批测脚本`、`e5bacfe feat(onboarding): 注入 time_context 杜绝时间幻觉`）定位重复提问 / 生成计划失败的退化点，再补端到端断言。
- 断言口径沿用 Phase 2H：只覆盖最终消息、卡片 payload、PlanTask 与候选状态。**不绑定**LangGraph 节点顺序、prompt 逐字内容、service helper 调用关系。
- 三条链路 E2E 测试接入 `npm run test:agent`，作为 CI 必跑项。

#### 体验硬交付

模型行为评分卡覆盖四组转折点，每组评分卡有评分项 + 抽样基线，达到阈值后视为体验硬完工。

四组转折点：

| 组 | 评分关注点 |
| --- | --- |
| **Summary 后接话** | 提交练习 → SessionSummary 出现 → Agent 接话有抓手、不空话、自然引下一步 |
| **候选交互** | Agent 在对话里自然引用 pending 候选；用户采纳 / 忽略后 Agent 接得住；3B 主动提候选的时机；不把待确认建议说成已生效任务（事实兜底） |
| **讲解后接续** | 讲解卡闭合后 Agent 引下一步的方向与措辞 |
| **首句 / Onboarding** | 工作台首句脚手架问题；onboarding 不重复提问、不卡 FSM；long_term plan 解释清晰、生成不失败 |

评分实现路径：

- 评分项以结构化评分卡（YAML / JSON）落库，每条评分卡含转折点描述、评分维度、合格示例、不合格示例。
- 第一批样本由人工标注建立 ground truth，再引入评委模型（默认 Opus 4.7）批量打分 + 人工抽样校准，逐步降低人工成本。
- 评分卡用 scripted LLM 回放夹具产生待评样本，避免直接打到外部 LLM 上引入随机性。
- 评分卡接入 `npm run test:agent`，作为体验硬回归基线。
- 阈值在第一批评分样本产出后再定（决策点 D 暂缓）。

#### 起步顺序

phase4 内部按此顺序施工，每一步完成后再启动下一步：

1. **修通 onboarding 闭环** —— phase4 体感门槛。新用户跑不通这一段，下游闭环都没意义。详见下方"Onboarding 重构子方案"，分阶段 A/B/C 交付；评分卡（首句 / Onboarding）在阶段 B 落地后补。
2. **日常练习闭环工程硬 + Summary 后接话评分卡** —— 用户每天走的路，体感权重最高的链路。
3. **候选采纳闭环工程硬 + 候选交互评分卡** —— 依赖 Phase 3B 完成后“主动提候选”的稳定行为，所以排在最后；与此同时讲解后接续评分卡可以并行。

#### Onboarding 重构子方案（Phase 4 #1 实施方案）

**问题诊断**

当前 onboarding 是 FSM + 双 LLM（Master/Harvest/Guard）「抽槽填满再行动」范式。批测中暴露：

- 同一缺口连续两轮重复追问，对话像表单
- 用户给出「直接生成计划」时仍因单字段缺失绕圈
- system default（"你帮我定吧" → 默认 120 分钟）与用户明确事实在 committed 列里无法区分
- 部分 deterministic regex（单科+程度、主攻科目推断）覆盖窄、对真实表述脆弱

**最终架构**

| 组件 | 职责 |
| --- | --- |
| **Profile Beliefs** | `onboarding_meta.profile_beliefs`：每字段记录 `value / confidence / source / evidence_span / updated_turn_id / usable_for_plan`，是 Policy 决策视图 |
| **UserProfile / SelfAssessment 列** | 已确信事实的最终结构化视图（已采纳的 belief 同步写入），Plan 服务读这里不变 |
| **Harvest** | evidence-backed 抽取：`commit_now` 必须 `evidence_span` 是用户原话连续子串；输入加 `time_context` |
| **Guard** | belief updater：校验字段/值/证据 → 更新 committed/pending belief；不再决定文案 |
| **Coaching Policy** | deterministic 策略层，基于 `beliefs + dialogue_meta + user_intent` → `next_action ∈ { answer_only, ask_light_question, confirm_pending, generate_initial_plan, suggest_diagnostic }` |
| **Master** | 自然回复生成器：接 `next_action / conversation_goal / avoid_repeating`，最多带出一个轻问题；输出顺带 `user_intent + last_question_topic` 给下一轮 Policy |
| **LangGraph** | 编排载体：runner 拆纯函数节点 → 接入 graph，与 runtime v2 共享 checkpoint |

**双阈值 plan-readiness**

- `is_complete_picture`：所有字段都 `usable_for_plan=True` 且 `source != system_default`（保留为完整画像判定）
- `is_ready_for_initial_plan`：`sections × 4 + exam_year` 必须 `source ∈ {user_explicit, user_implied_confirmed}`；`daily_minutes / learning_mode / primary_subject` 可 `source=system_default` 通过
- 用户明确请求计划时按 `is_ready_for_initial_plan` 决策；缺失低风险字段用安全默认 + 在初版计划里说明可后续修正

**反重复机制**

- Master 输出多一个 `last_question_topic ∈ {sections, time, mode, primary, year, action, none}`
- `onboarding_meta.dialogue_meta`：`recent_focus_count`（每个 topic 累计追问次数）+ `no_progress_streak`（本轮 Guard 既无 committed 也无新增 pending → +1，否则归零）
- Policy 直接禁止 `ask_light_question` 命中 `recent_focus_count[topic] >= 2` 的 focus；连续无进展 ≥ 2 时强制 `answer_only` 或 `generate_initial_plan`

**生命周期**

- pending belief 沿用现有 2 轮 TTL（`PENDING_TTL_TURNS`）
- pending → committed 时，`belief.source` 从 `user_implied` 升到 `user_implied_confirmed`，`evidence_span` 更新为最新确认轮原话
- `system_default` 写的 belief 永远 `usable_for_plan=True` 但 `source=system_default`，便于后续主动追问升级

**分阶段交付**

phase4 #1 内部按 A → B → C 顺序施工，每阶段独立 ship、独立验证：

##### 阶段 A：belief 模型 + 双阈值

范围：

- `apps/agent/app/services/onboarding/state.py` 引入 `ProfileBelief` dataclass + `OnboardingState.beliefs` 字段
- `apps/agent/app/services/onboarding/guard.py` 改为 belief updater：commit 时同步写 UserProfile/SelfAssessment 列 + belief；区分 `source ∈ {user_explicit, user_implied, user_implied_confirmed, system_default}`
- `apps/agent/app/services/onboarding/harvest.py` 的 `CandidateSlot` 增加 `evidence_span`；Harvest 输入加 `time_context`；prompt 改为「`evidence_span` 必须是 `user_utterances` 中最近一条的连续子串（去标点空格大小写比较）」
- `apps/agent/app/services/onboarding/runner.py` 的 `is_ready_after_guard` 拆成 `is_complete_picture` + `is_ready_for_initial_plan`；`_detect_terminal_action` 改用后者
- 删除 `_specific_section_slots / _detect_primary_subject / _LEVEL_PATTERNS` 等过拟合 regex；保留「四科零基础/挺弱」「显式数字时间」「sequential/parallel 关键词」三类低风险兜底
- `onboarding_meta` schema 升级为 `{pending_proposals, profile_beliefs}`，缺失字段降级为空（不做 legacy migration）

不在范围：Coaching Policy 抽出 / Master 改造 / LangGraph 节点化

测试：

- `test_onboarding_b_plus.py` 受影响约 5-6 个用例：pending 改读 `profile_beliefs`、`default_allowed` 后断言 `belief.source == system_default`、consumed 后断言升级为 `user_implied_confirmed`
- `test_onboarding_harvest.py` 删除 `test_deterministic_section_slots_extract_specific_mixed_levels`、`test_deterministic_profile_slots_extract_mode_and_primary_subject`，改为同 prompt 下 LLM mock 输出验证；新增 evidence_span 子串校验测试
- 新增 `test_onboarding_belief.py`：belief schema 序列化、source 升级、双阈值判定

验收：上述 pytest 全绿；`onboarding_walkthrough.py` 跑通且生成 plan 卡（不要求文案不重复——那是阶段 B）。

##### 阶段 B：Coaching Policy + dialogue_meta

范围：

- 新增 `apps/agent/app/services/onboarding/policy.py`：deterministic `decide_next_action(beliefs, dialogue_meta, user_intent, latest_user_text) -> CoachingDecision`
- `dialogue_meta` 落到 `onboarding_meta`，Master 输出 `last_question_topic + user_intent`，runner 在 persist 时累计 `recent_focus_count + no_progress_streak`
- Master prompt 改造：删除 `gap_hint`，改接 `next_action / conversation_goal / avoid_repeating: [{topic, last_text}]`；约束「每轮最多一个轻问题」「不重复上一轮原句」「不 echo 用户整段原话」
- `fallback_reply_for_state` 改为接 `CoachingDecision` 路由模板，避免 LLM 失败时退化成表单

不在范围：LangGraph 节点化

测试：

- 新增 `test_onboarding_policy.py`：5 种 next_action 决策矩阵、`recent_focus_count` 上限、`no_progress_streak` 触发的 `answer_only / generate_initial_plan`
- 新增 `test_onboarding_dialog_quality.py`：assistant 不 echo 用户整段原话、不出现内部词（slot/known/pending/gap_hint）、同 focus 不连续追问
- `onboarding_walkthrough.py` 加 3 个 persona：一次性给全 / 分轮给 / 含糊后更正；通过标准升级为「无重复追问、无表单化、无内部状态泄露」

验收：上述测试全绿；live walkthrough 三 persona 在 ≤ 6 轮内生成 plan 或 diagnostic 卡。

##### 阶段 C：LangGraph 节点化

范围：

- runner 拆纯函数节点：
  - **IO 节点**：`load_state`（DB → state）、`persist`（state diff → DB）、`execute_action`（emit 卡片/消息）
  - **纯函数节点**：`harvest` / `guard_update` / `decide_policy` / `generate_reply`
- 新增 `build_onboarding_graph`，复用 runtime v2 LangGraph checkpoint 基础设施
- `run_onboarding_turn` 内部从手写编排切换到 `graph.invoke`；`/threads/{id}/messages` 路由不变；onboarding 完成后仍走 runtime v2 graph

测试：

- 阶段 A/B 契约测试不动（断言层在节点输出和 DB 状态，不绑定节点顺序）
- 新增 graph-level smoke：onboarding graph 可中断/重放、checkpoint 与 runtime v2 共享 store 不冲突
- 沿用 Phase 2H 测试边界：不绑定 LangGraph 节点顺序、prompt 逐字内容、service helper 调用关系

验收：阶段 A/B 测试在 graph 路径下全绿；live walkthrough 与阶段 B 对齐。

**与暂不做的边界**

- 不引入 Rasa / BAML / Instructor（schema 稳定后再考虑）
- 不改前端 API、SSE 协议、卡片 payload、数据库表
- 不在 Master 里做 belief 提交决策；Master 只生成回复 + `user_intent` 分类
- 不让 Coaching Policy 调 LLM；Policy 是 deterministic
- 不为 `onboarding_meta` 老格式做 legacy migration；项目未上线，缺失字段降级为空即可

#### 完工标准

- **工程硬**：onboarding / 日常练习 / 候选采纳三条链路有端到端可重放回归，且 CI 必跑。
- **体验硬**：四组转折点评分卡上线，每组达到首批基线确定的阈值。

phase4 完工后进入 MVP2 后续方向（详见下方 MVP2 迭代总表）。

## MVP 阶段性完成标准（已达成）

Phase 3A + Phase 3B 完成后，本项目可以视为 **408 学习 Agent 的计划策略闭环 MVP 阶段性完成**。

> 截至 2026-04-27，Phase 3A 与 Phase 3B 均已落地并通过端到端冒烟验证，本项目计划策略闭环 MVP 已达阶段性封板。下一站进入 Phase 4（闭环做硬），详见后文。

这里的“完成”不是最终产品完成，也不是通用考试 Agent 底座完成，而是表示 408 MVP 已经具备一个学习 Agent 应有的核心闭环：

```text
用户学习
→ 系统观察结果
→ 发现问题或机会
→ 生成计划调整建议
→ Agent 理解这些建议
→ 在合适时机解释或提醒
→ 用户确认
→ 计划发生变化
→ 后续练习 / 复习按新计划执行
```

阶段性完成时，产品应满足以下标准：

1. Agent 能看懂学习状态：不只是知道用户做了几道题，还能识别低分、错题积压、连续薄弱和计划负荷过重。
2. Agent 能提出计划调整：包括复习建议、聚合复习建议和减负建议。
3. Agent 不越权：所有会改变计划的动作，都必须由用户确认。
4. Agent 能解释为什么：候选建议要面向学习事实解释来源，而不是暴露系统内部机制。
5. Agent 能把建议接进对话：当用户讨论明天安排、下一步、复盘或压力时，Agent 能自然引用待确认建议。
6. 卡片和对话形成闭环：候选中心、日报、下一任务推荐和计划卡不再是孤岛。

达到这个标准后，可以把当前阶段作为第一版 408 Agent MVP 的封版点。之后的工作进入产品打磨与泛化储备：更强 onboarding、更真实的 408 内容覆盖、更细的知识点诊断、更好的讲解卡、更长周期计划、更高质量 E2E 测试，以及未来向通用考试学习 Agent 底座演进。

## MVP2 迭代总表

Phase 3A + Phase 3B 完成后，LangGraph 仍然需要继续优化，但它不再是第一版 MVP 封版的阻塞项。MVP2 的产品目标从“让 Agent 像 Agent”转为“让 Agent 像一个更好的学习教练”。

从 MVP2 开始，本文档是后续迭代的唯一产品参考文档。任何新增方向、优先级调整、阶段完成、范围变更，都必须先更新本节；每完成一项，也必须在本表更新状态和完成说明。不要在散落文档、聊天记录或临时计划里维护另一个版本。

状态约定：

- `未开始`：方向已确认，但还没有进入实现。
- `进行中`：已经进入当前迭代。
- `已完成`：达到本表验收口径，并已更新完成说明。
- `暂缓`：方向仍有效，但当前阶段不做。

| 优先级 | 方向 | 状态 | 产品目标 | 验收口径 | 完成说明 |
| --- | --- | --- | --- | --- | --- |
| P0 | 408 内容覆盖与质量 | 未开始 | 让用户相信这个 Agent 真能服务 408 备考，而不是只会调度流程 | 四科核心知识点、题目、解析和讲解材料能支撑真实复习；高频考点和易错点有稳定内容基础 | - |
| P0 | 知识点诊断更细 | 未开始 | Agent 能看出用户具体卡在哪里，而不是只知道“低分” | 能区分知识点薄弱、题型薄弱、概念错、审题错、计算错、会但不稳等问题 | - |
| P0 | 讲解卡升级 | 未开始 | 讲解从“给解释”升级为“针对这个用户讲” | 讲解能结合错因、历史薄弱点和当前题目上下文，并自然衔接巩固练习 | - |
| P1 | 周计划 / 阶段计划 | 未开始 | 从今天 / 明天闭环扩展到一周、一个阶段和冲刺期节奏 | 能支持周计划、阶段复盘、补进度、减负和临近考试策略 | - |
| P1 | 教练人格打磨 | 未开始 | 温和、陪练、自适应不只是文案差异，而是影响行为策略 | 提醒频率、坚持程度、减负建议、鼓励方式能随用户偏好和反馈变化 | - |
| P1 | 复盘体系升级 | 未开始 | 日报之外，形成周报和阶段复盘能力 | 复盘不只总结做了什么，还能指出接下来最该改变什么 | - |
| P2 | 卡片体验打磨 | 未开始 | 候选中心、计划卡、总结卡、讲解卡之间更顺 | 用户能理解每张卡为什么出现、下一步该做什么，减少“卡片很多但不知道先看哪个”的感觉 | Phase 4 主目标之一：评分卡覆盖 Summary 后接话 / 候选交互 / 讲解后接续 / 首句&Onboarding 四组转折点 |
| P2 | 错题与复习体验升级 | 未开始 | 错题从列表变成复习节奏资产 | 能区分到期复习、聚合复习、考前回看、反复错题，并反馈复习后是否变好 | - |
| P2 | 真实使用质量 | 未开始 | 关键链路稳定，不靠手测兜底 | 登录、onboarding、练习、复盘、候选、采纳、复习等主链路有稳定回归护栏 | Phase 4 主目标之一：onboarding / 日常练习 / 候选采纳三条主链路 E2E 可重放回归并接入 CI |
| P3 | 通用考试底座泛化 | 未开始 | 408 跑顺后，再抽象考试配置、知识点结构、题型策略和复习节奏 | 能为其他考试复用底座能力，但不提前包装成多考试产品 | - |

MVP2 的优先级原则：

```text
先保证学得准
再保证讲得懂
再保证陪得久
最后再考虑泛化
```

MVP2 不应优先做大规模重构，而应围绕真实学习体验持续打磨：让 Agent 更会把握时机、更懂用户状态、更能解释取舍，并且在复杂情况里保持稳定。

## 暂不做

- 不恢复选科页、传统模考页、专项训练页、错题中心页。
- 不把多考试能力包装成当前产品卖点。
- 不为旧 URL 和旧前端状态做兼容。
- 不自动采纳计划调整候选。
- 主动提醒走硬模板拼接不调 LLM——保留"凭空诊断"红线在主动场景同样生效。
- phase4 不固化卡片跳转和 Agent 回复顺序——卡片驱动是模型领地（card-system 北极星）。phase4 用评分卡保护体验，不用前端 if-else 锁路径。
- phase4 不做 22:30 兜底日报与复盘叙事质量保护，留 phase5。
- phase4 不做内容 / 诊断 / 讲解升级，留 MVP2 P0；不做周计划 / 教练人格 / 复盘升级，留 MVP2 P1。
