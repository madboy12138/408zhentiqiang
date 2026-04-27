# 学习计划 · 领域规则

> 本文件是 `apps/agent/app/services/plan/` 模块的**领域规则**来源,经过产品 Q&A 多轮敲定。
> 起草日:2026-04-25(Q&A 完成)
> 状态:已敲定,可进入实现
> 关联:[cutover_plan.md](cutover_plan.md) · [agent_runtime_rebuild_plan.md](agent_runtime_rebuild_plan.md)

---

## 实现状态索引

状态口径:

- `[已实现]`: 已有代码路径和测试覆盖,可按当前实现理解。
- `[部分实现]`: 主路径已落地,但文档中的部分边界、自动化或产品流仍未完整串联。
- `[预留]`: 文档明确写给后续迭代,当前不应按已实现理解。
- `[架构方向]`: 已确认为后续 Runtime v2 / plan 策略层设计,当前仅作为架构约束。
- `[参考]`: 背景、附录、历史决策或经验列表,不直接对应实现完成度。

| 章节 | 状态 | 当前判断 |
|---|---|---|
| §0.1-§0.4 架构定位 / Agent-decides | `[已实现]` | plan 旧路径改造、conversational onboarding、Agent-decides 产品原则已进入实现主线。 |
| §0.5 Plan 策略层 | `[架构方向]` | `PlanContext` / `PlanPolicy` 尚未成为独立 runtime v2 节点或 service。 |
| §0.6 每日结果回流 | `[架构方向]` | 当前已有 `LearningActivity` / `PlanTask` / `UserKnowledgeState` / `DailyRetrospective` 分散回流,但没有统一 `DailyPlanOutcome`。 |
| §1 备考阶段划分 | `[已实现]` | `plan/phases.py`、`plan/arc.py` 已落地阶段、距考天数、自然周窗口。 |
| §2 阶段重点与任务配比 | `[已实现]` | 阶段配比、冷启动配比、学习模式 / 主攻科已进入规则与 prompt。 |
| §3.1-§3.5 周任务生成 | `[已实现]` | 周任务、自然周、任务数/时长、知识点来源、rollover/adopt 主路径已落地。 |
| §3.6 月主题 | `[预留]` | `month_theme` 仅为字段/展示预留,当前不生成。 |
| §4 任务状态与未完成处理 | `[已实现]` | `PlanTask.status`、auto-done、PlanCard task status、rollover decision 主路径已落地。 |
| §5 再规划触发 | `[部分实现]` | weekly autopilot、manual regenerate、关闭 autopilot 已落地; N=3/N=7 无活动重排与完整 proactive 策略仍未按文档串联。 |
| §6 失败与降级 | `[部分实现]` | pending generation、异步重试、错误落库已落地; `template_plan` / `demo_plan` 的完整用户选择流和 onboarding 30 分钟降级流仍未完整串联。 |
| §7 领域状态映射 | `[部分实现]` | 自评、诊断、mastery 已进入 plan context / prompt; 部分加权细则仍主要靠 prompt 约束,不是全部确定性规则。 |
| §8 Onboarding 流程改造 | `[已实现]` | slot 收集、删除非 408 chip、学习模式 + 主攻科、exam_year 已落地到 onboarding FSM。 |
| §9 跨模块落地清单 | `[参考]` | 对应 Phase A-G 的实施清单与拆分记录; 以实际代码和实施报告为准。 |
| §10 规则层 vs Prompt 层分工 | `[部分实现]` | 7 个 plan dialog hooks 已落地; 部分未来 prompt 场景仍是设计约束。 |
| §11 题库与 mock_exam 集成 | `[部分实现]` | `mock_exam_year`、schema、bridge、auto-done 主路径已落地; 未来题库扩容和部分前端/资源策略仍按预留处理。 |
| 附录 | `[参考]` | 历史硬编码、关键决策与经验点列表,不代表全部已有代码实现。 |

---

## 0. 本次 patch 的架构定位

### 0.1 改造旧路径,不接 Agent Runtime v2

`config.py:69` 有 `agent_runtime_v2_enabled` flag,`agent_runtime_rebuild_plan.md` 描述的 LangGraph + Pydantic AI 是未来架构。**本次 patch 改造旧路径**(`plan_service.py` → `plan/orchestrator.py`),v2 集成跟随 cutover_plan.md 的下一阶段一起做。

理由:plan 模块的领域规则、稳性、长期规划这些是产品价值,先把领域立起来;架构升级是工程优化,跟产品价值正交,后做不影响。

### 0.2 与 rebuild plan 的概念映射

`agent_runtime_rebuild_plan.md` 描述 `PlanGenerator(mode: long_term / mid_term / today)`。本文档的概念与之对应:

| rebuild plan 概念 | 本文档对应位置 | 实现 |
|---|---|---|
| `long_term` | §1 阶段 + 距考天数 | 规则算,无 LLM |
| `mid_term` | §3 周任务(本次主力) | LLM 生成 |
| `today` | §3.1 今日视图 | 前端从本周 filter |

后续 v2 接入时不再需要重新设计这三层,本次的产物即对应 mode。

### 0.3 规则层 vs Prompt 层的分工(关键政策)

不是所有决策都该写死规则。区分线:

- **规则层(本文档)**:系统状态、定时器、状态机转换、超时阈值、schema 约束 —— 需要确定性、可预测、跨用户一致
- **Prompt 层(LLM)**:对话内容、措辞、时机判断、用户意图理解 —— 非确定性更像 Agent

详见 §10。

### 0.4 Agent-decides 原则(产品宪法)

**用户的备考身份(考什么、考几场、什么模式、什么节奏),由 Agent 根据对话上下文判断和确定,不通过 UI 切换/选择按钮让用户主动操作**。

这是贯穿本文档的最高产品原则,跟"AI Agent 是主角"(§6.1)同等地位。具体落地散见多节:

| 场景 | 体现 | 位置 |
|---|---|---|
| 不问考试类型 | onboarding 删 6 个考试 chip,默认 408 | §8.2 |
| 不让切换考试 | PlanCard 无"切换考试"按钮,Agent 已决定 | §3.1 |
| 不做 autopilot 开关 UI | 关闭走对话,识别用户意图 | §5.3 / §10.2.3 |
| 不分步选学习模式 | onboarding 合并 1 个问题 + 自然语言推断 | §8.4 |
| 考期变更靠对话 | 用户改考期 / 重排,Agent 主导 | §10.2.1 |
| 主攻科切换 | Agent 主动建议 + 用户确认,不做切换列表 | §2.3 / §10.2.6 |

**反面教材**:Settings 页面里堆一堆开关("自动规划 [开/关]"、"考试类型 [下拉]"、"学习模式 [单选]"...)。这是 SaaS 产品做法,不是 Agent 产品做法。

**未来的多场次扩展(政治/英语/数学/专业课)**:仍然遵循这条原则——不让用户勾选"我考什么",而是 Agent 通过对话识别学硕/专硕、数一/数二、英一/英二等组合,自动配齐多场 plan。

### 0.5 Plan 作为学习策略层,不是全局巨型控制器

Plan 模块应深度参与 Agent 的学习决策,但职责边界必须清楚:

- **LangGraph / Runtime 负责流程编排**:这次输入走聊天、出卡、延迟、持久化,还是进入某个专门子流程。
- **Plan 负责学习策略判断**:当前目标是什么、今日优先做什么、为什么现在做、是否该补做、是否该降负荷、是否该复盘薄弱点。
- **Domain generator 负责具体卡片生成**:`question_card`、`concept_explanation_card`、`wrong_book_card`、`daily_retrospective` 等仍由各自领域生成器产出 payload,但输入必须带 plan context 或明确说明本次与 plan 无关。

因此,不是"所有卡片都由 plan 生成",而是"所有学习相关卡片都应被 plan-aware 的策略层影响"。Plan 是学习控制层,不是取代 LangGraph 的总入口,也不是把所有 service 都塞进 `plan/orchestrator.py`。

Runtime v2 接入时建议新增两个显式抽象:

| 抽象 | 职责 | 禁止 |
|---|---|---|
| `PlanContext` | 统一加载 active plan、今日任务、逾期 / rollover、薄弱点、考试阶段、可用时间、最近执行结果 | 不做决策,只提供可信上下文 |
| `PlanPolicy` | 基于 `PlanContext` 给出 next best action、优先级、负荷调整、是否需要复盘 / 练习 / 讲解 / 重排 | 不直接生成卡片 payload,不直接写 DB |

推荐 Runtime v2 流程:

```text
user/system event
  -> LangGraph router
  -> PlanContext
  -> PlanPolicy
  -> domain generator / conversation
  -> guard
  -> persist
```

### 0.6 每日执行结果必须反向影响后续决策

Plan 不应只是静态周计划表。每天的执行结果必须沉淀为可读信号,并在下一次 `PlanContext` / `PlanPolicy` 决策时被读取。

当前系统已经有分散回流:

- `LearningActivity` 记录练习、复习、诊断、采纳计划等行为。
- `PlanTask.completed_at / manual_completed_at / skipped_at / rolled_over` 记录任务执行状态。
- `UserKnowledgeState` 记录 point 级 mastery 变化。
- `DailyRetrospective` 汇总当天活动、错题变化与用户反思。
- rollover 机制会把未完成任务带入后续计划。

但这些信号目前仍是分散使用,未来应收敛成统一的每日结果摘要,建议命名为 `DailyPlanOutcome`。它不是新卡片,而是 plan 策略层的决策记忆。

```json
{
  "date": "2026-04-26",
  "planned_minutes": 90,
  "actual_minutes": 62,
  "completed_tasks": 3,
  "missed_tasks": 2,
  "weak_points_changed": ["os.process", "ds.tree"],
  "user_reflection": "今天操作系统卡住了",
  "adherence_score": 0.68,
  "next_day_bias": {
    "prefer_review": true,
    "reduce_new_content": true,
    "rollover_task_ids": ["..."]
  }
}
```

闭环定义:

