from __future__ import annotations

from app.core.config import settings
from app.services.tools import execute_tool, lookup, to_deepseek_tools
from app.services.tools import classify_ad_hoc_intent


def test_slice9_tool_registry_marks_side_effect_boundaries() -> None:
    side_effect_names = {
        "classify_ad_hoc_intent",
        "fetch_concept_explanation",
        "write_learning_activity",
    }
    read_only_names = {"get_today_plan", "get_mastery_summary"}
    exported_names = {tool["function"]["name"] for tool in to_deepseek_tools()}

    assert side_effect_names | read_only_names <= exported_names
    assert {name: lookup(name).is_side_effect for name in side_effect_names} == {
        "classify_ad_hoc_intent": True,
        "fetch_concept_explanation": True,
        "write_learning_activity": True,
    }
    assert {name: lookup(name).is_side_effect for name in read_only_names} == {
        "get_today_plan": False,
        "get_mastery_summary": False,
    }
    assert lookup("classify_ad_hoc_intent").timeout_seconds == float(
        settings.classify_intent_tool_timeout_seconds
    )
    assert lookup("fetch_concept_explanation").timeout_seconds == float(
        settings.concept_explanation_tool_timeout_seconds
    )
    assert lookup("write_learning_activity").timeout_seconds is None


def test_classify_intent_filters_unknown_points_and_keeps_out_of_scope(monkeypatch, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine

    def fake_classifier(query: str) -> dict:
        assert query == "讲一下线性表"
        return {
            "intent_type": "learn_concept",
            "confidence": 0.92,
            "point_ids": [
                "ds.linear.array",
                "unknown-point",
                "os.process.state",
                "cn.arch.layering",
                "co.number.representation",
            ],
            "normalized_query": "线性表",
            "out_of_scope": False,
            "reason": "matched",
        }

    monkeypatch.setattr(classify_ad_hoc_intent, "_run_classifier", fake_classifier)

    with SessionLocal() as db:
        result = execute_tool(
            db,
            name="classify_ad_hoc_intent",
            caller_user_id=42,
            arguments={"query": "讲一下线性表"},
        )

    assert result == {
        "intent_type": "learn_concept",
        "confidence": 0.92,
        "point_ids": ["ds.linear.array", "os.process.state", "cn.arch.layering"],
        "normalized_query": "线性表",
        "out_of_scope": False,
        "reason": "matched",
    }


def test_classify_intent_marks_out_of_scope_intent(monkeypatch, sqlite_engine) -> None:
    _, SessionLocal = sqlite_engine
    monkeypatch.setattr(
        classify_ad_hoc_intent,
        "_run_classifier",
        lambda _query: {
            "intent_type": "out_of_scope",
            "confidence": 0.8,
            "point_ids": ["ds.linear.array"],
            "out_of_scope": False,
        },
    )

    with SessionLocal() as db:
        result = execute_tool(
            db,
            name="classify_ad_hoc_intent",
            caller_user_id=42,
            arguments={"query": "问个非考研问题"},
        )

    assert result["intent_type"] == "out_of_scope"
    assert result["out_of_scope"] is True
