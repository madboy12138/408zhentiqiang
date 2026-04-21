-- ============================================================
-- kaoyanAgent MVP Schema DDL
-- Version: v0.1 (2026-04-21)
-- Target: PostgreSQL 15+
-- ============================================================
--
-- Prerequisites (managed by apps/api, NOT applied here):
--   1. public.users exists (BIGINT id PK)
--   2. public.questions exists with question_uid VARCHAR(64) UNIQUE
--   3. apps/api has applied the ALTER TABLE below
--
-- UUID generation: application layer produces UUID v7 (uuid_utils library).
-- DB does not default UUID PK columns.
--
-- Execution:
--   psql -U <user> -d <db> -f mvp_schema.sql
--
-- NOTE:
--   This file is a long-term reference model, not the Slice 3
--   implementation checklist. Slice 3 source of truth is Alembic
--   migration 0003 plus walking_skeleton_slice_3.md implementation status.
-- ============================================================


-- ============================================================
-- REFERENCE ONLY (apps/api Alembic managed; do NOT run here)
-- ============================================================
/*
ALTER TABLE public.users
    ALTER COLUMN password_hash DROP NOT NULL,
    ADD COLUMN email       VARCHAR(255) NULL,
    ADD COLUMN auth_mode   VARCHAR(16)  NOT NULL DEFAULT 'cloud',
    ADD COLUMN local_uuid  VARCHAR(36)  NULL,
    ADD CONSTRAINT uq_users_email      UNIQUE (email),
    ADD CONSTRAINT uq_users_local_uuid UNIQUE (local_uuid),
    ADD CONSTRAINT chk_users_auth_mode CHECK (auth_mode IN ('cloud','local')),
    ADD CONSTRAINT chk_users_auth_consistency CHECK (
        (auth_mode = 'cloud' AND password_hash IS NOT NULL)
        OR (auth_mode = 'local' AND local_uuid IS NOT NULL)
    );
*/


-- ============================================================
-- Schema
-- ============================================================

CREATE SCHEMA IF NOT EXISTS kaoyan_agent;

SET search_path TO kaoyan_agent, public;


-- ============================================================
-- Batch 1: Identity & Onboarding + Knowledge State
-- ============================================================