```text
PlanContext
  -> PlanPolicy 决策
  -> LangGraph 执行
  -> LearningActivity / PlanTask / mastery / retrospective 记录结果
  -> DailyPlanOutcome 聚合
  -> 下一次 PlanContext 读取
```

后续决策至少应读取这些信号:

- 昨日 / 近 3 日任务完成率,连续低完成度时降低任务量或优先处理 rollover。
- 实际学习时长 vs 计划时长,长期偏低时调整 `daily_minutes_*` 或生成澄清对话。
- 新增错题与 mastery 下降点,优先生成 review / concept explanation / targeted practice。
- 用户反思文本中的显式偏好,例如"太难""太多""想先学 OS"。
- 卡片忽略 / 跳过行为,用于降低同类主动推送频率。

---

## 1. 备考阶段划分

**目的**:让 plan 生成和 plan_card 展示告诉用户"你现在位于整个备考周期的哪一段,本阶段重点是什么"。

### 1.1 阶段定义

采用标准三阶段:**基础期 → 强化期 → 冲刺期**。

- 真题练习穿插在强化期和冲刺期内,不单独成段。
- 冲刺期内主流模拟卷集中上市,用户会买来做——Agent 未来可在冲刺期主动提示"建议本周开始做模拟卷"(功能,非规则,留作扩展)。

### 1.2 阶段切换触发(按距考天数反推)

| 阶段 | 距考天数 |
|---|---|
| 基础期 | > 180 天 |
| 强化期 | 60 – 180 天 |
| 冲刺期 | < 60 天 |

**晚起步用户**(例如 11 月才开始、距考 48 天)直接按距考天数落到对应阶段,**不做补基础**。

#### 跨周阶段分界处理

用户可能在周中跨过分界(例:周三距考从 181 → 180,从基础期变强化期)。规则:

- **当前周保持原阶段配比不变**(避免周中重排扰民)
- **下周生成时按新阶段算**
- 阶段切换的提示对话由 Prompt 层处理(详 §10),Agent 在用户首次打开时主动告知"本周你跨进了强化期,下周计划会按新阶段调整"

### 1.3 考试日期来源

**从 onboarding 对话中抽取**:
- 用户在 onboarding 明确说出年份(例"我要准备 2026 考研"),系统解析为 `2026-12-19`(当届 408 标准日期)
- 考试日期存到 `user_profile.exam_year`,不再走 `config.py` 的硬编码默认值
- 用户没说年份时,LLM 在 conversational onboarding 中追问(详 §8)
- **用户后来想改**:由 Prompt 层处理(详 §10),Agent 识别意图、确认更改、判断是否需要重排——本文档不写硬规则

**`exam_year` → `exam_date` 转换 lookup**:
- 历年 408 考试日期相对稳定(12 月第 3 个周末),但每年具体到哪一天有差异
- 实现:新增 `apps/agent/app/data/exam_dates_408.json`,内容形如 `[{"year": 2026, "date": "2026-12-19"}, {"year": 2027, "date": "2027-12-25"}, ...]`,由开发者每年开学前更新一次
- 加载器放 `plan/arc.py:get_exam_date(year)`,缺失年份时 fallback 到"该年 12 月第 3 个周日"作为兜底估算 + 上报告警

### 1.4 规则 vs LLM 决策空间

规则分**硬规则**和**软指引**两档:

**🔴 硬规则**(LLM 和用户都不能覆盖):
- 距考天数(客观事实)
- 当前阶段(由 §1.2 算出)
- 每日学习时长上限(来自 `user_profile.daily_minutes_*`,未设置时退到 `config` 默认值)
- 任务数量范围、任务时长范围(schema)
- 四科范围限定为 DS / CO / OS / CN
- **practice / mock_exam 任务的题目来源 = 产品内置题库**(`Question` 表),LLM 不直接产出题目,只指定 `point_ids` 和 `task_type`(详见 §11)

**🟡 软指引**(LLM 可以偏移,用户明确意愿可以覆盖):
- 各阶段任务类型配比
- 四科权重(默认按学习模式 + 薄弱度)
- 具体知识点挑选
- narrative 措辞

**冲突处理**:当用户意愿与阶段软指引严重不一致时,Agent 应先提示风险并请求确认,确认后按用户意愿生成,并在 `rationale` 中说明妥协。硬规则始终不可跨越。

---

## 2. 各阶段重点与任务配比

**目的**:让 LLM 在生成周任务时知道这个阶段偏讲解还是偏练习、四科怎么分配、哪些资源能用哪些不能用。

### 2.1 各阶段主线

- **基础期**:过一遍所有知识点,建立基础框架。lecture 为主,practice 巩固,review 极少
- **强化期**:真题 + 难点深挖 + 错题回炉。practice 为主,review 开始上量
- **冲刺期**:错题回炉 + 模拟卷节奏 + 查漏补缺。review 占大头,模拟卷压次,讲解仅用于难点查漏

### 2.2 task_type 默认配比(软指引)

**task_type 枚举扩展**:在现有 `lecture / practice / review / diagnostic` 基础上**新增 `mock_exam`**(项目其他地方已用,见 `glossary.md`"MockExamCard 预留")。

#### 标准配比

| 阶段 | lecture | practice | review | mock_exam | diagnostic |
|---|---:|---:|---:|---:|---:|
| 基础期 | 60% | 30% | 10% | 0% | 0% |
| 强化期 | 20% | 50% | 25% | 5% | 0% |
| 冲刺期 | 10% | 20% | 50% | 20% | 0% |

#### 基础期"冷启动"特例(进入计划后前 14 天)

刚开始基础期的用户没有错题积累、跨科 review 也没东西可 review。前 14 天配比改为:

| 阶段 | lecture | practice | review |
|---|---:|---:|---:|
| 基础期前 14 天 | 70% | 30% | 0% |

第 15 天起切回标准配比。

> **说明**:`mock_exam` 任务的题目来源(题库筛题机制、年份选择、`mock_exam_year` schema 字段、narrative 写法约束、未来扩容方向、落地动作)集中放在 §11 题库与 mock_exam 集成,本节不重复。

### 2.3 学习模式 + 四科权重(软指引)

**核心维度**:用户的学习模式分两类——**顺序(sequential)** 和 **并行(parallel)**。

#### 默认模式

| 阶段 | 默认模式 | 理由 |
|---|---|---|
| 基础期 | 顺序 | 零基础用户从头啃一门一门最有效率 |
| 强化期 | 并行 | 真题阶段四门都要动起来 |
| 冲刺期 | 并行 | 错题+模拟卷本来就跨科 |

用户可以在 onboarding 或对话中覆盖默认。

#### 顺序模式(sequential)

用户(或系统推荐)声明当前**主攻科**,其他三科作"维持科"。

| 角色 | 权重 | 任务类型倾向 |
|---|---|---|
| 主攻科(如 DS) | 60-70% | lecture 为主 + practice 巩固 |
| 维持科(其他 3 科,共 30-40%,各 10-13%) | 浮动 | **主要是"穿插复习"防止学一门丢一门** + 少量浅尝未学内容 |

**维持科 review 触发条件**:
- 该科至少完成过 1 个 lecture 任务
- 距上次该科活动 ≥ 7 天
- 否则该科不分配 review,任务挪给其他维持科

**主攻科切换时机**(全部走对话,不暴露 plan_card 上的切换按钮——遵循 §0.4 Agent-decides 原则):
- 用户主动跟 Agent 说"我想开始学 CO 了" → Agent 确认后系统切换
- 系统检测主攻科 lecture 任务 done 率 > 80% → 由 Prompt 层主动询问"DS 基础章节已覆盖 80%,要切到下一门吗?"
- **备份触发**:主攻科启动 ≥ 4 周仍未达 80% done 率,系统强制让 Agent 询问一次("DS 已经学了 4 周,是不是该考虑切到下一门了?或者你想继续?")—— 防止 lecture 手动 done 率虚低导致永远不切

#### 并行模式(parallel)

按薄弱度加权 + 限幅:

```
基础权重:每科 25%
自评 level 调整:
  none          / 零基础         → +10%
  basic         / 学过忘差不多    → +5%
  intermediate  / 有点基础        → 0%
  advanced      / 比较熟          → -5%
加权后 normalize 到 100%,再 clip 到 [15%, 40%]
```

**数据来源优先级**:
1. 有 8 题诊断 → 用诊断
2. 无诊断、有自评 → 用自评
3. 都没有 → 每科 25% 均匀

**限幅理由**:考研木桶原理,最强科保持手感,最弱科不挤垮其他科。

#### 学习模式 vs Point 优先级:谁优先

**科目权重赢**。先按学习模式 + 权重决定每科有多少任务,再在每科内按 §3.4 选具体 point。

举例:用户 CO 权重 35%,但 CO 没诊断也没 mastery 数据 → CO 仍排 35% 任务,从大纲按章节兜底选 point;不会因为"没数据信号"就把任务让给其他科。

---

## 3. 周任务生成规则(生成单位:1 周)

**重要决策**:plan 生成的原子单位是**1 周(7 天)**,不是 14 天。

### 3.1 时间层次(用户看到的结构)

```
[ExamWorkspaceCard compact:"408 计算机学科专业基础"]    ← 已实现(commit cbabe62)
距考研 N 天 · 当前阶段 · 学习模式                       ← long_term(规则算,本 patch 实现)
    ├── 本月主题(如"4月:完成 DS 一轮")                ← 字段预留,本 patch 不生成
    ├── 本周任务(7 天,LLM 生成的主力)                 ← mid_term(本 patch 核心)
    └── 今日视图(从本周 filter)                        ← today(前端展示)
```

#### 与 ExamWorkspaceCard 的衔接

PlanCard.vue 已读取 `payload.exam_code`(或 `task.exam_code`)在卡片顶部以 compact variant 展示考试上下文(commit `cbabe62` + 后续优化)。本次 patch 需要保证:

