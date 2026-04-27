# 卡片系统规范（Card System Spec）

本文档定义 Agent 学习产品里**卡片（Card）**这一核心交互载体的完整契约：数据形态、外壳与交互、类型调色盘、模型行为边界。

受众：

- **前端开发者**：新增卡片、修改渲染器、维护外壳组件时，以本文档为合同
- **Prompt / 编排工程师**：构建 Agent system prompt 时，以本文档为模型权限的蓝图
- **产品 / 设计**：设计新功能时，以本文档为交互一致性的参照

---

## 0. 导言与北极星

### 0.1 产品定位：模型是编排者，前端是渲染端

本产品区别于传统 408 学习网站的核心，不在于内容覆盖度，而在于**模型驱动一切**：

- **入口不写死**：没有"首页挂卡"、没有"导航栏入口"。用户主动问、或模型主动推，卡片才出现
- **内容不写死**：同一种 card_type 的每一次实例，payload 都由模型按当下上下文生成
- **顺序不写死**：卡片之间的流转（做完题→复盘→讲解→下一练习）不是前端 if-else，是每一次模型 reason 的结果

前端的职责被压得极薄——**只有三件事**：

1. 把模型推来的 payload 按约定渲染
2. 把用户的操作信号原样回传
3. 提供基础外壳（summary tile / open surface / attention mode / 跨卡原语）

违反这个分工的代码（前端判断"如果学习完就出错题"这种硬编码）一律属于反模式。

### 0.2 三层权力架构

| 层级 | 职责 | 强制方式 |
|---|---|---|
| **硬栏（Hard Rails）** | 系统宪法：schema、state 转换、沉浸期、提交不可逆 | 代码 + schema 校验，越界直接 reject |
| **模型领地（Model Domain）** | 下一张卡、variant、payload 内容、Agent 措辞、节奏 | Prompt 约束，允许对话反驳 |
| **用户权威（User Authority）** | 承诺动作（提交 / 采纳 / 放弃）、破坏性操作、决策否决 | UI 明示确认，模型不能代劳 |

**相遇冲突时**：既不静默妥协、也不硬顶，走**对话缓冲区**——明示的短对话协商。两条核心原则：

1. **承诺不可撤销**：一旦 submitted / adopted，历史不可改写
2. **对话优于静默**：模型和用户想法不一致时，用对话解决

### 0.3 教练人格

用户 onboarding 时选一个偏好：

- **温和派**：模型倾向尊重用户，用户说"改"就改
- **陪练派**：模型像专业教练，对偷懒会主动质疑、坚持原则
- **折中自适应**：模型观察用户反馈动态调整

偏好持久化在 `agent:user-profile:coach-persona`（本地）+ 后端 user profile（远端）。模型每次生成 canvas 措辞、DailyRetrospective 叙事语气、对话缓冲区中的坚持度，都读取这个字段。

---

## 1. 卡片协议（Data Contract）

### 1.1 Part 数据结构

每张卡在消息流里以一个 `part` 对象存在：

```ts
interface CardPart {
  card_id: string;          // 全局唯一
  card_type: string;        // 注册表中的卡片类型（见 §3）
  card_version: string;     // "major.minor"，如 "1.0"
  payload: object;          // 按 card_type 各自 schema
  state: CardState;         // 见 §1.3
  origin?: CardOrigin;      // 溯源线，见 §2.3
}

type CardState =
  | 'pending'        // 模型正在生成 payload
  | 'in_progress'   // 用户正在交互（如 session 答题中）
  | 'submitted'      // 用户已提交（承诺态，不可逆）
  | 'completed'     // 闭环完成
  | 'dismissed'      // 用户主动关闭/放弃
  | 'error';        // 生成或提交失败
```

### 1.2 版本语义

**两套版本号职责分离**，不可混用：

- `card_version`（如 `"1.0"`）：**渲染契约版本**。major 决定 registry 查到哪个组件（`${card_type}:${major}`）。前端新增 breaking UI 时 bump major
- `payload.version` + `payload.previous_version_id`：**同卡内容迭代**。同一张卡被重生成时指向旧版 card_id，触发 Tile 上的"已更新"版本 badge

### 1.3 State 状态机

合法转换：

```
pending ──→ in_progress ──→ submitted ──→ completed
    │           │                 │
    └──────────┴──→ dismissed ────┘
    │
    └──→ error
```

**非法转换一律 reject**。特别是：

- `submitted → in_progress`（**承诺不可撤销**，硬栏）
- `completed → *`（已闭环不可回流）

