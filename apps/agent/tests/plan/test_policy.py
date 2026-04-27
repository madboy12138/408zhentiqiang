from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

from sqlalchemy import select

from app.models import (
    DiagnosticTest,
    LearningActivity,
    PlanAdjustmentCandidate,
    PlanTask,
    PracticeSession,
    Question,
    QuestionAttempt,
    StudyPlan,
    Thread,
    WrongBookItem,
)
from app.services.plan import dialog_hooks
from app.services.plan.candidates import (
    adopt_plan_candidate,
    build_plan_adjustment_governance_summary,
    dismiss_plan_candidate,
    list_pending_plan_candidates,
    upsert_review_task_candidate,
)
from app.services.plan.policy import (
    PlanPolicyDecision,
    PlanPolicyResult,
    evaluate_learning_activity,
    evaluate_plan_adjustment_signals,
    execute_policy_result,
)


def _active_plan(db, *, is_active: bool = True) -> StudyPlan:
    today = date.today()
    plan = StudyPlan(
        user_id=42,
        valid_from=today,
        valid_to=today + timedelta(days=6),
        is_active=is_active,
    )
    db.add(plan)
    db.flush()
    return plan


def _plan_task(db, *, plan: StudyPlan, task_type: str) -> PlanTask:
    task = PlanTask(
        plan_id=plan.id,
        user_id=42,
        date=plan.valid_from,
        section="DS",
        task_type=task_type,
        task_source="auto",
        point_ids=[] if task_type == "mock_exam" else ["408-DS-1"],
        estimated_minutes=30,
        title=f"{task_type} task",
        sort_order=1,
    )
    db.add(task)
    db.flush()
    return task


def _question(db, *, uid: str, point_ids: list[str], question_id: int) -> Question:
    question = Question(
        id=question_id,
        question_uid=uid,
        exam_code="408",
        year=2026,
        question_id=question_id,
        answer_type="single_choice",
        question_type="choice",
        scorer_key="",
        rubric_template_key="",
        rubric_template_version="",
        result_view_key="",
        section="ds",
        score=2,
        title=f"题目 {question_id}",
        stem=f"题干 {question_id}",
        analysis="解析",
        point_ids=point_ids,
        options=[],
        answer="A",
        sub_questions=[],
        grading_rubric={},
        grading_rubric_draft={},
    )
    db.add(question)
    db.flush()
    return question


def _wrong_book_item(db, *, uid: str, question_id: int, due: bool = True) -> WrongBookItem:
    _question(db, uid=uid, point_ids=[f"408-DS-P{question_id}"], question_id=question_id)
    item = WrongBookItem(
        user_id=42,
        exam_code="408",
        question_uid=uid,
        year=2026,
        question_id=question_id,
        count=1,
        next_review_at=datetime(2026, 4, 24, 10, 0, tzinfo=UTC) if due else datetime(2026, 4, 30, 10, 0, tzinfo=UTC),
        mastered=False,
        removed_at=None,
        last_triggered_at=datetime(2026, 4, 20, 10, 0, tzinfo=UTC),
        created_at=datetime(2026, 4, 20, 10, 0, tzinfo=UTC),
        updated_at=datetime(2026, 4, 20, 10, 0, tzinfo=UTC),
    )
    db.add(item)
    db.flush()
    return item


def _finished_practice_session(
    db,
    *,
    correct: int,
    total: int,
    question_uids: list[str],
    finished_at: datetime,
) -> PracticeSession:
    thread = Thread(user_id=42, kind="practice")
    db.add(thread)
    db.flush()
    session = PracticeSession(
        user_id=42,
        thread_id=thread.id,
        section="ds",
        mode="study",
        total_questions=total,
        correct_count=correct,
        total_time_ms=1000,
        status="finished",
        strategy_json={"question_uids": question_uids},
        finished_at=finished_at,
    )
    db.add(session)
    db.flush()
    question_id_base = 9300 + int(finished_at.day) * 10 + int(finished_at.hour)
    for index, uid in enumerate(question_uids, start=1):
        _question(db, uid=uid, point_ids=[f"408-DS-C{index}"], question_id=question_id_base + index)
        db.add(
            QuestionAttempt(
                session_id=session.id,
                user_id=42,
                question_uid=uid,
                sequence_number=index,
                card_id=uuid4(),
                user_answer={"selected": "B"},
                correct=index <= correct,
                time_spent_ms=100,
                submitted_at=finished_at,
            )
        )
    db.flush()
    return session


