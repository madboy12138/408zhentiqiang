# MVP 数据模型参考

**版本**：v0.1（2026-04-21 决策快照）
**范围**：kaoyanAgent MVP 全部数据表、枚举值、JSONB 契约、索引清单

> **2026-04-22 Web-first pivot 影响：**
>
> - 表 15 `course_packs` 和表 16 `course_pack_videos` **不建**（本地课程包已从 MVP 移除，见 [../decisions/web_first_pivot.md](../decisions/web_first_pivot.md)、[../decisions/mvp_scope.md](../decisions/mvp_scope.md)）
> - 表 13 `watch_sessions`、14 `watch_segments`、17 `user_video_mappings` 仅在 journey #3（B 站王道）复活时建，MVP 期间**不建**
> - 本文档未重排表号，保留原编号便于与历史决策对齐

## 1. 总表清单

| # | 表名 | 域 | 说明 | 行数预估（单用户）|
|---|------|----|------|------|
| - | `public.users` | 身份 | 扩展 3 列：`email` / `auth_mode` / `local_uuid` | 1 |
| 1 | `kaoyan_agent.onboarding_states` | 身份 | Onboarding 阶段机 | 1 |
| 2 | `kaoyan_agent.study_goals` | 身份 | 考试目标（考试代码 + 日期） | 1 |
| 3 | `kaoyan_agent.study_baselines` | 身份 | 每日学习时长 + 复习阶段 | 1 |
| 4 | `kaoyan_agent.self_assessments` | 身份 | 自评薄弱章节（每章一行）| 25（408 全四科）|
| 5 | `kaoyan_agent.user_knowledge_states` | 知识 | 掌握度（每 pointId 一行） | ~56 |
| 6 | `kaoyan_agent.diagnostic_tests` | 诊断 | 摸底测 session（basic/deep） | 1-2 |
| 7 | `kaoyan_agent.diagnostic_answers` | 诊断 | 摸底答题（每题一行） | 8-15 |
| 8 | `kaoyan_agent.study_plans` | 计划 | 学习计划（仅一个 active） | N（按周期） |
| 9 | `kaoyan_agent.plan_tasks` | 计划 | 计划任务（每日 N 条） | N × 每日任务数 |
| 10 | `kaoyan_agent.learning_activities` | 证据 | 学习证据中枢（多态 ref） | 高频 |
| 11 | `kaoyan_agent.daily_open_events` | 证据 | 每日首开记录 | 每日 1 |
| 12 | `kaoyan_agent.user_activity_streaks` | 证据 | 连续学习天数（1:1 user）| 1 |
| 13 | `kaoyan_agent.watch_sessions` | 观看 | 观看会话 | 中频 |
| 14 | `kaoyan_agent.watch_segments` | 观看 | 观看切片（15s 一条） | **最高频**（~240/小时）|
| 15 | `kaoyan_agent.course_packs` | 观看 | 本地课程包 | 少量 |
| 16 | `kaoyan_agent.course_pack_videos` | 观看 | 课程包视频索引 | 每包 N |
| 17 | `kaoyan_agent.user_video_mappings` | 观看 | 用户手动关联视频→pointId | 少量 |
| 18 | `kaoyan_agent.practice_sessions` | 作答 | 刷题会话 | 中频 |
| 19 | `kaoyan_agent.question_attempts` | 作答 | 每题作答记录 | 高频 |
| 20 | `kaoyan_agent.wrong_book_items` | 作答 | 错题本 | N |
| 21 | `kaoyan_agent.review_sessions` | 作答 | 错题复习会话 | 中频 |
| 22 | `kaoyan_agent.review_attempts` | 作答 | 复习答题记录 | 高频 |
| 23 | `kaoyan_agent.agent_greetings` | Agent | 每日问候（LLM 生成）| 每日 1 |
| 24 | `kaoyan_agent.agent_conversation_threads` | Agent | 对话线程 | 中频 |
| 25 | `kaoyan_agent.agent_conversation_turns` | Agent | 对话轮次 | 高频 |
| 26 | `kaoyan_agent.agent_followup_actions` | Agent | 后续动作按钮埋点 | 中频 |
| 27 | `kaoyan_agent.marks` | 标记 | 四种标记中的三种（confused/quiz_later/post_mortem）| 中频 |
| 28 | `kaoyan_agent.ad_hoc_intents` | 意图 | 计划外学习意图分类 | 中频 |
| 29 | `kaoyan_agent.concept_explanations` | 意图 | 知识点讲解（共享 + 个性化）| N |
| 30 | `kaoyan_agent.pinned_card_configs` | 首页 | Pinned Cards 配置 | 3-5 |
| 31 | `kaoyan_agent.daily_retrospectives` | 复盘 | 一日复盘记录 | 每日 1 |