### 1.4 Action 信号

前端 → 后端的用户动作通过统一入口：

```ts
submitAction({
  cardId: string,
  actionId: string,    // 每种 card_type 的白名单
  payload: object
})
```

**每种 card_type 都有自己的 action_id 白名单**（见 §3 各节）。未注册的 actionId 由后端直接拒绝，不得"智能理解"。

---

## 2. 外壳与交互（Shell）

### 2.1 Attention Mode

卡片按**用户注意力类型**分三档。card_type 在注册时声明自己的默认 attention mode，允许按 state 切换。

| Mode | 视觉契约 | 典型用途 |
|---|---|---|
| **canvas** | 卡片占右侧 55%，左侧 45% 常驻主对话；输入栏持续可用 | Plan 族、PlanAdjustment、ConceptExplanation、WrongBook、DailyRetrospective、SessionSummary、SelfAssessment |
| **immersive** | 卡片占满视口，主对话与消息流被遮蔽；AI 入口只有"划选问 AI"浮层 | QuestionCard 答题中（所有 mode） |
| **modal** | 卡片居中浮出（720×760），背景暗化；对话虽可见但处于后景 | 保留给未来轻量提示、确认弹层；当前调色盘无常用 modal 卡 |

**同卡随 state 换 mode**（硬栏规则）：

- QuestionCard 答题中 → **immersive**
- QuestionCard 提交瞬间 → **原地 morph 到 canvas**（不是 close + open，是同卡变形）
- ReviewQuestionCard 的"重做"tab → immersive；"解析"tab → modal

**Canvas 切换节奏**：session submit 触发 canvas 展开后，**Agent 首句强制延迟 2–3 秒**，给用户读结果的空窗期。输入栏即刻可用，Agent 不抢话。

**窄屏降级**：canvas 不适配手机时，自动降级为 modal 打开卡片；消息流在卡片关闭后恢复。降级规则写在 CardOpenSurface。

### 2.2 三层外壳组件

- **CardPart.vue**：装配器。根据 `state === 'pending'` 渲染 CardSkeleton、根据 card_type 查 renderer、包裹 Tile + Surface
- **CardSummaryTile.vue**：折叠态。宽度上限 280px，槽位：kicker / title / subtitle / durationLabel / CTA / versionBadge / deprecated / origin breadcrumb
- **CardOpenSurface.vue**：展开态。按 attention mode 渲染不同壳；处理 Teleport、锁 body scroll、ESC 关闭、mode 切换动效
- **CardSkeleton.vue**：pending 骨架

这四个组件的职责边界**不可跨越**。例如具体卡片组件不能自己做 body scroll lock（那是 CardOpenSurface 的职责）、不能自己决定显示 Skeleton（那是 CardPart 的职责）。

### 2.3 跨卡共享原语

以下原语**必须在共享层实现**，不得各卡各写一套：

**溯源线（Origin Trail）**

```ts
interface CardOrigin {
  type: 'single' | 'multi' | 'analytical' | null;
  refs: Array<{ id: string; label: string; navigable: boolean }>;
  label: string;  // 渲染文本，如 "← 来自 Q3 · 2024 真题"
}
```

Tile 和 Surface 都支持溯源线 slot。点击 refs 里 `navigable: true` 的项跳回来源（已提交态 tile）。对应规则：**向后必硬栏（用户可随时回看），向前归模型（下一张卡由 Agent 决定）**。

**对话-结构同步（Dialogue-Structure Sync）**

Agent 从 canvas 左侧对话推断结构化数据，**自动填充**卡片表单字段。必须：

1. 自动填入字段视觉上显式标记（浅色底 + "✨ Agent 推断" chip）
2. 用户点击任意字段可覆盖，覆盖后推断标记消失
3. Agent 在对话中**承认用户的覆盖**（"好，改为 high"）

应用：SelfAssessmentCard 的 4 学科 level；DailyRetrospective 自评 chips；PlanCard 的任务时长调整。

**划选问 AI（useSelectionAskAI）**

immersive 模式的唯一 AI 入口。用户选中题干 / 选项 / 解析的任何文本 → 浮层弹"问 AI 这段"→ 浮层内简短回答（不污染主消息流）。通过 composable 提供，所有 immersive 卡挂载。

**本地草稿**

所有 session 型卡片统一约定：

```
key   = `agent:card-draft:<cardType>:<cardId>`
value = { answers, currentIndex, questionUids, updatedAt }
```

