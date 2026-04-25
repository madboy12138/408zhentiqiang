from __future__ import annotations

import pytest

from app.cards.contracts import CardOrigin
from app.orchestrator.origin_assembler import OriginAssembler


class TestForPlan:
    def test_pending_with_diagnostic_returns_single(self) -> None:
        origin = OriginAssembler.for_plan(diagnostic_test_id="dt-abc")

        assert origin.type == "single"
        assert [ref.ref_type for ref in origin.refs] == ["diagnostic_test"]
        assert origin.refs[0].ref_id == "dt-abc"
        assert origin.refs[0].navigable is True

    def test_both_diagnostic_and_previous_returns_multi(self) -> None:
        origin = OriginAssembler.for_plan(
            diagnostic_test_id="dt-abc",
            previous_plan_id="plan-prev",
        )

        assert origin.type == "multi"
        assert {ref.ref_type for ref in origin.refs} == {"diagnostic_test", "study_plan"}

    def test_first_plan_without_refs_returns_analytical(self) -> None:
        origin = OriginAssembler.for_plan(is_first_plan=True)

        assert origin.type == "analytical"
        assert origin.refs == []
        assert origin.label == "首次学习计划"

    def test_empty_inputs_fallback_to_agent_recommendation(self) -> None:
        origin = OriginAssembler.for_plan()

        assert origin.type == "analytical"
        assert origin.label == "Agent 推荐"


class TestForQuestion:
    def test_practice_with_session_and_task(self) -> None:
        origin = OriginAssembler.for_question(
            session_id="session-1",
            plan_task_id="task-42",
            context="practice",
        )

        assert origin.type == "multi"
        assert {ref.ref_type for ref in origin.refs} == {"practice_session", "plan_task"}

    def test_review_with_wrong_book_takes_precedence(self) -> None:
        origin = OriginAssembler.for_question(
            session_id="session-99",
            wrong_book_item_id=123,
            context="review",
        )

        assert origin.type == "single"
        assert origin.refs[0].ref_type == "wrong_book_item"
        assert origin.refs[0].ref_id == "123"

    def test_review_without_wrong_book_item_falls_back_to_session(self) -> None:
        origin = OriginAssembler.for_question(session_id="s-1", context="review")

        assert origin.type == "single"
        assert origin.refs[0].ref_type == "practice_session"

    def test_no_context_returns_analytical(self) -> None:
        origin = OriginAssembler.for_question()

        assert origin.type == "analytical"
        assert origin.label == "Agent 推荐"


class TestForDiagnostic:
    def test_is_constant(self) -> None:
        origin = OriginAssembler.for_diagnostic()

        assert origin.type == "analytical"
        assert origin.label == "Onboarding 诊断"


class TestForSessionSummary:
    def test_with_session_id(self) -> None:
        origin = OriginAssembler.for_session_summary(session_id="s-x", mode="practice_summary")

        assert origin.type == "single"
        assert origin.refs[0].ref_type == "practice_session"

    def test_fallback_label_by_mode(self) -> None:
        practice_origin = OriginAssembler.for_session_summary(mode="practice_summary")
        review_origin = OriginAssembler.for_session_summary(mode="review_summary")

        assert practice_origin.label == "练习回顾"
        assert review_origin.label == "错题回顾"


class TestForConceptExplanation:
    def test_inline_ask_trigger_fallback(self) -> None:
        origin = OriginAssembler.for_concept_explanation(trigger="inline_ask")

        assert origin.type == "analytical"
        assert origin.label == "划选问 AI"

    def test_source_card_takes_precedence(self) -> None:
        origin = OriginAssembler.for_concept_explanation(source_card_id="q-card-1", trigger="inline_ask")

        assert origin.type == "single"
        assert origin.refs[0].ref_type == "source_card"

    def test_concept_point_adds_ref(self) -> None:
        origin = OriginAssembler.for_concept_explanation(
            source_card_id="q-card-1",
            concept_point_id="408-DS-2-1",
        )

        assert origin.type == "multi"
        assert {ref.ref_type for ref in origin.refs} == {"source_card", "concept_point"}


class TestForWrongBook:
    def test_small_set_becomes_refs(self) -> None:
        origin = OriginAssembler.for_wrong_book(due_item_ids=[1, 2])

        assert origin.type == "multi"
        assert [ref.ref_id for ref in origin.refs] == ["1", "2"]

    def test_single_item_becomes_single(self) -> None:
        origin = OriginAssembler.for_wrong_book(due_item_ids=["42"])

        assert origin.type == "single"

    def test_large_set_becomes_analytical(self) -> None:
        origin = OriginAssembler.for_wrong_book(
            due_item_ids=[str(i) for i in range(10)],
            due_today_count=10,
        )

        assert origin.type == "analytical"
        assert "10" in (origin.label or "")

    def test_empty_fallback_label(self) -> None:
        origin = OriginAssembler.for_wrong_book()

        assert origin.type == "analytical"
        assert origin.label == "错题本"

    def test_count_takes_precedence_when_ids_are_truncated(self) -> None:
        """Regression for R3 smoke bug #1: caller truncates due_item_ids to 3 but
        real due_today_count is 7. OriginAssembler must use the count — not
        len(ids) — to pick the analytical branch."""
        origin = OriginAssembler.for_wrong_book(
            due_item_ids=["100", "101", "102"],
            due_today_count=7,
        )

        assert origin.type == "analytical"
        assert origin.refs == []
        assert origin.label == "今日待复习 7 条错题"

    def test_count_equals_len_ids_uses_multi_refs(self) -> None:
        origin = OriginAssembler.for_wrong_book(
            due_item_ids=["10", "11", "12"],
            due_today_count=3,
        )

        assert origin.type == "multi"
        assert [ref.ref_id for ref in origin.refs] == ["10", "11", "12"]

    def test_count_without_ids_falls_back_to_analytical_label(self) -> None:
        origin = OriginAssembler.for_wrong_book(due_today_count=2)

        assert origin.type == "analytical"
        assert origin.label == "今日待复习 2 条错题"