**合计**：`public.users` 扩展 + 31 张 `kaoyan_agent.*` 新表。

## 2. 枚举值字典

所有枚举均用 `VARCHAR + CHECK` 实现，不使用 PG ENUM 类型。

### 身份与入职

| 字段 | 表 | 值域 |
|------|----|------|
| `auth_mode` | `public.users` | `cloud` / `local` |
| `stage` | `onboarding_states` | `started` / `auth_set` / `goal_set` / `baseline_set` / `self_assessed` / `diagnostic_done` / `plan_confirmed` / `completed` |
| `phase` | `study_baselines` | `not_started` / `first_pass` / `second_pass` / `sprint` |
| `self_level` | `self_assessments` | `weak` / `not_started` / `default` |

### 诊断与计划

| 字段 | 表 | 值域 |
|------|----|------|
| `level` | `diagnostic_tests` | `basic` / `deep` |
| `task_type` | `plan_tasks` | `lecture` / `practice` / `review` / `diagnostic` |
| `task_source` | `plan_tasks` | `auto` / `manual` / `rollover` / `ad_hoc` |
| `source`（lecture）| `plan_tasks` | `bilibili_wangdao` / `local_pack` |
| `section` | 多表 | `DS` / `CO` / `OS` / `CN` / `mixed` |

### 学习证据

| 字段 | 表 | 值域 |
|------|----|------|
| `type` | `learning_activities` | `lecture` / `practice` / `review` / `concept_explained` / `diagnostic` |
| `ref_type` | `learning_activities` | `watch_session` / `practice_session` / `question_attempt` / `review_session` / `review_attempt` / `concept_explanation` / `diagnostic_test` |
| `alignment` | `learning_activities` | `aligned` / `ad_hoc_nearby` / `ad_hoc_far` |

### 视频观看

| 字段 | 表 | 值域 |
|------|----|------|
| `source` | `watch_sessions` | `bilibili_wangdao` / `local_pack` |
| `import_status` | `course_packs` | `pending` / `scanning` / `ready` / `error` / `missing` |
| `source` | `user_video_mappings` | `bilibili_wangdao` / `local_pack` / `bilibili_other` |

### 题目作答

| 字段 | 表 | 值域 |
|------|----|------|
| `mode` | `practice_sessions` | `study` / `test` |
| `result` | `question_attempts` / `review_attempts` | `correct` / `partial` / `incorrect` / `ungraded`（仅 `question_attempts`） |
| `grading_source` | `question_attempts` | `objective` / `llm` / `manual` |
| `current_interval_days` | `wrong_book_items` | `1` / `2` / `4` / `7` / `15` |
| `error_tags`（数组元素） | `wrong_book_items` / `review_attempts` | `concept_confused` / `step_error` / `calculation_error` / `misread` / `careless` / `unknown` |

### Agent 对话与意图

| 字段 | 表 | 值域 |
|------|----|------|
| `source_type` | `agent_conversation_threads` | `lecture_watching` / `question_answering` / `wrong_review` / `pinned_card_mention` / `home_free` |
| `role` | `agent_conversation_turns` | `user` / `assistant` |
| `user_rating` | `agent_conversation_turns` | `-1` / `1` |
| `action_type` | `agent_followup_actions` | `mark_confused` / `mark_quiz_later` / `continue_play` / `view_answer` / `next_question` / `add_to_wrongbook` / `try_again` / `mark_mastered` / `view_analysis` / `practice_3_questions` / `watch_lecture_clip` |
| `type` | `marks` | `confused` / `quiz_later` / `post_mortem` |
| `ref_type` | `marks` | `watch_session` / `question_attempt` / `wrong_book_item` / `concept_explanation` |
| `classified_type` | `ad_hoc_intents` | `learn_concept` / `practice_topic` / `watch_lecture` / `switch_plan` / `clarify_question` / `off_topic` / `unclassified` |

### 首页卡片

| 字段 | 表 | 值域 |
|------|----|------|
| `card_type` | `pinned_card_configs` | `today_plan` / `wrong_book` / `current_section` / `course_packs` / `streak` |

### pointId 格式

`{examCode}-{section}-{chapterNumber}-{pointNumber}` — 如 `408-DS-2-1`；应用层对照 `config/question-bank/syllabus.json` 校验。

