from __future__ import annotations

from datetime import date, timedelta
from uuid import UUID

from sqlalchemy import func, select

from app.cards.plan_adjustment import PLAN_ADJUSTMENT_CARD_TYPE
from app.models import Message, PlanAdjustmentCandidate, PlanTask, StudyPlan, Thread
from app.services.plan.adjustment_center import sync_plan_adjustment_card_on_home
from app.services.plan.candidates import (
    CONSECUTIVE_LOW_SCORE_SOURCE,
    LOW_PRACTICE_SCORE_SOURCE,
    REVIEW_GROUP_CANDIDATE_SOURCE,
    WRONG_BOOK_BACKLOG_SOURCE,
    adopt_plan_candidate,
    build_plan_adjustment_governance_summary,
    dismiss_plan_candidate,
    list_pending_plan_candidates,
    upsert_review_task_candidate,
)


def _target_date() -> date:
    return date.today() + timedelta(days=1)


def _active_plan(db) -> StudyPlan:
    today = date.today()
    plan = StudyPlan(
        user_id=42,
        valid_from=today,
        valid_to=today + timedelta(days=7),
        is_active=True,
        generation_context_json={"rationale": "测试计划"},
    )
    db.add(plan)
    db.flush()
    return plan


def _review_candidate(
    db,
    *,
    signal_id: str,
    source: str = LOW_PRACTICE_SCORE_SOURCE,
    point_ids: list[str] | None = None,
    target_date: date | None = None,
) -> PlanAdjustmentCandidate:
    target = target_date or _target_date()
    row = upsert_review_task_candidate(
        db,
        user_id=42,
        source=source,
        payload={
            "source": source,
            "session_id": signal_id,
            "source_ref_id": signal_id,
            "section": "DS",
            "target_date": target.isoformat(),
            "question_uids": [f"q-{signal_id}"],
            "wrong_question_uids": [f"q-{signal_id}"],
            "point_ids": point_ids or ["ds.linear.array"],
            "title": f"复习：{signal_id}",
            "estimated_minutes": 20,
        },
    )
    assert row is not None
    return row


def _latest_card(db, *, card_type: str = PLAN_ADJUSTMENT_CARD_TYPE) -> dict:
    messages = db.scalars(select(Message).where(Message.user_id == 42).order_by(Message.created_at.desc())).all()
    for message in messages:
        for part in reversed(message.content or []):
            if isinstance(part, dict) and part.get("card_type") == card_type:
                return part
    raise AssertionError(f"{card_type} card not found")


