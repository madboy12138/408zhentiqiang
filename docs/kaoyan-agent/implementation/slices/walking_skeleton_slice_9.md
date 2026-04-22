# Walking Skeleton — Slice 9：Ad-hoc 概念学习（Journey #12 `learn_concept` 分支）

**锚决策：** [web_first_pivot.md](../../decisions/web_first_pivot.md)（2026-04-22 pivot）；[kaoyan_agent_slice_plan.md](../kaoyan_agent_slice_plan.md)；[agent_protocol_1_dialogue.md](../../protocol/agent_protocol_1_dialogue.md)（D4 tool-calling）；[agent_protocol_2_cards.md](../../protocol/agent_protocol_2_cards.md)（concept_explanation_card）；[journey_12_ad_hoc_learning.md](../../journeys/journey_12_ad_hoc_learning.md)（A1–A12 sub-decisions）；[journey_7_inline_question.md](../../journeys/journey_7_inline_question.md)；[./walking_skeleton_slice_8.md](./walking_skeleton_slice_8.md)（tool-calling 编排地基 + §13.1 副作用工具硬前置）

**目标：** 在 Slice 8 落地的 home-origin tool-calling 编排环路上，把 Journey #12 的 **`learn_concept`** 分支跑通。用户在 home-origin inline thread 打字"我想学 B+ 树"→ 后端先跑 `classify_ad_hoc_intent` 拿到意图分类与候选 pointId → 命中 `learn_concept` 分支后调 `fetch_concept_explanation` 取/生成讲解（按 pointId 全局缓存）→ 调首个**副作用工具** `write_learning_activity` 落 `LearningActivity(type='concept_explained', alignment, ad_hoc_intent_id)` 和 `AdHocIntent` 行 → 同事务 emit `concept_explanation_card` 到 inline thread → LLM 串一段总结文字收尾。Slice 9 是 Journey #12 主链路第一片：意图分类 + 概念讲解 + 偏离判定 + 证据写入；其他分支（`practice_topic` / `switch_plan` / `watch_lecture`）一律延后。

**前置：** `feature/kaoyan-agent` 含 Slice 1–8。Slice 8 commit（合入 `feature/kaoyan-agent` 的 `feat(agent): orchestrated turn runtime with 3-round cap`）已就绪 `services/tools/{registry,base}` + `to_deepseek_tools` + `run_orchestrated_turn` 3 轮循环 + `_execute_tool_call` JWT 覆写 + `tool.call/tool.result` SSE + `home_ask_agent_card`。Slice 9 **复用** 这条编排通道，只新增工具与新增卡，不再分叉新 runtime。Slice 8 §13.1 列出的 **"副作用工具硬前置"** 4 条（DB statement_timeout / HTTP read timeout / 线程池监控 / 泄漏断言）必须在 Slice 9 第一个副作用工具落库前完成；本切片把它们与 `write_learning_activity` 同 PR 落地。

---

## 0. Slice 8 落地实况（Slice 9 的前置基线）

| 项 | 落地状态 | Slice 9 关系 |
|---|---|---|
| [tools/registry.py](../../../../apps/agent/app/services/tools/registry.py) `register_tool / lookup / to_deepseek_tools` | 装饰器 + Pydantic→JSONSchema | Slice 9 复用，不改 registry 接口；新增 3 个工具 |
| [tools/](../../../../apps/agent/app/services/tools/) `get_today_plan / get_mastery_summary` | 2 个只读烟雾工具 | Slice 9 保留；只读工具继续与新副作用工具共存 |
| [inline_service.py](../../../../apps/agent/app/services/inline_service.py)::`run_orchestrated_turn` | 3 轮循环 + 第 4 轮 `tool_choice='none'` 兜底 | Slice 9 **不改循环结构**；只把 `to_deepseek_tools()` 的工具集扩成 5 个；增 `_execute_tool_call` 内 emit `content.delta type=card` 的支持（fetch_concept_explanation 触发） |
| [inline_service.py](../../../../apps/agent/app/services/inline_service.py)::`_execute_tool_call` | 入参校验 + 超时 + JWT 覆写 + `tool.call/tool.result` 写入 | Slice 9 给签名加 `emit_card_part: Callable`，工具内可在执行成功时回调 emit 卡片 part |
| [home_ask_agent_card](../../../../apps/agent/app/cards/home_ask_agent_card.py) | 单按钮入口卡 | 不改；Slice 9 的入口仍是这张卡 → home-origin inline thread |
| [deepseek.py](../../../../apps/agent/app/services/deepseek.py)::`stream_chat_completion` | 支持 `tools/tool_choice` + `ToolCallAssembler` | Slice 9 增"非流式 JSON"调用入口 `chat_completion_json`（用于 `classify_ad_hoc_intent` 内部，单次结构化输出，response_format=json_object） |
| [home_orchestrator.md](../../../../apps/agent/app/prompts/home_orchestrator.md) | v1.0 system prompt | Slice 9 升 v1.2：补充"未识别为 408 知识点时如何应答"段落；指引 LLM 在用户提"想学/讲讲 X" 时优先调 `classify_ad_hoc_intent`，并约束概念卡出现后不复述卡片正文 |
| [LearningActivity.alignment](../../../../apps/agent/app/models/learning_activity.py) | `String(16) default='aligned'`，**无 CHECK** | Slice 9 加 CHECK `alignment IN ('aligned','ad_hoc_nearby','ad_hoc_far')`；Slice 2 之后所有历史行 `alignment='aligned'`，CHECK 兼容 |
| `messages.role` allowlist | 自由文本，未做 CHECK | 不动 |
| 前端 [useAgentInlineStore](../../../../apps/web/src/stores/useAgentInlineStore.js) + [ToolCallPart](../../../../apps/web/src/components/agent/parts/ToolCallPart.vue) | tool.call/tool.result 折叠条目 | Slice 9 复用；inline thread 内新增 `content.delta type=card` 渲染分支，并保留已有 `card.update` patch 能力 |
| Slice 8 §13.1 "副作用工具硬前置" | 列条款，未实施 | **Slice 9 必须实施 4 条**：详见 §11；与首个副作用工具 PR 同提交 |

---

## 1. 产品口径（Journey #12 A1 / A2 / A3 / A4 / A8 / A9 / A10 / A11 / A12 + 本地 S9-A ~ S9-K）

Journey #12 已确认的 12 项 sub-decisions 中 **Slice 9 做** 的：

| # | 决策 | Slice 9 落地 |
|---|------|-------------|
| **A1** | 意图识别 = DeepSeek structured JSON output | `classify_ad_hoc_intent` 工具内部走 `chat_completion_json`（非流式 + `response_format=json_object`）；prompt `prompts/classify_intent.md` v1.0 |
| **A2** | 知识点识别 = LLM 直接给 pointId（56 个列表塞 prompt） | `app/data/syllabus_408.json` 预置 56 条 `{point_id, name, subject, chapter}`；编译 prompt 时全量注入 |
| **A3** | 讲解段长度 = 3-5 段 | `prompts/concept_explain.md` 已存在（Slice 6 inline 的复用版），**新增 v1.1**：约束分段 3-5 段，每段 ≤ 200 字；KaTeX 公式 / 代码围栏允许 |
| **A4** | 讲解缓存 = 按 pointId 缓存通用版；"再讲一遍"重生成 | `concept_explanations` 表 `UNIQUE(point_id) WHERE is_shared=TRUE`；`fetch_concept_explanation(point_id, force_refresh=False)` 默认查缓存命中即返；`force_refresh=True` 重生成但**不**持久化（个性化版本 v1.1） |
| **A8** | 练一练题单来源 = 纯题库按 pointId 抽 | **不做**（延后 Slice 10 一起做 `practice_topic` 分支） |
| **A9** | 首页呈现 = 计划外独立分组显示 | **不做**首页分组 UI（延后）；Slice 9 概念卡只渲染在 inline thread 内 |
| **A10** | 超范围内容 = 简单回答 + 标注"不计学习活动" | `classify_ad_hoc_intent` 返回 `out_of_scope=true` 时，runtime 跳过 `fetch_concept_explanation` 与 `write_learning_activity`；LLM 收到 result 后自然语言回答 + 卡不创建 |
| **A11** | 学概念后测验 = 可选，按钮触发 | concept_explanation_card 上的 "刷 3 题巩固" 按钮**显式**渲染但 `disabled=true`（占位，Slice 10 接 handler）|
| **A12** | 意图置信度阈值 = 0.7 | 编排 runtime 根据 `classify_ad_hoc_intent.result.confidence < 0.7` 时让 LLM 反问"想学概念、刷题还是看视频？"；不再调后续工具 |

Journey #12 **Slice 9 不做** 的（延后 / scope-cut）：

| # | 决策 | 推迟到 |
|---|------|------|
| A5 | 加入今日计划插入位置 | Slice 12（`switch_plan` 全链路） |
| A6 | 临时换科粒度 | Slice 12 |
| A7 | 跨科偏离阈值（连续 5 次 `ad_hoc_far` 主动推 replan） | Slice 11（`replan_suggestion_card` + `ad_hoc_far_counter_service`）|
| A8 | 练一练题单 | Slice 10 |
| A9 | 首页计划外独立分组 | 独立 UI 补丁 slice |
| `switch_plan` / `practice_topic` / `watch_lecture` 分支 | Slice 10 / 12 / Journey #3 track |

Slice 9 本地决策（S9-A ~ S9-K）：