### chapter_id 格式

`{examCode}-{section}-{chapterNumber}` — 如 `408-DS-2`。

## 3. JSONB 结构契约

所有 JSONB 字段由应用层 Pydantic 模型校验；DB 不做 schema 约束。

### `study_plans.generation_context_json`

```json
{
  "generation_version": "v1",
  "snapshot_at": "2026-04-21T08:00:00Z",
  "user_knowledge_snapshot": {
    "408-DS-2-1": {"mastery": 0.45, "confidence": 0.6}
  },
  "yesterday_completion": {
    "completed": 3,
    "skipped": 1,
    "rolled": 1
  },
  "input_params": {
    "days_remaining": 245,
    "daily_minutes": 180
  }
}
```

### `plan_tasks.ref_json`

按 `task_type` 不同：

| task_type | 结构 |
|-----------|------|
| `lecture` (bilibili) | `{"video_id": "BV1xx411c7mD", "part_number": 3}` |
| `lecture` (local_pack) | `{"course_pack_video_id": "<uuid>"}` |
| `practice` | `{"n_questions": 10, "strategy": "plan_aligned", "filters": {"section": "DS"}}` |
| `review` | `{"n_questions": 5, "wrong_book_strategy": "due_first"}` |
| `diagnostic` | `{"level": "basic"}` |

### `practice_sessions.strategy_json` / `review_sessions.strategy_json`

```json
{
  "strategy": "plan_aligned" | "mastery_driven" | "exploratory" | "wrong_similar" | "user_query",
  "filters": {
    "section": "DS",
    "chapter_ids": ["408-DS-2"],
    "point_ids": ["408-DS-2-1"],
    "year": 2024,
    "question_type": "choice",
    "difficulty": "medium"
  },
  "mix_ratios": {
    "plan_aligned": 0.7,
    "mastery_driven": 0.2,
    "exploratory": 0.1
  },
  "count": 10
}
```

### `practice_sessions.stats_json` / `review_sessions.stats_json`

```json
{
  "total_count": 10,
  "correct_count": 7,
  "partial_count": 1,
  "incorrect_count": 2,
  "total_duration_ms": 720000,
  "point_mastery_delta": {
    "408-DS-2-1": {"before": 0.45, "after": 0.52}
  },
  "wrong_book_added_count": 2
}
```

### `question_attempts.user_answer` / `diagnostic_answers.user_answer` / `review_attempts.user_answer`

| questionType | 结构 |
|-------------|------|
| `single_choice` | `"A"` |
| `multi_choice` | `["A", "C"]` |
| `fill_blank` | `{"blanks": ["answer1", "answer2"]}` |
| `essay` / `comprehensive` | `{"format": "markdown", "content": "...", "attachments": []}` |
| `sub_questions`（综合题） | `{"sub_answers": [{"subId": "1", "content": "..."}]}` |

### `question_attempts.per_point_score_json`

```json
{
  "scoring_points": [
    {
      "scoring_point_id": "sp_001",
      "score": 2.5,
      "max_score": 3.0,
      "feedback": "缺少时间复杂度分析步骤"
    }
  ],
  "sub_question_scores": [
    {
      "sub_id": "1",
      "score": 5.0,
      "max_score": 6.0
    }
  ]
}
```

### `question_attempts.grading_feedback_json`

```json
{
  "overall_feedback": "整体思路正确，但关键步骤表达不完整。",
  "strengths": ["正确识别了递归结构"],
  "weaknesses": ["未说明基础情形", "时间复杂度推导跳步"],
  "model": "deepseek-chat",
  "confidence": 0.85
}
```

### `wrong_book_items.last_error_analysis_json`

```json
{
  "analyzed_at": "2026-04-21T10:00:00Z",
  "user_answer_summary": "选 B，错误",
  "correct_answer_summary": "正确答案 A",
  "error_tags": ["concept_confused"],
  "diagnosis": "将完全二叉树与满二叉树概念混淆",
  "suggestion": "复习二叉树定义章节",
  "model": "deepseek-chat"
}
```

### `review_attempts.error_evolution_json`

```json
{
  "first_wrong_answer": "B",
  "first_error_tags": ["misread"],
  "current_answer": "A",
  "current_error_tags": [],
  "improvement_note": "认真读题后作答正确"
}
```

### `diagnostic_tests.stats_json`