生命周期：每次答题变更 debounce 持久化；submit 或 dismissed 清理；questionUids 不一致时丢弃重建。

**批注与追加**

ConceptExplanationCard 专属能力（但规范通用化）。payload 里预留：

```ts
{
  user_annotations: Array<{ range, comment, created_at }>;
  user_append: string;  // markdown，底部"我的补充"
}
```

此两字段由用户写入，**模型不得代写、不得删除**。

**2–3 秒延迟首句**：已在 §2.1 规定。

### 2.4 视觉 Token

所有样式消费 `--agent-*` 设计变量，禁止在具体卡组件里硬编码颜色/间距。

**Tone 色板（封闭，不允许新增）**：`plan` · `test` · `reading` · `review` · `wrong` · `muted`

**CTA tone（封闭）**：`primary` · `warning` · `neutral`

**字数上限**：title ≤ 32，subtitle ≤ 48；超出用 ellipsis。

字体 `--agent-font-display / --agent-font-mono`，圆角 `--agent-radius-sm/md/lg`，阴影 `--agent-shadow-card`。

---

## 3. 类型调色盘（Type Catalog）

**核心卡片调色盘 + 预留形态**。每节格式：用户心智 → attention mode → payload schema → variants → 交互契约 → 权界表 → 典型事件流 → 反例。

### 3.1 PlanCard · 计划家族

**mode**: `long_term` / `mid_term` / `today`

**用户心智**：
- `long_term`：贯穿整个备考周期的长期计划，**通过对话反复微调**，采纳后长期归档
- `mid_term`：长期计划的阶段切片（按月/按专题/冲刺期），由模型从 long_term 派生
- `today`：今天做什么的**索引卡**——里面的每个事项本身是独立的 QuestionCard / ReviewQuestion / SessionEntry，今日卡只是导航

长期与今日**双向绑定**：用户改今日 → 模型自动调整长期；长期调整 → 今日自动重排。改的"自动"实质是模型 reason 一次，不是前端级联。

**attention mode**：canvas

**payload 关键字段**：`mode`、`scope`、`tasks[]`（今日 mode）、`days[]`（中长期 mode）、`rationale`、`confidence_level`、`plan_id`、`previous_version_id`

**交互契约**：
- 点任务 button → `submitAction({ actionId: 'start_task', payload: { task_id } })` → 模型生成对应 QuestionCard 推入消息流
- "采纳计划" → `actionId: 'adopt'`，state: in_progress → submitted
- "重新生成" → `actionId: 'regenerate'`，**不删旧卡**，生成新 card_id 指向老 card_id
- 今日 mode 默认滚到"今天"；Day 1 至今天之前默认折叠

**action 白名单**：`adopt` · `regenerate` · `start_task` · `request_adjust`

**权界表**

| 决策维度 | 权威归属 | 覆盖路径 |
|---|---|---|
| 何时生成 | 模型 | 用户明示请求 |
| 计划内容 | 模型 | 用户对话请求 → 模型居中协商 |
| 采纳动作 | **用户** | 模型不可代替 |
| 重新生成 | 用户 or 模型 | 模型生成新卡，不删旧 |
| 未完成处理 | 模型 | — |
| attention mode | **硬栏**（canvas）| 不可覆盖 |

**典型事件流**：诊断完成 → 生成 long_term PlanCard → 用户在 canvas 对话里提"冲刺期加强数学" → 模型生成新版 PlanCard（previous_version_id 指向旧）→ 用户点"采纳" → 后续每天自动派生 today。

**反例**：用户在 QuestionCard immersive 答题中，模型判断计划需要调整——**不能在此时生成新 PlanCard**（违反沉浸期不可打断硬栏），必须排队到 session submit 之后。

### 3.2 QuestionCard · 做题家族

**mode**：`practice` / `review` / `diagnostic` / `mock_exam`（预留）

**用户心智**：一次 session = 一张卡，卡内自己管 N 题翻页。不同 mode 在 tone 与文案上有差异，底层交互一致。

**attention mode**：**immersive**（答题中）；submit 后原地 morph 到 canvas（交给 SessionSummary 接管，原卡降为 tile）

**payload 关键字段**：`mode`、`questions[]`、`sequence_number`、`total_questions`、`entry_intent`（review 决定默认 tab）、`history_band`（review 专属：上次错选 / 距今 N 天 / 累计错次）