- `plan_task` 模型新增 `exam_code: str` 字段,默认 `'408'`(Alembic 迁移)
- `study_plan.generation_context_json` 增加 `exam_code` 字段
- `PlanGenerator` 在生成 plan_card 时把 `exam_code` 注入 `payload`
- 当前所有用户的 plan 默认 `exam_code='408'`,future 多考试时再扩展 onboarding 选考试 + 该字段动态化

**PlanCard 内的考试卡片为纯展示,无切换按钮**(`<ExamWorkspaceCard :show-primary="false" />`)。

#### 产品原则:考试由 Agent 决定,不暴露用户切换入口

> **用户考什么、考几场,由 Agent 根据上下文(对话、目标、计划)自行判断,不通过 UI 切换按钮让用户主动选**。这是 Agent-native 体验的延伸,跟 §8.2 删除"选考试类型 chip" 同源。

具体含义:

- **当前(单一 408)**:`exam_code` 默认 `'408'`,Agent 在 onboarding 对话里隐式确认("我帮你规划 408 备考"),用户不需选择
- **未来(多场次)**:完整考研一般是 4 场(政治 + 英语一/二 + 数学一/二/三 + 408 专业课)。Agent 通过对话识别用户具体方向(学硕/专硕、数一/二/三、英一/二),自动配齐 4 场 plan。**仍然不让用户在 UI 上勾选**,而是 Agent 通过对话锁定
- **`ExamSelectionView` 这个独立选择页的角色**:在产品 Agent-化彻底落地前,作为"练习场景下选哪门考试题练习"的入口保留(纯练习用,跟 plan 模块解耦);终极形态下它也应被 Agent 对话取代,但**不在本次 patch scope**

这条原则统一了几个看似分散的设计决策:

| 场景 | 表现 | 体现的原则 |
|---|---|---|
| onboarding 删 6 个考试 chip(§8.2) | 默认 408,不问 | Agent 决定 |
| PlanCard 无"切换考试"按钮(本节) | 纯展示考试上下文 | Agent 决定 |
| 关闭 autopilot 走对话(§5.3) | 不做 settings UI | Agent 决定 |
| 学习模式合并询问(§8.4) | 用对话推断,不分步选 | Agent 决定 |

### 3.2 任务数与时长

#### 周级数量

- 一周共 **7–12 个任务**(schema:`tasks: 5–14`,LLM 目标 7–10)
- 每天 **0–4 个任务**(0 代表休息日,允许但需 LLM 理由说明;4 是上限)

#### 小周 review 至少 1 个的硬规则

- 一周任务数 ≤ 10 时,**非冷启动期** review 至少 1 个(防止取整后 review = 0,失去"穿插复习"意图)
- 冷启动期(基础期前 14 天)review 必为 0(规则在前)

#### 单任务时长(按 task_type 分上限)

| task_type | estimated_minutes 范围 |
|---|---|
| lecture | 20 – 120 |
| practice | 20 – 120 |
| review | 20 – 120 |
| diagnostic | 20 – 120 |
| **mock_exam** | **20 – 180**(允许整卷 3 小时) |

#### 每日可用时长来源(onboarding 收集)

通过 conversational onboarding(详 §8)收集,存到 `user_profile.daily_minutes_weekday / weekend`。统一分四档(对齐 §8.5 chip):

| 用户身份 | weekday / weekend min |
|---|---|
| 在校上课只挤时间 | 30 / 60 |
| 课业较多 / 边工作边备考 | 120 / 240 |
| 全职考研(默认推荐) | 240 / 360 |
| 二战脱产 | 360 / 480 |

未设置时回退到 `config.default_daily_minutes_weekday=60` / `weekend=120`。

#### 首周天数过短的过渡处理

按决策 1B,首周对齐自然周:

- **首周剩余 ≤ 3 天**(用户周五/周六/周日注册):**不为本周生成 plan**,跳到下周一开始。本周用 Prompt 层主导的"过渡引导"(详 §10),Agent 自然语言告诉用户"本周剩 X 天先做诊断 / 看错题本熟悉系统,正式计划下周一开始"。**不写死过渡卡片文案,LLM 按上下文自然生成**
- **首周剩余 4-7 天**(周一到周四注册):正常生成"今天到本周日"的短周计划,**任务数下限按"剩余天数 × 1"动态算**

**短周下限的实现路径**:Pydantic schema 仍保留通用下限 5(覆盖完整周),但 plan 编排层(`plan/orchestrator.py`)在调用 LLM 前根据剩余天数算实际 `min_tasks = days_remaining`,把这个数字写进 prompt 让 LLM 遵守;LLM 输出后,在 `GeneratedPlan.model_validate` 之外再做一次 application-level 校验(`plan/llm.py:_validate_short_week`),低于动态下限就走修补重试。schema 不能直接动态化,但可以分两步:静态 schema 兜底 + application 校验微调。

### 3.3 一天的任务结构

允许一天混多个 task_type。例:周一 "DS 链表讲解 60min" + "CO 数制练习 30min"。

**附加约束(防止 LLM 抽风):**
- 一天内同一 section 最多 2 个任务(schema 校验)
- 一天内同一 task_type 最多 3 个任务(schema 校验)
- 一天总时长不超过 `min(当日可用时长 × 1.3, 480 min)`

### 3.4 知识点选择来源

**已存在基础设施**:
- `apps/agent/app/data/syllabus_408.json`:56 个知识点(DS/CO/OS/CN + 章节)
- `apps/agent/app/services/syllabus_service.py`:加载 + 校验 + 查询
- `Question.point_ids`:每道题挂 point
- `UserKnowledgeState`:按 point 的掌握度累积

#### 选择优先级

1. **诊断 by_point**:做错的 point 优先(权重 × 2)
2. **mastery 低分**:`mastery_score < 0.5` 的 point 次优先(权重 × 1.5)
3. **大纲兜底**:从 `valid_point_ids()` 选未被前两档命中的 point(权重 × 1)

#### 大纲兜底子排序——按考频优先

408 各 point 有考频差异。基础期早期(没诊断没 mastery)走兜底时,按以下顺序:

1. **高频 point 优先**(prompt 中提示 LLM 经验列表,详见附录 C)
2. 章节顺序作为次序
3. 同优先级在不同 section 间均衡,避免一周全是某科

**未来扩展**:`syllabus_408.json` 增加 `frequency: "high" / "medium" / "low"` 字段,数据驱动而非 prompt 经验。

#### 硬约束

- LLM 输出的每个 `point_ids` 元素必须属于 `valid_point_ids()`(56 个之一),否则 schema_violation
- 单任务 `point_ids` 长度 `0–5`(0 仅限 `mock_exam` 整卷任务,且 `mock_exam_year` 必填——详 §11.2;其他类型 `point_ids ≥ 1`)

### 3.5 自动再规划与用户决策空间

#### 周日 22:00 自动生成下周

- 北京时间(UTC+8)定时任务为每位 autopilot 用户生成下周 plan
- **同时把本周仍 pending 的任务一并放入下周补做候选**(避免"本周还没结算就给下周")

#### Rollover 触发规则

跨日的 pending 任务自动标 `rolled_over` + 弹补做决策(详 §4.2)。**触发时机分两种**:

| 触发场景 | 触发条件 | 呈现内容 |
|---|---|---|
| **跨周触发**(周一首次打开) | 上周存在 pending 任务 | "上周整周漏 X 项" |
| **同周触发**(周二-周日) | 昨天有 pending 任务 | "昨天漏 X 项" |

确保用户每个时段看到的"漏做提示"颗粒度合理:周一看一周总览,周内看昨日。

#### 用户决策空间(首次 / 非 autopilot 状态)

| 用户动作 | 系统反应 |
|---|---|
| 一键采纳 | draft → active |
| 查看并微调 | inline 编辑 draft,保存后采纳 |
| 跳过本周 | active 计划延期,draft 归档 |
| 重新生成(可带偏好) | 丢弃 draft,按新偏好生成 |

#### 用户决策空间(autopilot 状态)

进入 autopilot 后(详 §5.3),周日生成的下周 plan **自动激活,无需 adopt**。但保留入口:

| 用户动作 | 系统反应 |
|---|---|
| 调整本周任务(增删改) | 直接修改 active plan |
| 跳过本周 | active plan 任务全部 → skipped,Prompt 层询问"要重新生成?" |
| 重新生成本周 | 丢弃当前 active,生成新 draft 等 adopt |
| 关闭 autopilot | 详 §5.3 |

### 3.6 月主题(预留,本次 patch 不生成)

- `study_plan.generation_context_json` 预留 `month_theme: str | null`
- plan_card 第二行为 month_theme 留位置,值为空时不显示
- 下一轮迭代再决定是纯规则模板还是轻量 LLM 生成

---

## 4. 任务状态与未完成处理

### 4.1 任务状态枚举

```
pending          ← 生成后默认
  │
  ├─→ in_progress  (仅对有"练习页"的任务类型)
  │     │
  │     ├─→ done (manual)  (用户手动打勾)
  │     ├─→ done (auto)    (系统检测到完成证据)
  │     └─→ skipped        (用户主动跳过)
  │
  └─→ rolled_over   (跨日未做,次日系统询问)
```

#### `in_progress` 触发条件

- `practice` / `review` / `mock_exam` / `diagnostic`:用户进入对应练习/复习页面
- **`lecture` 跳过 `in_progress`**:看视频 / 教程没有客观信号,直接 `pending → done(manual)` / `skipped`

#### `done` 的两种判定(混合)

| 任务类型 | auto-done 触发条件 |
|---|---|
| `practice` | 关联题目全部提交即可(**不看分数**) |
| `review` | 错题本中关联错题全部重答一轮 |
| `mock_exam` | 整卷提交(不看分数) |
| `lecture` | ❌ 无自动判定,只能 manual done |
| `diagnostic` | 完整提交 |

**关于"分数低想重做"**:用户做完即标 `done(auto)`,这是状态机硬规则。**Prompt 层负责"主动建议重做"**——`LearningActivity` 写入时若正确率低,Agent 在消息流主动开口"今天对了 3/8 题,要重做或加进错题本吗?"(详 §10)。

#### AI 协助打勾(Agent "主动感知"价值)

