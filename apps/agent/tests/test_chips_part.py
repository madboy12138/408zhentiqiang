from __future__ import annotations

from app.services.thread_events import build_chips_part, build_message_events


def _sample_suggestions() -> list[dict]:
    return [
        {"id": "chip_a", "label": "考研", "value": "我要考研"},
        {"id": "chip_b", "label": "雅思", "value": "我要考雅思"},
    ]


def test_build_chips_part_without_chip_set_id() -> None:
    part = build_chips_part(_sample_suggestions())
    assert part["type"] == "chips"
    assert part["suggestions"] == _sample_suggestions()
    assert "chip_set_id" not in part


def test_build_chips_part_with_chip_set_id() -> None:
    part = build_chips_part(_sample_suggestions(), chip_set_id="onboarding_target")
    assert part["chip_set_id"] == "onboarding_target"


def test_build_message_events_emits_chips_delta() -> None:
    part = build_chips_part(_sample_suggestions(), chip_set_id="onboarding_target")
    events = build_message_events(
        message_id="msg-1",
        role="assistant",
        content=[{"type": "text", "text": "你好"}, part],
    )
    # expected: message.start + 2 content.delta (text + chips) + message.end
    event_names = [name for name, _ in events]
    assert event_names == ["message.start", "content.delta", "content.delta", "message.end"]

    chips_delta = events[2][1]
    assert chips_delta["type"] == "chips"
    assert chips_delta["index"] == 1
    assert chips_delta["chips"]["suggestions"][0]["label"] == "考研"
    assert chips_delta["chips"]["chip_set_id"] == "onboarding_target"


def test_build_message_events_falls_back_to_text_for_unknown_parts() -> None:
    events = build_message_events(
        message_id="msg-2",
        role="assistant",
        content=[{"type": "unknown_future_part", "text": "fallback"}],
    )
    delta = events[1][1]
    assert delta["type"] == "text"
    assert delta["text"] == "fallback"