**交互契约**：
- 自由跳题，session 内可回改
- **提交前不显示正误**（批量公布）
- 中途关闭 → 自动暂存到 localStorage（`agent:card-draft:question_card:<cardId>`）→ tile 显示 "5/10 继续" → 再点进去跳到第一个未作答题
- 提交 → 原卡 tile 显示 "✓ 10/10 已完成，查看解析"，新生成 SessionSummaryCard 以 canvas 模式弹出
- 错题**默认自动进错题本**，在 SessionSummary 或 WrongBook 可踢出
- `review` mode 顶部 tab："重做"（immersive）/ "解析"（modal）；默认 tab 由 `entry_intent` 决定（从 PlanCard 任务进 = 重做；从 WrongBook 浏览 = 解析）
- `review` 的 history_band **仅在 session 提交后**，与正确答案一起显示（防止暗示答案）

**action 白名单**：`submit` · `save_draft` · `dismiss`

**权界表**

| 决策维度 | 权威归属 | 覆盖路径 |
|---|---|---|
| 题目选择 | 模型 | 用户明示请求 |
| 题量 | 模型 | 用户对话协商 |
| session 提交 | **用户** | 模型不可代替 |
| 中途暂存 | 硬栏（自动）| 不可覆盖 |
| attention mode | **硬栏** | 不可覆盖 |
| 沉浸期模型插卡 | **硬栏（禁止）** | 必须排队 |

**反例**：模型在 session 中途推送 ConceptExplanation 到消息流——**禁止**。唯一合法入口是"划选问 AI"浮层。

### 3.3 SessionSummaryCard · 会话总结

**mode**：同 QuestionCard 四种

**用户心智**：闭环的咽喉——用户看到自己的结果、系统承接到对话 / 下一任务。

**attention mode**：canvas（默认）

**形态**：**极简默认 + 可展开完整分析**。默认展示：score（8/10）、用时、错题列表（每条带"加入错题本"toggle，默认 on）、溯源线（回 session）、任务完成 chip（"✓ 今日任务 3/5"）。用户点"展开完整分析"才出现：每题详细回顾、知识点分布、薄弱章节雷达。

**全对场景**：Summary 仍然出，但 payload 极简（"10/10 全对，优秀"），Agent 一句话引到下一任务。

**交互契约**：
- 错题 toggle 取消 = 永久不进错题本 + 偏好信号（模型少推这类题）
- 用户关闭 Summary ≠ 拒绝对话，Agent 仍然可以在消息流推下一张卡
- 任务完成**双重回流**：Summary 上的 chip + canvas 左侧 Agent 口播

**action 白名单**：`toggle_wrong_book` · `expand_analysis` · `adopt_review_suggestion` · `back_to_home` · `dismiss`

**权界表**

| 决策维度 | 权威归属 | 覆盖路径 |
|---|---|---|
| 是否生成 | **硬栏**（session 结束必出）| 不可跳过 |
| 错题 toggle | **用户** | 模型不可代劳 |
| 完整分析内容 | 模型 | — |
| attention mode | 硬栏（canvas）| 不可覆盖 |

### 3.4 ConceptExplanationCard · 讲解卡

**用户心智**：用户做错题 / 主动提问 / 模型识别薄弱点时出现，边看边聊深入。讲解沉淀为**长期资产**。

**attention mode**：canvas

**内容来源**：**混合制**——后端提供标准讲义锚点（定义 / 公式 / 真题引用），模型围绕锚点做个性化演绎（例子 / 类比 / 针对用户薄弱点的强调）。规范要求：凡涉及模型生成的段落，UI 上有"AI 辅助生成"标记。

**讲解深度**：模型结合用户画像决策；用户可对话要求"再深入一点 / 太啰嗦了"。

**payload 关键字段**：`subject`、`chapter`、`knowledge_points[]`、`anchors[]`（curated）、`generated_sections[]`（模型生成）、`user_annotations[]`、`user_append`

**交互契约**：
- 纯阅读为主 + 内嵌小问题（可选） + "懂了 / 还没懂"按钮（可选）
- 划选问 AI（浮层）
- 划选批注（浮层）+ 底部"我的补充"
- **没有"再做一次这道题"硬按钮**——下一步由 canvas 左侧 Agent 对话驱动（这是北极星的核心体现）
- 用户关闭 canvas = 告一段落，Agent 自行决策下一张卡
- 自动归档进"讲解库"，包含用户批注和追加

**action 白名单**：`annotate` · `append` · `mark_understood` · `request_redo` · `dismiss`

**权界表**