- 对话中用户说"今天 DS 链表我看完了"等,Agent 触发 intent 检测,主动询问"要帮你把今天的 DS 链表讲解任务标记为完成吗?"
- `LearningActivity` 写入时(如练习提交)同步检查是否命中某个 pending 任务的 auto-done 条件,命中则自动 `done (auto)` + 消息流 inline 提示"已自动标记今日 DS 链表练习为完成"

#### 状态转换硬规则

- `done` / `skipped` 一旦设定不可回退为 `pending`(可通过"编辑任务"重新拆分出新 pending)
- `rolled_over` 是过渡态:次日用户确认后必然流向 `done` / `skipped` / 新 `pending`

### 4.2 未完成任务的流转(整合进 PlanCard,不另起卡)

**触发点**:按 §3.5 的 Rollover 触发规则——跨周看上周整周,周内看昨天。

**展示**:**集成在 PlanCard 顶部**(不另起新卡),用红色角标 / 醒目样式:

```
[卡片顶部]  ⚠ 上周漏了 5 项 / 昨天漏了 2 项  [处理 →]

· DS 链表讲解 60min
· CO 数制练习 30min

[ 补做到今天 ]  [ 挪到下周 ]  [ 跳过 ]  [ 我来手动处理 ]
```

**四种选项的实际动作**:
- **补做到今天**:任务 `date` 更新为今天,状态回 `pending`,挤进今日列表
- **挪到下周**:任务 `date` 更新到下周对应位置,状态 `pending`(下周 draft 已生成则进待采纳)
- **跳过**:`rolled_over → skipped`,不再出现
- **我来手动处理**:保持 `rolled_over`,用户逐个操作

---

## 5. 再规划触发

### 5.1 自动再规划的条件

**常规周级再规划**(主路径):周日 22:00(北京时间)定时任务为每位 autopilot 用户生成下周 draft plan,详 §3.5。

**连续无活动触发**(下一轮 proactive 实现):
- **N=3 个自然日连续无 LearningActivity / 无任务完成**:推送温和提醒"已经 3 天了,需要调整节奏吗?可以缩小本周任务",给"调整本周""不用管,我会跟上"两个按钮
- **N=7 个自然日连续无活动**:触发"整周重置"——本周未完成任务标 `skipped`,弹卡片"本周基本错过了,要重新规划下周?",选项"重新规划下周""把本周任务顺延一周""暂停计划"

**阶段切换主动询问时长**(下一轮 proactive 实现,本次定规则):
- 用户跨过 180 / 60 天界限时(`days_until_exam` 从 ≥180 降到 <180,或 ≥60 降到 <60),由 Prompt 层主导对话(详 §10),Agent 自己说"你已经进入强化期,距考还有 180 天。强化期一般每天需要 4-6 小时学习,你现在的 [基础期每天 2 小时] 还能保持吗?要调高吗?"
- 用户回答后更新 `user_profile.daily_minutes_*`

**本次 patch scope 内**:
- 阈值和触发条件定义(上面)
- 数据端的检测逻辑(`LearningActivity` 最后时间 / 最近 N 天任务完成统计 / 阶段判定)
- **具体推送由下一轮 proactive engine 改造对接**,本次只预留接入点

### 5.2 用户手动再规划

- 首页 plan_card 或对话中"重新生成本周计划"按钮,支持带偏好(文本输入,例:"这周多做 CO")
- 用户对话表达"重做 / 换计划 / 调整一下" → Agent intent 分类后走 `regenerate_plan`
- `regenerate_plan` 丢弃当前 active 本周 draft,按新偏好生成新 draft 等采纳

### 5.3 一次性 adopt 长期关系

#### 首次 adopt 的语义升级

用户对第一份 plan 的 adopt 不仅是"激活这一份",更是"与 Agent 签订长期备考关系"。

#### 实现

- `user_profile` 新增 `plan_autopilot_adopted_at: datetime | null`
- 第一次 adopt 时同步写入 `plan_autopilot_adopted_at = now()`
- 后续周日 22:00 定时生成下周 plan:
  - `plan_autopilot_adopted_at` 非 null → **自动激活,无需 adopt**
  - 为 null → 按旧流程,生成 draft 挂着等 adopt

#### 关闭 autopilot

**对话入口**(由 Prompt 层主导,详 §10):
- 用户对 Agent 说"关掉自动计划""我不想要自动规划"等 → Agent 通过 intent 识别 + 澄清对话(询问关闭原因 / 是要暂停还是手动)
- Agent 确认后系统更新字段

**关闭后的系统行为**(规则层硬规定):
- `plan_autopilot_adopted_at = null`
- **定时任务不再为该用户自动生成下周 plan**(完全靠用户手动触发)
- 用户随时可以手动"重新生成本周计划",或对 Agent 说"再开自动计划"重新激活

不做 settings UI(下一轮),本次仅对话入口。

---

## 6. 失败与降级

### 6.1 核心原则

**AI 永远是主角**。规则模板**不做系统默认降级**,只在用户**主动要求**时作为过渡品出现。

三个根本出发点:

1. **产品特色**:用户买的是 AI Agent,默认给规则模板等于承诺失效
2. **重大决策不儿戏**:408 是 200+ 天的大事,宁可让用户多等几十秒得到好计划,也不赶时间给应付品
3. **失败可能是外部突发**:网络抖动、DeepSeek 限流、运营问题 ≠ AI 本身不行

### 6.2 失败处理流程

```
用户触发 plan 生成
  │
  ├─→ 首次同步生成:90-120 秒深度思考(启用 thinking 模式)
  │     │
  │     ├─ 成功 → 输出计划
  │     └─ 失败 → 按错误类型分流
  │           │
  │           ├─ schema_violation → 修补重试(1 次,把错误详情喂回 LLM)
  │           │                     │
  │           │                     ├─ 成功 → 输出计划
  │           │                     └─ 失败 → 加入异步重试队列
  │           │
  │           ├─ timeout / http_5xx / http_429(暂时性) → 秒级快速重试 1 次 → 仍失败进异步队列
  │           │
  │           └─ http_401 / http_402(系统性) → 立刻告知用户"非 AI 问题,已上报运营"
  │
  ├─→ 异步重试队列(5min / 30min / 2h 三档)
  │     │
  │     ├─ 任一次成功 → 推送通知"你的计划已生成",plan 入账
  │     └─ 2 小时仍失败 → Agent 主动对话(详 §6.4)
  │
  └─→ 用户主动说"先给我个应急版" → 给 template_plan(详 §6.3,标"临时版")
```

#### 配置调整

- `llm_plan_timeout_seconds` 从 30 → **90**(首次同步生成给深度思考时间)
- `llm_plan_max_retries` 从 2 → **1**(对 timeout / 5xx 保留秒级快速重试 1 次,不要"30秒+30秒+30秒"那种盲重)
- 启用 DeepSeek `thinking` 模式(`deepseek.py` 已支持,`request_plan_json` 带参数)

### 6.3 规则模板(template_plan)的定位

**`template_plan` 是"用户主动要求的过渡品"**,不是系统默认降级。

> ⚠️ **注意区分**:`template_plan`(为用户本人生成的规则版 plan)≠ `demo_plan`(产品预设的演示用 plan,见 §6.5 第 4 步)。两者不同。

#### 何时展示

- 用户在异步等待期明确选择"先给我个应急版"
- 异步重试 30 分钟内无成功(对 onboarding 首次场景),Agent 主动提议;或 2 小时彻底失败,Agent 主动提议(对常规重新生成场景)

#### 如何展示

- 卡片标 `[临时版 · AI 生成好会替换]`
- `rationale` 明确说"这是按你的自评 + 诊断生成的基础版,AI 生成完成后自动替换"
- `payload.is_template = true`,前端淡化色 / 不同图标区分

#### 规则模板生成逻辑(纯规则,不走 LLM)

- 按 §1.2 算阶段
- 按 §2.2 取阶段配比(包括基础期冷启动特例)
- 按 §2.3 算学习模式 + 四科权重
- 按 §3.4 优先级取 point(诊断 > mastery > 大纲)
- 填充每天 1-3 个任务,`narrative` 留空或填通用模板("按考纲推荐,巩固 {point_name} 基础")
- `mock_exam` 在冲刺期模板中按"用户尚未完成的真题年份"动态分配,**倒序**(详细年份策略见 §11.4)

### 6.4 异步重试失败 2 小时后的 Agent 对话

**Agent 模板**:

> AI 深度规划暂时不稳定,已经反复尝试 2 小时。这可能是服务繁忙,通常过几小时就好。你可以:
>
> ① **继续等(推荐)**:我在后台继续尝试,好了立即告诉你。你同时可以看错题本 / 做诊断。
> ② **先用基础模板**:我给你一份规则版本的计划,你可以开始学。AI 生成好我自动替换。
> ③ **联系运营**:如果你频繁遇到此问题,可能是你账户配置问题,我帮你上报。

**用户选择后的动作**:
- ①:标记"延时等待中",plan_card 显示"AI 生成中·预计还需 X 小时",后台继续重试(间隔 → 每 2 小时)
- ②:立刻生成 `template_plan`,标 `is_template`,后台继续重试 AI 版本
- ③:上报 Sentry / 运营后台 + 展示"已上报,请耐心等待运营回复"

**Follow-up**:`async_retry_exhausted` 系统降级文案待迁入 `plan_dialog_hooks.md`,由 Prompt 层生成用户可见内容,规则层仅保留 2 小时失败触发与状态更新。

### 6.5 Onboarding 首次生成的特殊处理

首次生成时用户在线(onboarding 尾声),不能干等。**onboarding 失败窗口缩短到 30 分钟**(原来的 24 小时太长,用户早走了)。

#### 流程

