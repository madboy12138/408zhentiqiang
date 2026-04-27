from __future__ import annotations

from app.generators.plan_adjustment import PlanAdjustmentGenerator, PlanAdjustmentInput
from app.generators.retrospective import RetrospectiveGenerator, RetrospectiveInput


def _candidate() -> dict:
    return {
        "candidate_id": "candidate-1",
        "kind": "review_group",
        "source": "plan_policy_review_point_group",
        "title": "复习：数组与顺序表",
        "question_uids": ["q-1", "q-2"],
        "point_ids": ["ds.linear.array"],
        "source_breakdown": {
            "plan_policy_low_practice_score": 1,
            "plan_policy_wrong_book_backlog": 1,
        },
        "explanation": "已合并 2 条同类复习建议，来源：单次低分、错题积压。",
        "is_group": True,
        "primary_point_id": "ds.linear.array",
        "point_name": "数组与顺序表",
    }


def _governance() -> dict:
    candidate = _candidate()
    return {
        "visible_count": 1,
        "hidden_child_count": 2,
        "review_group_count": 1,
        "review_candidate_count": 1,
        "load_reduction_count": 0,
        "top_candidate": {
            "candidate_id": candidate["candidate_id"],
            "kind": candidate["kind"],
            "title": candidate["title"],
            "priority_score": 91,
            "explanation": candidate["explanation"],
            "source_breakdown": candidate["source_breakdown"],
        },
        "review_focus": {
            "candidate_id": candidate["candidate_id"],
            "title": candidate["title"],
            "point_ids": candidate["point_ids"],
            "primary_point_id": candidate["primary_point_id"],
            "point_name": candidate["point_name"],
            "question_count": 2,
            "is_group": True,
        },
        "load_reduction": None,
    }


def test_plan_adjustment_payload_exposes_candidate_source_explanation() -> None:
    card = PlanAdjustmentGenerator().generate_card(
        PlanAdjustmentInput(candidates=[_candidate()], governance_summary=_governance())
    )

    payload = card["payload"]
    assert payload["candidates"][0]["explanation"] == _candidate()["explanation"]
    assert payload["candidates"][0]["source_breakdown"] == _candidate()["source_breakdown"]
    assert payload["source_explanation"] == {
        "candidate_id": "candidate-1",
        "explanation": _candidate()["explanation"],
        "source_breakdown": _candidate()["source_breakdown"],
        "review_focus": _governance()["review_focus"],
        "load_reduction": None,
    }


def test_retrospective_payload_exposes_plan_source_explanation() -> None:
    card = RetrospectiveGenerator().generate_card(
        RetrospectiveInput(
            retrospective_id="retro-1",
            local_date="2026-04-26",
            status="active",
            agent_summary={
                "affirmation": "完成了今日复盘。",
                "issue": "数组错题集中。",
                "suggestion": "明天先处理错题。",
            },
            next_day_suggestions=["复习数组与顺序表"],
            plan_adjustment_candidates=[_candidate()],
            plan_adjustment_governance=_governance(),
        )
    )

    payload = card["payload"]
    assert payload["plan_adjustment_source_explanation"]["explanation"] == _candidate()["explanation"]
    assert payload["plan_adjustment_source_explanation"]["source_breakdown"] == _candidate()["source_breakdown"]
    keys = list(payload.keys())
    assert keys.index("agent_summary") < keys.index("plan_adjustment_source_explanation")
    assert keys.index("plan_adjustment_source_explanation") < keys.index("next_day_suggestions")


def test_retrospective_summary_patch_keeps_plan_source_explanation() -> None:
    patch = RetrospectiveGenerator().generate_summary_patch(
        summary={
            "affirmation": "完成了今日复盘。",
            "issue": "数组错题集中。",
            "suggestion": "明天先处理错题。",
        },
        suggestions=["复习数组与顺序表"],
        error_message=None,
        plan_adjustment_candidates=[_candidate()],
        plan_adjustment_governance=_governance(),
    )

    assert patch["payload"]["plan_adjustment_source_explanation"]["explanation"] == _candidate()["explanation"]