```json
{
  "section_breakdown": {
    "DS": {"correct": 3, "total": 4},
    "CO": {"correct": 2, "total": 3},
    "OS": {"correct": 1, "total": 3},
    "CN": {"correct": 2, "total": 3}
  },
  "difficulty_breakdown": {
    "easy": {"correct": 4, "total": 5},
    "medium": {"correct": 3, "total": 5},
    "hard": {"correct": 1, "total": 3}
  }
}
```

### `agent_greetings.context_snapshot_json` / `agent_conversation_turns.context_json`

```json
{
  "days_remaining": 245,
  "yesterday_completion": "3/4 任务完成，50 分钟",
  "today_main_section": "数据结构",
  "wrong_count_due": 5,
  "current_streak_days": 7,
  "recent_weak_points": ["408-DS-5-2", "408-OS-3-1"]
}
```

### `agent_conversation_threads.primary_ref_json`

```json
{"ref_type": "watch_session", "ref_id": "<uuid>"}
```

或 `{"ref_type": "question_attempt", "ref_id": "<uuid>"}` 等。

### `agent_followup_actions.action_params_json`

| action_type | 参数结构 |
|-------------|---------|
| `mark_confused` / `mark_quiz_later` | `{"ref_type": "...", "ref_id": "..."}` |
| `add_to_wrongbook` | `{"question_uid": "408-2024-5"}` |
| `practice_3_questions` | `{"point_ids": ["408-DS-2-1"], "count": 3}` |
| `watch_lecture_clip` | `{"video_ref": "BV...", "start_seconds": 120}` |

### `daily_retrospectives.alignment_breakdown_json`

```json
{
  "aligned_minutes": 90,
  "ad_hoc_nearby_minutes": 20,
  "ad_hoc_far_minutes": 15,
  "aligned_ratio": 0.72
}
```

### `daily_retrospectives.stats_json`

```json
{
  "activities_by_type": {
    "lecture": 1,
    "practice": 15,
    "review": 8,
    "concept_explained": 2
  },
  "wrong_book_delta": {
    "added": 3,
    "mastered": 2,
    "net": 1
  },
  "mastery_top_up": [
    {"point_id": "408-DS-5-2", "delta": 0.15}
  ],
  "mastery_top_down": [
    {"point_id": "408-OS-3-1", "delta": -0.08}
  ],
  "weakest_point_ids": ["408-OS-3-1", "408-CN-5-2"]
}
```

### `daily_retrospectives.next_day_suggestions_json`

```json
{
  "suggestions": [
    {
      "type": "rollover",
      "description": "滚入今天未完成的 CO 第 3 章练习",
      "plan_task_ref": {"date": "2026-04-22", "task_params": {...}}
    },
    {
      "type": "review_due",
      "description": "明天有 5 道到期错题需复习"
    },
    {
      "type": "focus_weak",
      "description": "主攻最薄弱知识点 408-OS-3-1"
    }
  ]
}
```

### `pinned_card_configs.card_ref_json`

| card_type | 结构 |
|-----------|------|
| `today_plan` | `null`（无需额外参数） |
| `wrong_book` | `{"filter": "due" | "all"}` |
| `current_section` | `{"section": "DS"}` |
| `course_packs` | `{"filter": "imported"}` |
| `streak` | `null` |

## 4. 索引概览（按用途分类）

### 按用户 + 时间查询（首页 / 列表）

| 索引 | 用途 |
|------|------|
| `idx_la_user_occurred` | 首页时间线 / 复盘 |
| `idx_ps_user_started` | 刷题历史 |
| `idx_rs_user_started` | 复习历史 |
| `idx_ws_user_started` | 观看历史 |
| `idx_act_user_started` | 对话线程历史 |

### 按状态查询（待办 / 待复习）

| 索引 | 用途 |
|------|------|
| `idx_tasks_user_incomplete` | 今日未完成任务（partial） |
| `idx_wbi_user_nextreview` | 到期错题复习（partial） |
| `idx_marks_user_type_unresolved` | 未处理的标记（partial） |

### 按引用反查

| 索引 | 用途 |
|------|------|
| `idx_la_ref` | 某 session 产生了哪些 LA |
| `idx_marks_ref` | 某对象被标记了几次 |
| `idx_qa_question_user` | 用户做过这题吗 |

### 数组查询（GIN）

| 索引 | 用途 |
|------|------|
| `idx_la_points_gin` | 查"哪些活动涉及 pointId X" |
| `idx_cpv_points_gin` | 查"哪些视频讲 pointId X" |
| `idx_wbi_error_tags_gin` | 按错因标签筛选错题 |

### 唯一性约束（业务规则）