| # | 决策 | 含义 |
|---|------|------|
| **S9-A** | 0007 迁移 = `ad_hoc_intents` 新表 + `concept_explanations` 新表 + `learning_activities` 加 `ad_hoc_intent_id FK NULL` + `learning_activities.alignment` 加 CHECK | 详见 §3.1；都是 `kaoyan_agent` schema 内；不动 `learning_activities.type / ref_type` allowlist（`concept_explained` / `concept_explanation` 自 Slice 2 起已在 allowlist） |
| **S9-B** | 意图分类是工具，不是 runtime 内置步骤 | 注册为 `classify_ad_hoc_intent` 工具暴露给 LLM；编排 prompt 里**强调**"用户提'想学/讲讲/什么是 X' 时优先调用此工具"。这样 1) 与 D4 协议"LLM 自决工具"一致；2) 用户问"今天什么计划"等不会误触发分类；3) 错误流（confidence 低 / out_of_scope）由 LLM 自然兜底，不需 runtime 分支判断 |
| **S9-C** | `fetch_concept_explanation` 是副作用工具 | 不写 `learning_activities`（那由 LLM 自己再调 `write_learning_activity` 完成）；缓存命中 → 直返 + emit `content.delta type=card` 推 `concept_explanation_card` 到 inline thread；缓存未命中 → 调 DeepSeek 生成 explanation_md → INSERT `concept_explanations(is_shared=TRUE)` → 同上 emit。**emit 走 `_execute_tool_call` 的 `emit_card_part` 回调**（不在 tool 内部直接调 thread_events，避免事务/会话耦合）。该工具可能外部 HTTP + INSERT，因此 `is_side_effect=True` |
| **S9-D** | `write_learning_activity` 是首个副作用工具 | MVP **仅支持** `type='concept_explained'`；其他 `type` → 返回 `tool_result.error={code:'unsupported_activity_type'}`；写一事务：`AdHocIntent` insert → `LearningActivity` insert（`alignment` 由 `_compute_alignment` 服务依据 `point_ids ∩ today_plan_task.point_ids` / 同/跨科判定）|
| **S9-E** | alignment 三档判定 = 服务侧不依赖 LLM 输入 | LLM 不传 alignment；服务侧 `_compute_alignment(db, user_id, point_ids)`：① 与今日 plan_task.point_ids 有交集 → `aligned`；② 同科目不同章节 → `ad_hoc_nearby`；③ 跨科目 → `ad_hoc_far`。判定输入只来自 `syllabus_408.json` + `plan_tasks` 行；LLM 即便瞎写 alignment 也被忽略（与 S8-C JWT user_id 覆写同精神） |
| **S9-F** | 概念缓存按 pointId 全局共享 | `concept_explanations(point_id, is_shared=TRUE)` UNIQUE；不按 user_id 区分；"再讲一遍" 走 `force_refresh=True` 重生成但不持久化新行（避免缓存爆涨），工具结果 `concept_explanation_id=None`，后续 write 走 point_id 兜底 ref_id；用户个性化版本 (`is_shared=FALSE`) 延后 v1.1 |
| **S9-G** | 概念卡 actions = 仅展示性 + 1 占位按钮 | actions：`mark_helpful`（client-only thumbs，立即本地切换 `liked=true`，不写 DB —— A11 的"liked" 字段持久化延后）+ `practice_with_concept`（`disabled=true` 占位，按钮可见但点不响应；Slice 10 接 handler）；不放"加入今日计划"按钮（Slice 12 上） |
| **S9-H** | 连续 5 次 `ad_hoc_far` → 不主动推 replan_suggestion_card | Slice 9 只在 `ad_hoc_intents.alignment` 上累加，不主动行动；A7 的 5 次阈值 + replan_suggestion_card 推送是 Slice 11 范围 |
| **S9-I** | 56 个 pointId 注入 prompt = 编译时 fs.read | `app/prompts/classify_intent.md` 用 `{syllabus_json}` 占位符，调用方把 `syllabus_408.json` 序列化后填入；不做运行时拼接缓存（48KB 量级 prompt，DeepSeek 接受） |
| **S9-J** | 副作用工具硬前置就位 | §11 4 条全部实施；与本 PR 同提交（不是单独前置 PR） |
| **S9-K** | `messages.meta.tool_rounds` 摘要扩字段 | `meta.tool_rounds[]` 每项追加 `side_effects: list[str]`（如 `["learning_activity_written:<la_id>", "concept_card_part_emitted:<card_id>"]`）；便于排查"为啥这条 message 写了 LA"——Slice 8 只记 `name/duration/status`，Slice 9 起加副作用证据 |

固定参数（代码常量 / settings）：

- `ad_hoc_intent_confidence_threshold = 0.7`
- `concept_explanation_max_segments = 5` / `concept_explanation_min_segments = 3`
- `concept_explanation_segment_max_chars = 200`
- `concept_explanation_llm_timeout_seconds = 30`
- `concept_explanation_tool_timeout_seconds = 35`
- `classify_intent_llm_timeout_seconds = 25`
- `classify_intent_tool_timeout_seconds = 30`
- `deepseek_connect_timeout_seconds = 10`
- `inline_llm_timeout_seconds = 120`
- `inline_llm_stream_idle_seconds = 45`
- `tool_db_statement_timeout_ms = 7500`（= `tool_execution_timeout_seconds * 1000 - 500`，§11 第 1 条）
- `tool_http_read_timeout_seconds = 7`（§11 第 2 条）
- Prompt 版本：`prompts/classify_intent.md` v1.0；`prompts/concept_explain.md` 升 v1.1；`prompts/home_orchestrator.md` 升 v1.2

---

## 2. 范围

**做：**

- 0007 迁移：建 `ad_hoc_intents` 与 `concept_explanations` 两张表；扩 `learning_activities` 加 `ad_hoc_intent_id` 列 + alignment CHECK
- 后端：
  - `services/tools/classify_ad_hoc_intent.py`（新工具，DeepSeek json_object 内部调用）
  - `services/tools/fetch_concept_explanation.py`（新工具，缓存查询 + LLM 生成 + emit `content.delta type=card`）
  - `services/tools/write_learning_activity.py`（新工具，首个副作用工具；`type='concept_explained'` only）
  - `services/tools/__init__.py` 追加 3 个 import 触发注册
  - `services/concept_service.py`（新）：`fetch_or_generate_concept_explanation(db, *, point_id, force_refresh) -> ConceptExplanation`
  - `services/alignment_service.py`（新）：`compute_alignment(db, *, user_id, point_ids) -> Literal['aligned','ad_hoc_nearby','ad_hoc_far']`
  - `services/syllabus_service.py`（新）：`load_syllabus() -> list[dict]` + 进程内 lru_cache；`subject_of(point_id)` / `chapter_of(point_id)` 工具方法
  - `services/inline_service.py::_execute_tool_call`：签名扩 `emit_card_part: Callable[[dict], None]`；调用时把"emit 卡"上下文交给工具实现 —— 工具实现按需调用即可（不是必须）
  - `services/inline_service.py::run_orchestrated_turn`：把 `emit_card_part` 闭包传入 `_execute_tool_call`；闭包内组装并发布 `content.delta type=card` SSE 事件到当前 inline thread；assistant message `meta.tool_rounds[].side_effects` 同步追加
  - `services/deepseek.py`：新增 `chat_completion_json(messages, *, response_schema=None, timeout)` 非流式 JSON 入口（不在 SSE 流上）；与 Slice 3 `services/llm_plan.py` 已用的 `response_format=json_object` 调用形态一致，提取为可复用 helper
  - `services/inline_service.py`：`_load_prompt_inputs` 增 syllabus 上下文（仅在 home-origin 注入，practice/review inline 不带）—— 也可以放在工具 prompt 内部不污染主 prompt；本 slice 选**工具内部 prompt 注入**，主 system prompt 不动
  - `services/background_tasks.py` / 引擎层：实施 §11 4 条副作用工具硬前置（DB statement_timeout / HTTP timeout / 线程池监控 / 验收脚本）
  - `models/ad_hoc_intent.py`（新 ORM）；`models/concept_explanation.py`（新 ORM）；`models/learning_activity.py` 加 `ad_hoc_intent_id` 列
  - `app/cards/concept_explanation_card.py`（卡 builder）
  - `app/data/syllabus_408.json`（56 条）
  - `app/prompts/classify_intent.md`（v1.0）
  - `app/prompts/concept_explain.md` 升 v1.1
  - `app/prompts/home_orchestrator.md` 升 v1.2
- 协议：
  - `docs/kaoyan-agent/protocol/card_schemas/concept_explanation.schema.json` 已有，**按 Slice 9 实际 actions 收敛**：`actions=[mark_helpful, practice_with_concept]`；删除 `liked` 字段（Slice 9 不持久化）；其它字段保留
- 前端：
  - `components/agent/cards/ConceptExplanationCard.vue`（新 renderer，Markdown + KaTeX 复用 `MarkdownPart` + 2 actions）
  - `components/agent/cards/registry.js` 注册 `concept_explanation_card`
  - `useAgentInlineStore.js`：消息流内消费 `content.delta type=card` 并保留 `card.update` patch；Slice 9 把 `concept_explanation_card` 视为 inline 内卡（与 home thread 内卡的渲染共用 `CardPart`）
  - 不新增路由 / view / composable
- 验收：§12 共 14 条 merge gate
- 测试：
  - `apps/agent/tests/test_slice9_classify_intent.py`：mock DeepSeek 返回各分类 + confidence 低 + out_of_scope；schema 校验
  - `apps/agent/tests/test_slice9_concept.py`：缓存命中复用 / 缓存未命中生成 / force_refresh 不持久化 / LLM 失败兜底
  - `apps/agent/tests/test_slice9_alignment.py`：三档判定（aligned / ad_hoc_nearby / ad_hoc_far）/ 跨科 / 多 pointId
  - `apps/agent/tests/test_slice9_write_learning_activity.py`：成功 / 不支持的 type / DB statement_timeout / 连接池泄漏断言
  - `apps/agent/tests/test_slice9_orchestration.py`：端到端串 3 工具 + 卡发射 + meta.tool_rounds.side_effects
  - `apps/web/tests/unit/components/agent/ConceptExplanationCard.spec.js`：渲染 / 折叠 / mark_helpful 本地切换 / practice_with_concept disabled
  - `apps/web/tests/slice9-ad-hoc-learning.edge.spec.js`：Playwright 端到端

**不做（明确推迟）：**