-- 1. onboarding_states
CREATE TABLE kaoyan_agent.onboarding_states (
    id         UUID PRIMARY KEY,
    user_id    BIGINT NOT NULL UNIQUE REFERENCES public.users(id) ON DELETE CASCADE,
    stage      VARCHAR(32) NOT NULL
               CHECK (stage IN ('started','auth_set','goal_set','baseline_set',
                                'self_assessed','diagnostic_done','plan_confirmed','completed')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. study_goals
CREATE TABLE kaoyan_agent.study_goals (
    id               UUID PRIMARY KEY,
    user_id          BIGINT NOT NULL UNIQUE REFERENCES public.users(id) ON DELETE CASCADE,
    exam_code        VARCHAR(16) NOT NULL,
    target_exam_date DATE NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_goals_future_date CHECK (target_exam_date > CURRENT_DATE)
);

-- 3. study_baselines
CREATE TABLE kaoyan_agent.study_baselines (
    id                     UUID PRIMARY KEY,
    user_id                BIGINT NOT NULL UNIQUE REFERENCES public.users(id) ON DELETE CASCADE,
    daily_minutes_weekday  INT NOT NULL CHECK (daily_minutes_weekday BETWEEN 0 AND 1440),
    daily_minutes_weekend  INT NOT NULL CHECK (daily_minutes_weekend BETWEEN 0 AND 1440),
    phase                  VARCHAR(32) NOT NULL
                           CHECK (phase IN ('not_started','first_pass','second_pass','sprint')),
    created_at             TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at             TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. self_assessments
CREATE TABLE kaoyan_agent.self_assessments (
    id             UUID PRIMARY KEY,
    user_id        BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    exam_code      VARCHAR(16) NOT NULL,
    section        VARCHAR(16) NOT NULL,
    chapter_number INT NOT NULL,
    chapter_id     VARCHAR(64) NOT NULL,
    self_level     VARCHAR(16) NOT NULL
                   CHECK (self_level IN ('weak','not_started','default')),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE UNIQUE INDEX uq_self_assess_user_chapter
    ON kaoyan_agent.self_assessments (user_id, chapter_id);
CREATE INDEX idx_self_assess_user_section
    ON kaoyan_agent.self_assessments (user_id, section);

-- 5. user_knowledge_states
CREATE TABLE kaoyan_agent.user_knowledge_states (
    id                UUID PRIMARY KEY,
    user_id           BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    point_id          VARCHAR(64) NOT NULL,
    mastery_score     NUMERIC(4,3) NOT NULL DEFAULT 0.000
                      CHECK (mastery_score BETWEEN 0 AND 1),
    confidence        NUMERIC(4,3) NOT NULL DEFAULT 0.500
                      CHECK (confidence BETWEEN 0 AND 1),
    last_activity_at  TIMESTAMPTZ NULL,
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE UNIQUE INDEX uq_uks_user_point
    ON kaoyan_agent.user_knowledge_states (user_id, point_id);
CREATE INDEX idx_uks_user_mastery
    ON kaoyan_agent.user_knowledge_states (user_id, mastery_score);
CREATE INDEX idx_uks_user_updated
    ON kaoyan_agent.user_knowledge_states (user_id, updated_at DESC);


-- ============================================================
-- Batch 2: Diagnostic + Plan
-- ============================================================

-- 6. diagnostic_tests
CREATE TABLE kaoyan_agent.diagnostic_tests (
    id              UUID PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    level           VARCHAR(16) NOT NULL CHECK (level IN ('basic','deep')),
    parent_test_id  UUID NULL REFERENCES kaoyan_agent.diagnostic_tests(id) ON DELETE CASCADE,
    started_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at    TIMESTAMPTZ NULL,
    question_count  INT NOT NULL,
    score           NUMERIC(5,2) NULL,
    stats_json      JSONB NULL,
    CONSTRAINT chk_diag_level_parent CHECK (
        (level = 'basic' AND parent_test_id IS NULL)
        OR (level = 'deep' AND parent_test_id IS NOT NULL)
    )
);
CREATE INDEX idx_diag_tests_user_started
    ON kaoyan_agent.diagnostic_tests (user_id, started_at DESC);
CREATE INDEX idx_diag_tests_parent
    ON kaoyan_agent.diagnostic_tests (parent_test_id)
    WHERE parent_test_id IS NOT NULL;

-- 7. diagnostic_answers
CREATE TABLE kaoyan_agent.diagnostic_answers (
    id               UUID PRIMARY KEY,
    test_id          UUID NOT NULL REFERENCES kaoyan_agent.diagnostic_tests(id) ON DELETE CASCADE,
    question_uid     VARCHAR(64) NOT NULL REFERENCES public.questions(question_uid),
    sequence_number  INT NOT NULL,
    user_answer      JSONB NOT NULL,
    correct          BOOLEAN NOT NULL,
    time_spent_ms    INT NOT NULL CHECK (time_spent_ms >= 0),
    submitted_at     TIMESTAMPTZ NOT NULL
);
CREATE UNIQUE INDEX uq_diag_ans_test_question
    ON kaoyan_agent.diagnostic_answers (test_id, question_uid);
CREATE UNIQUE INDEX uq_diag_ans_test_sequence
    ON kaoyan_agent.diagnostic_answers (test_id, sequence_number);

-- 8. study_plans
CREATE TABLE kaoyan_agent.study_plans (
    id                        UUID PRIMARY KEY,
    user_id                   BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    generated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    valid_from                DATE NOT NULL,
    valid_to                  DATE NOT NULL,
    is_active                 BOOLEAN NOT NULL DEFAULT TRUE,
    manual_override           BOOLEAN NOT NULL DEFAULT FALSE,
    override_reason           TEXT NULL,
    generation_context_json   JSONB NULL,
    CONSTRAINT chk_plans_valid_range CHECK (valid_to >= valid_from)
);
CREATE UNIQUE INDEX uq_plans_user_active
    ON kaoyan_agent.study_plans (user_id)
    WHERE is_active = TRUE;
CREATE INDEX idx_plans_user_validfrom
    ON kaoyan_agent.study_plans (user_id, valid_from DESC);

-- 9. plan_tasks
CREATE TABLE kaoyan_agent.plan_tasks (
    id                   UUID PRIMARY KEY,
    plan_id              UUID NOT NULL REFERENCES kaoyan_agent.study_plans(id) ON DELETE CASCADE,
    user_id              BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    date                 DATE NOT NULL,
    section              VARCHAR(16) NOT NULL,
    task_type            VARCHAR(16) NOT NULL
                         CHECK (task_type IN ('lecture','practice','review','diagnostic')),
    task_source          VARCHAR(16) NOT NULL
                         CHECK (task_source IN ('auto','manual','rollover','ad_hoc')),
    source               VARCHAR(32) NULL,
    ref_json             JSONB NULL,
    point_ids            TEXT[] NOT NULL DEFAULT '{}',
    estimated_minutes    INT NOT NULL CHECK (estimated_minutes > 0),
    title                TEXT NOT NULL,
    narrative            TEXT NULL,
    sort_order           INT NOT NULL DEFAULT 0,
    completed_at         TIMESTAMPTZ NULL,
    skipped_at           TIMESTAMPTZ NULL,
    manual_completed_at  TIMESTAMPTZ NULL,
    rolled_to_date       DATE NULL,
    rolled_from_task_id  UUID NULL REFERENCES kaoyan_agent.plan_tasks(id),
    rolled_count         INT NOT NULL DEFAULT 0
                         CHECK (rolled_count BETWEEN 0 AND 3),
    created_at           TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_tasks_not_both_states CHECK (
        NOT (completed_at IS NOT NULL AND skipped_at IS NOT NULL)
    )
);
CREATE INDEX idx_tasks_user_date
    ON kaoyan_agent.plan_tasks (user_id, date);
CREATE INDEX idx_tasks_plan
    ON kaoyan_agent.plan_tasks (plan_id);
CREATE INDEX idx_tasks_user_incomplete
    ON kaoyan_agent.plan_tasks (user_id, date)
    WHERE completed_at IS NULL AND skipped_at IS NULL;
CREATE INDEX idx_tasks_rolled_from
    ON kaoyan_agent.plan_tasks (rolled_from_task_id)
    WHERE rolled_from_task_id IS NOT NULL;


-- ============================================================
-- Batch 3: Learning Activity + Video Watching
-- ============================================================

-- 10. learning_activities
-- Note: ad_hoc_intent_id FK added at the end (after ad_hoc_intents table is created)
CREATE TABLE kaoyan_agent.learning_activities (
    id                UUID PRIMARY KEY,
    user_id           BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    type              VARCHAR(32) NOT NULL
                      CHECK (type IN ('lecture','practice','review','concept_explained','diagnostic')),
    ref_type          VARCHAR(32) NOT NULL
                      CHECK (ref_type IN ('watch_session','practice_session','question_attempt',
                                          'review_session','review_attempt','concept_explanation',
                                          'diagnostic_test')),
    ref_id            TEXT NOT NULL,
    point_ids         TEXT[] NOT NULL DEFAULT '{}',
    duration_ms       INT NOT NULL CHECK (duration_ms >= 0),
    alignment         VARCHAR(16) NOT NULL DEFAULT 'aligned'
                      CHECK (alignment IN ('aligned','ad_hoc_nearby','ad_hoc_far')),
    plan_task_id      UUID NULL REFERENCES kaoyan_agent.plan_tasks(id) ON DELETE SET NULL,
    ad_hoc_intent_id  UUID NULL,
    occurred_at       TIMESTAMPTZ NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_la_user_occurred
    ON kaoyan_agent.learning_activities (user_id, occurred_at DESC);
CREATE INDEX idx_la_user_type_occurred
    ON kaoyan_agent.learning_activities (user_id, type, occurred_at DESC);
CREATE INDEX idx_la_ref
    ON kaoyan_agent.learning_activities (ref_type, ref_id);
CREATE INDEX idx_la_plan_task
    ON kaoyan_agent.learning_activities (plan_task_id)
    WHERE plan_task_id IS NOT NULL;
CREATE INDEX idx_la_user_alignment_date
    ON kaoyan_agent.learning_activities (user_id, alignment, occurred_at DESC);
CREATE INDEX idx_la_points_gin
    ON kaoyan_agent.learning_activities USING gin (point_ids);

-- 11. daily_open_events
CREATE TABLE kaoyan_agent.daily_open_events (
    id                UUID PRIMARY KEY,
    user_id           BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    local_date        DATE NOT NULL,
    opened_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    idle_days_prior   INT NOT NULL DEFAULT 0
);
CREATE UNIQUE INDEX uq_doe_user_date
    ON kaoyan_agent.daily_open_events (user_id, local_date);

-- 12. user_activity_streaks
CREATE TABLE kaoyan_agent.user_activity_streaks (
    user_id               BIGINT PRIMARY KEY REFERENCES public.users(id) ON DELETE CASCADE,
    current_streak_days   INT NOT NULL DEFAULT 0 CHECK (current_streak_days >= 0),
    longest_streak_days   INT NOT NULL DEFAULT 0 CHECK (longest_streak_days >= 0),
    last_active_date      DATE NULL,
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 13. watch_sessions
CREATE TABLE kaoyan_agent.watch_sessions (
    id                       UUID PRIMARY KEY,
    user_id                  BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    source                   VARCHAR(32) NOT NULL
                             CHECK (source IN ('bilibili_wangdao','local_pack')),
    video_ref                TEXT NOT NULL,
    part_number              INT NOT NULL DEFAULT 1,
    started_at               TIMESTAMPTZ NOT NULL,
    completed_at             TIMESTAMPTZ NULL,
    total_effective_seconds  INT NOT NULL DEFAULT 0,
    progress_ratio           NUMERIC(5,4) NOT NULL DEFAULT 0.0000
                             CHECK (progress_ratio BETWEEN 0 AND 1),
    last_position_seconds    INT NULL,
    completed_marker         BOOLEAN NOT NULL DEFAULT FALSE,
    created_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_ws_user_started
    ON kaoyan_agent.watch_sessions (user_id, started_at DESC);
CREATE INDEX idx_ws_source_videoref
    ON kaoyan_agent.watch_sessions (source, video_ref, part_number);
CREATE INDEX idx_ws_user_completed
    ON kaoyan_agent.watch_sessions (user_id, completed_marker, completed_at DESC);

-- 14. watch_segments
CREATE TABLE kaoyan_agent.watch_segments (
    id                     UUID PRIMARY KEY,
    session_id             UUID NOT NULL REFERENCES kaoyan_agent.watch_sessions(id) ON DELETE CASCADE,
    from_position_seconds  INT NOT NULL CHECK (from_position_seconds >= 0),
    to_position_seconds    INT NOT NULL,
    effective_seconds      INT NOT NULL CHECK (effective_seconds >= 0),
    speed                  NUMERIC(3,2) NOT NULL DEFAULT 1.00,
    page_visible           BOOLEAN NOT NULL DEFAULT TRUE,
    reported_at            TIMESTAMPTZ NOT NULL,
    CONSTRAINT chk_wseg_position_order CHECK (to_position_seconds >= from_position_seconds)
);
CREATE INDEX idx_wseg_session_reported
    ON kaoyan_agent.watch_segments (session_id, reported_at);

-- 15. course_packs
CREATE TABLE kaoyan_agent.course_packs (
    id                UUID PRIMARY KEY,
    user_id           BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    pack_id           VARCHAR(64) NOT NULL,
    title             VARCHAR(255) NOT NULL,
    provider          VARCHAR(64) NOT NULL,
    exam_code         VARCHAR(16) NOT NULL,
    section           VARCHAR(16) NULL,
    root_path         TEXT NOT NULL,
    version           VARCHAR(32) NULL,
    import_status     VARCHAR(16) NOT NULL DEFAULT 'pending'
                      CHECK (import_status IN ('pending','scanning','ready','error','missing')),
    last_scanned_at   TIMESTAMPTZ NULL,
    imported_at       TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE UNIQUE INDEX uq_cp_user_pack
    ON kaoyan_agent.course_packs (user_id, pack_id);
CREATE INDEX idx_cp_user_status
    ON kaoyan_agent.course_packs (user_id, import_status);

-- 16. course_pack_videos
CREATE TABLE kaoyan_agent.course_pack_videos (
    id                UUID PRIMARY KEY,
    pack_id           UUID NOT NULL REFERENCES kaoyan_agent.course_packs(id) ON DELETE CASCADE,
    file_path         TEXT NOT NULL,
    chapter_number    INT NOT NULL,
    part_number       INT NOT NULL DEFAULT 1,
    title             VARCHAR(255) NOT NULL,
    duration_seconds  INT NOT NULL CHECK (duration_seconds > 0),
    point_ids         TEXT[] NOT NULL DEFAULT '{}',
    subtitle_path     TEXT NULL,
    file_hash         VARCHAR(64) NULL
);
CREATE UNIQUE INDEX uq_cpv_pack_chapter_part
    ON kaoyan_agent.course_pack_videos (pack_id, chapter_number, part_number);
CREATE INDEX idx_cpv_pack_chapter
    ON kaoyan_agent.course_pack_videos (pack_id, chapter_number);
CREATE INDEX idx_cpv_points_gin
    ON kaoyan_agent.course_pack_videos USING gin (point_ids);

-- 17. user_video_mappings
CREATE TABLE kaoyan_agent.user_video_mappings (
    id           UUID PRIMARY KEY,
    user_id      BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    source       VARCHAR(32) NOT NULL
                 CHECK (source IN ('bilibili_wangdao','local_pack','bilibili_other')),
    video_ref    TEXT NOT NULL,
    part_number  INT NOT NULL DEFAULT 1,
    point_ids    TEXT[] NOT NULL,
    chapter_id   VARCHAR(64) NULL,
    note         TEXT NULL,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE UNIQUE INDEX uq_uvm_user_source_video
    ON kaoyan_agent.user_video_mappings (user_id, source, video_ref, part_number);
CREATE INDEX idx_uvm_source_videoref
    ON kaoyan_agent.user_video_mappings (source, video_ref, part_number);


-- ============================================================
-- Batch 4: Question Attempts
-- ============================================================

-- 18. practice_sessions
CREATE TABLE kaoyan_agent.practice_sessions (
    id               UUID PRIMARY KEY,
    user_id          BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    mode             VARCHAR(16) NOT NULL CHECK (mode IN ('study','test')),
    strategy_json    JSONB NOT NULL,
    started_at       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at     TIMESTAMPTZ NULL,
    question_count   INT NOT NULL CHECK (question_count BETWEEN 3 AND 20),
    stats_json       JSONB NULL,
    plan_task_id     UUID NULL REFERENCES kaoyan_agent.plan_tasks(id) ON DELETE SET NULL
);
CREATE INDEX idx_ps_user_started
    ON kaoyan_agent.practice_sessions (user_id, started_at DESC);
CREATE INDEX idx_ps_plan_task
    ON kaoyan_agent.practice_sessions (plan_task_id)
    WHERE plan_task_id IS NOT NULL;

-- 19. question_attempts
CREATE TABLE kaoyan_agent.question_attempts (
    id                     UUID PRIMARY KEY,
    session_id             UUID NOT NULL REFERENCES kaoyan_agent.practice_sessions(id) ON DELETE CASCADE,
    user_id                BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    question_uid           VARCHAR(64) NOT NULL REFERENCES public.questions(question_uid),
    sequence_number        INT NOT NULL,
    user_answer            JSONB NOT NULL,
    score                  NUMERIC(5,2) NOT NULL DEFAULT 0,
    max_score              NUMERIC(5,2) NOT NULL CHECK (max_score > 0),
    per_point_score_json   JSONB NULL,
    grading_source         VARCHAR(16) NOT NULL
                           CHECK (grading_source IN ('objective','llm','manual')),
    grading_feedback_json  JSONB NULL,
    result                 VARCHAR(16) NOT NULL
                           CHECK (result IN ('correct','partial','incorrect','ungraded')),
    answer_locked          BOOLEAN NOT NULL DEFAULT FALSE,
    started_at             TIMESTAMPTZ NOT NULL,
    submitted_at           TIMESTAMPTZ NULL,
    duration_ms            INT NOT NULL DEFAULT 0
);
CREATE UNIQUE INDEX uq_qa_session_sequence
    ON kaoyan_agent.question_attempts (session_id, sequence_number);
CREATE INDEX idx_qa_user_submitted
    ON kaoyan_agent.question_attempts (user_id, submitted_at DESC)
    WHERE submitted_at IS NOT NULL;
CREATE INDEX idx_qa_question_user
    ON kaoyan_agent.question_attempts (question_uid, user_id, submitted_at DESC);
CREATE INDEX idx_qa_session
    ON kaoyan_agent.question_attempts (session_id);

-- 20. wrong_book_items
CREATE TABLE kaoyan_agent.wrong_book_items (
    id                         UUID PRIMARY KEY,
    user_id                    BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    question_uid               VARCHAR(64) NOT NULL REFERENCES public.questions(question_uid),
    first_wrong_at             TIMESTAMPTZ NOT NULL,
    last_wrong_at              TIMESTAMPTZ NOT NULL,
    last_reviewed_at           TIMESTAMPTZ NULL,
    next_review_at             TIMESTAMPTZ NOT NULL,
    current_interval_days      INT NOT NULL DEFAULT 1
                               CHECK (current_interval_days IN (1,2,4,7,15)),
    review_count               INT NOT NULL DEFAULT 0,
    consecutive_correct        INT NOT NULL DEFAULT 0 CHECK (consecutive_correct >= 0),
    mastered                   BOOLEAN NOT NULL DEFAULT FALSE,
    manual_mastered            BOOLEAN NOT NULL DEFAULT FALSE,
    manual_flag                BOOLEAN NOT NULL DEFAULT FALSE,
    error_tags                 TEXT[] NOT NULL DEFAULT '{}',
    last_error_analysis_json   JSONB NULL,
    removed_at                 TIMESTAMPTZ NULL,
    created_at                 TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at                 TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE UNIQUE INDEX uq_wbi_user_question_active
    ON kaoyan_agent.wrong_book_items (user_id, question_uid)
    WHERE removed_at IS NULL;
CREATE INDEX idx_wbi_user_nextreview
    ON kaoyan_agent.wrong_book_items (user_id, next_review_at)
    WHERE removed_at IS NULL AND mastered = FALSE;
CREATE INDEX idx_wbi_user_mastered
    ON kaoyan_agent.wrong_book_items (user_id, mastered, next_review_at)
    WHERE removed_at IS NULL;
CREATE INDEX idx_wbi_user_manual
    ON kaoyan_agent.wrong_book_items (user_id)
    WHERE manual_flag = TRUE AND removed_at IS NULL;
CREATE INDEX idx_wbi_error_tags_gin
    ON kaoyan_agent.wrong_book_items USING gin (error_tags);

-- 21. review_sessions
CREATE TABLE kaoyan_agent.review_sessions (
    id              UUID PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    strategy_json   JSONB NOT NULL,
    started_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at    TIMESTAMPTZ NULL,
    item_count      INT NOT NULL CHECK (item_count > 0),
    stats_json      JSONB NULL,
    plan_task_id    UUID NULL REFERENCES kaoyan_agent.plan_tasks(id) ON DELETE SET NULL
);
CREATE INDEX idx_rs_user_started
    ON kaoyan_agent.review_sessions (user_id, started_at DESC);

-- 22. review_attempts
CREATE TABLE kaoyan_agent.review_attempts (
    id                     UUID PRIMARY KEY,
    session_id             UUID NOT NULL REFERENCES kaoyan_agent.review_sessions(id) ON DELETE CASCADE,
    user_id                BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    wrong_book_item_id     UUID NOT NULL REFERENCES kaoyan_agent.wrong_book_items(id) ON DELETE CASCADE,
    question_uid           VARCHAR(64) NOT NULL REFERENCES public.questions(question_uid),
    sequence_number        INT NOT NULL,
    user_answer            JSONB NOT NULL,
    score                  NUMERIC(5,2) NOT NULL DEFAULT 0,
    max_score              NUMERIC(5,2) NOT NULL,
    result                 VARCHAR(16) NOT NULL
                           CHECK (result IN ('correct','partial','incorrect')),
    new_error_tags         TEXT[] NOT NULL DEFAULT '{}',
    error_evolution_json   JSONB NULL,
    started_at             TIMESTAMPTZ NOT NULL,
    submitted_at           TIMESTAMPTZ NOT NULL,
    duration_ms            INT NOT NULL
);
CREATE UNIQUE INDEX uq_ra_session_sequence
    ON kaoyan_agent.review_attempts (session_id, sequence_number);
CREATE INDEX idx_ra_user_submitted
    ON kaoyan_agent.review_attempts (user_id, submitted_at DESC);
CREATE INDEX idx_ra_wbi
    ON kaoyan_agent.review_attempts (wrong_book_item_id, submitted_at DESC);


-- ============================================================
-- Batch 5: Agent Conversation + Marks/Intents + Home/Retrospective
-- ============================================================

-- 23. agent_greetings
CREATE TABLE kaoyan_agent.agent_greetings (
    id                      UUID PRIMARY KEY,
    user_id                 BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    local_date              DATE NOT NULL,
    generated_at            TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    context_snapshot_json   JSONB NOT NULL,
    message_text            TEXT NOT NULL,
    model                   VARCHAR(64) NULL,
    tokens_prompt           INT NULL,
    tokens_completion       INT NULL,
    llm_latency_ms          INT NULL
);
CREATE UNIQUE INDEX uq_greetings_user_date
    ON kaoyan_agent.agent_greetings (user_id, local_date);

-- 24. agent_conversation_threads
CREATE TABLE kaoyan_agent.agent_conversation_threads (
    id                 UUID PRIMARY KEY,
    user_id            BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    source_type        VARCHAR(32) NOT NULL
                       CHECK (source_type IN ('lecture_watching','question_answering',
                                              'wrong_review','pinned_card_mention','home_free')),
    primary_ref_json   JSONB NULL,
    started_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ended_at           TIMESTAMPTZ NULL,
    turn_count         INT NOT NULL DEFAULT 0
);
CREATE INDEX idx_act_user_started
    ON kaoyan_agent.agent_conversation_threads (user_id, started_at DESC);
CREATE INDEX idx_act_source
    ON kaoyan_agent.agent_conversation_threads (user_id, source_type, started_at DESC);

-- 25. agent_conversation_turns
CREATE TABLE kaoyan_agent.agent_conversation_turns (
    id                  UUID PRIMARY KEY,
    thread_id           UUID NOT NULL REFERENCES kaoyan_agent.agent_conversation_threads(id) ON DELETE CASCADE,
    turn_index          INT NOT NULL,
    role                VARCHAR(16) NOT NULL CHECK (role IN ('user','assistant')),
    content             TEXT NOT NULL,
    context_json        JSONB NULL,
    tokens_prompt       INT NULL,
    tokens_completion   INT NULL,
    llm_latency_ms      INT NULL,
    model               VARCHAR(64) NULL,
    user_rating         SMALLINT NULL CHECK (user_rating IN (-1, 1)),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE UNIQUE INDEX uq_aconv_turn_thread_index
    ON kaoyan_agent.agent_conversation_turns (thread_id, turn_index);

-- 26. agent_followup_actions
CREATE TABLE kaoyan_agent.agent_followup_actions (
    id                   UUID PRIMARY KEY,
    turn_id              UUID NOT NULL REFERENCES kaoyan_agent.agent_conversation_turns(id) ON DELETE CASCADE,
    action_type          VARCHAR(32) NOT NULL,
    action_params_json   JSONB NULL,
    clicked_at           TIMESTAMPTZ NULL,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_afa_turn
    ON kaoyan_agent.agent_followup_actions (turn_id);
CREATE INDEX idx_afa_clicked
    ON kaoyan_agent.agent_followup_actions (action_type, clicked_at DESC)
    WHERE clicked_at IS NOT NULL;

-- 27. marks
CREATE TABLE kaoyan_agent.marks (
    id                      UUID PRIMARY KEY,
    user_id                 BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    type                    VARCHAR(32) NOT NULL
                            CHECK (type IN ('confused','quiz_later','post_mortem')),
    ref_type                VARCHAR(32) NOT NULL
                            CHECK (ref_type IN ('watch_session','question_attempt',
                                                'wrong_book_item','concept_explanation')),
    ref_id                  TEXT NOT NULL,
    note                    TEXT NULL,
    video_position_seconds  INT NULL,
    resolved_at             TIMESTAMPTZ NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_marks_user_created
    ON kaoyan_agent.marks (user_id, created_at DESC);
CREATE INDEX idx_marks_ref
    ON kaoyan_agent.marks (ref_type, ref_id);
CREATE INDEX idx_marks_user_type_unresolved
    ON kaoyan_agent.marks (user_id, type)
    WHERE resolved_at IS NULL;

-- 28. ad_hoc_intents
CREATE TABLE kaoyan_agent.ad_hoc_intents (
    id                       UUID PRIMARY KEY,
    user_id                  BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    raw_text                 TEXT NOT NULL,
    classified_type          VARCHAR(32) NOT NULL
                             CHECK (classified_type IN ('learn_concept','practice_topic',
                                                        'watch_lecture','switch_plan',
                                                        'clarify_question','off_topic',
                                                        'unclassified')),
    classified_confidence    NUMERIC(4,3) NOT NULL
                             CHECK (classified_confidence BETWEEN 0 AND 1),
    point_ids_detected       TEXT[] NOT NULL DEFAULT '{}',
    created_at               TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX idx_ahi_user_created
    ON kaoyan_agent.ad_hoc_intents (user_id, created_at DESC);
CREATE INDEX idx_ahi_type_created
    ON kaoyan_agent.ad_hoc_intents (classified_type, created_at DESC);

-- 29. concept_explanations
CREATE TABLE kaoyan_agent.concept_explanations (
    id                  UUID PRIMARY KEY,
    user_id             BIGINT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    point_id            VARCHAR(64) NOT NULL,
    explanation_md      TEXT NOT NULL,
    is_shared           BOOLEAN NOT NULL DEFAULT FALSE,
    liked               BOOLEAN NULL,
    model               VARCHAR(64) NULL,
    tokens_prompt       INT NULL,
    tokens_completion   INT NULL,
    ad_hoc_intent_id    UUID NULL REFERENCES kaoyan_agent.ad_hoc_intents(id) ON DELETE SET NULL,
    generated_at        TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_ce_shared_vs_user CHECK (
        (is_shared = TRUE AND user_id IS NULL)
        OR (is_shared = FALSE AND user_id IS NOT NULL)
    )
);
CREATE UNIQUE INDEX uq_ce_point_shared
    ON kaoyan_agent.concept_explanations (point_id)
    WHERE is_shared = TRUE;
CREATE INDEX idx_ce_user_point
    ON kaoyan_agent.concept_explanations (user_id, point_id, generated_at DESC)
    WHERE is_shared = FALSE;
CREATE INDEX idx_ce_point_shared
    ON kaoyan_agent.concept_explanations (point_id, is_shared);

-- 30. pinned_card_configs
CREATE TABLE kaoyan_agent.pinned_card_configs (
    id              UUID PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    card_type       VARCHAR(32) NOT NULL,
    card_ref_json   JSONB NULL,
    position        INT NOT NULL CHECK (position > 0),
    enabled         BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE UNIQUE INDEX uq_pcc_user_card_type
    ON kaoyan_agent.pinned_card_configs (user_id, card_type);
CREATE UNIQUE INDEX uq_pcc_user_position
    ON kaoyan_agent.pinned_card_configs (user_id, position)
    WHERE enabled = TRUE;

-- 31. daily_retrospectives
CREATE TABLE kaoyan_agent.daily_retrospectives (
    id                          UUID PRIMARY KEY,
    user_id                     BIGINT NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    local_date                  DATE NOT NULL,
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    total_minutes               INT NOT NULL DEFAULT 0,
    plan_completion_rate        NUMERIC(5,4) NOT NULL DEFAULT 0.0000
                                CHECK (plan_completion_rate BETWEEN 0 AND 1),
    alignment_breakdown_json    JSONB NOT NULL DEFAULT '{}'::jsonb,
    stats_json                  JSONB NOT NULL DEFAULT '{}'::jsonb,
    agent_summary_text          TEXT NOT NULL,
    user_reflection_text        TEXT NULL,
    next_day_suggestions_json   JSONB NULL,
    next_day_plan_generated     BOOLEAN NOT NULL DEFAULT FALSE,
    model                       VARCHAR(64) NULL,
    tokens_prompt               INT NULL,
    tokens_completion           INT NULL
);
CREATE UNIQUE INDEX uq_retrospectives_user_date
    ON kaoyan_agent.daily_retrospectives (user_id, local_date);


-- ============================================================
-- Deferred FK: learning_activities.ad_hoc_intent_id
-- ============================================================

ALTER TABLE kaoyan_agent.learning_activities
    ADD CONSTRAINT fk_la_ad_hoc_intent
    FOREIGN KEY (ad_hoc_intent_id)
    REFERENCES kaoyan_agent.ad_hoc_intents(id)
    ON DELETE SET NULL;


-- ============================================================
-- Schema DDL Complete
-- Total: 31 tables in kaoyan_agent schema
-- ============================================================