1. 前 90-120 秒同步等待,明确进度提示"AI 正在为你深度规划,约 1-2 分钟"
2. 失败 → 1 次修补重试
3. 再失败 → Agent 对话:"AI 在深度思考,可能需要几分钟,你先做 8 题诊断吧,生成好我告诉你",用户边做诊断边后台异步重试
4. 诊断做完 AI 还没好 → 展示 **`demo_plan`**(产品预设的演示用 plan,**仅供浏览了解产品**,不能"采纳"或"开始"),Agent 说"AI 还在生成中,你可以先看看产品长什么样"
5. AI 生成成功 → 推送通知 + home 页 plan_card 替换
6. **30 分钟仍失败** → Agent 道歉 + 主动给 `template_plan`(标"临时版,AI 好了会替换") + 后台继续重试 + 上报

#### `demo_plan` 数据来源

- 静态文件 `apps/agent/app/data/demo_plan.json`(本次 patch 创建)
- 内容:产品预设的演示用 plan(基础期 / 顺序模式 / 主攻 DS 的样例),只用于"看产品长啥样"
- 与 `template_plan`(用户专属规则版)严格区分

#### 首次 plan 的 rationale 长度

- **首次生成**(`is_first_plan = True`):rationale 上限 **200 字**(深度解释"为什么这么排",建立用户信任)
- **后续周计划**:rationale 上限 80 字(简洁即可)
- LLM prompt 区分这两种情况

### 6.6 失败日志的可见性

**对用户:默认隐藏**。用户界面只展示"AI 正在尝试 / 稍等 / 已生成"等产品语言,不暴露 `schema_violation` / `timeout` 等技术错误码。

**对运营:完全透明**。`PlanGeneration.error_code / error_message / response_json` 全部落 DB。未来运营后台(单独 patch)按 error_code 分布可视化。

**对技术用户**:plan_card 底部角落不显眼的"?"图标,点开可看技术详情——给少数懂行用户,不占视觉。

---

## 7. 领域状态映射

### 7.1 自评 level 的语义

| chip 文案 | enum | 含义 | 对 plan 生成的影响 |
|---|---|---|---|
| 零基础 | `none` | 从未系统学过 | lecture 权重 +10% · practice 延后到基础期后半 |
| 学过忘差不多 | `basic` | 学过但忘得差不多 | lecture 权重 +5% · 从大纲第 1 章快速过 |
| 有点基础 | `intermediate` | 基础扎实但细节有漏 | 默认配比,LLM 自由组合 |
| 比较熟 | `advanced` | 已系统掌握 | lecture 权重 -5% · 直接 practice + review · 弱点专项 |

### 7.2 诊断得分 → 薄弱判定

8 题诊断,每题挂一个 point,可能 point 重复。

#### point 级判定(决定 `point_ids` 选择)

- 错 1 题 → `priority_weight = 2`
- 错 2 题+ → `priority_weight = 3`
- 全对 → 不额外加权

#### 整体判定(决定 plan 风格)

- 正确率 `< 50%` → 偏基础期风格,lecture 比例上浮 10%
- 正确率 `≥ 80%` → 偏强化期风格,practice 比例上浮 10%(即便仍在基础期)
- 中间 → 默认阶段配比

### 7.3 mastery_score 的使用

`UserKnowledgeState.mastery_score` 范围 [0.0, 1.0]。

#### 分档

| 范围 | 含义 | plan 行为 |
|---|---|---|
| `< 0.3` | 严重薄弱 | 最高优先,`priority_weight = 3` |
| `0.3 – 0.6` | 薄弱 | 次优先,`priority_weight = 2` |
| `0.6 – 0.85` | 一般 | 默认,`priority_weight = 1` |
| `> 0.85` | 已掌握 | 跳过(冲刺期前不安排,冲刺期做 1 次复查) |

#### 数据鲜度

- 30 天内更新(以 `UserKnowledgeState.updated_at` 为准)→ 完整权重
- 30-90 天未更新 → 权重 × 0.7
- 90 天+ 未更新 → 权重 × 0.5

`confidence` 字段本轮不用(下一轮考虑 confidence 与 mastery 的组合)。

### 7.4 数据源优先级与作用层次(汇总)

**重要**:三个数据源**作用在不同层次**,不应混进同一个 max() 公式。区分如下:

#### 自评 level —— 作用在**科目层**(决定四科分配比例)

详 §2.3 并行模式与 §7.1。自评只到科目粒度,无 point 级信号:

```
科目权重(基础 25%) + 自评 level 调整(+10% / +5% / 0 / -5%) → normalize + clip → 各科任务占比
```

#### 诊断 + mastery —— 作用在 **point 层**(科目内部选哪些 point)

二者都是 point 级信号,合并取最强:

```
point 最终权重 = max(
    诊断 priority_weight,                # 整数 2(错 1 题)/ 3(错 2 题+),最强(刚测的)
    mastery priority_weight × 数据鲜度系数  # 整数 1/2/3 × 0.5/0.7/1.0
)
```

#### 完整流程

1. §2.3 + §7.1 算出**科目权重**(自评层)→ 决定每科分配多少任务
2. 在每个科目内,按 §3.4 优先级 + 上式算出**point 权重**(诊断 + mastery 层)→ 决定挑哪些 point
3. 大纲兜底:某科若两层信号都没命中(零基础 + 无诊断 + 无 mastery),从 `valid_point_ids()` 按章节顺序兜底

**用 max 而非 sum 的理由**(point 层):避免"诊断 + mastery 都给信号 → 权重爆炸"。max 取最强信号,行为更可预测。

---

## 8. Onboarding 流程改造

### 8.1 产品定位:Conversational Onboarding(Agent 特色)

**抛弃 form-filling 式分步引导**,改成**对话式 slot 收集**。这是 AI Agent 产品的核心差异化体验。

**核心理念**:LLM 决定问什么、什么时候推进,用户感觉是在聊天,不是在填表。

#### Form-filling vs Conversational 对比

| Form-filling(传统) | Conversational(Agent-native) |
|---|---|
| 第 1 步选考试 [chip] | 开场:"先聊聊你各科基础?" |
| 第 2 步自评 DS [chip] | 用户:"DS 经常考倒数,CO 全逃课,OS 班级第一,CN 没学过" |
| 第 3 步自评 CO [chip] | LLM 一次抽取 4 个 slot |
| 第 4 步自评 OS [chip] | Agent:"了解,每天能学多久?" |
| ... 共 8 步 | 用户:"工作日 2 小时,周末多点" |
| 用户感:在填表 | 用户感:在聊天 |

### 8.2 删除"选考试类型"