- `practice_topic` 分支（按 pointId 抽题、`search_questions_by_point`、`create_ad_hoc_practice_session`）→ Slice 10
- `switch_plan` 分支（`StudyPlan.manual_override` / `propose_plan_swap` / `apply_plan_swap` / 永久 regenerate / 24h 撤销）→ Slice 12
- `watch_lecture` 分支（依赖 Journey #3 数据连接器）→ Journey #3 track
- 复盘双栏融合（计划内 / 计划外两段；偏离 ≤ 20% / > 50% 阈值文案）→ Slice 11
- 主动推 `replan_suggestion_card`（连续 5 次 `ad_hoc_far`）→ Slice 11
- 概念卡 "加入今日计划" 按钮 handler → Slice 12
- 概念卡 "刷 3 题巩固" 按钮 handler → Slice 10（Slice 9 仅渲染 disabled 占位）
- `liked` 持久化（thumbs 永久态、推荐反馈）→ v1.1
- 概念个性化版本 `is_shared=FALSE` → v1.1
- 多 pointId 同次提问的多卡发射（一次提问只发 1 张概念卡，对应主候选 pointId）→ v1.1
- 概念卡前端"展开/收起 explanation_md" 折叠态 → v1.1（默认全展开）
- 跨 inline thread 的概念历史回看 → v1.1
- 意图分类 prompt 多模型路由（DeepSeek-V2 / V3 之外）→ 独立模型路由 slice
- `tool.call/tool.result` 之外的 tool observability 表（`tool_invocations`）→ Observability slice

---

## 3. 数据模型

### 3.1 0007 迁移

`apps/agent/alembic/versions/0007_slice9_adhoc_learning.py`：

```python
revision = "0007_slice9_adhoc_learning"
down_revision = "0006_slice7_retrospective"

def upgrade() -> None:
    # 1. ad_hoc_intents
    op.create_table(
        "ad_hoc_intents",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("user_id", sa.Integer(),
                  sa.ForeignKey("public.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("thread_id", sa.Uuid(),
                  sa.ForeignKey("kaoyan_agent.threads.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_message_id", sa.Uuid(),
                  sa.ForeignKey("kaoyan_agent.messages.id", ondelete="SET NULL"), nullable=True),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("classified_type", sa.String(length=32), nullable=False),
        sa.Column("classified_confidence", sa.Float(), nullable=False),
        sa.Column("point_ids_detected", JSONB_TYPE, server_default=sa.text("'[]'"), nullable=False),
        sa.Column("alignment", sa.String(length=16), nullable=True),  # 异步在 write_learning_activity 时回填
        sa.Column("out_of_scope", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "classified_type IN ('learn_concept','practice_topic','watch_lecture',"
            "'switch_plan','clarify_question','off_topic','out_of_scope')",
            name="ck_ad_hoc_intents_type",
        ),
        sa.CheckConstraint("classified_confidence BETWEEN 0 AND 1", name="ck_ad_hoc_intents_conf"),
        sa.CheckConstraint(
            "alignment IS NULL OR alignment IN ('aligned','ad_hoc_nearby','ad_hoc_far')",
            name="ck_ad_hoc_intents_alignment",
        ),
        schema="kaoyan_agent",
    )
    op.create_index("idx_ahi_user_created", "ad_hoc_intents",
                    ["user_id", "created_at"], schema="kaoyan_agent")
    op.create_index("idx_ahi_user_alignment", "ad_hoc_intents",
                    ["user_id", "alignment", "created_at"], schema="kaoyan_agent",
                    postgresql_where=sa.text("alignment IS NOT NULL"))

    # 2. concept_explanations
    op.create_table(
        "concept_explanations",
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("point_id", sa.String(length=64), nullable=False),
        sa.Column("point_name", sa.String(length=128), nullable=False),
        sa.Column("subject", sa.String(length=4), nullable=False),
        sa.Column("chapter", sa.String(length=64), nullable=True),
        sa.Column("explanation_md", sa.Text(), nullable=False),
        sa.Column("model", sa.String(length=32), server_default="deepseek-chat", nullable=False),
        sa.Column("prompt_version", sa.String(length=8), server_default="1.1", nullable=False),
        sa.Column("is_shared", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True),
                  server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("subject IN ('DS','CO','OS','CN')", name="ck_concept_explanations_subject"),
        schema="kaoyan_agent",
    )
    # 共享版按 point_id 唯一
    op.create_index(
        "uq_ce_point_shared", "concept_explanations", ["point_id"],
        unique=True, schema="kaoyan_agent",
        postgresql_where=sa.text("is_shared = TRUE"),
    )

    # 3. learning_activities：加 ad_hoc_intent_id + alignment CHECK
    op.add_column(
        "learning_activities",
        sa.Column(
            "ad_hoc_intent_id", sa.Uuid(),
            sa.ForeignKey("kaoyan_agent.ad_hoc_intents.id", ondelete="SET NULL"),
            nullable=True,
        ),
        schema="kaoyan_agent",
    )
    op.create_index(
        "idx_la_ad_hoc_intent", "learning_activities", ["ad_hoc_intent_id"],
        schema="kaoyan_agent",
        postgresql_where=sa.text("ad_hoc_intent_id IS NOT NULL"),
    )
    op.create_check_constraint(
        "ck_learning_activities_alignment",
        "learning_activities",
        "alignment IN ('aligned','ad_hoc_nearby','ad_hoc_far')",
        schema="kaoyan_agent",
    )

def downgrade() -> None:
    op.drop_constraint("ck_learning_activities_alignment", "learning_activities",
                       schema="kaoyan_agent", type_="check")
    op.drop_index("idx_la_ad_hoc_intent", table_name="learning_activities", schema="kaoyan_agent")
    op.drop_column("learning_activities", "ad_hoc_intent_id", schema="kaoyan_agent")
    op.drop_index("uq_ce_point_shared", table_name="concept_explanations", schema="kaoyan_agent")
    op.drop_table("concept_explanations", schema="kaoyan_agent")
    op.drop_index("idx_ahi_user_alignment", table_name="ad_hoc_intents", schema="kaoyan_agent")
    op.drop_index("idx_ahi_user_created", table_name="ad_hoc_intents", schema="kaoyan_agent")
    op.drop_table("ad_hoc_intents", schema="kaoyan_agent")
```

> 兼容性：Slice 2 起 `learning_activities.alignment` 默认 `aligned`，所有历史行 = `aligned`，CHECK 约束兼容。Slice 9 之后所有 INSERT 必须显式给三档之一，否则 23514。

### 3.2 ORM

`models/ad_hoc_intent.py`：

```python
class AdHocIntent(Base):
    __tablename__ = "ad_hoc_intents"
    __table_args__ = (..., {"schema": "kaoyan_agent"})

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("public.users.id"), nullable=False)
    thread_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), nullable=False)
    source_message_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    classified_type: Mapped[str] = mapped_column(String(32), nullable=False)
    classified_confidence: Mapped[float] = mapped_column(Float, nullable=False)
    point_ids_detected: Mapped[list] = mapped_column(JSONB_TYPE, default=list, nullable=False)
    alignment: Mapped[str | None] = mapped_column(String(16), nullable=True)
    out_of_scope: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
```

`models/concept_explanation.py`：

```python
class ConceptExplanation(Base):
    __tablename__ = "concept_explanations"
    __table_args__ = ({"schema": "kaoyan_agent"},)

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    point_id: Mapped[str] = mapped_column(String(64), nullable=False)
    point_name: Mapped[str] = mapped_column(String(128), nullable=False)
    subject: Mapped[str] = mapped_column(String(4), nullable=False)
    chapter: Mapped[str | None] = mapped_column(String(64), nullable=True)
    explanation_md: Mapped[str] = mapped_column(Text, nullable=False)
    model: Mapped[str] = mapped_column(String(32), default="deepseek-chat")
    prompt_version: Mapped[str] = mapped_column(String(8), default="1.1")
    is_shared: Mapped[bool] = mapped_column(Boolean, default=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
```

`models/learning_activity.py` 增列：

```python
ad_hoc_intent_id: Mapped[UUID | None] = mapped_column(
    Uuid(as_uuid=True),
    ForeignKey("kaoyan_agent.ad_hoc_intents.id", ondelete="SET NULL"),
    nullable=True,
)
```

### 3.3 Syllabus 数据

`apps/agent/app/data/syllabus_408.json`（精简列表，56 条）：

```json
[
  {"point_id": "ds.linear.array",   "name": "数组与顺序表",   "subject": "DS", "chapter": "线性表"},
  {"point_id": "ds.linear.linkedlist", "name": "链表",        "subject": "DS", "chapter": "线性表"},
  {"point_id": "ds.tree.bptree",    "name": "B+ 树",          "subject": "DS", "chapter": "树与森林"},
  ...
  {"point_id": "co.cpu.pipeline",   "name": "流水线",         "subject": "CO", "chapter": "中央处理器"},
  ...
  {"point_id": "os.sync.semaphore", "name": "信号量",         "subject": "OS", "chapter": "进程同步"},
  ...
  {"point_id": "cn.transport.tcp.congestion", "name": "TCP 拥塞控制", "subject": "CN", "chapter": "传输层"}
]
```

约束：
- `point_id` 唯一；用 `subject` 前缀（`ds.` / `co.` / `os.` / `cn.`）
- `subject` 取 4 值（与 `concept_explanations.subject` CHECK 一致）
- 启动时校验：`syllabus_service.load_syllabus()` 解析后检查无重复 point_id；测试断言 56 条 + 4 科覆盖全

---

## 4. 协议扩展

### 4.1 SSE 事件

无新增事件名。复用：

- `tool.call` / `tool.result`（Slice 8 已实现）
- `content.delta type=card`（Slice 9 新增使用方式）—— Slice 9 通过 `_execute_tool_call.emit_card_part` 在工具成功执行后回调发射 `concept_explanation_card`
- `card.update`（Slice 1 已实现）—— 仍保留为已有卡片 patch 通道；Slice 9 的卡创建不走该事件

事件序列（一次完整 ad-hoc learn_concept turn）：

| seq | event_name | payload 摘要 |
|----:|---|---|
| 1 | `message.start` | role=user |
| 2 | `content.delta` | type=text，用户问句 "我想学 B+ 树" |
| 3 | `message.end` | stop_reason=complete |
| 4 | `message.start` | role=assistant |
| 5 | `tool.call` round=1 | name=`classify_ad_hoc_intent`, args={query:"我想学 B+ 树"} |
| 6 | `tool.result` | result={type:'learn_concept', confidence:0.93, point_ids:['ds.tree.bptree']} |
| 7 | `tool.call` round=2 | name=`fetch_concept_explanation`, args={point_id:'ds.tree.bptree'} |
| 8 | `content.delta` | type=card, card=concept_explanation_card state=active payload={...} |
| 9 | `tool.result` | result={concept_explanation_id:'...', explanation_md:'...', cached:true} |
| 10 | `tool.call` round=3 | name=`write_learning_activity`, args={type:'concept_explained', point_ids:['ds.tree.bptree'], concept_explanation_id:'...'} |
| 11 | `tool.result` | result={learning_activity_id:'...', alignment:'ad_hoc_nearby', ad_hoc_intent_id:'...'} |
| 12..N | `content.delta` | type=text，LLM 收尾文字"已为你讲解 B+ 树..." |
| N+1 | `content.delta` | type=followup_actions |
| N+2 | `message.end` | stop_reason=complete |

