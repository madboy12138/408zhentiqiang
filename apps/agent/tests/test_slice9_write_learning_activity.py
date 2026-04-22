from __future__ import annotations

from uuid import uuid4

import pytest
from sqlalchemy import func, select

from app.models import AdHocIntent, LearningActivity, Message, Thread
from app.services.tools import ToolContext, ToolContextState, ToolError, execute_tool


def _persist_thread_and_user_message(SessionLocal):
    with SessionLocal() as db:
        thread = Thread(user_id=42, kind="inline", title="Slice 9")
        db.add(thread)
        db.flush()
        message = Message(
            id=uuid4(),
            thread_id=thread.id,
            user_id=42,
            role="user",
            content=[{"type": "text", "text": "讲一下线性表"}],
            meta={},
        )
        db.add(message)
        db.commit()
        return thread.id, message.id


def _context(*, thread_id, user_message_id, state: ToolContextState) -> ToolContext:
    return ToolContext(
        thread_id=thread_id,
        assistant_message_id=uuid4(),
        user_message_id=user_message_id,
        user_id=42,
        round_num=1,
        raw_user_text="讲一下线性表",
        state=state,
    )


def test_write_learning_activity_requires_prior_classify_and_does_not_write(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    thread_id, user_message_id = _persist_thread_and_user_message(SessionLocal)
    context = _context(thread_id=thread_id, user_message_id=user_message_id, state=ToolContextState())

    with SessionLocal() as db:
        with pytest.raises(ToolError) as exc_info:
            execute_tool(
                db,
                name="write_learning_activity",
                caller_user_id=42,
                arguments={"type": "concept_explained", "point_ids": ["ds.linear.array"], "duration_ms": 1200},
                tool_context=context,
            )
        db.rollback()
        activity_count = db.scalar(select(func.count()).select_from(LearningActivity))
        intent_count = db.scalar(select(func.count()).select_from(AdHocIntent))

    assert exc_info.value.code == "classify_required"
    assert activity_count == 0
    assert intent_count == 0
    assert context._side_effects == []


def test_write_learning_activity_rejects_low_confidence_intent(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    thread_id, user_message_id = _persist_thread_and_user_message(SessionLocal)
    state = ToolContextState(last_intent_type="learn_concept", last_intent_confidence=0.3)
    context = _context(thread_id=thread_id, user_message_id=user_message_id, state=state)

    with SessionLocal() as db:
        with pytest.raises(ToolError) as exc_info:
            execute_tool(
                db,
                name="write_learning_activity",
                caller_user_id=42,
                arguments={"type": "concept_explained", "point_ids": ["ds.linear.array"], "duration_ms": 1200},
                tool_context=context,
            )
        db.rollback()
        activity_count = db.scalar(select(func.count()).select_from(LearningActivity))
        intent_count = db.scalar(select(func.count()).select_from(AdHocIntent))

    assert exc_info.value.code == "low_confidence_intent"
    assert activity_count == 0
    assert intent_count == 0
    assert context._side_effects == []


def test_write_learning_activity_persists_activity_and_intent_after_classify(sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    thread_id, user_message_id = _persist_thread_and_user_message(SessionLocal)
    state = ToolContextState(last_intent_type="learn_concept", last_intent_confidence=0.91)
    context = _context(thread_id=thread_id, user_message_id=user_message_id, state=state)

    with SessionLocal() as db:
        result = execute_tool(
            db,
            name="write_learning_activity",
            caller_user_id=42,
            arguments={"type": "concept_explained", "point_ids": ["ds.linear.array"], "duration_ms": 1200},
            tool_context=context,
        )
        db.commit()
        activity = db.scalar(select(LearningActivity))
        intent = db.scalar(select(AdHocIntent))

    assert result["alignment"] == "ad_hoc_far"
    assert result["point_ids_persisted"] == ["ds.linear.array"]
    assert activity.ad_hoc_intent_id == intent.id
    assert intent.classified_type == "learn_concept"
    assert intent.classified_confidence == 0.91
    assert context._side_effects == [
        f"learning_activity_written:{activity.id}",
        f"ad_hoc_intent_written:{intent.id}",
    ]