class TestForRetrospective:
    def test_few_refs_become_multi(self) -> None:
        origin = OriginAssembler.for_retrospective(session_ids=["s1", "s2"])

        assert origin.type == "multi"

    def test_too_many_refs_become_analytical(self) -> None:
        origin = OriginAssembler.for_retrospective(
            session_ids=["s1", "s2", "s3", "s4"],
        )

        assert origin.type == "analytical"

    def test_no_refs_fallback(self) -> None:
        origin = OriginAssembler.for_retrospective()

        assert origin.type == "analytical"
        assert origin.label == "每日复盘"


class TestForSelfAssessment:
    def test_onboarding_label(self) -> None:
        origin = OriginAssembler.for_self_assessment(source="onboarding")

        assert origin.label == "Onboarding 采集"

    def test_profile_update_label(self) -> None:
        origin = OriginAssembler.for_self_assessment(source="profile_update")

        assert origin.label == "设置中主动更新"

    def test_default_falls_back_to_onboarding(self) -> None:
        origin = OriginAssembler.for_self_assessment()

        assert origin.label == "Onboarding 采集"


# --- Generator round-trip: ensure card output carries origin ---


class TestGeneratorOriginRoundTrip:
    def test_plan_generator_pending_includes_origin(self) -> None:
        from app.generators.plan import PendingPlanInput, PlanGenerator

        card = PlanGenerator().generate_pending_card(
            PendingPlanInput(
                generation_id="gen-1",
                diagnostic_test_id="dt-1",
                is_first_plan=True,
            )
        )

        assert card["origin"]["type"] == "single"
        assert card["origin"]["refs"][0]["ref_type"] == "diagnostic_test"

    def test_question_generator_practice_carries_origin(self) -> None:
        from app.generators.question import QuestionGenerator, QuestionInput

        card = QuestionGenerator().generate_question_card(
            QuestionInput(
                context="practice",
                mode="practice",
                session_id="session-1",
                plan_task_id="task-1",
                sequence_number=1,
                total_questions=3,
                question_uid="q-1",
                exam_code="408",
                section="DS",
                stem="题干",
                options=[{"key": "A", "text": "A"}],
            )
        )

        assert card["origin"]["type"] == "multi"
        assert {ref["ref_type"] for ref in card["origin"]["refs"]} == {
            "practice_session",
            "plan_task",
        }

    def test_wrong_book_generator_carries_origin(self) -> None:
        from app.generators.wrong_book import WrongBookGenerator, WrongBookInput

        card = WrongBookGenerator().generate_card(
            WrongBookInput(
                due_today_count=2,
                total_open_count=5,
                due_item_ids=["10", "11"],
            )
        )

        assert card["origin"]["type"] == "multi"
        assert [ref["ref_type"] for ref in card["origin"]["refs"]] == [
            "wrong_book_item",
            "wrong_book_item",
        ]

    def test_explanation_generator_source_card_carries_origin(self) -> None:
        from datetime import datetime, UTC

        from app.generators.explanation import ExplanationGenerator, ExplanationInput

        card = ExplanationGenerator().generate_card(
            ExplanationInput(
                concept_explanation_id="exp-1",
                point_id="408-DS-2-1",
                point_name="链表",
                subject="DS",
                alignment="aligned",
                explanation_md="## 讲解",
                generated_at=datetime.now(UTC),
                source_card_id="q-card-1",
                trigger="inline_ask",
            )
        )

        assert card["origin"]["type"] == "multi"
        assert {ref["ref_type"] for ref in card["origin"]["refs"]} == {
            "source_card",
            "concept_point",
        }

    def test_explicit_origin_overrides_assembler(self) -> None:
        from app.generators.wrong_book import WrongBookGenerator, WrongBookInput

        custom = CardOrigin(type="analytical", refs=[], label="人工覆盖")
        card = WrongBookGenerator().generate_card(
            WrongBookInput(
                due_today_count=0,
                total_open_count=1,
                due_item_ids=["99"],
                origin=custom,
            )
        )

        assert card["origin"]["label"] == "人工覆盖"


@pytest.mark.parametrize(
    "factory_name, kwargs",
    [
        ("for_plan", {"diagnostic_test_id": "dt-1"}),
        ("for_question", {"session_id": "s-1", "context": "practice"}),
        ("for_diagnostic", {}),
        ("for_session_summary", {"session_id": "s-1"}),
        ("for_concept_explanation", {"source_card_id": "c-1"}),
        ("for_wrong_book", {"due_item_ids": ["1"]}),
        ("for_retrospective", {"session_ids": ["s-1"]}),
        ("for_self_assessment", {}),
    ],
)
def test_every_factory_returns_card_origin(factory_name, kwargs) -> None:
    factory = getattr(OriginAssembler, factory_name)
    origin = factory(**kwargs)

    assert isinstance(origin, CardOrigin)
    # type is either one of the valid literals or None (analytical fallback has label)
    assert origin.type in {"single", "multi", "analytical", None}