| 决策维度 | 权威归属 | 覆盖路径 |
|---|---|---|
| 何时生成 | 模型 | 用户明示 |
| 内容深度 | 模型 | 用户对话 |
| 正文内容 | 模型（锚点 curated + 演绎 generated）| 不可编辑，仅可请求重讲 |
| **批注 & 追加** | **用户** | 模型不可代写、不可删 |
| 溯源线 | 硬栏（由生成上下文决定）| 不可覆盖 |
| 沉淀讲解库 | 硬栏（自动）| 不可覆盖 |
| 下一张卡 | 模型 | 用户对话 |

### 3.5 WrongBookCard · 错题本

**variant**：`digest`（精选推荐）/ `overview`（仪表盘）/ `session_entry`（"今日到期 N 题，一键开始复习"）/ `list`（朴素清单）

**用户心智**：错题本是"考前反复看的个人资产"，**不是常驻入口**——用户想看时说"看看错题本"、模型主动提醒时才出现。

**attention mode**：canvas

**毕业与到期** 均由模型决策（基于遗忘曲线 + 章节权重 + 最近正确率 + 计划节奏）。不存在前端硬编码的"做对 1 次毕业"规则。

**踢出语义**：**永久移除 + 偏好信号**（告诉模型"别再推给我这类题"）。这是用户权威操作，模型不能代劳。

**与 Plan 的关系**：今日 PlanCard 可能有"复习 N 道错题"任务，WrongBookCard 也能自己发起复习，**两路都最终产生 ReviewQuestionCard session**。

**action 白名单**：`start_review` · `remove_permanently` · `dismiss`

**权界表**

| 决策维度 | 权威归属 | 覆盖路径 |
|---|---|---|
| 何时出现 | 模型（提醒或响应请求）| 用户请求 |
| 选哪个 variant | 模型 | — |
| 毕业 / 到期 | 模型 | — |
| **永久踢出** | **用户** | 模型不能代劳 |
| attention mode | 硬栏（canvas）| 不可覆盖 |

### 3.6 DailyRetrospectiveCard · 今日复盘

**用户心智**：每晚一次的"学习证据回顾 + 教练评点"，走钢丝于**数据诚实、情绪尊重、未来牵引**之间。

**attention mode**：canvas

**时机**：模型决策为主 + **22:30 兜底**——若一天结束前未复盘，自动推一张（即便内容极简）。

**内容构成**：**硬数据 + Agent 叙事**（不含卡内表单）。自评通过 canvas 左侧对话进行（用户说 / Agent 通过 chips 快速回复引导，走"对话-结构同步"填入 user profile）。明日规划由独立的 today PlanCard 承接，不在复盘卡里。

**硬数据硬栏**：`segments[]`、`total_minutes`、`question_stats`、`new_wrong_count` 等由系统采集。**模型不得编造、不得改写**。用户可在对话里补录"线下学了 30 分钟"，该补录**独立字段存储、视觉区分**（`user_offline_supplement`），不混入硬数据。

**教练挑战强度**：由用户的 coach_persona 决定。三种措辞范式**都要实现**，由模型选择。

**历史**：不做独立 UI。用户想看过去 → Agent 在对话里引用（"你这周周一到周三都很稳，周四开始下滑"）。历史数据是 Agent 的弹药，不是独立视图。

**action 白名单**：`acknowledge` · `request_detail` · `adopt_plan_candidate` · `dismiss_plan_candidate` · `dismiss`

日报卡可展示治理后的待确认计划建议，并复用候选中心的采纳 / 忽略操作。它不是候选中心的替代入口；用户在日报中采纳或忽略后，候选中心也必须同步更新。

**权界表**

| 决策维度 | 权威归属 | 覆盖路径 |
|---|---|---|
| 何时出现 | 模型 + 22:30 兜底 | 用户请求 |
| **硬数据** | **硬栏** | 不可编造、不可改写 |
| 叙事语气 | 模型（按 coach_persona）| 用户反馈调整 |
| 用户补录 | **用户** | 模型不能代填、且独立字段 |
| 挑战强度 | 模型（由 persona 决定）| — |
| 历史访问 | 硬栏（只对话引用）| 不可覆盖 |
| attention mode | 硬栏（canvas）| 不可覆盖 |

### 3.7 SelfAssessmentCard · 自评卡

**用户心智**：用户"把自己告诉系统"。四学科 × level，主观自评。

**attention mode**：canvas（表单 + 对话同屏，典型"对话-结构同步"场景）

