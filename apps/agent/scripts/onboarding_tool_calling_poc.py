"""Tool-calling PoC: 验证 schema enum 能否强约束 LLM 输出 sections 等级。

跑法：
    cd apps/agent && ./.venv/bin/python scripts/onboarding_tool_calling_poc.py

预期：LLM 不再输出 weak / intermediate_low / below_intermediate 等英文枚举词，
所有 section level 落在 none / basic / intermediate / advanced 之内。
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services import deepseek  # noqa: E402


SECTION_TOOL = {
    "type": "function",
    "function": {
        "name": "record_onboarding_signals",
        "description": (
            "记录用户在最近一句话里给出的画像信号。每个 section 必须给出 "
            "none / basic / intermediate / advanced 之一，禁止使用 weak / "
            "intermediate_low / below_intermediate 等其它词。"
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "section_levels": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "section": {
                                "type": "string",
                                "enum": ["DS", "CO", "OS", "CN"],
                            },
                            "level": {
                                "type": "string",
                                "enum": ["none", "basic", "intermediate", "advanced"],
                            },
                            "evidence_span": {
                                "type": "string",
                                "description": "用户原话中支持该判断的连续片段",
                            },
                            "commit_policy": {
                                "type": "string",
                                "enum": ["commit_now", "confirm_first", "do_not_commit"],
                            },
                        },
                        "required": ["section", "level", "evidence_span", "commit_policy"],
                    },
                },
                "exam_year": {
                    "type": "integer",
                    "description": "目标考试年份；用户没说就省略",
                },
                "daily_minutes_weekday": {
                    "type": "integer",
                    "description": "工作日每天分钟数；省略表示用户未说",
                },
                "daily_minutes_weekend": {
                    "type": "integer",
                    "description": "周末每天分钟数；省略表示用户未说",
                },
                "learning_mode": {
                    "type": "string",
                    "enum": ["sequential", "parallel"],
                    "description": "用户更想一门一门攻还是并行多科",
                },
                "primary_subject": {
                    "type": "string",
                    "enum": ["DS", "CO", "OS", "CN"],
                    "description": "若 sequential，主攻科目",
                },
            },
            "required": ["section_levels"],
        },
    },
}


SAMPLE_INPUTS = [
    "我是二战考生，目标是 2027 年 408 上岸。数据结构中等，操作系统较弱，计算机网络和计算机组成都是中等偏下。工作日每天 3 小时，周末每天 6 小时。我比较配合，可以一门一门攻，先补操作系统。如果可以，先跳过诊断，直接给我计划。",
    "我四科都是零基础。工作日 0 小时根本没时间，周末也 0 小时太忙了。具体哪年考还没定。",
    "数据结构挺熟的，操作系统刷过题，计网薄弱，组成原理一窍不通。",
]


async def run_one(user_text: str) -> dict:
    messages = [
        {
            "role": "system",
            "content": (
                "你是 408 考研 onboarding 的画像信号抽取器。读取用户最新一句话，"
                "严格按照工具 schema 调用 record_onboarding_signals。所有 section "
                "等级必须落在 enum 之内；evidence_span 必须是用户原话中的连续片段。"
            ),
        },
        {
            "role": "user",
            "content": f"用户原话：{user_text}",
        },
    ]
    tool_call = await deepseek.request_tool_completion(
        messages=messages,
        tools=[SECTION_TOOL],
        tool_choice={"type": "function", "function": {"name": "record_onboarding_signals"}},
        temperature=0.0,
        timeout_seconds=60,
    )
    args = tool_call.arguments if isinstance(tool_call.arguments, dict) else {}
    return {"user_text": user_text, "args": args}


async def main() -> int:
    print("--- onboarding tool-calling PoC ---", flush=True)
    failures = 0
    for idx, text in enumerate(SAMPLE_INPUTS, 1):
        try:
            result = await run_one(text)
        except Exception as exc:  # pragma: no cover
            print(f"[{idx}] FAILED: {exc}", flush=True)
            failures += 1
            continue
        print(f"\n[{idx}] user: {text}")
        print(f"     args: {json.dumps(result['args'], ensure_ascii=False, indent=2)}")
        slots = result["args"].get("section_levels") or []
        bad = [s for s in slots if s.get("level") not in {"none", "basic", "intermediate", "advanced"}]
        if bad:
            print(f"     ❌ schema violations: {bad}")
            failures += 1
        else:
            print(f"     ✓ all {len(slots)} section levels within enum")
    print(f"\n--- summary: failures={failures}/{len(SAMPLE_INPUTS)} ---", flush=True)
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