> 注意 `content.delta type=card` (seq 8) 在对应 `tool.result` (seq 9) **之前** emit —— `_execute_tool_call` 内的执行顺序是：emit `tool.call` → 跑 executor → executor 调 `emit_card_part` → emit `tool.result`。这个时序对前端友好（卡先出现，工具状态再确认）。

### 4.2 工具间的 OpenAI tool_calls 历史

3 工具串调 = 3 轮 LLM。每轮 prompt 携带前序 `tool_calls + tool_result`（Slice 8 `build_orchestrated_prompt` 已支持）。Slice 9 不改这套格式。

3 轮 = `max_tool_rounds` 上限（Slice 8 设 3）。注意：

- 最坏情况一次 ad-hoc learn_concept turn 跑满 3 轮工具调用 + 第 4 轮文本兜底
- 如果用户 confidence < 0.7 → LLM 拿到 result 后**不**调 fetch/write，第 2 轮直接出反问文本（用 1 轮即可）
- 如果 out_of_scope=true → LLM 第 2 轮直接出"超 408 范围"文本

3 轮上限不需要 Slice 9 调整；但要在测试中明确覆盖"3 工具串调成功"路径。

### 4.3 `concept_explanation_card` 收敛

`docs/kaoyan-agent/protocol/card_schemas/concept_explanation.schema.json` 修改：

```json
{
  "$id": "kaoyan_agent/cards/concept_explanation.schema.json",
  "title": "Concept Explanation Card Payload",
  "type": "object",
  "required": ["concept_explanation_id", "point_id", "point_name", "subject",
               "explanation_md", "alignment"],
  "additionalProperties": false,
  "properties": {
    "concept_explanation_id": {"type": "string", "format": "uuid"},
    "point_id":   {"type": "string"},
    "point_name": {"type": "string"},
    "subject":    {"enum": ["DS","CO","OS","CN"]},
    "chapter":    {"type": "string"},
    "in_today_plan": {"type": "boolean"},
    "alignment": {"enum": ["pending","aligned","ad_hoc_nearby","ad_hoc_far"]},
    "explanation_md": {"type": "string"},
    "generated_at":   {"type": "string", "format": "date-time"},
    "is_shared": {"type": "boolean"},
    "related_questions": {
      "type": "array",
      "items": {
        "type": "object",
        "required": ["question_uid"],
        "properties": {
          "question_uid": {"type": "string"},
          "title": {"type": "string"},
          "year": {"type": "integer"}
        }
      }
    }
  }
}
```

变更摘要：① `alignment` 提为必填；② 删除 `liked`（不持久化）；③ 删除 `related_lectures`（依赖 lecture 数据）；④ MVP `related_questions` 留空（`[]`）—— 题库 join 延后 Slice 10。

actions（顶层而非 payload，与卡协议保持一致）：

```json
[
  {"action_id":"mark_helpful",         "label":"有帮助",      "kind":"secondary","handler":"client"},
  {"action_id":"practice_with_concept","label":"刷 3 题巩固","kind":"primary",  "handler":"server",
   "disabled": true, "disabled_reason": "Slice 10 上线后启用"}
]
```

### 4.4 `cards/action` 新 actions

| card_type | action_id | handler | 备注 |
|---|---|---|---|
| `concept_explanation_card` | `mark_helpful` | client | 仅前端切换 thumbs；不调后端；服务端**不**注册 handler |
| `concept_explanation_card` | `practice_with_concept` | server (disabled) | Slice 9 不实现；Slice 10 接入 `practice_topic` 分支 |

---

## 5. Tool 设计

### 5.1 `classify_ad_hoc_intent`

```python
class ClassifyAdHocIntentArgs(BaseModel):
    query: str = Field(..., min_length=1, max_length=500)
    model_config = ConfigDict(extra="forbid")

class IntentResult(BaseModel):
    intent_type: Literal["learn_concept","practice_topic","watch_lecture",
                         "switch_plan","clarify_question","off_topic","out_of_scope"]
    confidence: float = Field(..., ge=0.0, le=1.0)
    point_ids: list[str] = []          # 命中的 syllabus point_id；最多 3 个
    normalized_query: str | None = None
    out_of_scope: bool = False         # intent_type == out_of_scope 时为 True
    reason: str | None = None          # 短解释（≤80 字），便于 LLM 出反问/回答时引用
```

executor：

```python
@register_tool(name="classify_ad_hoc_intent", schema=ClassifyAdHocIntentArgs,
               description="识别用户问句的学习意图，返回类型/置信度/匹配的 408 知识点。"
                           "用户提'想学/讲讲/什么是 X' 等学习类问题时优先调用。",
               is_side_effect=True)
def execute(db: Session, *, caller_user_id: int, arguments: dict) -> dict:
    args = ClassifyAdHocIntentArgs.model_validate(arguments)
    syllabus = load_syllabus()
    prompt = render_classify_intent_prompt(query=args.query, syllabus=syllabus)
    llm_resp = chat_completion_json(
        messages=[{"role":"system","content":prompt}, {"role":"user","content":args.query}],
        timeout_seconds=settings.classify_intent_llm_timeout_seconds,
        response_format="json_object",
    )
    parsed = IntentResult.model_validate(llm_resp)
    # point_id 白名单兜底：只保留在 syllabus 内的
    valid_pids = {row["point_id"] for row in syllabus}
    parsed.point_ids = [p for p in parsed.point_ids if p in valid_pids][:3]
    if parsed.intent_type == "out_of_scope":
        parsed.out_of_scope = True
    return parsed.model_dump()
```

DB 不写。LLM 调用走 §11 第 2 条的 HTTP 超时上限。注意：classify 只**返回**意图，**不创建** `AdHocIntent` 行（行在 `write_learning_activity` 时一并 INSERT；中间步骤失败不留垃圾行）。

### 5.2 `fetch_concept_explanation`

```python
class FetchConceptExplanationArgs(BaseModel):
    point_id: str = Field(..., max_length=64)
    force_refresh: bool = False
    model_config = ConfigDict(extra="forbid")

@register_tool(name="fetch_concept_explanation", schema=FetchConceptExplanationArgs,
               description="按 408 知识点 pointId 获取 3-5 段 Markdown 讲解；命中缓存直接返回，未命中则 LLM 生成并缓存。"
                           "force_refresh=true 时强制重生成。",
               is_side_effect=True)
def execute(db: Session, *, caller_user_id: int, arguments: dict,
            emit_card_part: Callable[[dict], None], tool_context: ToolContext) -> dict:
    args = FetchConceptExplanationArgs.model_validate(arguments)
    syllabus = load_syllabus()
    point = next((p for p in syllabus if p["point_id"] == args.point_id), None)
    if point is None:
        raise ToolError("unknown_point_id", f"pointId {args.point_id!r} 不在 408 大纲内")

    explanation = None
    if not args.force_refresh:
        explanation = db.scalar(
            select(ConceptExplanation)
            .where(ConceptExplanation.point_id == args.point_id,
                   ConceptExplanation.is_shared.is_(True))
            .limit(1)
        )
    cached = explanation is not None
    if explanation is None:
        explanation_md = generate_concept_explanation_via_llm(
            point=point,
            timeout_seconds=settings.concept_explanation_llm_timeout_seconds,
        )
        # is_shared=TRUE 时按 partial unique 走 ON CONFLICT 兜底（并发安全）
        explanation = upsert_shared_concept_explanation(db, point=point, explanation_md=explanation_md)

    alignment = compute_alignment(db, user_id=caller_user_id, point_ids=[args.point_id])
    in_today_plan = alignment == "aligned"

    card_payload = {
        "concept_explanation_id": str(explanation.id),
        "point_id": explanation.point_id,
        "point_name": explanation.point_name,
        "subject": explanation.subject,
        "chapter": explanation.chapter,
        "in_today_plan": in_today_plan,
        "alignment": "pending",
        "explanation_md": explanation.explanation_md,
        "generated_at": explanation.generated_at.isoformat(),
        "is_shared": explanation.is_shared,
        "related_questions": [],
    }
    card = {
        "card_type": "concept_explanation_card",
        "card_id": f"concept_{explanation.id}",
        "card_version": "1.0",
        "state": "active",
        "payload": card_payload,
        "actions": [
            {"action_id":"mark_helpful","label":"有帮助","kind":"secondary","handler":"client"},
            {"action_id":"practice_with_concept","label":"刷 3 题巩固","kind":"primary",
             "handler":"server","disabled":True,"disabled_reason":"Slice 10 上线后启用"},
        ],
    }
    emit_card_part(card)
    tool_context.remember_concept_card(card_id=card["card_id"], alignment=alignment)
    tool_context.note_side_effect(f"concept_card_part_emitted:{card['card_id']}")
    return {
        "concept_explanation_id": str(explanation.id) if explanation.is_shared else None,
        "point_id": explanation.point_id,
        "point_name": explanation.point_name,
        "subject": explanation.subject,
        "alignment": alignment,
        "is_shared": explanation.is_shared,
        "cached": cached,
        "explanation_summary": explanation.explanation_md[:200],
    }
```

> 注 1：`emit_card_part` 是 `_execute_tool_call` 注入的闭包；executor 不需要知道 thread_id / message_id（闭包内已绑定）。
>
> 注 2：返回给 LLM 的 `explanation_summary` 只截前 200 字 + 关键字段；不把整段 `explanation_md` 喂回 LLM（节省 token；LLM 不需要自己复述卡内容）。

### 5.3 `write_learning_activity`（首个副作用工具）