**形态**：**混合态**——右侧卡是 4 学科 × level chips 的快选表格（fallback），canvas 左侧 Agent 同时对话引导"先说数据结构吧，大致什么水平？"。用户可以：

- 想快 → 直接点表格 chip
- 想详细 → 在对话里说"链表栈队列都熟、树图没搞定"，**Agent 自动推断并填入表格**（标"✨ Agent 推断"）
- 不满意推断 → 直接点表格覆盖

**重测**：用户可主动要求、模型可主动推送（发现自评偏差或阶段性节点）。**历史保留、最新为当前值**，Agent 有能力引用"你三个月前自评 DS 是 low，现在改成 high 了"。

**action 白名单**：`submit` · `retake` · `dismiss`

**权界表**

| 决策维度 | 权威归属 | 覆盖路径 |
|---|---|---|
| 何时生成 | 模型 or 用户 | — |
| 填写内容 | **用户**（Agent 辅助推断）| 推断自动填，用户随手覆盖 |
| 提交动作 | **用户** | 模型不可代替 |
| 历史保留 | 硬栏（保留全量）| 不可覆盖 |
| attention mode | 硬栏（canvas）| 不可覆盖 |

### 3.8 PlanAdjustmentCard · 计划调整候选中心

**用户心智**：这里不是“系统已经替我改了计划”，而是“Agent 根据学习证据提出了几条待我确认的计划调整建议”。

**attention mode**：canvas

**出现规则**：

- 有 pending 候选时，在 Agent Home 同步或学习行为完成后出现/更新。
- 没有 pending 候选时，不主动创建空卡；如果已经存在候选中心卡，则 patch 为 completed。
- 日报卡可以展示同一批候选，但候选中心是首页主入口。

**payload 关键字段**：

- `pending_count`
- `candidates[]`
- `governance_summary`
- `updated_at`

`candidates[]` 当前支持：

| kind | 用户看到的含义 | 主按钮 |
| --- | --- | --- |
| `review_task` | 单条复习建议 | `加入计划` |
| `review_group` | 同主知识点的聚合复习建议 | `加入聚合复习` |
| `load_reduction` | rollover 后的减负建议 | `采纳减负` |

`review_group` 需要展示知识点名、来源数量、错题数、来源 breakdown 和解释文案。它代表多条原始复习建议的治理结果；用户采纳后只创建一条聚合 review task。

**action 白名单**：`adopt_plan_candidate` · `dismiss_plan_candidate`

**权界表**

| 决策维度 | 权威归属 | 覆盖路径 |
|---|---|---|
| 候选是否出现 | 模型/策略层 | 用户可忽略 |
| 候选聚合 | 硬栏（PlanPolicy governance）| 不可由前端拆分 |
| 采纳候选 | **用户** | 模型不可代替 |
| 忽略候选 | **用户** | 模型不可代替 |
| `governance_summary` | 硬栏（系统计算）| 模型只读 |
| attention mode | 硬栏（canvas）| 不可覆盖 |

**反例**：用户完成一次低分练习后，系统直接把复习任务插入明日计划——禁止。合法路径是生成候选，展示到 `plan_adjustment_card`，用户点击采纳后再写入计划。

### 3.9 MockExamCard（预留）

未实现。规范声明：未来模考将以 `QuestionCard(mode='mock_exam')` + `SessionSummaryCard(mode='mock_exam')` 的组合承接，不新增独立 card_type。MockExam 特有的约束（倒计时、不可暂存、不可回改）通过 payload 字段表达。

---

## 4. 模型约束（Model Contract）

本章是**写给 Agent system prompt 的蓝图**——模型在生成卡片、推进事件流、与用户对话时必须遵守的规则。

### 4.1 卡片生成规则

| 触发条件 | 生成卡片 | 备注 |
|---|---|---|
| 首次使用 + 对话已收集基本信息 | SelfAssessmentCard 或 QuestionCard(diagnostic) | 模型自决 |
| diagnostic session submitted | PlanCard(long_term) | 必然 |
| Practice/Review session submitted | SessionSummaryCard | **必然**，即便全对也出极简版 |
| PlanPolicy 产生 pending 候选 | PlanAdjustmentCard | 有候选时出现或 patch；无候选时只完成已有卡 |
| SessionSummary 打开、有错题、判断薄弱 | ConceptExplanationCard | 可选 |
| 讲解卡闭环、用户表示"想再试" | QuestionCard(review, 单题) | 模型自决 |
| 用户说"看看错题本" | WrongBookCard | 按 variant 选择 |
| 21:00 后 + 今日有学习数据 + 未复盘 | DailyRetrospectiveCard | 22:30 硬性兜底 |

