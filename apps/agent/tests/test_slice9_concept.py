from __future__ import annotations

from sqlalchemy import func, select

from app.models import ConceptExplanation
from app.services import concept_service
from app.services.tools import ToolContext, ToolContextState, execute_tool


def _tool_context(state: ToolContextState | None = None) -> ToolContext:
    return ToolContext(
        thread_id="00000000-0000-0000-0000-000000000001",
        assistant_message_id="00000000-0000-0000-0000-000000000002",
        user_message_id="00000000-0000-0000-0000-000000000003",
        user_id=42,
        round_num=1,
        raw_user_text="讲一下线性表",
        state=state or ToolContextState(
            last_intent_type="learn_concept",
            last_intent_confidence=0.9,
            last_intent_point_ids=["ds.linear.array"],
        ),
    )


def test_fetch_concept_explanation_cache_miss_writes_shared_row_and_emits_card(monkeypatch, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    generated = []

    def fake_generate(*, point: dict) -> str:
        generated.append(point["point_id"])
        return "第一段：线性表说明。\n\n第二段：顺序表和链表。"

    monkeypatch.setattr(concept_service, "generate_concept_explanation_via_llm", fake_generate)
    cards = []
    context = _tool_context()

    with SessionLocal() as db:
        result = execute_tool(
            db,
            name="fetch_concept_explanation",
            caller_user_id=42,
            arguments={"point_id": "ds.linear.array"},
            emit_card_part=cards.append,
            tool_context=context,
        )
        db.commit()
        count = db.scalar(select(func.count()).select_from(ConceptExplanation))

    assert generated == ["ds.linear.array"]
    assert count == 1
    assert result["cached"] is False
    assert result["point_id"] == "ds.linear.array"
    assert result["alignment"] == "ad_hoc_far"
    assert cards[0]["type"] == "card"
    assert cards[0]["card_type"] == "concept_explanation_card"
    assert cards[0]["payload"]["alignment"] == "pending"
    assert context.consume_side_effects() == [f"concept_card_part_emitted:{cards[0]['card_id']}"]


def test_fetch_concept_explanation_cache_hit_does_not_generate(monkeypatch, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    monkeypatch.setattr(
        concept_service,
        "generate_concept_explanation_via_llm",
        lambda *, point: "缓存种子讲解。",
    )

    with SessionLocal() as db:
        first = execute_tool(
            db,
            name="fetch_concept_explanation",
            caller_user_id=42,
            arguments={"point_id": "ds.linear.array"},
            emit_card_part=lambda _card: None,
            tool_context=_tool_context(),
        )
        db.commit()

    monkeypatch.setattr(
        concept_service,
        "generate_concept_explanation_via_llm",
        lambda *, point: (_ for _ in ()).throw(AssertionError("should use cache")),
    )
    with SessionLocal() as db:
        second = execute_tool(
            db,
            name="fetch_concept_explanation",
            caller_user_id=42,
            arguments={"point_id": "ds.linear.array"},
            emit_card_part=lambda _card: None,
            tool_context=_tool_context(),
        )

    assert first["concept_explanation_id"] == second["concept_explanation_id"]
    assert second["cached"] is True


def test_fetch_concept_explanation_force_refresh_does_not_return_phantom_persisted_id(
    monkeypatch,
    sqlite_engine,
) -> None:
    _, SessionLocal = sqlite_engine
    monkeypatch.setattr(
        concept_service,
        "generate_concept_explanation_via_llm",
        lambda *, point: "强制刷新讲解。",
    )

    with SessionLocal() as db:
        result = execute_tool(
            db,
            name="fetch_concept_explanation",
            caller_user_id=42,
            arguments={"point_id": "ds.linear.array", "force_refresh": True},
            emit_card_part=lambda _card: None,
            tool_context=_tool_context(),
        )
        db.commit()
        count = db.scalar(select(func.count()).select_from(ConceptExplanation))

    assert result["concept_explanation_id"] is None
    assert result["is_shared"] is False
    assert count == 0


def test_fetch_concept_explanation_notes_missing_classify(monkeypatch, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    monkeypatch.setattr(
        concept_service,
        "generate_concept_explanation_via_llm",
        lambda *, point: "未分类直接 fetch。",
    )
    context = _tool_context(ToolContextState())
    cards = []

    with SessionLocal() as db:
        execute_tool(
            db,
            name="fetch_concept_explanation",
            caller_user_id=42,
            arguments={"point_id": "ds.linear.array"},
            emit_card_part=cards.append,
            tool_context=context,
        )

    assert context.consume_side_effects()[0] == "fetch_without_classify"