def test_review_candidate_governance_groups_visible_contract(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        first = _review_candidate(db, signal_id="low-score", source=LOW_PRACTICE_SCORE_SOURCE)
        second = _review_candidate(db, signal_id="wrong-book", source=WRONG_BOOK_BACKLOG_SOURCE)
        third = _review_candidate(db, signal_id="streak", source=CONSECUTIVE_LOW_SCORE_SOURCE)

        visible = list_pending_plan_candidates(db, user_id=42)
        summary = build_plan_adjustment_governance_summary(db, user_id=42, candidates=visible)
        rows = db.scalars(select(PlanAdjustmentCandidate)).all()
        db.refresh(first)
        db.refresh(second)
        db.refresh(third)

    assert len(rows) == 4
    assert [item["kind"] for item in visible] == ["review_group"]
    group = visible[0]
    assert group["source"] == REVIEW_GROUP_CANDIDATE_SOURCE
    assert group["is_group"] is True
    assert group["primary_point_id"] == "ds.linear.array"
    assert group["point_name"] == "数组与顺序表"
    assert group["source_breakdown"] == {
        LOW_PRACTICE_SCORE_SOURCE: 1,
        WRONG_BOOK_BACKLOG_SOURCE: 1,
        CONSECUTIVE_LOW_SCORE_SOURCE: 1,
    }
    assert set(group["child_candidate_ids"]) == {str(first.id), str(second.id), str(third.id)}
    assert {str(first.parent_candidate_id), str(second.parent_candidate_id), str(third.parent_candidate_id)} == {
        group["candidate_id"]
    }
    assert {item["candidate_id"] for item in visible}.isdisjoint(
        {str(first.id), str(second.id), str(third.id)}
    )
    assert summary["visible_count"] == 1
    assert summary["hidden_child_count"] == 3
    assert summary["review_group_count"] == 1
    assert summary["review_focus"]["candidate_id"] == group["candidate_id"]
    assert summary["review_focus"]["is_group"] is True


def test_review_group_action_contract_adopts_parent_when_child_id_is_submitted(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        _active_plan(db)
        first = _review_candidate(db, signal_id="child-adopt-a")
        second = _review_candidate(db, signal_id="child-adopt-b")
        group = list_pending_plan_candidates(db, user_id=42)[0]

        result = adopt_plan_candidate(db, user_id=42, candidate_id=str(first.id))
        db.flush()
        db.refresh(first)
        db.refresh(second)
        parent = db.scalar(select(PlanAdjustmentCandidate).where(PlanAdjustmentCandidate.id == UUID(group["candidate_id"])))
        task_count = db.scalar(select(func.count()).select_from(PlanTask).where(PlanTask.task_type == "review"))
        task = db.scalar(select(PlanTask).where(PlanTask.id == UUID(str(result.plan_task_id))))

    assert result.plan_task_id is not None
    assert result.duplicate is False
    assert task_count == 1
    assert parent.status == "adopted"
    assert first.status == "adopted"
    assert second.status == "adopted"
    assert str(first.adopted_plan_task_id) == result.plan_task_id
    assert str(second.adopted_plan_task_id) == result.plan_task_id
    assert task.source == REVIEW_GROUP_CANDIDATE_SOURCE
    assert task.ref_json["candidate_id"] == group["candidate_id"]
    assert set(task.ref_json["wrong_question_uids"]) == {"q-child-adopt-a", "q-child-adopt-b"}


def test_review_group_action_contract_dismisses_parent_and_children(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        first = _review_candidate(db, signal_id="dismiss-a")
        second = _review_candidate(db, signal_id="dismiss-b")
        group = list_pending_plan_candidates(db, user_id=42)[0]

        result = dismiss_plan_candidate(db, user_id=42, candidate_id=group["candidate_id"])
        db.flush()
        db.refresh(first)
        db.refresh(second)
        parent = db.scalar(select(PlanAdjustmentCandidate).where(PlanAdjustmentCandidate.id == UUID(group["candidate_id"])))
        visible = list_pending_plan_candidates(db, user_id=42)

    assert result.candidate["candidate_id"] == group["candidate_id"]
    assert parent.status == "dismissed"
    assert first.status == "dismissed"
    assert second.status == "dismissed"
    assert visible == []


def test_plan_adjustment_center_card_shows_only_visible_governed_candidates(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    with SessionLocal() as db:
        home = Thread(user_id=42, kind="home")
        db.add(home)
        _review_candidate(db, signal_id="center-a")
        _review_candidate(db, signal_id="center-b")

        sync_plan_adjustment_card_on_home(db, user_id=42, apply_existing_patch=True)
        card = _latest_card(db)
        child_ids = db.scalars(
            select(PlanAdjustmentCandidate.id).where(
                PlanAdjustmentCandidate.kind == "review_task",
                PlanAdjustmentCandidate.parent_candidate_id.is_not(None),
            )
        ).all()

    assert card["state"] == "active"
    assert card["payload"]["pending_count"] == 1
    assert card["payload"]["governance_summary"]["visible_count"] == 1
    assert card["payload"]["governance_summary"]["hidden_child_count"] == 2
    assert [item["kind"] for item in card["payload"]["candidates"]] == ["review_group"]
    assert {item["candidate_id"] for item in card["payload"]["candidates"]}.isdisjoint(
        {str(candidate_id) for candidate_id in child_ids}
    )
