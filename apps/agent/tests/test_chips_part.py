from __future__ import annotations

from app.services.thread_events import build_chips_part, build_message_events, with_card_intro_text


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

    text_delta = events[1][1]
    assert text_delta["type"] == "text"
    assert text_delta["text_delta"] == "你好"
    assert "text" not in text_delta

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
    assert delta["text_delta"] == "fallback"
    assert "text" not in delta


def test_with_card_intro_text_adds_intro_for_card_only_content() -> None:
    card = {"type": "card", "card_id": "plan-card-1", "card_type": "plan_card"}

    content = with_card_intro_text([card])

    assert content == [
        {"type": "text", "text": "我把学习计划整理成卡片了，你可以先看安排，再决定下一步。"},
        card,
    ]


def test_with_card_intro_text_keeps_existing_text_for_card_content() -> None:
    text = {"type": "text", "text": "先看这张计划卡。"}
    card = {"type": "card", "card_id": "plan-card-1", "card_type": "plan_card"}

    assert with_card_intro_text([text, card]) == [text, card]