**当前问题**:`thread_service.py:39` WELCOME_TEXT 写"408 备考 Agent",但 `ONBOARDING_TARGET_SUGGESTIONS` 给 6 个考试类型 chip,prompt 又写"只支持 408"——三处矛盾,其余 5 个 chip 点了就被拒(R3 smoke bug #1)。

**改造**:
- 删除 `ONBOARDING_TARGET_SUGGESTIONS` 6 个 chip
- 开场白改为"欢迎使用 408 备考 Agent,我帮你规划 200+ 天的备考。先聊聊你各科的基础?"
- 直接进自评流程,不再问考试类型

**理由**:产品当前明确聚焦 408,贪多嚼不烂。未来扩展再加,不为"未来可能"留假选项。

### 8.3 必要 slot 清单

LLM 通过对话需要收集的 slot:

| Slot | 必填 | 来源 | 默认值 |
|---|---|---|---|
| `self_assessment.DS / CO / OS / CN`(各 level) | **必填** | 用户描述 / chip 快答 | 缺则追问 |
| `daily_minutes_weekday` | **必填** | 用户描述 / chip 快答 | 缺则追问 |
| `daily_minutes_weekend` | 推荐 | 用户描述 | 默认 weekday × 2 |
| `learning_mode` | 推荐 | 用户描述 / chip 快答 | 默认按阶段(基础期 sequential,其他 parallel) |
| `primary_subject`(顺序模式必填) | 条件必填 | 用户描述 / chip 快答 | 系统按薄弱度推荐 |
| `exam_year` | 推荐 | 用户描述 | 缺则追问 / 默认当届 |

**LLM 抽取规则**:
- 用户一句话填多个 slot → 一次性确认所有
- 缺哪个就追问,但**自然口吻**(不机械)
- 用户跳过 / 拒答 → 用默认值,不强求

### 8.4 学习模式 + 主攻科合并询问

为缩短 onboarding,**合并成 1 个问题**:

> "你想怎么学?
>  · [主攻 DS,其他科少量维持]
>  · [主攻 CO,其他科少量维持]
>  · [主攻 OS,其他科少量维持]
>  · [主攻 CN,其他科少量维持]
>  · [四门同时学]
>  · [让我推荐一个]"

- 选前 4 项 → `learning_mode=sequential` + `primary_subject=X`
- 选第 5 项 → `learning_mode=parallel`
- 选第 6 项 → 系统按薄弱度推荐主攻科,默认 sequential

LLM 也接受用户自然语言。

### 8.5 每日时长选项

**Chip 快答**(用户也可打字):

```
"你每天能学多久?"
[在校上课只挤时间(30min/60min)]
[课业较多 / 边工作边备考(2 小时 / 4 小时)]
[全职考研(4 小时 / 6 小时)]   ← 默认推荐
[二战脱产(6 小时+ / 8 小时)]
```

斜杠前后分别为 weekday / weekend。

### 8.6 Onboarding 整体流程(对话化版)

```
1. Agent 开场白 + 第一轮自评追问
   └─ 用户回复 → LLM 抽取(可能一次给齐 2-4 个 self_assessment slot)
2. 缺啥补啥 + 询问每日时长 + 学习模式
   └─ 用户回复 → LLM 抽取
3. 推荐主攻科(若顺序)+ 用户确认
4. 询问要不要做 8 题诊断
   ├─ 做 → 进入诊断流程
   └─ 跳过 → 直接进入计划生成
5. 计划生成(详 §6.5)
```

**最少 3-4 轮对话搞定**,用户感觉是聊天,不是填表。

### 8.7 落地动作

- 修改 `apps/agent/app/services/thread_service.py:39`:`WELCOME_TEXT` 改新版开场
- 删除 `ONBOARDING_TARGET_SUGGESTIONS`(6 个考试 chip)
- 改造 `apps/agent/app/prompts/onboarding_dialog.md`:
  - 扩展必要 slot 清单(增加 `daily_minutes_*` / `learning_mode` / `primary_subject` / `exam_year`)
  - 加 chip set:`level_subjects` / `daily_minutes` / `study_mode`(替换原 `confirm_408`)
  - 强化"自然口吻 + 灵活推进"的指引
- 修改 `apps/agent/app/services/onboarding_dialog_service.py`:slot 写入逻辑,把新 slot 写到 `user_profile`
- 新增 `user_profile` 字段(配 §5.3 + §3.2 + §2.3):
  - `daily_minutes_weekday: int | null`
  - `daily_minutes_weekend: int | null`
  - `learning_mode: str | null`("sequential" / "parallel")
  - `primary_subject: str | null`("DS" / "CO" / "OS" / "CN")
  - `exam_year: int | null`
  - `plan_autopilot_adopted_at: datetime | null`
  - 配 Alembic 迁移

---

## 9. 跨模块落地清单

本次 patch 涉及的所有改动,按文件维度:

### 9.1 新增模块 `apps/agent/app/services/plan/`

- `plan/__init__.py`(re-export 公开接口)
- `plan/orchestrator.py`(原 `plan_service.py`,生成/采纳/重新规划编排)
- `plan/llm.py`(原 `llm_plan.py`,LLM 调用 + schema)
- `plan/phases.py`(**新增**,阶段判定 + 冷启动特例 + 配比表)
- `plan/arc.py`(**新增**,备考弧线:距考天数 / 当前阶段 / 周窗口位置 / 学习模式默认)
- `plan/repair.py`(**新增**,schema 修补重试逻辑)
- `plan/template.py`(**新增**,`template_plan` 规则版生成器)

### 9.2 数据文件

- 新增 `apps/agent/app/data/demo_plan.json`(产品预设演示用 plan)
- (未来扩展)`syllabus_408.json` 增加 `frequency` 字段

### 9.3 模型 / DB 迁移

- `models/plan_task.py` 新增 `status` 字段(`pending` / `in_progress` / `done` / `skipped` / `rolled_over`)+ Alembic
- `models/plan_task.py` `task_type` 枚举增加 `mock_exam` + Alembic
- `models/plan_task.py` 新增 `mock_exam_year: int | null` 字段 + Alembic
- **`models/plan_task.py` 新增 `exam_code: str` 字段(默认 `'408'`)+ Alembic**(配合 commit `cbabe62` 的 ExamWorkspaceCard 复用)
- `models/user_profile.py` 新增字段(详 §8.7)+ Alembic

### 9.4 配置

- `config.py`:
  - `llm_plan_timeout_seconds`:30 → 90
  - `llm_plan_max_retries`:2 → 1(秒级快速重试 1 次)
  - `default_daily_minutes_weekday / weekend`:保留作兜底默认
  - `default_exam_date`:保留作兜底默认
  - `default_study_phase`:**先保留作 fallback**,不删除——动态阶段算法全链路验证后(包括 retrospective、proactive 等下游消费方),下一轮再清理。删除前需 `grep -r 'default_study_phase'` 确认无残留引用

### 9.5 Prompt

- `prompts/plan_generate.md` 大改:
  - 单位 14 天 → 1 周
  - 任务数 16 → 7-12
  - task_type 配比(按阶段 + 冷启动特例)
  - 学习模式(顺序/并行)
  - 题源约束(LLM 只指定 point_ids,题从 Question 表筛;narrative 不写题库外的来源)
  - 高频 point 经验列表(详附录 C)
  - first-time vs subsequent rationale 长度区分(200 字 / 80 字)
  - 各阶段资源具体使用说明
  - `mock_exam_year` 字段用法
- `prompts/onboarding_dialog.md` 改造(详 §8.7)
- **新增 `prompts/plan_dialog_hooks.md`**(承载 §10 prompt 层规则,Agent 在多种 plan 相关情境下的对话引导)

### 9.6 服务层 / handlers

- `services/onboarding_dialog_service.py`:slot 写入逻辑扩展
- `services/thread_service.py`:WELCOME_TEXT + chip 删除
- **写 `LearningActivity` 的 services 加 auto-done hook**(配 §4.1):`practice_service.py` / `review_service.py` / `diagnostic_service.py` 在 `LearningActivity` 落库后调用 `plan/auto_done.check_and_complete(user_id, activity)`,集中实现状态机转换与消息流提示
- **跨模块特殊处理:mock_exam**——`mock_exam` 提交在 `apps/api` 而非 agent 模块,需要从 `apps/api/app/services/exams/lifecycle.py:finalize_session` 直接调 agent 的 `write_learning_activity` 触发 auto-done(详 §11.7 Gap 2),Phase 10 改造时统一
- `services/home_context_service.py`:加"AI 生成中"状态展示
- `services/handlers/plan_card.py`:新增任务状态切换 / 补做决策卡的 actions

### 9.7 Cards / Generators

- `cards/plan_card.py`:新增 variant `with_rollover`(承载 §4.2 补做决策展示)
- `generators/plan.py`:
  - 配合 status 字段、阶段/弧线展示、`is_template` 标志
  - **payload 注入 `exam_code`**(默认 `'408'`),供前端 PlanCard.vue 的 ExamWorkspaceCard 渲染
  - payload 注入 `mock_exam_year`(对应 task 级别)
- 前端 `apps/web/src/components/agent/cards/PlanCard.vue` 已支持(commit `cbabe62`),本次后端补齐数据即可

### 9.8 Scheduler

- `scheduler/jobs.py`:新增 `weekly_autopilot_generate`(周日 22:00 北京时间)
- `scheduler/jobs.py`:新增 `async_retry_plan_generation`(异步重试队列)

### 9.9 测试

- `tests/plan/` 新建子目录
- 单测:`phases.py` / `arc.py` / `repair.py` / `template.py` 各自的纯逻辑
- 集成测:plan 生成全链路 + 修补重试 + 异步队列触发
- 集成测:conversational onboarding(模拟用户多种说话方式)

### 9.10 实施 Phase 分解

**前置 patch**(已完成 ✅):

- `feature/plan-mock-exam-bridge`(commit `286aacf`):§11.7 Gap 1 + Gap 2 + `PlanTask.task_type/exam_code/mock_exam_year` + `LearningActivity.mock_exam_session` + 跨模块 import shim + PlanCard handleTaskClick 框架。审查通过。

**broader plan-module-rebuild 拆成 7 个子 phase**,每个独立 PR / 独立 ship,不必一口气做。按依赖关系:

#### Phase A:领域基础(规则纯函数)

- **Scope**:
  - 新增 `plan/phases.py`(§1.2 阶段判定 + §2.2 配比表)
  - 新增 `plan/arc.py`(距考天数、当前阶段、周窗口位置、学习模式默认)
  - 新增 `apps/agent/app/data/exam_dates_408.json`(§1.3)+ `plan/arc.get_exam_date(year)` 查表
  - 新增 `apps/agent/app/data/demo_plan.json`(§6.5)
  - Alembic:`PlanTask.status` 字段(`pending/in_progress/done/skipped/rolled_over`)+ `user_profile` 新增 6 字段(§8.7)
- **Ship 价值**:规则和数据层立起来,任何后续 phase 都可依赖;自身可单测
- **依赖**:前置 patch

#### Phase B:plan 模块化 + LLM 升级

- **Scope**:
  - `plan_service.py` → `plan/orchestrator.py`(rename + 子模块归位)
  - `llm_plan.py` → `plan/llm.py`
  - `config.py`:`llm_plan_timeout_seconds` 30→90、`llm_plan_max_retries` 2→1、启用 thinking 模式
  - `plan_generate.md` 大改(§9.5)
  - 新增 `plan/repair.py`(schema 修补重试,§6.2)
- **Ship 价值**:LLM 失败率降下来,plan 模块文件归位
- **依赖**:Phase A

#### Phase C:周任务单位切换

- **Scope**:
  - 生成单位 14 天 → 1 周(§3)
  - first-time(200 字)vs subsequent(80 字)rationale 区分(§6.5)
  - 冷启动特例 + 高频 point 经验列表(附录 C 写入 prompt)
  - `plan/template.py`(§6.3 规则模板生成)
- **Ship 价值**:周计划真正 ship,用户看到"距考 N 天 · 当前阶段"
- **依赖**:Phase B

#### Phase D:Conversational Onboarding

- **Scope**:
  - `onboarding_dialog_service.py` slot 扩展(§8.3 / §8.7)
  - `onboarding_dialog.md` 改造(§8)
  - `thread_service.py:WELCOME_TEXT` + 6 个考试 chip 删除(§8.2)
  - 新 chip set:`level_subjects` / `daily_minutes` / `study_mode`
- **Ship 价值**:onboarding 体验 Agent-native 化
- **依赖**:Phase A(user_profile 字段就位)

#### Phase E:状态机 + 补做决策

- **Scope**:
  - `PlanTask.status` 真正启用(替代 mock_exam patch 的 `completed_at` 占位)
  - 新增 `plan/auto_done.py` 中央 hook(`check_and_complete(user_id, activity)`)
  - `mock_exam_bridge` 改调 `auto_done.check_and_complete()`,桥接职责仅保留"写 LearningActivity"
  - `practice_service.py` / `review_service.py` / `diagnostic_service.py` 加 auto-done hook(§9.6)
  - `cards/plan_card.py` 新增 `with_rollover` variant(§4.2)+ 补做决策卡前端 + `handlers/plan_card.py` 对应 actions
- **Ship 价值**:任务状态完整 + 漏做能补
- **依赖**:Phase A(status 字段)

#### Phase F:Autopilot + 异步重试

- **Scope**:
  - `scheduler/jobs.py:weekly_autopilot_generate`(周日 22:00 北京时间)
  - `scheduler/jobs.py:async_retry_plan_generation`(5min/30min/2h 三档队列)
  - `plan_autopilot_adopted_at` 状态机(§5.3)+ adopt 升级语义
  - `home_context_service.py` 加 "AI 生成中" 状态展示
- **Ship 价值**:长期备考关系成立,失败异步等待跑通
- **依赖**:Phase B(config 就位)+ Phase A(user_profile 字段)

#### Phase G:Prompt 层对话引导

- **Scope**:
  - 新增 `prompts/plan_dialog_hooks.md`(§10.4)
  - §10.2 各对话场景实现(关 autopilot / 主攻科切换 / 阶段切换 / 考期变更 / 跳过本周 / 分数低重做 / 跨周阶段告知)
- **Ship 价值**:Agent 对话感真正立起来,用户感觉是在跟 Agent 聊而不是填表
- **依赖**:Phase E(auto_done hook 存在才能接分数低重做);其余可早

#### Phase 间依赖关系

```
前置 patch (已完成)
    │
    ▼
Phase A (基础)
    │
    ├───▶ Phase B ──▶ Phase C
    │        │
    │        └───▶ Phase F
    │
    ├───▶ Phase D
    │
    └───▶ Phase E ──▶ Phase G
```

- Phase A 是所有后续的前置
- B → C(主线)、B → F(autopilot 依赖 config)
- D / E / G 之间相对独立,Phase A 之后可并行推进
- **proactive engine 改造**(N 天无活动检测、阶段切换主动推送)不在 7 个 phase 内,留给下一轮独立 patch

#### 单 phase 工作量估计

每个 phase 约 0.5-1.5 天,单 PR 可 review。比一口气合 broader patch(7+ 天一个 PR)风险低一个量级。

---

## 10. 规则层 vs Prompt 层分工

### 10.1 设计原则

不是所有"决策"都该写死规则。把适合 LLM 的部分**移到 prompt 层**,文档只描述系统层规则:

- 文档更短、更稳(LLM 行为变了不需要改文档)
- LLM 行为可灰度迭代(改 prompt 而非改代码)
- 真正"硬"的规则留在文档里

### 10.2 移到 Prompt 层的决策(本次 patch 不写硬规则)

#### 10.2.1 考试日期变更后的连锁

**触发**:用户的 `exam_year` 字段被更新(对话或主动设置)
**LLM 行为**:Agent 自己判断对当前 plan 的影响,主动询问用户

> "考试日期改成 2027 届了。你之前的计划是按 2026 届排的,现在距考还有 600 天,从冲刺期变回基础期。要重新规划本周计划吗?"

**为什么交 LLM**:纯对话决策,LLM 比规则更能根据上下文调整说法。

#### 10.2.2 practice 分数低想重做的提示

**触发**:`LearningActivity` 写入时正确率 < 50%
**LLM 行为**:任务已自动标 done(状态机硬规则),但 Agent 主动开口建议

> "今天 DS 链表练习已完成,但只对了 3/8 题。要不要重做一次,或者把这个 point 加进错题本重点关注?"

**为什么交 LLM**:状态机要确定性(避免数据库混乱),但"建议重做"的判断和措辞 LLM 更灵活。

#### 10.2.3 关闭 autopilot 时的澄清对话

**触发**:用户对 Agent 说"关掉自动计划"等
**LLM 行为**:在系统更新字段前先澄清

> "关掉后,我不会再自动给你规划下周。你是想:
>  ① 自己每周一来手动让我生成,还是
>  ② 先暂停一段时间,等想要时再开?
> 顺便问下,关的原因是什么?(让我以后做得更好)"

LLM 根据回答可能反过来推荐"要不试试每两周生成?"。**最终的状态变化(autopilot 字段)由系统按用户意图写**,不是 LLM "拍"。

#### 10.2.4 跳过本周的过渡卡内容

**触发**:用户首周剩余 ≤ 3 天,系统决定"跳过本周到下周一开始"
**LLM 行为**:自然语言对用户说欢迎话,推荐过渡期可做的事

> "你刚来,本周还剩 2 天。先做 8 题诊断 / 翻翻错题本熟悉一下,周一我给你正式计划。要从哪个开始?"

**为什么交 LLM**:UX 文案,LLM 写比规则模板自然。

#### 10.2.5 阶段切换主动询问时长

**触发**:`days_until_exam` 跨过 180 / 60 天界限
**LLM 行为**:Agent 主动对话询问时长调整(详 §5.1)

#### 10.2.6 主攻科达成切换的询问

**触发**:主攻科 lecture done 率 > 80% **或** 主攻科启动 ≥ 4 周
**LLM 行为**:Agent 询问是否切换主攻科,根据情况调整措辞(详 §2.3)

#### 10.2.7 跨周阶段切换的告知

**触发**:用户跨过分界(周三距考 181 → 180)
**LLM 行为**:首次打开时主动告知"本周跨进了强化期,下周计划会按新阶段调整"(详 §1.2)

### 10.3 留在规则层的决策(写死)

- 状态机转换(`pending → done` 等)
- 定时器触发(周日 22:00)
- 超时阈值(`llm_plan_timeout_seconds=90`、onboarding 30 分钟、异步队列 5/30/2h)
- Schema 校验(任务数范围、字段类型)
- 阶段判定算法(180/60 天界限、§2.2 配比表)
- 题库筛题逻辑

### 10.4 落地动作

- 新增 `prompts/plan_dialog_hooks.md`,承载 §10.2 所有 LLM 行为规则
- 现有 prompt(`plan_generate.md` / `onboarding_dialog.md`)只管单一职责,不混入对话引导

---

## 11. 题库与 mock_exam 集成

**目的**:plan 模块本身负责"编排",不负责"出题"。本章描述 plan 任务如何对接产品内置题库(`Question` 表)与 mock_exam 整卷模拟,把 §2、§6 里 plan 生成相关的"接口/集成"细节集中在此,避免污染 plan 编排主线。

### 11.1 题库机制(核心架构)

**`practice` / `mock_exam` / `review` 任务的题目来源 = 产品内置题库**(`Question` 表)。

| 角色 | 谁决定 | 内容 |
|---|---|---|
| LLM | plan 生成时 | `point_ids` + `task_type` + `estimated_minutes` + `title` + `narrative` + `mock_exam_year`(可选) |
| 系统(规则层) | 用户进入任务时 | 按 `point_ids` / `mock_exam_year` 从 `Question` 表筛具体题目 |

**LLM 不直接产出题目内容**,只指定"做哪类知识点的什么类型任务"。题库扩容(加教辅题等)时,plan 模块零代码改动。

### 11.2 `mock_exam_year` 字段(GeneratedPlanTask schema 新增)

- `mock_exam_year: int | null` —— 仅 `task_type=mock_exam` 时使用
- 取值范围对齐 `Question` 表当前覆盖的 408 年份(见 §11.3),题库扩容时自动对齐
- 系统按 `WHERE exam_code='408' AND year=mock_exam_year` 拉整套题
- LLM 在 narrative 里也明示"做 2021 年完整真题"

### 11.3 当前题库覆盖范围(2026-04-25 实测)

| `exam_code` | 年份 | 数量 |
|---|---|---|
| `408` | 2009-2026(18 年完整) | 每年 47-53 题,共约 850 题 |

**当前题库仅含 408 真题**,没有教辅课后题、模拟卷。

### 11.4 各阶段题源使用(基于当前题库)

| 阶段 / 任务类型 | 题源策略 |
|---|---|
| 基础期 `practice` | 按 `point_ids` 从真题题库筛"该 point 的简单题"(优先早年,2009-2014) |
| 强化期 `practice` | 按 `point_ids` 从真题题库筛中等难度题 |
| 强化期 `mock_exam` (5%) | 整套真题计时模拟,优先早年(2010-2014),`mock_exam_year` 指定 |
| 冲刺期 `practice` | 按 `point_ids` 从真题筛 + 错题本(`WrongBookItem`)精练 |
| 冲刺期 `mock_exam` (20%) | 整套真题重做,**近年优先,倒序**(从最近一届往前推 6-7 年,例:当年是 2026 届时优先 2025 → 2024 → … → 2019),每年至多做 2 次(初做 + 错题重做) |
| 任意阶段 `review` | 从用户错题本(`WrongBookItem`)中按 `point_ids` 筛 |

### 11.5 LLM narrative 写法约束

- ✅ **可以写**:"按 `ds.linear.linkedlist` 知识点练 3 道真题"、"做完整 2021 年真题(3 小时计时)"、"今天的 OS 错题本回顾"
- ❌ **不能写**:"王道课后题第 3 章"(题库里没,用户找不到)、"自创练习:写一个二叉树遍历"(没题源支撑)、"网上随便找几道题做"(野题禁令)

**禁野题是天然防御**:LLM 没有"凭空生成题"的口子,因为题源由系统决定。

### 11.6 未来题库扩容(不在本次 patch)

- 教辅课后题(王道 / 天勤 / 唐书等)入库 → 基础期 `practice` 自动切到课后题为主
- 官方模拟卷(王道 8 套等)入库 → 冲刺期 `mock_exam` 增加非真题选项

题库扩容是数据层工作,plan 模块的 prompt 和规则不需要改。

### 11.7 落地动作(本次 patch scope)

#### Schema / 数据层

- `llm_plan.py:GeneratedPlanTask`:`task_type` Literal 添加 `"mock_exam"`、新增 `mock_exam_year: int | None`
- `plan_task` 模型 / DB schema 同步 Alembic 迁移(增加 `mock_exam_year` 列 + `task_type` 枚举值)
- `plan_generate.md` prompt 同步:task_type 描述、资源约束、各阶段资源使用、`mock_exam_year` 用法

#### MockExam 既有能力评估(无需重做)

后端(`apps/api`):`ExamSession` 模型 + `POST /api/v1/exams/sessions` 创建整卷 + 答题/提交/复盘 endpoints + 客观题计分 + 主观题 OCR/LLM 评分,**已完整可用**。
前端(`apps/web`):`/mock-exam`(landing)、`/mock-exam/session/:id`(答题)、`/mock-exam/result/:id`(结果)、`/mock-exam/review/:id`(复盘)+ `mockExamRouteContext.js` helper(`buildMockExamLandingLocation(year, examCode)` 直接接 `task.mock_exam_year` + `task.exam_code`),**已完整可用**。

#### Gap 1:PlanCard.vue 加 mock_exam 跳转分支

`apps/web/src/components/agent/cards/PlanCard.vue` 目前 task 点击分发只处理 `practice` / `review`。需要新增:

```javascript
import { buildMockExamLandingLocation } from '../../../router/mockExamRouteContext'

function startMockExam(task) {
  if (!task.mock_exam_year) return
  router.push(buildMockExamLandingLocation(task.mock_exam_year, task.exam_code || '408'))
}
```

并在任务点击分发里增加 `task.task_type === 'mock_exam'` 的 case。**工作量** ~15 行 + 1 个 spec。

#### Gap 2:`finalize_session` 写 `LearningActivity`,触发 plan auto-done

`apps/api/app/services/exams/lifecycle.py:finalize_session` 当前**不写 `LearningActivity`**,导致 §4.1 的 mock_exam auto-done("整卷提交即 done")触发不了。

跨模块边界:`LearningActivity` 在 agent 模块,`exam_sessions` 在 api 模块。本次方案——**api 直接调 agent 的 write_learning_activity service**(import 跨模块,简单但破坏模块边界)。

> **遗留问题**:这是临时方案。Phase 10 cutover(Agent Runtime v2)时统一改造跨模块通讯协议(可能走 outbox 或内部 HTTP 回调),本次不做更彻底的解耦。

**工作量** ~30 行 + 集成测试。

#### 实施分期:本次 patch 是 broader plan-module-rebuild 的前置铺垫

**Gap 1 + Gap 2 单独成一个先行 patch**(代号:`feature/plan-mock-exam-bridge` 或类似),在 broader `feature/plan-module-rebuild` 之前合入。它**不等待**整个 plan 模块重构完成,可独立 ship。

**该先行 patch 的覆盖范围**:

- §11.7 Schema 数据层:`PlanTask.task_type` 加 `mock_exam` + 新增 `exam_code` / `mock_exam_year` 字段 + `GeneratedPlanTask` / `PlanTaskInput` / `PlanTaskPayload` 同步 + Alembic
- §11.7 Gap 1:PlanCard 跳转分支
- §11.7 Gap 2:Mock exam bridge(`apps/agent/app/services/mock_exam_bridge.py:record_mock_exam_submission`)+ API `finalize_session` 调用 + file-path import shim
- `LearningActivity.type/ref_type` 增加 `mock_exam_session` 枚举值 + Alembic
- 命中条件:同用户 `is_active=True` 计划、`task_type="mock_exam"`、同 `exam_code`、同 `mock_exam_year`、未完成、未跳过 → 写 LearningActivity + 设 `task.completed_at`(状态机字段 `task.status='done'` 待 broader patch 引入 `PlanTask.status` 时补,代码里留 TODO 标记)
- 未命中 active plan task 时(用户从 `/mock-exam` landing 直接发起):**本次 patch 不写 LearningActivity**,留待 broader patch 的 plan auto_done 中央 hook 出现时再补 ad_hoc 路径

**该先行 patch 不覆盖**(留给 broader plan-module-rebuild):

- §1-§3 阶段判定 / 周任务生成 / 学习模式 / 四科权重
- §4.1 完整 task 状态机(`PlanTask.status` 字段)
- §6 LLM 失败降级(修补重试 / 异步队列)
- §8 Conversational onboarding 改造
- §9.6 中央 `plan/auto_done.check_and_complete()` hook(届时 `record_mock_exam_submission` 改为调用它,bridge 仅保留 api↔agent 桥接职责)

**为这一波先行 patch 立的工程基础**(broader patch 直接复用):

- 模型迁移 pattern(`task_type` 加值 + 新字段 + Alembic 三件套)
- 跨模块通讯范式(`file-path import shim` + 桥接 service 层)
- `LearningActivity` 扩展枚举的方法
- PlanCard 任务点击分发框架(`handleTaskClick` 中预留 `lecture` / `diagnostic` 分支位)
- 测试三层(`apps/web` unit + `apps/agent` model/schema + `apps/api` integration)的流程

---

## 附录

### A. 现有代码里散落的硬编码(本次 patch 完成后将被新规则替代)

> **说明**:以下是改造**前**的现状,本次 patch 完成后将被正文(§1-§7)的新规则取代或迁移到模块内。读者请以正文为准,本附录仅作"出发点"参考。

- `config.py`:`default_exam_date=2026-12-19`、`default_daily_minutes_weekday=60`、`default_daily_minutes_weekend=120`、`default_study_phase="first_pass"`(其中 `default_study_phase` 暂保留作 fallback,详 §9.4)
- `config.py`:`review_intervals_days=[1,2,4,7,15]`、`review_mastered_threshold=2`、`review_mastery_skip_threshold=0.9`(属于错题本,**不在本文件范围**,仅记录)
- `prompts/plan_generate.md`:"正好 16 个 tasks / 每 section 正好 4 个"、"至少 10 个不同日期" → 替代为 §3.2 的 7-12 任务 / 自然周
- `llm_plan.py:GeneratedPlan`:`tasks 15-30`、`每 section >=3`、`estimated_minutes 5-180`、`narrative <= 240` → 替代为 §3.2 的 5-14 任务 / §3.3 的 section-task_type 限制 / §3.2 的 estimated_minutes 按 type 分上限

### B. 关键决策摘录

| 决策 | 选项 | 备注 |
|---|---|---|
| **Agent-decides 原则** | **考试身份 / 学习模式 / autopilot 等由 Agent 对话决定,不暴露切换按钮** | **产品宪法,贯穿全文,详 §0.4** |
| 阶段划分 | 三段(基础/强化/冲刺),按距考天数 | 180 / 60 天分界 |
| 跨周阶段切换 | 当前周保持原阶段,下周按新阶段 | 避免周中重排 |
| 考试日期 | 从 onboarding 抽取,默认当届 12-19 | 用户可对话改 |
| 任务单位 | 1 周(自然周) | 不是 14 天 |
| 首周 anchor | 对齐自然周,首周 ≤ 3 天则跳到下周一 | 决策 1B |
| 学习模式 | 顺序 / 并行,按阶段默认 | 用户可覆盖 |
| 主攻科 | 顺序模式必填,系统推荐 + 用户确认 + 4 周备份触发 | 推荐基于薄弱度 |
| task_type 加 mock_exam | 是,新增 `mock_exam_year` schema 字段 | 项目其他地方已用 |
| 题源机制 | LLM 只指定 point_ids,题目从 Question 表筛(当前 408 真题 2009-2026) | 禁野题靠题库天然防御 |
| 时区 | 北京时间(UTC+8,内部 IANA `Asia/Shanghai`) | 99% 用户在国内 |
| Rollover 触发 | 跨周看上周整周,周内看昨天 | 颗粒度合理 |
| 失败处理 | 异步重试 + 修补重试,不默认降级模板 | 保留 AI Agent 主角地位 |
| max_retries | 1(秒级快速重试,非盲重) | timeout/5xx 兼容,不浪费时间 |
| onboarding 失败窗口 | 30 分钟主动给 template_plan | 24 小时太长 |
| lecture 任务状态 | 跳过 in_progress(看视频无信号) | pending → done(manual) / skipped |
| auto-done 阈值 | 全部提交即 done,**不看分数** | 分数低重做由 Prompt 层提示 |
| 小周 review 至少 1 | 任务数 ≤ 10 时强制(冷启动期除外) | 防止取整失意图 |
| 首次 plan rationale | 200 字(后续 80 字) | 建立信任 |
| autopilot | 一次 adopt 长期生效,对话关闭 | 关闭后系统不再自动生成 |
| 补做决策 | 整合进 PlanCard | 不另起新卡 |
| Onboarding | conversational,LLM 驱动 slot 填充 | 删除假考试类型 chip |
| 大纲考频字段 | 本次 prompt-level,不改 syllabus 数据 | 数据驱动下一轮 |
| 阶段切换主动询问时长 | 本次定规则,proactive 实现下一轮 | 预留接入点 |
| §7 数值参数 | 按默认值跑,数据反馈后调整 | 没有"正确答案" |
| 规则层 vs Prompt 层 | 系统行为留规则,对话内容交 LLM | 详 §10 |
| 实施分期 | 前置 mock_exam 桥接 patch(已完成 `286aacf`)+ broader 拆 7 个子 phase(A 领域基础 → G Prompt 对话引导) | 详 §9.10 实施 Phase 分解 |

### C. 高频考点经验列表(写入 `plan_generate.md` prompt)

供 LLM 在大纲兜底时参考。**这是经验值,不是数据驱动**——下一轮用真题统计替换。

#### DS 高频(基础期前 1 个月覆盖)
- `ds.linear.linkedlist`(链表)
- `ds.tree.binary`(二叉树)
- `ds.tree.traversal`(树的遍历)
- `ds.tree.bst`(二叉排序树)
- `ds.graph.traversal`(图的遍历)
- `ds.graph.shortest_path`(最短路径)
- `ds.sort.quick`(快速排序)
- `ds.sort.heap`(堆排序)

#### CO 高频
- `co.number.fixed_float`(定点数与浮点数)
- `co.memory.cache`(Cache 映射)
- `co.memory.virtual`(虚拟存储器)
- `co.instruction.addressing`(寻址方式)
- `co.cpu.pipeline`(流水线)
- `co.cpu.datapath`(数据通路)

#### OS 高频
- `os.process.schedule`(处理机调度)
- `os.process.deadlock`(死锁)
- `os.sync.semaphore`(信号量)
- `os.memory.paging`(分页存储管理)
- `os.memory.replacement`(页面置换算法)
- `os.io.disk`(磁盘调度)

#### CN 高频
- `cn.network.subnet`(子网划分)
- `cn.network.ip`(IPv4)
- `cn.transport.tcp.reliable`(TCP 可靠传输)
- `cn.transport.tcp.flow`(TCP 流量控制)
- `cn.transport.tcp.congestion`(TCP 拥塞控制)
- `cn.link.mac`(介质访问控制)