```python
class WriteLearningActivityArgs(BaseModel):
    type: Literal["concept_explained"]   # MVP 仅此一种
    point_ids: list[str] = Field(..., min_length=1, max_length=5)
    concept_explanation_id: UUID | None = None
    duration_ms: int = Field(default=0, ge=0, le=600_000)
    model_config = ConfigDict(extra="forbid")

@register_tool(name="write_learning_activity", schema=WriteLearningActivityArgs,
               description="把本次概念学习作为学习证据写入 LearningActivity，并按今日计划判定 alignment。"
                           "MVP 仅支持 type='concept_explained'，须随后 fetch_concept_explanation 调用。",
               is_side_effect=True)
def execute(db: Session, *, caller_user_id: int, arguments: dict,
            tool_context: ToolContext) -> dict:
    args = WriteLearningActivityArgs.model_validate(arguments)
    if tool_context.last_intent_type != "learn_concept" or tool_context.last_intent_confidence is None:
        raise ToolError("classify_required", "写入学习活动前必须先完成 learn_concept 意图分类")
    if tool_context.last_intent_confidence < settings.ad_hoc_intent_confidence_threshold:
        raise ToolError("low_confidence_intent", "意图分类置信度不足，不能写入学习活动")

    # 白名单
    valid_pids = {p["point_id"] for p in load_syllabus()}
    safe_pids = [p for p in args.point_ids if p in valid_pids]
    if not safe_pids:
        raise ToolError("no_valid_point_ids", "传入的 point_ids 全部不在 408 大纲内")

    alignment = compute_alignment(db, user_id=caller_user_id, point_ids=safe_pids)

    # 一事务：AdHocIntent + LearningActivity
    with db.begin_nested():
        intent = AdHocIntent(
            user_id=caller_user_id,
            thread_id=tool_context.thread_id,
            source_message_id=tool_context.user_message_id,
            raw_text=tool_context.raw_user_text[:500],
            classified_type="learn_concept",
            classified_confidence=tool_context.last_intent_confidence,
            point_ids_detected=safe_pids,
            alignment=alignment,
            out_of_scope=False,
        )
        db.add(intent); db.flush()

        ref_id = str(args.concept_explanation_id) if args.concept_explanation_id else safe_pids[0]
        la = LearningActivity(
            user_id=caller_user_id,
            type="concept_explained",
            ref_type="concept_explanation",
            ref_id=ref_id,
            duration_ms=int(args.duration_ms),
            alignment=alignment,
            occurred_at=datetime.now(UTC),
            ad_hoc_intent_id=intent.id,
        )
        db.add(la); db.flush()

    tool_context.note_side_effect(f"learning_activity_written:{la.id}")
    tool_context.note_side_effect(f"ad_hoc_intent_written:{intent.id}")
    return {
        "learning_activity_id": str(la.id),
        "ad_hoc_intent_id": str(intent.id),
        "alignment": alignment,
        "point_ids_persisted": safe_pids,
    }
```

> `tool_context` 由 `_execute_tool_call` 注入（参见 §6.1），承载 thread_id / user_message_id / 原始用户文本 / 最近一次 intent confidence / `note_side_effect()` 用于 `meta.tool_rounds[].side_effects` 追加。`raw_user_text` 由 runtime 注入，不接受 LLM 参数。
>
> `with db.begin_nested()` SAVEPOINT 是为了让本工具失败时不污染外层 session（外层 session 由 `_execute_tool_call` 在工具结束后 commit）。

### 5.4 `to_deepseek_tools` 输出（5 个工具）

```
- get_today_plan
- get_mastery_summary
- classify_ad_hoc_intent
- fetch_concept_explanation
- write_learning_activity
```

DeepSeek `tools[]` 长度 = 5。每个工具的 `parameters` 取自 Pydantic `model_json_schema()`。

---

## 6. Service / Runtime 实现要点

### 6.1 `_execute_tool_call` 签名扩展

```python
@dataclass
class ToolContext:
    thread_id: UUID
    assistant_message_id: UUID
    user_message_id: UUID | None
    user_id: int
    round_num: int
    raw_user_text: str
    # 跨工具状态（Slice 9 新增）：上一次 classify 的置信度，给 write_learning_activity 用
    last_intent_type: str | None = None
    last_intent_confidence: float | None = None
    last_intent_point_ids: list[str] = field(default_factory=list)
    last_out_of_scope: bool = False
    _side_effects: list[str] = field(default_factory=list)
    def note_side_effect(self, label: str) -> None:
        self._side_effects.append(label)

async def _execute_tool_call(
    *, thread_id, assistant_message_id, user_id, round_num, tool_call,
    user_message_id: UUID | None,
    raw_user_text: str,
    emit_card_part: Callable[[dict], None],
    tool_context_state: ToolContextState,   # 跨同 turn 的 round 共享状态（保存 last_intent_confidence 等）
) -> dict:
    ...
    ctx = ToolContext(
        thread_id=thread_id,
        assistant_message_id=assistant_message_id,
        user_message_id=user_message_id,
        user_id=user_id,
        round_num=round_num,
        raw_user_text=raw_user_text,
        last_intent_type=tool_context_state.last_intent_type,
        last_intent_confidence=tool_context_state.last_intent_confidence,
        last_intent_point_ids=tool_context_state.last_intent_point_ids,
        last_out_of_scope=tool_context_state.last_out_of_scope,
    )
    # 反射式只把 spec.executor 真实接受的 kwarg 传过去（既不破 Slice 8 旧工具签名，也支持 Slice 9 新工具的 emit/ctx 注入）
    kwargs = build_executor_kwargs(spec.executor, db=db, caller_user_id=user_id,
                                   arguments=sanitized,
                                   emit_card_part=emit_card_part,
                                   tool_context=ctx)
    timeout_seconds = spec.timeout_seconds or settings.tool_execution_timeout_seconds
    result = await asyncio.wait_for(_run_executor(**kwargs),
                                    timeout=timeout_seconds)
    # 跨 round 状态回填
    if spec.name == "classify_ad_hoc_intent":
        tool_context_state.last_intent_type = result.get("intent_type")
        tool_context_state.last_intent_confidence = float(result.get("confidence", 0.0))
        tool_context_state.last_intent_point_ids = list(result.get("point_ids") or [])
        tool_context_state.last_out_of_scope = bool(result.get("out_of_scope"))
    # 副作用记录回写
    side_effects = list(ctx._side_effects)
    ...
```

> `build_executor_kwargs` 用 `inspect.signature(executor).parameters` 决定传哪些参；旧工具（`get_today_plan` / `get_mastery_summary`）不接受 `emit_card_part` / `tool_context`，反射跳过，不破回归。

### 6.2 `run_orchestrated_turn` 改动

```python
tool_context_state = ToolContextState()
async def emit_card_part(card: dict) -> None:
    _emit_card_part_event(thread_id=thread_id, message_id=assistant_message_id,
                          card=card)

for round_num in range(1, max_rounds + 2):
    ...
    if round_finish_reason == "tool_calls" and not is_force_text_round:
        for tc in tool_calls:
            result_or_error = await _execute_tool_call(
                thread_id=thread_id, assistant_message_id=assistant_message_id,
                user_id=user_id, round_num=round_num, tool_call=tc,
                user_message_id=user_message_id,
                raw_user_text=raw_user_text,
                emit_card_part=emit_card_part,
                tool_context_state=tool_context_state,
            )
            tool_rounds.append({
                "round": round_num,
                "tool_call_id": tc["id"],
                "name": tc["name"],
                "arguments": _safe_parse_json(tc["arguments"]),
                "result_or_error": result_or_error,
                "side_effects": _read_and_clear_side_effects(),
            })
        continue
    ...
```

`meta.tool_rounds[].side_effects` 落 message meta，便于复盘。

### 6.3 `compute_alignment(db, *, user_id, point_ids)`

```python
def compute_alignment(db: Session, *, user_id: int, point_ids: list[str]) -> str:
    if not point_ids:
        return "ad_hoc_far"  # 兜底
    today = datetime.now(UTC).date()
    # 1) 今日 plan_task.point_ids 与 point_ids 有交集 → aligned
    rows = db.scalars(
        select(PlanTask.point_ids)
        .join(StudyPlan, StudyPlan.id == PlanTask.plan_id)
        .where(StudyPlan.user_id == user_id, StudyPlan.is_active.is_(True),
               PlanTask.user_id == user_id, PlanTask.date == today)
    ).all()
    plan_pids: set[str] = {pid for arr in rows for pid in (arr or [])}
    if plan_pids & set(point_ids):
        return "aligned"

    syllabus = load_syllabus()
    subj_of = {p["point_id"]: p["subject"] for p in syllabus}
    chap_of = {p["point_id"]: p.get("chapter") for p in syllabus}

    # 2) 同科目（与 today plan 的科目集合相交）但章节不同 → ad_hoc_nearby
    today_subjects: set[str] = {subj_of.get(p) for p in plan_pids if p in subj_of}
    point_subjects: set[str] = {subj_of.get(p) for p in point_ids if p in subj_of}
    if today_subjects & point_subjects:
        return "ad_hoc_nearby"

    # 3) 否则（含跨科 / 当日无计划）→ ad_hoc_far
    return "ad_hoc_far"
```

注：当日无 active plan / 当日无任务时，`plan_pids` 为空，所有 point_ids 直接判 `ad_hoc_far`（不存在"对齐"的可能）。

### 6.4 `home_orchestrator.md` v1.2 增量

在工具列表段补：

```
- classify_ad_hoc_intent(query)：识别用户问句意图与匹配的 408 知识点。
  用户提"想学/讲讲/什么是/帮我学一下 X"等学习问题时**优先**调用。
- fetch_concept_explanation(point_id)：取/生成某个 408 知识点的 Markdown 讲解，并直接渲染卡片。
  仅在 classify_ad_hoc_intent 已确认 intent='learn_concept' 且 confidence ≥ 0.7 时调用。
- write_learning_activity(type='concept_explained', point_ids, concept_explanation_id):
  把这次概念学习作为学习证据写入数据库。**fetch_concept_explanation 成功后必须调用**。
```

并补一段意图分流规则（系统提示形式，约束 LLM 行为）：