| 约束 | 规则 |
|------|------|
| `onboarding_states.user_id UNIQUE` | 每用户 1 个 onboarding 状态 |
| `study_plans.user_id UNIQUE WHERE is_active` | 每用户仅一个 active 计划 |
| `wrong_book_items(user_id, question_uid) UNIQUE WHERE removed_at IS NULL` | 同题仅一条活跃错题 |
| `daily_open_events(user_id, local_date) UNIQUE` | 每日一条首开事件 |
| `daily_retrospectives(user_id, local_date) UNIQUE` | 每日一份复盘 |
| `concept_explanations(point_id) UNIQUE WHERE is_shared` | 每知识点一条共享讲解 |

## 5. 命名与类型约定

| 规则 | 示例 |
|------|------|
| 表名 | 复数 snake_case：`learning_activities` |
| 字段名 | snake_case：`user_id`、`question_uid`、`next_review_at` |
| 时间戳字段 | `*_at` 后缀，类型 `TIMESTAMPTZ` |
| 日期字段 | `*_date` 后缀（如 `local_date`），类型 `DATE` |
| JSON 字段 | `*_json` 后缀，类型 `JSONB` |
| 布尔字段 | `is_*` / `has_*` 前缀或 `*_marker` 后缀 |
| 外键 | `<表单名>_id` 或 `<角色>_id`（如 `parent_test_id`） |
| 枚举 | `VARCHAR + CHECK IN (...)` |
| 主键 | `id UUID`（应用层 UUID v7）；配置型 1:1 表用 `user_id BIGINT PK` |
| `user_id` 类型 | 全局 `BIGINT`，FK `public.users(id)` CASCADE |
| `question_uid` 类型 | `VARCHAR(64)`，FK `public.questions(question_uid)` |
| 索引命名 | `idx_<表缩写>_<列序列>`；UNIQUE 由约束生成 |
| 数值精度 | 掌握度 / 置信度 / 比率：`NUMERIC(4,3)` 或 `NUMERIC(5,4)`；分数：`NUMERIC(5,2)` |

## 6. 跨表引用约束

### 级联规则

| 父表 | 删除行为 |
|------|---------|
| `public.users` | 所有子表 `ON DELETE CASCADE` |
| `study_plans` → `plan_tasks` | CASCADE |
| `plan_tasks` → `learning_activities.plan_task_id` | SET NULL |
| `ad_hoc_intents` → `learning_activities.ad_hoc_intent_id` | SET NULL |
| `practice_sessions` → `question_attempts` | CASCADE |
| `review_sessions` → `review_attempts` | CASCADE |
| `wrong_book_items` → `review_attempts` | CASCADE |
| `watch_sessions` → `watch_segments` | CASCADE |
| `course_packs` → `course_pack_videos` | CASCADE |
| `agent_conversation_threads` → `agent_conversation_turns` | CASCADE |
| `agent_conversation_turns` → `agent_followup_actions` | CASCADE |

### 延迟添加的 FK

`learning_activities.ad_hoc_intent_id` → `ad_hoc_intents(id)`：在批次 5 migration 中追加（因 `ad_hoc_intents` 晚于 `learning_activities` 建表）。

## 7. 与 apps/api 的共享资源

| 资源 | 位置 | 共享方式 |
|------|------|---------|
| `public.users` | apps/api Alembic | kaoyanAgent 只读业务字段，仅扩展 3 列 |
| `public.questions` | apps/api Alembic | kaoyanAgent 只读；JOIN 用 `question_uid` |
| `public.questions.grading_rubric` | JSONB 字段 | 复用现有 `scoringPoints` 结构（apps/api 已有 AI-draft 工作流）|
| JWT secret_key | 环境变量 | 两服务共用 HS256 签名 |

## 8. 待实现的应用层约束

DB 不做、应用层必须做的校验：

1. `point_ids[]` 元素是否存在于 `syllabus.json`
2. `question_uid` 是否在 `public.questions` 中（FK 会保证，但跨 schema FK 要显式声明）
3. `user_answer` JSONB 与题目 `questionType` 匹配
4. `learning_activities` 粒度规则（lecture = session / practice = question）
5. `wrong_book_items` 软删复活逻辑
6. `study_plans.is_active` 切换时的原子性（新计划激活 → 旧计划失活）
7. `current_interval_days` 的艾宾浩斯演进逻辑（`1 → 2 → 4 → 7 → 15`）
8. `answer_locked` 的 UPDATE 拦截
9. `daily_open_events` 的 4AM 日界点计算
10. `rolled_count` 达 3 时拒绝再次 rollover
