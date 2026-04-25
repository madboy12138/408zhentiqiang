from __future__ import annotations

from datetime import date, timedelta
from typing import Literal

from app.services.plan.phases import PlanPhase, task_ratios_for_phase


LearningMode = Literal["sequential", "parallel"]

HIGH_FREQUENCY_POINTS: dict[str, list[str]] = {
    "DS": ["ds.linear.linkedlist", "ds.tree.binary", "ds.tree.traversal", "ds.graph.traversal"],
    "CO": ["co.number.fixed_float", "co.memory.cache", "co.cpu.pipeline"],
    "OS": ["os.process.schedule", "os.sync.semaphore", "os.memory.paging"],
    "CN": ["cn.network.subnet", "cn.transport.tcp.reliable", "cn.link.mac"],
}


def _section_order(*, learning_mode: LearningMode, primary_subject: str | None) -> list[str]:
    base = ["DS", "CO", "OS", "CN"]
    if learning_mode != "sequential" or primary_subject not in base:
        return base
    return [primary_subject, primary_subject, primary_subject, "DS", "CO", "OS", "CN"]


def _task_type_order(phase: PlanPhase, *, is_cold_start: bool) -> list[str]:
    ratios = task_ratios_for_phase(phase, days_since_plan_start=0 if is_cold_start else None)
    ordered = sorted(ratios.items(), key=lambda item: item[1], reverse=True)
    values = [task_type for task_type, ratio in ordered if ratio > 0]
    if not is_cold_start and "review" not in values:
        values.append("review")
    return values


def build_template_plan(
    *,
    valid_from: date,
    valid_to: date,
    phase: PlanPhase,
    learning_mode: LearningMode,
    primary_subject: str | None = None,
    is_cold_start: bool = False,
    min_tasks: int = 7,
) -> dict:
    section_order = _section_order(learning_mode=learning_mode, primary_subject=primary_subject)
    task_type_order = _task_type_order(phase, is_cold_start=is_cold_start)
    days = max((valid_to - valid_from).days + 1, 1)
    task_count = max(7, min(12, min_tasks))
    tasks = []
    for index in range(task_count):
        section = section_order[index % len(section_order)]
        task_type = task_type_order[index % len(task_type_order)]
        if is_cold_start and task_type == "review":
            task_type = "practice"
        point = HIGH_FREQUENCY_POINTS[section][index % len(HIGH_FREQUENCY_POINTS[section])]
        task_date = valid_from + timedelta(days=index % days)
        tasks.append(
            {
                "date": task_date.isoformat(),
                "section": section,
                "task_type": task_type,
                "exam_code": "408",
                "mock_exam_year": None,
                "title": f"{section} {point} {task_type}",
                "estimated_minutes": 60 if task_type != "mock_exam" else 180,
                "point_ids": [point] if task_type != "mock_exam" else [],
                "narrative": "按产品内置 408 真题题库完成本任务。",
            }
        )
    if not is_cold_start and task_count <= 10 and not any(task["task_type"] == "review" for task in tasks):
        tasks[-1]["task_type"] = "review"
        tasks[-1]["title"] = f"{tasks[-1]['section']} 错题回顾"
    return {
        "rationale": "按规则模板生成本周计划，可在稍后重新生成 AI 版本。",
        "tasks": tasks,
        "is_template": True,
    }