def _activity(*, activity_type: str, ref_type: str, ref_id: str) -> LearningActivity:
    return LearningActivity(
        user_id=42,
        type=activity_type,
        ref_type=ref_type,
        ref_id=ref_id,
        duration_ms=1000,
        alignment="aligned" if ref_type == "plan_task" else "ad_hoc_far",
        occurred_at=datetime(2026, 4, 25, 10, 0, tzinfo=UTC),
    )


def _decision_types(result) -> list[str]:
    return [decision.type for decision in result.decisions]


def test_policy_marks_practice_plan_task_done(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        plan = _active_plan(db)
        task = _plan_task(db, plan=plan, task_type="practice")
        activity = _activity(activity_type="practice_session", ref_type="plan_task", ref_id=str(task.id))
        db.add(activity)
        db.flush()

        result = evaluate_learning_activity(db, user_id=42, activity=activity)
        db.flush()
        db.refresh(task)

        assert result.completed is True
        assert result.plan_task_id == str(task.id)
        assert "mark_task_done" in _decision_types(result)
        assert "patch_plan_card" in _decision_types(result)
        assert result.plan_card_patch["payload"]["tasks"][0]["status"] == "done"
        assert task.status == "done"


def test_policy_marks_review_plan_task_done(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        plan = _active_plan(db)
        task = _plan_task(db, plan=plan, task_type="review")
        activity = _activity(activity_type="review_session", ref_type="plan_task", ref_id=str(task.id))
        db.add(activity)
        db.flush()

        result = evaluate_learning_activity(db, user_id=42, activity=activity)
        db.flush()
        db.refresh(task)

        assert result.completed is True
        assert result.plan_task_id == str(task.id)
        assert task.status == "done"


def test_policy_marks_active_diagnostic_task_done(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        plan = _active_plan(db)
        task = _plan_task(db, plan=plan, task_type="diagnostic")
        diagnostic = DiagnosticTest(user_id=42, level="basic", question_count=8)
        db.add(diagnostic)
        db.flush()
        activity = _activity(activity_type="diagnostic", ref_type="diagnostic_test", ref_id=str(diagnostic.id))
        db.add(activity)
        db.flush()

        result = evaluate_learning_activity(db, user_id=42, activity=activity)
        db.flush()
        refreshed = db.scalar(select(PlanTask).where(PlanTask.id == task.id))

        assert result.completed is True
        assert result.plan_task_id == str(task.id)
        assert refreshed.status == "done"


def test_policy_returns_noop_without_active_plan(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        plan = _active_plan(db, is_active=False)
        task = _plan_task(db, plan=plan, task_type="diagnostic")
        diagnostic = DiagnosticTest(user_id=42, level="basic", question_count=8)
        db.add(diagnostic)
        db.flush()
        activity = _activity(activity_type="diagnostic", ref_type="diagnostic_test", ref_id=str(diagnostic.id))
        db.add(activity)
        db.flush()

        result = evaluate_learning_activity(db, user_id=42, activity=activity)
        db.flush()
        db.refresh(task)

        assert result.completed is False
        assert result.plan_task_id is None
        assert result.plan_card_patch is None
        assert _decision_types(result) == ["no_op"]
        assert task.status == "pending"


def test_policy_ignores_ad_hoc_concept_activity(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        activity = _activity(activity_type="concept_explained", ref_type="concept_explanation", ref_id="408-DS-1")
        db.add(activity)
        db.flush()

        result = evaluate_learning_activity(db, user_id=42, activity=activity)

        assert result.completed is False
        assert result.plan_task_id is None
        assert _decision_types(result) == ["no_op"]
        assert result.decisions[0].reason == "non_plan_activity"


def test_policy_emits_low_practice_score_decisions_with_focus(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        _question(db, uid="q-low-1", point_ids=["408-DS-1", "408-DS-2"], question_id=9101)
        _question(db, uid="q-low-2", point_ids=["408-DS-2", "408-OS-1"], question_id=9102)
        activity = {
            "type": "practice_session",
            "ref_type": "practice_session",
            "ref_id": "practice-session-1",
            "occurred_at": datetime(2026, 4, 25, 10, 0, tzinfo=UTC),
        }

        result = evaluate_learning_activity(
            db,
            user_id=42,
            activity=activity,
            context={
                "practice_result": {
                    "session_id": "practice-session-1",
                    "plan_task_id": "plan-task-1",
                    "plan_task_title": "线性表 10 题练习",
                    "section": "DS",
                    "correct": 1,
                    "total": 4,
                    "accuracy": 0.25,
                    "wrong_question_uids": ["q-low-1", "q-low-2"],
                }
            },
        )

        assert "emit_dialog_hook" in _decision_types(result)
        assert "suggest_review_task" in _decision_types(result)
        assert "update_learning_focus" in _decision_types(result)
        suggestion = next(decision for decision in result.decisions if decision.type == "suggest_review_task")
        focus = next(decision for decision in result.decisions if decision.type == "update_learning_focus")
        assert suggestion.payload["source"] == "plan_policy_low_practice_score"
        assert suggestion.payload["session_id"] == "practice-session-1"
        assert suggestion.payload["section"] == "DS"
        assert suggestion.payload["question_uids"] == ["q-low-1", "q-low-2"]
        assert suggestion.payload["point_ids"] == ["408-DS-1", "408-DS-2", "408-OS-1"]
        assert suggestion.payload["title"] == "复习：线性表 10 题练习"
        assert suggestion.payload["estimated_minutes"] == 20
        assert suggestion.payload["target_date_policy"] == "tomorrow"
        assert suggestion.payload["next_suggestion"] == "建议先复盘「线性表 10 题练习」里的错题，再安排一次同主题复习。"
        assert suggestion.payload["review_task_candidate"] == {
            "source": "plan_policy_low_practice_score",
            "session_id": "practice-session-1",
            "source_plan_task_id": "plan-task-1",
            "section": "DS",
            "question_uids": ["q-low-1", "q-low-2"],
            "wrong_question_uids": ["q-low-1", "q-low-2"],
            "point_ids": ["408-DS-1", "408-DS-2", "408-OS-1"],
            "title": "复习：线性表 10 题练习",
            "estimated_minutes": 20,
            "target_date_policy": "tomorrow",
            "accuracy": 0.25,
        }
        assert focus.payload == {
            "source": "low_practice_score",
            "session_id": "practice-session-1",
            "plan_task_id": "plan-task-1",
            "point_ids": ["408-DS-1", "408-DS-2", "408-OS-1"],
            "wrong_count": 2,
            "accuracy": 0.25,
        }
        assert result.dialog_hook_context == {
            "practice_result": {
                "session_id": "practice-session-1",
                "plan_task_id": "plan-task-1",
                "plan_task_title": "线性表 10 题练习",
                "section": "DS",
                "correct": 1,
                "total": 4,
                "accuracy": 0.25,
                "wrong_question_uids": ["q-low-1", "q-low-2"],
                "point_ids": ["408-DS-1", "408-DS-2", "408-OS-1"],
            }
        }
        assert result.effects["suggest_review_task"] == suggestion.payload
        assert result.effects["learning_focus"] == focus.payload


def test_policy_low_practice_suggests_review_without_wrong_point_ids(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        activity = {
            "type": "practice_session",
            "ref_type": "practice_session",
            "ref_id": "practice-session-1",
            "occurred_at": datetime(2026, 4, 25, 10, 0, tzinfo=UTC),
        }

        result = evaluate_learning_activity(
            db,
            user_id=42,
            activity=activity,
            context={
                "practice_result": {
                    "session_id": "practice-session-1",
                    "correct": 1,
                    "total": 4,
                    "accuracy": 0.25,
                    "wrong_question_uids": [],
                }
            },
        )

        suggestion = next(decision for decision in result.decisions if decision.type == "suggest_review_task")
        assert suggestion.payload["point_ids"] == []
        assert suggestion.payload["wrong_question_uids"] == []
        assert suggestion.payload["review_task_candidate"]["question_uids"] == []
        assert suggestion.payload["next_suggestion"] == "建议先复盘本次错题，再安排一次同主题复习。"


def test_policy_does_not_emit_low_practice_hook_for_passing_score(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        activity = {
            "type": "practice_session",
            "ref_type": "practice_session",
            "ref_id": "practice-session-1",
            "occurred_at": datetime(2026, 4, 25, 10, 0, tzinfo=UTC),
        }

        result = evaluate_learning_activity(
            db,
            user_id=42,
            activity=activity,
            context={
                "practice_result": {
                    "session_id": "practice-session-1",
                    "correct": 3,
                    "total": 4,
                    "accuracy": 0.75,
                }
            },
        )

        assert "emit_dialog_hook" not in _decision_types(result)
        assert "suggest_review_task" not in _decision_types(result)
        assert "update_learning_focus" not in _decision_types(result)
        assert result.dialog_hook_context is None


def test_policy_creates_wrong_book_backlog_candidate_when_threshold_reached(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        for index in range(10):
            _wrong_book_item(db, uid=f"q-backlog-{index}", question_id=9200 + index, due=True)

        result = evaluate_plan_adjustment_signals(db, user_id=42)
        suggestion = next(decision for decision in result.decisions if decision.reason == "wrong_book_backlog")
        execution = execute_policy_result(db, user_id=42, result=result)
        row = db.scalar(select(PlanAdjustmentCandidate))

    assert suggestion.type == "suggest_review_task"
    assert suggestion.payload["review_task_candidate"]["source"] == "plan_policy_wrong_book_backlog"
    assert suggestion.payload["review_task_candidate"]["metrics"]["due_today"] == 10
    assert row is not None
    assert row.kind == "review_task"
    assert row.source == "plan_policy_wrong_book_backlog"
    assert row.source_ref_type == "wrong_book_backlog"
    assert row.status == "pending"
    assert execution.executed_decisions[0]["candidate_id"] == str(row.id)


def test_policy_skips_wrong_book_backlog_below_threshold(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        for index in range(9):
            _wrong_book_item(db, uid=f"q-small-backlog-{index}", question_id=9250 + index, due=True)

        result = evaluate_plan_adjustment_signals(db, user_id=42)

    assert _decision_types(result) == ["no_op"]
    assert result.decisions[0].reason == "plan_adjustment_signals_noop"


def test_policy_uses_oldest_open_items_for_wrong_book_open_backlog(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        for index in range(30):
            _wrong_book_item(db, uid=f"q-open-backlog-{index}", question_id=9260 + index, due=False)

        result = evaluate_plan_adjustment_signals(db, user_id=42)
        suggestion = next(decision for decision in result.decisions if decision.reason == "wrong_book_backlog")

    candidate = suggestion.payload["review_task_candidate"]
    assert candidate["metrics"]["due_today"] == 0
    assert candidate["metrics"]["open_total"] == 30
    assert len(candidate["question_uids"]) == 10


def test_policy_creates_consecutive_low_score_candidate(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        _finished_practice_session(
            db,
            correct=1,
            total=4,
            question_uids=["q-low-a1", "q-low-a2", "q-low-a3", "q-low-a4"],
            finished_at=datetime(2026, 4, 24, 10, 0, tzinfo=UTC),
        )
        latest = _finished_practice_session(
            db,
            correct=1,
            total=4,
            question_uids=["q-low-b1", "q-low-b2", "q-low-b3", "q-low-b4"],
            finished_at=datetime(2026, 4, 25, 11, 0, tzinfo=UTC),
        )

        result = evaluate_plan_adjustment_signals(db, user_id=42)
        suggestion = next(decision for decision in result.decisions if decision.reason == "consecutive_low_score")
        execute_policy_result(db, user_id=42, result=result)
        row = db.scalar(
            select(PlanAdjustmentCandidate).where(PlanAdjustmentCandidate.source == "plan_policy_consecutive_low_score")
        )

    assert suggestion.payload["review_task_candidate"]["source_ref_id"] == str(latest.id)
    assert suggestion.payload["review_task_candidate"]["question_uids"] == [
        "q-low-a2",
        "q-low-a3",
        "q-low-a4",
        "q-low-b2",
        "q-low-b3",
        "q-low-b4",
    ]
    assert row is not None
    assert row.source_ref_type == "practice_streak"
    assert row.payload_json["metrics"]["threshold"] == 0.5


def test_policy_creates_rollover_load_reduction_candidate_and_adopts(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        plan = _active_plan(db)
        rollover = _plan_task(db, plan=plan, task_type="practice")
        rollover.task_source = "rollover"
        lecture = _plan_task(db, plan=plan, task_type="lecture")
        lecture.title = "低优先讲解"
        lecture.estimated_minutes = 25
        practice = _plan_task(db, plan=plan, task_type="practice")
        practice.title = "低优先练习"
        practice.estimated_minutes = 20
        review = _plan_task(db, plan=plan, task_type="review")

        result = evaluate_plan_adjustment_signals(db, user_id=42)
        decision = next(decision for decision in result.decisions if decision.reason == "rollover_load_reduction")
        execution = execute_policy_result(db, user_id=42, result=result)
        row = db.scalar(
            select(PlanAdjustmentCandidate).where(PlanAdjustmentCandidate.source == "plan_policy_rollover_load_reduction")
        )
        action = adopt_plan_candidate(db, user_id=42, candidate_id=str(row.id))
        db.flush()
        db.refresh(lecture)
        db.refresh(practice)
        db.refresh(review)

    assert decision.type == "suggest_load_reduction"
    assert decision.payload["affected_task_ids"] == [str(lecture.id), str(practice.id)]
    assert execution.executed_decisions[0]["candidate_status"] == "pending"
    assert row.kind == "load_reduction"
    assert row.status == "adopted"
    assert action.affected_task_ids == [str(lecture.id), str(practice.id)]
    assert lecture.status == "skipped"
    assert practice.status == "skipped"
    assert review.status == "pending"


def test_policy_executor_turns_plan_patch_decision_into_card_type_patch(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        result = PlanPolicyResult(
            decisions=[
                PlanPolicyDecision(
                    type="patch_plan_card",
                    reason="plan_task_status_changed",
                    payload={"payload": {"tasks": [{"task_id": "task-1", "status": "done"}]}},
                )
            ]
        )

        execution = execute_policy_result(db, user_id=42, result=result)

        assert execution.follow_up_card_type_patches == [
            ("plan_card", {"payload": {"tasks": [{"task_id": "task-1", "status": "done"}]}})
        ]
        assert execution.follow_up_messages == []
        assert execution.summary_payload_patch == {}
        assert execution.executed_decisions == [
            {
                "type": "patch_plan_card",
                "reason": "plan_task_status_changed",
                "executed": True,
                "target": "plan_card",
            }
        ]


def test_policy_executor_turns_dialog_hook_decision_into_follow_up_message(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine

    def fake_hook_content(db, *, user_id, scenario, trigger, context=None):
        return [{"type": "text", "text": f"HOOK:{scenario}:{trigger}:{context['practice_result']['accuracy']}"}]

    monkeypatch.setattr(dialog_hooks, "build_plan_dialog_hook_content", fake_hook_content)
    with SessionLocal() as db:
        result = PlanPolicyResult(
            decisions=[
                PlanPolicyDecision(
                    type="emit_dialog_hook",
                    reason="low_practice_score",
                    payload={
                        "scenario": "low_practice_score",
                        "trigger": "learning_activity_created",
                        "context": {"practice_result": {"accuracy": 0.25}},
                    },
                )
            ]
        )

        execution = execute_policy_result(db, user_id=42, result=result)

        assert execution.follow_up_messages == [
            [{"type": "text", "text": "HOOK:low_practice_score:learning_activity_created:0.25"}]
        ]
        assert execution.follow_up_card_type_patches == []
        assert execution.summary_payload_patch == {}
        assert execution.executed_decisions[0]["executed"] is True
        assert execution.executed_decisions[0]["message_parts"] == 1


def test_policy_executor_turns_review_suggestion_into_summary_payload_patch(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        result = PlanPolicyResult(
            decisions=[
                PlanPolicyDecision(
                    type="suggest_review_task",
                    reason="low_practice_score",
                    payload={
                        "next_suggestion": "建议先复盘「线性表 10 题练习」里的错题，再安排一次同主题复习。",
                        "review_task_candidate": {
                            "source": "plan_policy_low_practice_score",
                            "session_id": "practice-session-1",
                            "source_plan_task_id": "plan-task-1",
                            "section": "DS",
                            "question_uids": ["q-low-1"],
                            "wrong_question_uids": ["q-low-1"],
                            "point_ids": ["408-DS-1"],
                            "title": "复习：线性表 10 题练习",
                            "estimated_minutes": 20,
                            "target_date_policy": "tomorrow",
                            "accuracy": 0.25,
                        },
                    },
                )
            ]
        )

        execution = execute_policy_result(db, user_id=42, result=result)
        candidate_row = db.scalar(select(PlanAdjustmentCandidate))

        assert execution.follow_up_messages == []
        assert execution.follow_up_card_type_patches == []
        assert candidate_row is not None
        assert candidate_row.status == "pending"
        assert candidate_row.kind == "review_task"
        assert candidate_row.source == "plan_policy_low_practice_score"
        assert candidate_row.source_ref_type == "practice_session"
        assert candidate_row.source_ref_id == "practice-session-1"
        assert candidate_row.payload_json["question_uids"] == ["q-low-1"]
        assert execution.summary_payload_patch["next_suggestion"] == "建议先复盘「线性表 10 题练习」里的错题，再安排一次同主题复习。"
        candidate = execution.summary_payload_patch["review_task_candidate"]
        assert candidate["candidate_id"] == str(candidate_row.id)
        assert candidate["status"] == "pending"
        assert candidate["source"] == "plan_policy_low_practice_score"
        assert candidate["session_id"] == "practice-session-1"
        assert candidate["question_uids"] == ["q-low-1"]
        assert candidate["point_ids"] == ["408-DS-1"]
        assert candidate["next_suggestion"] == "建议先复盘「线性表 10 题练习」里的错题，再安排一次同主题复习。"
        assert execution.executed_decisions[0]["type"] == "suggest_review_task"
        assert execution.executed_decisions[0]["executed"] is True
        assert execution.executed_decisions[0]["target"] == "plan_adjustment_candidate"
        assert execution.executed_decisions[0]["summary_target"] == "session_summary"
        assert execution.executed_decisions[0]["candidate_id"] == str(candidate_row.id)


def test_policy_executor_dedupes_review_candidate_by_session(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        decision = PlanPolicyDecision(
            type="suggest_review_task",
            reason="low_practice_score",
            payload={
                "next_suggestion": "建议先复盘本次错题，再安排一次同主题复习。",
                "review_task_candidate": {
                    "source": "plan_policy_low_practice_score",
                    "session_id": "practice-session-dedupe",
                    "section": "DS",
                    "question_uids": ["q-low-1"],
                    "wrong_question_uids": ["q-low-1"],
                    "point_ids": ["408-DS-1"],
                    "title": "复习本次错题",
                    "estimated_minutes": 20,
                    "target_date_policy": "tomorrow",
                    "accuracy": 0.25,
                },
            },
        )

        first = execute_policy_result(db, user_id=42, result=PlanPolicyResult(decisions=[decision]))
        second = execute_policy_result(db, user_id=42, result=PlanPolicyResult(decisions=[decision]))
        rows = db.scalars(select(PlanAdjustmentCandidate)).all()

    assert len(rows) == 1
    assert first.summary_payload_patch["review_task_candidate"]["candidate_id"] == str(rows[0].id)
    assert second.summary_payload_patch["review_task_candidate"]["candidate_id"] == str(rows[0].id)


def test_policy_executor_does_not_reopen_closed_review_candidate(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        decision = PlanPolicyDecision(
            type="suggest_review_task",
            reason="low_practice_score",
            payload={
                "next_suggestion": "建议先复盘本次错题，再安排一次同主题复习。",
                "review_task_candidate": {
                    "source": "plan_policy_low_practice_score",
                    "session_id": "practice-session-dismissed",
                    "section": "DS",
                    "question_uids": ["q-low-1"],
                    "wrong_question_uids": ["q-low-1"],
                    "point_ids": ["408-DS-1"],
                    "title": "复习本次错题",
                    "estimated_minutes": 20,
                    "target_date_policy": "tomorrow",
                    "accuracy": 0.25,
                },
            },
        )
        execute_policy_result(db, user_id=42, result=PlanPolicyResult(decisions=[decision]))
        row = db.scalar(select(PlanAdjustmentCandidate))
        row.status = "dismissed"
        db.flush()

        execution = execute_policy_result(db, user_id=42, result=PlanPolicyResult(decisions=[decision]))
        db.refresh(row)

    assert row.status == "dismissed"
    assert "review_task_candidate" not in execution.summary_payload_patch
    assert execution.executed_decisions[0]["candidate_status"] == "dismissed"


def _review_candidate(db, *, session_id: str, point_ids: list[str], source: str = "plan_policy_low_practice_score"):
    return upsert_review_task_candidate(
        db,
        user_id=42,
        payload={
            "source": source,
            "session_id": session_id,
            "source_ref_id": session_id if source != "plan_policy_low_practice_score" else None,
            "section": "DS",
            "question_uids": [f"q-{session_id}"],
            "wrong_question_uids": [f"q-{session_id}"],
            "point_ids": point_ids,
            "title": f"复习：{session_id}",
            "target_date_policy": "tomorrow",
        },
    )


def test_plan_candidate_governance_groups_same_primary_point(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        first = _review_candidate(db, session_id="group-1", point_ids=["ds.linear.array", "ds.linear.linkedlist"])
        second = _review_candidate(db, session_id="group-2", point_ids=["ds.linear.array"])

        visible = list_pending_plan_candidates(db, user_id=42)
        rows = db.scalars(select(PlanAdjustmentCandidate)).all()
        db.refresh(first)
        db.refresh(second)

    assert [item["kind"] for item in visible] == ["review_group"]
    group = visible[0]
    assert group["is_group"] is True
    assert group["primary_point_id"] == "ds.linear.array"
    assert group["point_name"] == "数组与顺序表"
    assert group["primary_action_label"] == "加入聚合复习"
    assert set(group["child_candidate_ids"]) == {str(first.id), str(second.id)}
    assert first.parent_candidate_id is not None
    assert second.parent_candidate_id == first.parent_candidate_id
    assert len(rows) == 3


def test_plan_candidate_governance_keeps_different_primary_points_visible(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        first = _review_candidate(db, session_id="point-1", point_ids=["ds.linear.array"])
        second = _review_candidate(db, session_id="point-2", point_ids=["ds.linear.linkedlist"])

        visible = list_pending_plan_candidates(db, user_id=42)

    assert {item["candidate_id"] for item in visible} == {str(first.id), str(second.id)}
    assert [item["kind"] for item in visible] == ["review_task", "review_task"]


def test_plan_candidate_governance_groups_no_point_by_source(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        first = _review_candidate(db, session_id="source-1", point_ids=[])
        second = _review_candidate(db, session_id="source-2", point_ids=[])

        visible = list_pending_plan_candidates(db, user_id=42)

    assert [item["kind"] for item in visible] == ["review_group"]
    assert visible[0]["group_key_type"] == "source"
    assert visible[0]["group_key"] == "plan_policy_low_practice_score"
    assert set(visible[0]["child_candidate_ids"]) == {str(first.id), str(second.id)}


def test_plan_candidate_governance_excludes_closed_children(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        pending = _review_candidate(db, session_id="closed-1", point_ids=["ds.linear.array"])
        closed = _review_candidate(db, session_id="closed-2", point_ids=["ds.linear.array"])
        closed.status = "dismissed"
        db.flush()

        visible = list_pending_plan_candidates(db, user_id=42)

    assert [item["candidate_id"] for item in visible] == [str(pending.id)]
    assert visible[0]["kind"] == "review_task"


def test_plan_candidate_governance_updates_existing_group(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        first = _review_candidate(db, session_id="update-1", point_ids=["ds.linear.array"])
        second = _review_candidate(db, session_id="update-2", point_ids=["ds.linear.array"])
        first_visible = list_pending_plan_candidates(db, user_id=42)
        group_id = first_visible[0]["candidate_id"]
        third = _review_candidate(db, session_id="update-3", point_ids=["ds.linear.array"])

        second_visible = list_pending_plan_candidates(db, user_id=42)

    assert second_visible[0]["candidate_id"] == group_id
    assert set(second_visible[0]["child_candidate_ids"]) == {str(first.id), str(second.id), str(third.id)}
    assert len(second_visible[0]["question_uids"]) == 3


def test_plan_candidate_governance_summary_counts_visible_and_hidden(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        _review_candidate(db, session_id="summary-1", point_ids=["ds.linear.array"])
        _review_candidate(db, session_id="summary-2", point_ids=["ds.linear.array"])
        visible = list_pending_plan_candidates(db, user_id=42)

        summary = build_plan_adjustment_governance_summary(db, user_id=42, candidates=visible)

    assert summary["visible_count"] == 1
    assert summary["hidden_child_count"] == 2
    assert summary["review_group_count"] == 1
    assert summary["top_candidate"]["kind"] == "review_group"
    assert summary["review_focus"]["point_name"] == "数组与顺序表"


def test_adopting_review_group_creates_one_task_and_adopts_children(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        _active_plan(db)
        first = _review_candidate(db, session_id="adopt-group-1", point_ids=["ds.linear.array"])
        second = _review_candidate(db, session_id="adopt-group-2", point_ids=["ds.linear.array"])
        group = list_pending_plan_candidates(db, user_id=42)[0]

        result = adopt_plan_candidate(db, user_id=42, candidate_id=group["candidate_id"])
        db.flush()
        db.refresh(first)
        db.refresh(second)
        tasks = db.scalars(select(PlanTask).where(PlanTask.task_type == "review")).all()
        parent = db.scalar(select(PlanAdjustmentCandidate).where(PlanAdjustmentCandidate.id == first.parent_candidate_id))

    assert result.plan_task_id == str(tasks[0].id)
    assert len(tasks) == 1
    assert tasks[0].title == "复习：数组与顺序表"
    assert set(tasks[0].ref_json["wrong_question_uids"]) == {"q-adopt-group-1", "q-adopt-group-2"}
    assert parent.status == "adopted"
    assert first.status == "adopted"
    assert second.status == "adopted"
    assert str(first.adopted_plan_task_id) == result.plan_task_id
    assert str(second.adopted_plan_task_id) == result.plan_task_id


def test_adopting_child_candidate_uses_pending_parent_group(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        _active_plan(db)
        first = _review_candidate(db, session_id="child-adopt-1", point_ids=["ds.linear.array"])
        second = _review_candidate(db, session_id="child-adopt-2", point_ids=["ds.linear.array"])
        list_pending_plan_candidates(db, user_id=42)

        result = adopt_plan_candidate(db, user_id=42, candidate_id=str(first.id))
        db.flush()
        db.refresh(first)
        db.refresh(second)

    assert result.plan_task_id
    assert first.status == "adopted"
    assert second.status == "adopted"


def test_dismissing_review_group_dismisses_children(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        first = _review_candidate(db, session_id="dismiss-group-1", point_ids=["ds.linear.array"])
        second = _review_candidate(db, session_id="dismiss-group-2", point_ids=["ds.linear.array"])
        group = list_pending_plan_candidates(db, user_id=42)[0]

        dismiss_plan_candidate(db, user_id=42, candidate_id=group["candidate_id"])
        db.flush()
        db.refresh(first)
        db.refresh(second)
        parent = db.scalar(select(PlanAdjustmentCandidate).where(PlanAdjustmentCandidate.id == first.parent_candidate_id))

    assert parent.status == "dismissed"
    assert first.status == "dismissed"
    assert second.status == "dismissed"


def test_policy_executor_skips_empty_dialog_hook_without_error(sqlite_engine, monkeypatch) -> None:
    _, SessionLocal = sqlite_engine
    monkeypatch.setattr(dialog_hooks, "build_plan_dialog_hook_content", lambda *args, **kwargs: None)
    with SessionLocal() as db:
        result = PlanPolicyResult(
            decisions=[
                PlanPolicyDecision(
                    type="emit_dialog_hook",
                    reason="low_practice_score",
                    payload={
                        "scenario": "low_practice_score",
                        "trigger": "learning_activity_created",
                        "context": {"practice_result": {"accuracy": 0.25}},
                    },
                )
            ]
        )

        execution = execute_policy_result(db, user_id=42, result=result)

        assert execution.follow_up_messages == []
        assert execution.follow_up_card_type_patches == []
        assert execution.summary_payload_patch == {}
        assert execution.executed_decisions == [
            {
                "type": "emit_dialog_hook",
                "reason": "low_practice_score",
                "executed": False,
            }
        ]
