#!/usr/bin/env python3
"""API-only onboarding walkthrough.

Drives a complete onboarding flow against the live agent stack, simulating a
user persona through the API. Used both as a manual probe and (via
``test_onboarding_api_smoke.py``) as a pytest live-smoke test guarded behind
``LIVE_ONBOARDING=1``.

Hard guardrails:
- 600s total budget, 18 turn cap, 240s plan-wait inside that
- Two consecutive no-progress rounds → stuck failure
- Adopts the first ``mode=weekly`` plan_card with tasks (Y-plan dual-card layout)

Persona is loaded from ``profiles/<name>.json`` so multi-persona expansion does
not require touching this file.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent))

from sse_client import (  # noqa: E402  (path-relative import after sys.path mod)
    ProbeError,
    SseEvent,
    merge_card_patch,
    read_sse_stream,
)


RUN_TIMEOUT_SECONDS = 600
MAX_TURNS = 18
PLAN_WAIT_SECONDS = 240


class TimeoutBudget:
    def __init__(self, seconds: float) -> None:
        self.deadline = time.monotonic() + seconds

    def remaining(self) -> float:
        return self.deadline - time.monotonic()

    def ensure(self, label: str = "run") -> None:
        if self.remaining() <= 0:
            raise ProbeError(f"{label} timeout")


@dataclass
class ProbeState:
    last_event_id: int | None = None
    cards: dict[str, dict[str, Any]] = field(default_factory=dict)
    assistant_texts: list[str] = field(default_factory=list)
    observed_stage_hint: str = ""
    pending_plan_seen_at: float | None = None
    weekly_plan_card_id: str | None = None
    long_term_plan_card_id: str | None = None
    adopted_plan_id: str | None = None
    new_cards_seen: int = 0


@dataclass
class Persona:
    name: str
    display_name: str
    account_prefix: str
    summary: str
    all_facts: str
    stage_replies: dict[str, str]
    stage_hint_keywords: dict[str, list[str]]

    @classmethod
    def load(cls, profile_path: Path) -> "Persona":
        data = json.loads(profile_path.read_text(encoding="utf-8"))
        return cls(
            name=str(data["name"]),
            display_name=str(data.get("display_name") or data["name"]),
            account_prefix=str(data.get("account_prefix") or data["name"]),
            summary=str(data.get("summary") or ""),
            all_facts=str(data["all_facts"]),
            stage_replies=dict(data.get("stage_replies") or {}),
            stage_hint_keywords={
                str(k): [str(x) for x in (v or [])]
                for k, v in (data.get("stage_hint_keywords") or {}).items()
            },
        )

    def stage_hint_from_text(self, text: str) -> str:
        for stage, keywords in self.stage_hint_keywords.items():
            if any(keyword in text for keyword in keywords):
                return stage
        return "unknown"

    def reply_for_turn(self, turn_index: int, current_hint: str) -> str:
        if turn_index == 1:
            return self.all_facts
        return self.stage_replies.get(current_hint, self.all_facts)


def json_request(
    method: str,
    url: str,
    *,
    token: str | None = None,
    payload: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: float = 15,
) -> tuple[int, dict[str, Any]]:
    body = None
    request_headers = {"Accept": "application/json", **(headers or {})}
    if token:
        request_headers["Authorization"] = f"Bearer {token}"
    if payload is not None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request_headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=body, headers=request_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            detail: dict[str, Any] = json.loads(raw)
        except json.JSONDecodeError:
            detail = {"raw": raw}
        raise ProbeError(f"{method} {url} failed: HTTP {exc.code} {detail}") from exc
    except urllib.error.URLError as exc:
        raise ProbeError(f"{method} {url} failed: {exc.reason}") from exc


def observe_card_state(state: ProbeState, card_id: str, card: dict[str, Any]) -> None:
    if card.get("card_type") != "plan_card":
        return
    card_state = str(card.get("state") or "")
    payload = card.get("payload") if isinstance(card.get("payload"), dict) else {}
    if card_state == "pending" and state.pending_plan_seen_at is None:
        state.pending_plan_seen_at = time.monotonic()

    has_error = isinstance(payload.get("error"), dict) and payload["error"].get("code")
    mode = payload.get("mode")
    if card_state in {"active", "completed"} and not has_error:
        if mode == "weekly" and payload.get("tasks"):
            state.weekly_plan_card_id = card_id
        elif mode == "long_term" and payload.get("phases"):
            state.long_term_plan_card_id = card_id


def observe_event(state: ProbeState, event: SseEvent) -> None:
    if event.seq is not None:
        state.last_event_id = max(state.last_event_id or 0, event.seq)

    if event.name == "content.delta":
        event_type = event.data.get("type")
        if event_type == "text":
            text = str(event.data.get("text") or event.data.get("text_delta") or "")
            if text:
                state.assistant_texts.append(text)
        elif event_type == "card" and isinstance(event.data.get("card"), dict):
            card = event.data["card"]
            card_id = str(card.get("card_id") or "")
            if card_id:
                if card_id not in state.cards:
                    state.new_cards_seen += 1
                state.cards[card_id] = card
                observe_card_state(state, card_id, card)

    if event.name == "card.update":
        card_id = str(event.data.get("card_id") or "")
        patch = event.data.get("patch") if isinstance(event.data.get("patch"), dict) else {}
        if card_id and card_id in state.cards:
            state.cards[card_id] = merge_card_patch(state.cards[card_id], patch)
            observe_card_state(state, card_id, state.cards[card_id])


def stream_until(
    *,
    agent_base: str,
    thread_id: str,
    token: str,
    state: ProbeState,
    budget: TimeoutBudget,
    persona: Persona,
    stop_after_assistant_end: bool = False,
    stop_when_weekly_active: bool = False,
    max_seconds: float = 30,
) -> list[SseEvent]:
    saw_new_assistant = {"flag": False}

    def _on_event(event: SseEvent) -> None:
        observe_event(state, event)
        if event.name == "message.start" and event.data.get("role") == "assistant":
            saw_new_assistant["flag"] = True
        if event.name == "content.delta" and event.data.get("type") == "text":
            text = str(event.data.get("text") or event.data.get("text_delta") or "")
            hint = persona.stage_hint_from_text(text)
            if hint != "unknown":
                state.observed_stage_hint = hint

    def _stop_when(events: list[SseEvent]) -> bool:
        budget.ensure("walkthrough")
        last = events[-1] if events else None
        if last is None:
            return False
        if (
            stop_after_assistant_end
            and saw_new_assistant["flag"]
            and last.name == "message.end"
        ):
            return True
        if stop_when_weekly_active and state.weekly_plan_card_id:
            return True
        return False

    return read_sse_stream(
        url=f"{agent_base}/threads/{thread_id}/stream",
        token=token,
        last_event_id=state.last_event_id,
        deadline_monotonic=budget.deadline,
        on_event=_on_event,
        stop_when=_stop_when,
        max_seconds=max_seconds,
    )


def register_or_login(api_base: str, account: str, password: str, name: str) -> str:
    payload = {"account": account, "password": password, "name": name}
    try:
        _, data = json_request("POST", f"{api_base}/auth/register", payload=payload)
    except ProbeError as exc:
        if "HTTP 409" not in str(exc):
            raise
        _, data = json_request(
            "POST",
            f"{api_base}/auth/login",
            payload={"account": account, "password": password},
        )
    token = str(data.get("accessToken") or "")
    if not token:
        raise ProbeError("auth response missing accessToken")
    return token


def adopt_plan(agent_base: str, token: str, card_id: str) -> str:
    _, data = json_request(
        "POST",
        f"{agent_base}/cards/action",
        token=token,
        headers={"Idempotency-Key": str(uuid.uuid4())},
        payload={
            "card_id": card_id,
            "action_id": "adopt",
            "payload": {},
            "idempotency_key": str(uuid.uuid4()),
        },
        timeout=20,
    )
    result = data.get("result") if isinstance(data.get("result"), dict) else {}
    plan_id = str(result.get("plan_id") or "")
    if not plan_id:
        raise ProbeError(f"adopt response missing plan_id: {data}")
    return plan_id


def run(args: argparse.Namespace, on_progress: Any = None) -> dict[str, Any]:
    profile_path = Path(args.profile)
    if not profile_path.is_absolute():
        profile_path = Path(__file__).parent / "profiles" / f"{args.profile}.json"
    persona = Persona.load(profile_path)

    budget = TimeoutBudget(args.timeout_seconds)
    api_base = args.api_base.rstrip("/")
    agent_base = args.agent_base.rstrip("/")
    account = args.account or f"{persona.account_prefix}_{int(time.time())}"
    password = args.password
    transcript: list[dict[str, Any]] = []

    def _tick(state_obj: ProbeState) -> None:
        if on_progress is not None:
            on_progress(transcript, state_obj)

    start = time.monotonic()
    json_request("GET", f"{api_base}/health", timeout=5)
    json_request("GET", f"{agent_base}/healthz", timeout=5)
    token = register_or_login(api_base, account, password, persona.display_name)
    _, me = json_request("GET", f"{agent_base}/me", token=token)
    _, thread = json_request(
        "POST",
        f"{agent_base}/threads",
        token=token,
        payload={"kind": "home", "client": f"api-walkthrough/{persona.name}"},
    )
    thread_id = str(thread.get("id") or "")
    if not thread_id:
        raise ProbeError(f"create thread response missing id: {thread}")

    state = ProbeState()
    initial_events = stream_until(
        agent_base=agent_base,
        thread_id=thread_id,
        token=token,
        state=state,
        budget=budget,
        persona=persona,
        stop_after_assistant_end=True,
        max_seconds=20,
    )
    transcript.append({"phase": "initial_stream", "events": [event.raw for event in initial_events]})
    _tick(state)

    no_progress_rounds = 0
    previous_progress = (state.observed_stage_hint, state.new_cards_seen, state.weekly_plan_card_id)
    turns = 0

    for turn_index in range(1, args.max_turns + 1):
        turns = turn_index
        budget.ensure("walkthrough")

        if state.weekly_plan_card_id:
            state.adopted_plan_id = adopt_plan(agent_base, token, state.weekly_plan_card_id)
            stream_until(
                agent_base=agent_base,
                thread_id=thread_id,
                token=token,
                state=state,
                budget=budget,
                persona=persona,
                max_seconds=10,
            )
            break

        reply = persona.reply_for_turn(turn_index, state.observed_stage_hint)
        _, sent = json_request(
            "POST",
            f"{agent_base}/threads/{thread_id}/messages",
            token=token,
            headers={"Idempotency-Key": str(uuid.uuid4())},
            payload={"role": "user", "content": [{"type": "text", "text": reply}]},
            timeout=15,
        )
        events = stream_until(
            agent_base=agent_base,
            thread_id=thread_id,
            token=token,
            state=state,
            budget=budget,
            persona=persona,
            stop_after_assistant_end=True,
            stop_when_weekly_active=True,
            max_seconds=45,
        )
        transcript.append(
            {
                "turn": turn_index,
                "reply": reply,
                "post_response": sent,
                "events": [event.raw for event in events],
            }
        )
        _tick(state)

        if state.pending_plan_seen_at is not None and not state.weekly_plan_card_id:
            events = stream_until(
                agent_base=agent_base,
                thread_id=thread_id,
                token=token,
                state=state,
                budget=budget,
                persona=persona,
                stop_when_weekly_active=True,
                max_seconds=PLAN_WAIT_SECONDS,
            )
            transcript.append({"phase": "plan_wait", "events": [event.raw for event in events]})
            _tick(state)
            if not state.weekly_plan_card_id:
                raise ProbeError(
                    f"plan generation did not produce active weekly plan_card within {PLAN_WAIT_SECONDS}s"
                )

        progress = (state.observed_stage_hint, state.new_cards_seen, state.weekly_plan_card_id)
        if progress == previous_progress:
            no_progress_rounds += 1
        else:
            no_progress_rounds = 0
        previous_progress = progress
        if no_progress_rounds >= 2:
            raise ProbeError("stuck: two consecutive rounds without stage/card/plan progress")

    if not state.adopted_plan_id and state.weekly_plan_card_id:
        state.adopted_plan_id = adopt_plan(agent_base, token, state.weekly_plan_card_id)
    if not state.adopted_plan_id:
        raise ProbeError("onboarding did not reach adopted active weekly plan")

    return {
        "status": "PASS",
        "elapsed_seconds": round(time.monotonic() - start, 3),
        "turns": turns,
        "persona": persona.name,
        "account": account,
        "me": me,
        "thread": thread,
        "adopted_plan_id": state.adopted_plan_id,
        "weekly_plan_card_id": state.weekly_plan_card_id,
        "long_term_plan_card_id": state.long_term_plan_card_id,
        "long_term_seen": state.long_term_plan_card_id is not None,
        "last_event_id": state.last_event_id,
        "cards": state.cards,
        "assistant_texts": state.assistant_texts,
        "transcript": transcript,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--profile", default=os.environ.get("ONBOARDING_PROFILE", "xiaoli_2027"))
    parser.add_argument("--api-base", default=os.environ.get("API_BASE", "http://127.0.0.1:8000/api/v1"))
    parser.add_argument("--agent-base", default=os.environ.get("AGENT_BASE", "http://127.0.0.1:8100/api/v1"))
    parser.add_argument("--account", default=os.environ.get("ONBOARDING_ACCOUNT", ""))
    parser.add_argument("--password", default=os.environ.get("ONBOARDING_PASSWORD", "walkthrough123456"))
    parser.add_argument("--timeout-seconds", type=int, default=RUN_TIMEOUT_SECONDS)
    parser.add_argument("--max-turns", type=int, default=MAX_TURNS)
    parser.add_argument("--json-output", default="")
    args = parser.parse_args()

    progress_state = {"transcript": [], "state": None}

    def _capture(local_transcript: list[dict[str, Any]], local_state: ProbeState) -> None:
        progress_state["transcript"] = local_transcript
        progress_state["state"] = local_state

    try:
        result = run(args, on_progress=_capture)
    except ProbeError as exc:
        captured_state = progress_state["state"]
        result = {
            "status": "FAIL",
            "error": str(exc),
            "persona": args.profile,
            "turns_executed": len(progress_state["transcript"]),
            "last_event_id": captured_state.last_event_id if captured_state else None,
            "cards": captured_state.cards if captured_state else {},
            "assistant_texts": captured_state.assistant_texts if captured_state else [],
            "weekly_plan_card_id": captured_state.weekly_plan_card_id if captured_state else None,
            "long_term_plan_card_id": captured_state.long_term_plan_card_id if captured_state else None,
            "transcript": progress_state["transcript"],
        }
        print(json.dumps({"status": "FAIL", "error": str(exc)}, ensure_ascii=False, indent=2), file=sys.stderr)
        if args.json_output:
            Path(args.json_output).write_text(
                json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
            )
        return 1

    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.json_output:
        out_path = Path(args.json_output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
