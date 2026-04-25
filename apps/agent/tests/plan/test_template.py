from __future__ import annotations

from datetime import date

from app.services.plan.template import build_template_plan


def test_template_plan_sequential_mode_biases_primary_subject() -> None:
    plan = build_template_plan(
        valid_from=date(2026, 4, 20),
        valid_to=date(2026, 4, 26),
        phase="foundation",
        learning_mode="sequential",
        primary_subject="DS",
        is_cold_start=True,
    )

    tasks = plan["tasks"]
    assert plan["is_template"] is True
    assert len(tasks) == 7
    assert sum(1 for task in tasks if task["section"] == "DS") >= 4
    assert all(task["task_type"] != "review" for task in tasks)


def test_template_plan_parallel_small_week_contains_review() -> None:
    plan = build_template_plan(
        valid_from=date(2026, 9, 7),
        valid_to=date(2026, 9, 13),
        phase="intensive",
        learning_mode="parallel",
        is_cold_start=False,
    )

    tasks = plan["tasks"]
    assert len(tasks) == 7
    assert any(task["task_type"] == "review" for task in tasks)
    assert {task["section"] for task in tasks} == {"DS", "CO", "OS", "CN"}