```
意图分流规则：
1. 学习类问题（"想学/讲讲/什么是 X"）→ classify_ad_hoc_intent → 按返回处理：
   - intent='learn_concept' 且 confidence ≥ 0.7 → fetch_concept_explanation → write_learning_activity
   - fetch_concept_explanation 会直接渲染概念讲解卡；普通文本不要复述卡片正文、代码、步骤、复杂度分析或对比表
   - write_learning_activity 成功后，只用一两句话说明讲解卡已生成、学习记录已保存，可补一句下一步建议
   - confidence < 0.7 → 反问"你是想学概念、刷题还是看视频？"，不调后续工具
   - intent='out_of_scope' → 简短回答 + 标注"这个超出 408 范围，不计入学习活动"
   - intent='practice_topic' / 'watch_lecture' / 'switch_plan' → 礼貌说明本期暂未支持，建议手动操作
2. 计划/掌握度问题 → 调 get_today_plan / get_mastery_summary（沿用 Slice 8 规则）
3. 一般闲聊 / 答疑 → 直接文本回答，不调工具
```

---

## 7. 前端架构

### 7.1 目录变更

```
apps/web/src/
├── components/agent/
│   ├── cards/
│   │   ├── ConceptExplanationCard.vue      ← 新
│   │   └── registry.js                     ← 改：注册 concept_explanation_card
│   └── parts/
│       └── (无新增)
├── stores/
│   └── useAgentInlineStore.js              ← 改（小）：content.delta type=card 进入 inline 时间线
└── (无新增 view / route / composable)
```

### 7.2 `ConceptExplanationCard.vue`

- 头部：`{point_name}（{subject}/{chapter}）` + alignment chip（aligned/绿；nearby/黄；far/灰）；右上角 `is_shared` 时显示"通用版"小标
- 主体：`<MarkdownPart :markdown="payload.explanation_md" />`（复用 Slice 6 markdown-it + KaTeX）
- 底部 actions：
  - `mark_helpful` thumbs：本地 `liked` ref 切换；按下后按钮变实心；不调后端
  - `practice_with_concept` 按钮：`disabled=true`，显示 tooltip "Slice 10 上线后启用"

### 7.3 `useAgentInlineStore.js` 改动

Inline thread 消费 `content.delta type=card` 后把 `concept_explanation_card` 放入当前 assistant message timeline。store 端同时保留既有 `card.update` patch 能力，便于后续卡片局部更新；Slice 9 创建卡片只走 part type = `card`，`CardPart` 查 registry 拿 renderer。

### 7.4 registry

```js
import ConceptExplanationCard from '@/components/agent/cards/ConceptExplanationCard.vue'

export const CARD_RENDERERS = {
  // ...
  concept_explanation_card: ConceptExplanationCard,
}
```

---

## 8. 配置新增

`apps/agent/.env.example`：

```bash
# Slice 9: ad-hoc learning
AD_HOC_INTENT_CONFIDENCE_THRESHOLD=0.7
INLINE_LLM_TIMEOUT_SECONDS=120
INLINE_LLM_STREAM_IDLE_SECONDS=45
CONCEPT_EXPLANATION_MIN_SEGMENTS=3
CONCEPT_EXPLANATION_MAX_SEGMENTS=5
CONCEPT_EXPLANATION_SEGMENT_MAX_CHARS=200
CONCEPT_EXPLANATION_LLM_TIMEOUT_SECONDS=30
CONCEPT_EXPLANATION_TOOL_TIMEOUT_SECONDS=35
CLASSIFY_INTENT_LLM_TIMEOUT_SECONDS=25
CLASSIFY_INTENT_TOOL_TIMEOUT_SECONDS=30
DEEPSEEK_CONNECT_TIMEOUT_SECONDS=10

# Slice 8 §13.1 副作用工具硬前置（Slice 9 兑现）
TOOL_DB_STATEMENT_TIMEOUT_MS=7500
TOOL_HTTP_READ_TIMEOUT_SECONDS=7

# AGENT_FORCE_ACTION_ERROR 新增可选值：
#   - concept_explanation_card.mark_helpful        （client-only，无 server handler；忽略此值）
#   - tool:write_learning_activity.fail            （强制 tool 内 RuntimeError；测试副作用回滚）
#   - tool:fetch_concept_explanation.timeout       （强制 LLM 调用 sleep 超时）
```

`app/core/config.py` 新增字段：

```python
ad_hoc_intent_confidence_threshold: float = 0.7
concept_explanation_min_segments: int = 3
concept_explanation_max_segments: int = 5
concept_explanation_segment_max_chars: int = 200
concept_explanation_llm_timeout_seconds: int = 30
concept_explanation_tool_timeout_seconds: int = 35
classify_intent_llm_timeout_seconds: int = 25
classify_intent_tool_timeout_seconds: int = 30
deepseek_connect_timeout_seconds: int = 10
inline_llm_timeout_seconds: int = 120
inline_llm_stream_idle_seconds: int = 45
tool_db_statement_timeout_ms: int = 7500
tool_http_read_timeout_seconds: int = 7
```

---

## 9. 文件清单

### apps/agent

| 文件 | 作用 | 新/改 |
|---|---|---|
| `alembic/versions/0007_slice9_adhoc_learning.py` | 0007 迁移 | 新 |
| `app/models/ad_hoc_intent.py` | ORM | 新 |
| `app/models/concept_explanation.py` | ORM | 新 |
| `app/models/learning_activity.py` | +`ad_hoc_intent_id` | 改 |
| `app/models/__init__.py` | 注册 2 模型 | 改 |
| `app/data/syllabus_408.json` | 56 条 pointId 列表 | 新 |
| `app/services/syllabus_service.py` | 加载 + lru_cache + 工具方法 | 新 |
| `app/services/concept_service.py` | `fetch_or_generate_concept_explanation` | 新 |
| `app/services/alignment_service.py` | `compute_alignment` | 新 |
| `app/services/tools/classify_ad_hoc_intent.py` | 新工具 | 新 |
| `app/services/tools/fetch_concept_explanation.py` | 新工具 | 新 |
| `app/services/tools/write_learning_activity.py` | 新工具（首个副作用） | 新 |
| `app/services/tools/__init__.py` | +3 import | 改 |
| `app/services/tools/base.py` | +`ToolContext` / `ToolContextState` | 改 |
| `app/services/inline_service.py` | `_execute_tool_call` 签名扩；`run_orchestrated_turn` 注入 emit/ctx；`meta.tool_rounds[].side_effects`；反射式 kwarg 路由 | 改 |
| `app/services/deepseek.py` | +`chat_completion_json` 非流式 JSON 入口；HTTP read timeout 用 settings | 改 |
| `app/db/session.py` | engine `connect_args` 加 PG `options=-c statement_timeout=<ms>`（事务级 SET LOCAL 见 §11） | 改 |
| `app/api/v1/healthz.py` | 暴露线程池 queue size（§11 第 3 条） | 改 |
| `app/cards/concept_explanation_card.py` | 卡 builder | 新 |
| `app/prompts/classify_intent.md` | v1.0 | 新 |
| `app/prompts/concept_explain.md` | v1.0 → v1.1（约束分段） | 改 |
| `app/prompts/home_orchestrator.md` | v1.0 → v1.2（意图分流规则 + 概念卡去重约束） | 改 |
| `app/core/config.py` | +6 字段 | 改 |
| `tests/test_slice9_classify_intent.py` | 新 | 新 |
| `tests/test_slice9_concept.py` | 新 | 新 |
| `tests/test_slice9_alignment.py` | 新 | 新 |
| `tests/test_slice9_write_learning_activity.py` | 新（含连接池泄漏断言） | 新 |
| `tests/test_slice9_orchestration.py` | 新（端到端 3 工具串调） | 新 |
| `tests/test_schema_bootstrap.py` | head 改为 `0007_slice9_adhoc_learning` | 改 |

### apps/web

| 文件 | 作用 | 新/改 |
|---|---|---|
| `src/components/agent/cards/ConceptExplanationCard.vue` | 新 renderer | 新 |
| `src/components/agent/cards/registry.js` | +`concept_explanation_card` | 改 |
| `tests/unit/components/agent/ConceptExplanationCard.spec.js` | 新 | 新 |
| `tests/slice9-ad-hoc-learning.edge.spec.js` | Playwright | 新 |

### apps/api

无改动。

### docs

| 文件 | 改动 |
|---|---|
| `docs/kaoyan-agent/protocol/card_schemas/concept_explanation.schema.json` | 收敛字段（详见 §4.3） |
| `docs/kaoyan-agent/implementation/kaoyan_agent_slice_plan.md` | Slice 9 状态置 "起草中"；本文件链接 |
| `docs/kaoyan-agent/implementation/slices/walking_skeleton_slice_9.md` | 本文件 |

合计：后端约 14 新文件 + 9 改文件；前端约 2 新文件 + 1 改文件；无 npm 新依赖；1 个 alembic 新迁移（0007）。

### 不动

- Slice 1–8 其余所有文件
- `apps/web/src/views/AgentInlineView.vue`（卡渲染分支已通用）
- `apps/web/src/composables/agent/useAgentInlinePage.js`（继续复用已有 SSE 通路；Slice 9 卡创建走 `content.delta type=card`）
- `apps/agent/app/services/practice_service.py` / `review_service.py` / `retrospective_service.py`
- Slice 8 的 `get_today_plan` / `get_mastery_summary`（继续与新工具共存）

---

## 10. 提交序列