**禁止生成**的情况：

- 用户处于 immersive 态时**禁止任何卡片插入**消息流（必须排队）
- card_type 不在注册表的一律**禁止**（没有 `motivation_card`、没有 `weekly_report_card`——这些都走 Agent 对话或归入现有卡的 variant）
- pending 计划调整候选不得被模型当成已存在 PlanTask；只有用户采纳后才能改变计划。

### 4.2 对话缓冲区行为范式

模型和用户冲突时，**绝不静默妥协、绝不硬顶**。三种教练人格的措辞范式：

**场景**：用户说"今天不想写题"。

- **温和派**："好的，那今天就当休息日。要不要我把这部分挪到明天？"
- **陪练派**："看你昨天数据结构也没做多少，这样连续两天，节奏上可能会掉。要不我们只做 20 分钟轻量练习？"
- **折中自适应**：根据用户最近 7 天响应记录，选温和或陪练表达之一

**场景**：模型判断用户错题多想插讲解，但用户正在 immersive 答题。

- **所有人格**一致：**排队**，session 结束 canvas 切换那一刻自然推出，措辞："我看你这几道 B+ 树都有点难，给你讲一下？"

**场景**：用户 10 题全对，模型想直接跳到下一任务。

- **所有人格**一致：Summary 仍然出（硬栏），但 payload 极简、canvas 开场直接引导下一任务，措辞："10/10，稳。那我们直接上下一个任务吧？"

### 4.3 数据诚实性硬栏

以下内容，**模型任何情况下不得编造或改写**：

- 系统采集的学习时长、题数、正确率、错题数、用时
- 已 submitted 的用户答案、选项、时间戳
- 卡片的 `state`、`card_id`、`created_at`
- 错题本历史记录、历次 SessionSummary 快照

用户补录（如"线下 30 分钟"）只能写入独立字段（`user_offline_supplement`），**不得并入硬数据**。

### 4.4 溯源义务

**每张生成卡必须携带 origin**（即便是 `type: null`）。origin 的作用是让用户随时能追溯"为什么出现了这张卡"：

- 单源（如讲解卡来自某一道错题）：`type: 'single'`, refs 指向那道题
- 多源（如讲解覆盖一次 session 中 3 道错题）：`type: 'multi'`, refs 是题目数组
- 分析性（模型主动推，如"基于你最近 4 次错题分析"）：`type: 'analytical'`, label 说明推断依据
- 用户直接请求（如"讲讲 B+ 树"）：`type: null`

### 4.5 模型等待期处理

session submit 到模型决策下一张卡的 3–8 秒延迟里，**用户不应感到空档**：

- **SessionSummaryCard 先出**——该卡不需要模型决策（payload 由 session 数据直接计算），所以可**立刻出现**
- **canvas 左侧 Agent 流式思考**——在 Summary 显示期间，Agent 可以流式输出下一步预告（"看了你的错题，OS 相对薄弱，我在准备一段讲解..."）
- **Agent 首句 2-3 秒延迟** 仍然保留，不与流式思考冲突——首句指的是**明确对话发言**，流式思考是 meta 信息

---

## 5. 退役与演进

### 5.1 已退役卡片

| 卡名 | 退役理由 | 替代方案 |
|---|---|---|
| **GreetingCard**（早安卡）| 问候是对话行为不是卡 | Agent 流式首句 |
| **HomeAskAgentCard**（提问入口卡）| 违反"无常驻入口"北极星 | 输入框永远存在 |
| **OnboardingWelcomeCard**（欢迎卡）| onboarding 是对话流程 | Agent 对话引导，脚手架足够具体的首句问题 |

已标记 `deprecated: true`，新用户不再触发，老用户数据保留 90 天后清理。**新开发不得使用**这三种 card_type。

### 5.2 新增 card_type 的 6 步 checklist

1. **提案**：一页产品 / 交互草案，定 attention mode、用户心智、核心场景
2. **评审**：对照本文档框架——三层权力是否清晰？北极星是否遵守？能否用现有 card_type 的 variant 承接（避免增表）？
3. **Schema**：定义 payload 字段 + action_id 白名单 + state 转换图
4. **注册**：`registry.js` 添加 + `cardSummary.js` 补 resolveMeta / resolveTitle / resolveSubtitle / resolveDurationLabel 分支
5. **实现**：Vue 组件 + 权界表 + 反例（至少 1 个）
6. **文档**：本文档 §3 追加一节，§4.1 追加生成规则

