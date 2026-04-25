"""B+ Onboarding 重构后入口。

设计参考：artifacts/onboarding-llm-experiment/B_plus_design.md
"""

from app.services.onboarding.runner import run_onboarding_turn

__all__ = ["run_onboarding_turn"]