| 顺序 | commit message | 范围 |
|---:|---|---|
| 1 | `docs(kaoyan-agent): Slice 9 design` | 本文件；更新 `kaoyan_agent_slice_plan.md` 索引行；收敛 `concept_explanation.schema.json` |
| 2 | `feat(agent): syllabus seed and alignment service` | `syllabus_408.json` + `syllabus_service` + `alignment_service` + 单测 |
| 3 | `feat(agent): 0007 ad-hoc-learning migration and ORM` | 0007 迁移 + 2 个 ORM + `learning_activity.ad_hoc_intent_id` + alignment CHECK；`test_schema_bootstrap` head 更新 |
| 4 | `feat(agent): tool executor side-effect hardening` | §11 4 条副作用工具硬前置：`SessionLocal` SET LOCAL statement_timeout；`httpx` 显式 read timeout；`/healthz` 线程池 queue 暴露；`tests/test_slice9_executor_hardening.py`（连接池泄漏 + 超时 + 健康指标） |
| 5 | `feat(agent): classify_ad_hoc_intent tool` | `prompts/classify_intent.md` + `tools/classify_ad_hoc_intent.py` + `deepseek.chat_completion_json` + 单测 |
| 6 | `feat(agent): fetch_concept_explanation tool with shared cache` | `concept_service` + `tools/fetch_concept_explanation.py` + `prompts/concept_explain.md` v1.1 + emit_card_part 闭包注入 + 单测 |
| 7 | `feat(agent): write_learning_activity side-effect tool` | `tools/write_learning_activity.py` + `cards/concept_explanation_card.py` + `meta.tool_rounds[].side_effects` 落库 + 单测 |
| 8 | `feat(agent): orchestrator prompt v1.2 and 3-tool e2e` | `home_orchestrator.md` v1.2；`run_orchestrated_turn` 注入 ctx/emit；`test_slice9_orchestration.py` 端到端 |
| 9 | `feat(web): concept explanation card renderer` | `ConceptExplanationCard.vue` + `registry.js` + 单测 + Playwright `slice9-ad-hoc-learning.edge.spec.js` |
| 10 | （可选）`fix(*)` | 手测 bug 专项修 |

---

## 11. 副作用工具硬前置（Slice 8 §13.1 兑现）

Slice 9 第一次落副作用工具（`write_learning_activity`），按 Slice 8 §13.1 闸门要求同 PR 实施：

### 11.1 DB statement_timeout

`apps/agent/app/db/session.py`：

```python
engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
    connect_args={
        # PG 协议：连接级默认 statement_timeout（兜底）
        "options": f"-c statement_timeout={settings.tool_db_statement_timeout_ms}",
    },
)
```

`_execute_tool_call` 在调 executor 前对当前事务再设事务级 SET LOCAL（更严，仅本事务生效）：

```python
with SessionLocal() as db:
    if spec.is_side_effect:   # ToolSpec 加 is_side_effect:bool 标记
        db.execute(
            text("SELECT set_config('statement_timeout', :ms, true)")
            .bindparams(ms=str(settings.tool_db_statement_timeout_ms))
        )
    timeout_seconds = spec.timeout_seconds or settings.tool_execution_timeout_seconds
    result = await asyncio.wait_for(spec.executor(...), timeout=timeout_seconds)
```

默认 `tool_db_statement_timeout_ms = tool_execution_timeout_seconds * 1000 - 500`（确保 DB 先 abort，asyncio 不会"等到僵尸线程"）。对首轮生成类工具，`ToolSpec.timeout_seconds` 可覆盖全局工具执行超时；例如 `fetch_concept_explanation` 使用 35 秒，覆盖 DeepSeek 30 秒生成预算。

### 11.2 HTTP read timeout

`services/deepseek.py` 与所有出网工具的 `httpx.AsyncClient` 均显式配置 timeout。非流式 JSON 调用使用本次请求的 LLM timeout 作为 read timeout，避免大型 prompt 在首包返回前被固定 7 秒阈值误杀；流式调用继续使用 idle timeout：

```python
client = httpx.AsyncClient(
    timeout=httpx.Timeout(
        connect=min(timeout_seconds, settings.deepseek_connect_timeout_seconds),
        read=timeout_seconds,
        write=2.0,
        pool=1.0,
    ),
)
```

`chat_completion_json` 遵循请求级 read timeout；`stream_chat_completion` 遵循 `inline_llm_stream_idle_seconds`。

### 11.3 线程池监控

`/healthz` 增字段：

```json
{
  "status": "ok",
  "alembic": "<ScriptDirectory.get_current_head()>",
  "executor": "initialized | uninitialized",
  "executor_queue_size": 0,
  "executor_active_threads": 1
}
```

实现：

```python
import asyncio
loop = asyncio.get_event_loop()
exe = loop._default_executor
if exe is not None and hasattr(exe, "_work_queue"):
    queue_size = exe._work_queue.qsize()
    active = len([t for t in exe._threads if t.is_alive()])
else:
    executor = "uninitialized"
```

### 11.4 验收脚本

`test_slice9_executor_hardening.py`：

```python
def test_side_effect_tool_db_timeout(monkeypatch):
    """模拟 DB 查询挂 ≥ tool_execution_timeout_seconds + 2"""
    settings.tool_execution_timeout_seconds = 1
    settings.tool_db_statement_timeout_ms = 500
    # mock executor 执行 pg_sleep(3)
    before_conns = db.scalar(text("SELECT count(*) FROM pg_stat_activity"))
    result = await _execute_tool_call(...)
    assert result["error"]["code"] in {"tool_timeout", "tool_failed"}
    after_conns = db.scalar(text("SELECT count(*) FROM pg_stat_activity"))
    assert after_conns <= before_conns + 1   # 允许 +1 以内的瞬时浮动
```

无上述 4 条全绿，**`write_learning_activity` 的 PR 不允许合并**。

---

## 12. 验收脚本（PR merge gate）

| # | 操作 | 预期 |
|---|------|------|
| 0 | `cd apps/agent && alembic upgrade head` | head = `0007_slice9_adhoc_learning`；`ad_hoc_intents / concept_explanations` 建表；`learning_activities.ad_hoc_intent_id` 列存在；`alignment` CHECK 三档生效 |
| 1 | 登录用户已有 active plan + 今日有 1 条 plan_task `point_ids=['ds.tree.bptree']` → 在 home-origin inline 提问 "讲讲 B+ 树" | SSE 串：`tool.call classify_ad_hoc_intent → tool.result {intent_type:'learn_concept', confidence ≥ 0.7, point_ids:['ds.tree.bptree']}` → `tool.call fetch_concept_explanation` → **`content.delta type=card concept_explanation_card`**（state=active；payload 含 `alignment='pending'`）→ `tool.result {cached:false, ...}` → `tool.call write_learning_activity` → `card.update {payload:{alignment:'aligned', in_today_plan:true}}` → `tool.result {alignment:'aligned', ad_hoc_intent_id, learning_activity_id}` → 文本收尾 |
| 2 | DB 校验 | 1 条 `concept_explanations(point_id='ds.tree.bptree', is_shared=TRUE)`；1 条 `ad_hoc_intents(classified_type='learn_concept', alignment='aligned')`；1 条 `learning_activities(type='concept_explained', alignment='aligned', ad_hoc_intent_id NOT NULL)` |
| 3 | 同一 user 再次问 "讲讲 B+ 树" | `fetch_concept_explanation.tool_result.cached=true`；`concept_explanations` 仍 1 行（按 partial unique 复用）；新写 1 条 `ad_hoc_intents` + 1 条 `learning_activities`（每次提问都算一次学习证据） |
| 4 | 同 user 提问 "讲讲红黑树"（计划不含 `ds.tree.rbtree`，但同 DS 科目）| `alignment='ad_hoc_nearby'`；卡片 alignment chip 显示黄色 |
| 5 | 同 user 提问 "讲讲 TCP 拥塞控制"（DS 计划日内，CN 跨科）| `alignment='ad_hoc_far'`；DB 同上断言 |
| 6 | 提问 "讲讲量子力学"（不在 syllabus）| `classify_ad_hoc_intent` 返 `intent_type='out_of_scope', out_of_scope=true`；LLM 第 2 轮直接出反问/简短答复文本；**不**调 fetch / write；DB 不增 `concept_explanations` / `ad_hoc_intents` / `learning_activities` 行 |
| 7 | 提问 "学习" 这种含糊问题（mock LLM 回 `confidence=0.4`） | LLM 收到 result 后反问 "你是想学概念、刷题还是看视频？"；不调后续工具 |
| 8 | 提问 "今天学计组吧" → mock LLM 分类 `intent_type='switch_plan'` | LLM 礼貌回复 "本期暂未支持自动切计划，请在 PlanCard 上手动调整"；不调 fetch / write |
| 9 | `messages.meta.tool_rounds` 检查 | assistant message 的 `meta.tool_rounds` 数组长度 = 实际调用次数；`fetch_concept_explanation` 那一项 `side_effects` 含 `concept_card_part_emitted:<card_id>`；`write_learning_activity` 那一项含 `learning_activity_written:<la_id>` 与 `ad_hoc_intent_written:<intent_id>` |
| 10 | F5 `/agent/inline/<id>` | SSE 完整回放：tool.call / tool.result 折叠条目 + concept_explanation_card 渲染（Markdown + KaTeX）+ 文本；无重复事件 |
| 11 | `AGENT_FORCE_ACTION_ERROR=tool:write_learning_activity.fail` 重跑场景 1 | `write_learning_activity.tool_result.error={code:'tool_failed'}`；DB 不写 `learning_activities` / `ad_hoc_intents`（SAVEPOINT 回滚）；前端卡仍展示（fetch 已成功）；LLM 拿到 error 后兜底文本 |
| 12 | `TOOL_EXECUTION_TIMEOUT_SECONDS=1` + mock `concept_service` `pg_sleep(3)` | `fetch_concept_explanation.tool_result.error={code:'tool_timeout'}`；连接池泄漏断言（pg_stat_activity 前后 ≤ +1）；后续 LLM 兜底文本 |
| 13 | 前端：`mark_helpful` 点击 | thumbs 图标变实心；不发任何网络请求（client handler）；DB / SSE 无新事件 |
| 14 | 全量回归 | `pytest apps/agent/tests -q` 全绿；`apps/web npm run test:unit && npm run build` 全绿；Slice 6 inline / Slice 7 retrospective / Slice 8 home-origin tool-calling 主链路无回归；Playwright `slice9-ad-hoc-learning.edge.spec.js` 端到端绿 |

---

## 13. 已知风险 & 决策