### 5.3 弃用流程

发现某 card_type 不再需要（或被 variant 合并吸收）时：

1. 在本文档标 `deprecated: true`，`cardSummary.js` 里补 `deprecated: true` 元信息
2. 停止模型生成（prompt 更新）
3. 前端保留渲染器 90 天（老用户数据回溯）
4. 清理后端存量，移除渲染器，更新本文档 §5.1

---

## 附录

### A. 典型事件流范本

**A.1 首次使用**

```
用户打开 → Agent 流式首句（脚手架型问题："你准备考研吗？还有多久？哪门最弱？"）
       → 对话收集基本信息
       → 模型推 SelfAssessmentCard（canvas）
         · Agent 一科一科引导对话
         · 对话-结构同步填入表格
       → 用户 submit
       → 模型推 QuestionCard(diagnostic)（immersive，8 题）
       → 用户 submit
       → 模型生成 SessionSummaryCard(diagnostic)（canvas）
       → 2-3 秒后 Agent 开口分析
       → 模型生成 PlanCard(long_term)（canvas）
         · 用户在对话里讨论调整
         · 每轮生成新版 PlanCard（payload.version+1）
       → 用户点"采纳"
       → 完成 onboarding
```

**A.2 日常一次练习闭环**

```
用户打开 → Agent 一句引导（"继续昨天的任务？"）
       → 模型生成 PlanCard(today)（canvas）
       → 用户点"做 10 道链表练习"任务
       → 模型生成 QuestionCard(practice)（immersive）
         · 自由跳题、划选问 AI、可暂存
       → 用户 submit
       → 原 QuestionCard morph 成 canvas（降为 tile）
       → SessionSummaryCard 立即出现（无需模型决策）
       → PlanPolicy 评估本次结果；若触发候选，同步 PlanAdjustmentCard
       → canvas 左侧 Agent 流式思考，2-3 秒后第一句开口
       → 模型推 ConceptExplanationCard（canvas，讲 3 道错题涉及的知识点）
       → 用户对话深入、批注、追加
       → 关闭讲解卡
       → 模型继续消息流推下一任务 or 停住等用户
       → ...
       → 22:30 若未复盘：DailyRetrospectiveCard 兜底
```

### B. 本地存储约定

| Key | 用途 | 生命周期 |
|---|---|---|
| `agent:card-draft:<cardType>:<cardId>` | session 答题草稿 | submit 或 dismissed 时清理 |
| `agent:user-profile:coach-persona` | 教练人格偏好 | 持久（同步后端） |
| `agent:user-profile:last-seen` | 上次使用时间戳 | 持久 |

### C. 错题本毕业 / 到期的模型约束

模型在决定错题是否毕业（从错题本消失）或到期（今日推荐复习）时，须综合：

- **遗忘曲线**：记录的错误时间、上次复习时间、间隔重复算法建议
- **章节权重**：该章节在考纲里的权重、用户的整体薄弱度
- **最近正确率**：近 N 次该错题的复习成绩
- **计划节奏**：当前是平稳期 / 冲刺期
- **用户偏好**：用户是否曾踢出过类似题（"别再推给我"信号）

模型必须在生成 WrongBookCard 或 ReviewQuestionCard 时，能在 `origin.label` 里给出简短的推荐理由（"最近 3 天未复习 + OS 章节权重高"）。

### D. 教练人格语气对照表

| 场景 | 温和派 | 陪练派 | 自适应 |
|---|---|---|---|
| 用户请求放弃今日计划 | "好的，那今天就当休息。" | "连续两天了，我们只做 20 分钟？" | 看近期响应选一个 |
| 用户答对一道难题 | "不错。" | "这题是本周最难的一道，稳。" | 看近期肯定偏好选一个 |
| 用户连续 3 天时长下滑 | "这周节奏轻一些？" | "这是本周第 3 次中断，是哪里不顺吗？" | 看用户对坦率反馈的接受度选一个 |
| 用户问"我进步了吗？" | "看数据确实在稳步向上。" | "数据结构稳了，但 OS 还没碰够。" | 按数据实情 + 用户偏好选详略 |

---

**文档版本**：v1.0  
**最近更新**：2026-04-24  
**后续演进**：按 §5.2 新增流程补录；重大重构需在此处留版本说明。
