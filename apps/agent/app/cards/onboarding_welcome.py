from __future__ import annotations


ONBOARDING_WELCOME_CARD_TYPE = "onboarding_welcome"
ONBOARDING_WELCOME_CARD_VERSION = "1.0"

ONBOARDING_STEPS = (
    ("self_assessment", "基础自评"),
    ("diagnostic", "8 题诊断"),
    ("plan", "14 天计划"),
)


def build_onboarding_progress_payload(current_step: str) -> dict:
    order = [step_id for step_id, _label in ONBOARDING_STEPS]
    current_index = order.index(current_step) if current_step in order else len(order)
    steps = []
    for index, (step_id, label) in enumerate(ONBOARDING_STEPS):
        if current_step == "completed":
            status = "done"
        elif index < current_index:
            status = "done"
        elif index == current_index:
            status = "active"
        else:
            status = "pending"
        steps.append({"id": step_id, "label": label, "status": status})
    return {"current_step": current_step, "steps": steps}