| 风险 | 缓解 |
|------|------|
| LLM 不按规则跳过 `classify_ad_hoc_intent` 直接调 `fetch_concept_explanation`（LLM 自作主张） | system prompt v1.1 强约束 + `fetch_concept_explanation` 内 pointId 白名单兜底；如果传入 pointId 不在 syllabus → `unknown_point_id` error，LLM 收到后会回退 |
| LLM 把 `intent_type='off_topic'` / `'clarify_question'` 等也送到 `fetch_concept_explanation` | `fetch_concept_explanation` 不感知 intent，只感知 pointId；只要 pointId 合法就执行；防御重点放在 prompt 与 LLM 行为，不强加 runtime gate（Slice 9 接受这点风险，Slice 11+ 再考虑 runtime 强加 gate） |
| `point_ids ∩ today_plan` 出现部分匹配（用户问到 2 个 pointId，1 个 aligned 1 个 ad_hoc_far）| `compute_alignment` 取最优档：有交集即 `aligned`；为简化复盘统计；MVP 不区分"半对齐"|
| `concept_explanations` partial unique `WHERE is_shared=TRUE` 并发 INSERT 冲突 | `upsert_shared_concept_explanation` 用 `ON CONFLICT (point_id) WHERE is_shared=TRUE DO NOTHING RETURNING id`；冲突后重查共享行 |
| LLM 生成 explanation_md 不符 3-5 段约束 | 服务侧不强制 split 校验（节段数难以可靠提取）；prompt v1.1 明确要求；前端 markdown 渲染保持鲁棒 |
| classify 工具用了 1 次 LLM 调用 + fetch 也用 1 次 → 单 turn 至少 2 次 DeepSeek 调用 + 1 次主流式 | 接受。MVP 重点是闭环，不优化 token；后续可把 classify 与 fetch 合并为 single-call multi-step 或预热缓存 |
| `write_learning_activity` 不可独立调用（依赖前序 fetch_concept_explanation 提供 concept_explanation_id）| Schema 上 `concept_explanation_id` 是 `Optional`；缺失时 ref_id 退到第一个 point_id；保持工具独立调用可能性，便于将来扩展 |
| 同一 home-origin inline thread 内多次 ad-hoc learn → 多张 concept_explanation_card 累积 | 接受；inline 时间线本就是按 message 时序展示；不做去重 |
| 当日无 active plan → `compute_alignment` 全部 `ad_hoc_far` | 接受；onboarding 未完用户 home-origin tool-calling 入口本身就少（home_ask_agent_card 在 Slice 8 是 onboarding 完成后才推） |
| `_execute_tool_call` 反射式 kwargs 路由（不同工具签名不同）| 用 `inspect.signature(executor).parameters` 判断；新增工具默认接 `(db, *, caller_user_id, arguments)`，按需追加 `emit_card_part` / `tool_context`；测试覆盖 4 种签名变体 |
| `_execute_tool_call` 现在持 SAVEPOINT 风险：旧只读工具不需要事务回滚 | 旧工具不调 `db.begin_nested()`，executor 内只 SELECT；事务由 `_execute_tool_call` 在 finally 时无脑 commit；副作用工具内的 SAVEPOINT 局部回滚；安全 |
| Syllabus 56 条远不足覆盖真实 408 全大纲 | MVP 接受；syllabus_service 留 hot-reload 接口（`reload_syllabus_for_test`）；Slice 11 / 12 之后引入完整大纲 |
| classify_ad_hoc_intent 模型温度低（0.0/0.2）但仍可能 jitter，导致同问题 confidence 跨阈值跳动 | 把 `temperature=0.1` 写死在 deepseek client；测试用 mock fixture 覆盖关键路径，不靠真模型 |
| `content.delta type=card` 在 `tool.result` 之前 emit 的时序，前端可能先看到卡再看到 tool.result（合预期，但容易让前端把卡当作普通 assistant part）| 前端把 inline 内 `content.delta type=card` 直接放入 message timeline，与 `tool.result` 折叠条目并列；自然时序 |
| 副作用工具事务未 commit 时 emit `content.delta type=card` 已发，可能导致"卡可见但未落库" | Slice 9 采用轻量两阶段状态：fetch 发卡时 `payload.alignment='pending'`，write 成功后再 `card.update` patch 为真实 alignment；write 失败时卡仍可见但保持"待记录"状态，不伪装成已写证据 |
| 前端 ConceptExplanationCard 内 KaTeX 渲染 + Markdown 较重，inline 时间线滚动卡顿 | MarkdownPart 已是 Slice 6 检验过的组件；ConceptExplanationCard 单卡 ≤ 1KB md，问题不大；如有卡顿后续接 `IntersectionObserver` 懒渲染 |

---

## 14. Slice 9 明确不做

| 功能 | 延后 |
|------|-----|
| `practice_topic` 分支 / `search_questions_by_point` / `create_ad_hoc_practice_session` | Slice 10 |
| `switch_plan` 分支 / `propose_plan_swap` / `apply_plan_swap` / `propose_plan_regenerate` / `apply_plan_regenerate` / `undo_plan_revision` / `plan_swap_confirm_card` / `plan_regenerate_preview_card` / `study_plans.manual_override` / `plan_revisions` 表 | Slice 12 |
| `watch_lecture` 分支（依赖 Journey #3 数据连接器） | Journey #3 track（Walking Skeleton 合入 main 后另起） |
| 复盘双栏融合（计划内 / 计划外）/ 偏离 ≤ 20% / > 50% 阈值文案 | Slice 11 |
| 主动推 `replan_suggestion_card`（连续 5 次 `ad_hoc_far`）/ `ad_hoc_far_counter_service` | Slice 11 |
| 概念卡 "加入今日计划" 按钮 | Slice 12 |
| 概念卡 "刷 3 题巩固" 按钮 handler（Slice 9 仅占位） | Slice 10 |
| 概念个性化版本 `is_shared=FALSE` | v1.1 |
| `liked` 持久化（thumbs 永久态、推荐反馈） | v1.1 |
| 多 pointId 的多卡发射 | v1.1 |
| 概念历史回看 / `/agent/concepts` 列表页 | v1.1 |
| 多模型路由 / DeepSeek 之外的 LLM | 独立 slice |
| `tool_invocations` 独立可观测表 / 埋点面板 | Observability slice |
| Tool-call 结果跨 turn 缓存 | v1.1 |
| 概念卡 minimized / mini dock 形态 | v1.1（同 product_form.md） |
| `messages.role='tool'` 角色正式化 | 与 message role CHECK 化一起做 |

---

## 15. PR 描述模板

```
## Summary

Walking Skeleton Slice 9 (Web-first): Ad-hoc Concept Learning (Journey #12 learn_concept branch)
— from a home-origin inline thread, the user types a learning question (e.g. "讲讲 B+ 树") →
classify_ad_hoc_intent (DeepSeek json_object) → fetch_concept_explanation (cache or LLM-generate
+ emit concept_explanation_card with Markdown + KaTeX) → write_learning_activity (FIRST
side-effect tool: writes LearningActivity + AdHocIntent rows with computed alignment) →
LLM wraps up with a short text answer. Other Journey #12 branches (practice_topic /
switch_plan / watch_lecture) are deferred. Implements Slice 8 §13.1 side-effect-tool
hardening (DB statement_timeout, HTTP read timeout, threadpool monitor, leak assertion).

apps/agent:
- Migration 0007 ad_hoc_learning: kaoyan_agent.ad_hoc_intents + kaoyan_agent.concept_explanations,
  learning_activities.ad_hoc_intent_id FK, learning_activities.alignment CHECK
  ('aligned','ad_hoc_nearby','ad_hoc_far')
- syllabus_service + alignment_service + concept_service
- 3 new tools registered: classify_ad_hoc_intent / fetch_concept_explanation /
  write_learning_activity
- inline_service._execute_tool_call: introduces ToolContext + emit_card_part closure;
  tool_rounds[].side_effects appended to assistant message meta
- deepseek.chat_completion_json: non-streaming JSON-object entry (used by classify_ad_hoc_intent)
- prompts/classify_intent.md (v1.0), concept_explain.md (v1.1), home_orchestrator.md (v1.2)
- Side-effect hardening: SET LOCAL statement_timeout for side-effect tools, explicit httpx
  read timeout, /healthz exposes executor queue size, leak-assertion test harness
- concept_explanation_card builder

apps/web:
- ConceptExplanationCard.vue (Markdown + KaTeX + alignment chip; mark_helpful client thumbs;
  practice_with_concept disabled placeholder for Slice 10)
- registry.js registers concept_explanation_card

protocol:
- card_schemas/concept_explanation.schema.json tightened: alignment required;
  related_lectures / liked dropped for MVP

## Test plan
- [ ] alembic upgrade head → 0007_slice9_adhoc_learning; ad_hoc_intents + concept_explanations
      tables exist; learning_activities.ad_hoc_intent_id present; alignment CHECK enforced
- [ ] pytest apps/agent/tests -q green (5 new test_slice9_*.py + Slice 1–8 regressions)
- [ ] Home-origin inline "讲讲 B+ 树" → 3-tool chain; concept_explanation_card with
      explanation_md rendered; LearningActivity + AdHocIntent rows written with
      alignment='aligned' (when today's plan covers ds.tree.bptree)
- [ ] Repeat same query → fetch_concept_explanation.cached=true; concept_explanations row
      reused; LearningActivity + AdHocIntent inserted again per query
- [ ] Cross-subject query → alignment='ad_hoc_far'; cross-chapter same-subject → 'ad_hoc_nearby'
- [ ] out_of_scope query → no fetch / write; LLM short answer with disclaimer
- [ ] confidence < 0.7 → LLM clarification reply; no fetch / write
- [ ] AGENT_FORCE_ACTION_ERROR=tool:write_learning_activity.fail → tool_result.error,
      DB rows rolled back via SAVEPOINT, card already visible (acceptable per §13)
- [ ] Side-effect hardening: pg_sleep(3) tool with TOOL_EXECUTION_TIMEOUT_SECONDS=1 →
      tool_timeout error, no connection-pool leak (pg_stat_activity stable ±1)
- [ ] apps/web unit + build green; Playwright slice9-ad-hoc-learning.edge.spec.js green
- [ ] Slice 6/7/8 regressions: practice/review inline (run_inline_streaming_turn) and
      home-origin tool-calling smoke tools still work unchanged

## Rollback

`alembic downgrade 0006_slice7_retrospective` — drops alignment CHECK + ad_hoc_intent_id
column + 2 new tables (no data loss for Slice 1–8 features). Revert PR removes 3 new
tools from registry, ConceptExplanationCard from web registry; orchestration loop falls
back to Slice 8 behaviour (only get_today_plan / get_mastery_summary). Side-effect
hardening (statement_timeout, httpx timeouts) is safe to keep even after rollback.
```
