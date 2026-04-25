"""旧 onboarding 对话服务的薄壳。

B+ 重构后真实实现位于 `app.services.onboarding/`，保留此模块仅暴露：
- `ONBOARDING_CHIP_SETS`：thread_service 创建 home thread 欢迎气泡时仍引用
- `run_onboarding_turn`：向后兼容旧 import 路径，转发到新包
"""

from __future__ import annotations

from app.services.onboarding import run_onboarding_turn

__all__ = ["ONBOARDING_CHIP_SETS", "run_onboarding_turn"]


# 旧 chip 数据：进 home thread 时静态展示，引导用户给第一波信息。
# 新 onboarding 流程不再分阶段问 chip——LLM 抽取自然语言；这里只给开场用。
ONBOARDING_CHIP_SETS = {
    "level_subjects": [
        {
            "id": "level_all_none",
            "label": "四科零基础",
            "value": "DS CO OS CN 四科基本零基础",
        },
        {
            "id": "level_ds_co_weak",
            "label": "DS/CO 薄弱",
            "value": "数据结构和计算机组成学过但忘得差不多，OS 和 CN 有点基础",
        },
        {
            "id": "level_os_cn_weak",
            "label": "OS/CN 薄弱",
            "value": "操作系统和计算机网络零基础，DS 和 CO 有点基础",
        },
        {
            "id": "level_all_basic",
            "label": "都有基础",
            "value": "四门专业课都有点基础",
        },
    ],
    "skip_or_diag": [
        {
            "id": "start_diagnostic",
            "label": "开始 8 题诊断",
            "value": "开始 8 题诊断",
            "description": "约 3 分钟，让计划更贴近你的薄弱点",
        },
        {
            "id": "skip_to_plan",
            "label": "跳过,先给我计划",
            "value": "跳过诊断,先给我计划",
            "description": "先看大致计划，之后仍可回来诊断",
        },
    ],
}
