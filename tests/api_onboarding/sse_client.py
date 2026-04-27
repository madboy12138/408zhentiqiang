"""SSE 解析与 Last-Event-ID 续读工具(API-only walkthrough 复用)。"""

from __future__ import annotations

import json
import socket
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Iterable


class ProbeError(RuntimeError):
    pass


@dataclass
class SseEvent:
    seq: int | None
    name: str
    data: dict[str, Any]
    raw: str


def parse_sse_event(lines: list[str]) -> SseEvent | None:
    if not lines:
        return None
    raw = "\n".join(lines)
    event_name = "message"
    seq: int | None = None
    data_lines: list[str] = []
    for line in lines:
        if line.startswith(":"):
            return SseEvent(seq=None, name="comment", data={"comment": line[1:].strip()}, raw=raw)
        if line.startswith("id:"):
            value = line[3:].strip()
            seq = int(value) if value.isdigit() else None
        elif line.startswith("event:"):
            event_name = line[6:].strip()
        elif line.startswith("data:"):
            data_lines.append(line[5:].strip())
    data_raw = "\n".join(data_lines)
    if data_raw:
        try:
            data = json.loads(data_raw)
        except json.JSONDecodeError:
            data = {"raw": data_raw}
    else:
        data = {}
    return SseEvent(seq=seq, name=event_name, data=data, raw=raw)


def read_sse_stream(
    *,
    url: str,
    token: str,
    last_event_id: int | None,
    deadline_monotonic: float,
    on_event: Callable[[SseEvent], None],
    stop_when: Callable[[list[SseEvent]], bool] | None = None,
    max_seconds: float = 30,
) -> list[SseEvent]:
    local_deadline = min(time.monotonic() + max_seconds, deadline_monotonic)
    headers = {
        "Accept": "text/event-stream",
        "Authorization": f"Bearer {token}",
        "Cache-Control": "no-cache",
    }
    if last_event_id is not None:
        headers["Last-Event-ID"] = str(last_event_id)

    req = urllib.request.Request(url, headers=headers, method="GET")
    events: list[SseEvent] = []
    current_lines: list[str] = []

    try:
        with urllib.request.urlopen(
            req, timeout=min(20, max(1, local_deadline - time.monotonic()))
        ) as resp:
            while time.monotonic() < local_deadline:
                line_bytes = resp.readline()
                if not line_bytes:
                    break
                line = line_bytes.decode("utf-8", errors="replace").rstrip("\r\n")
                if line:
                    current_lines.append(line)
                    continue
                event = parse_sse_event(current_lines)
                current_lines = []
                if event is None:
                    continue
                events.append(event)
                on_event(event)
                if stop_when is not None and stop_when(events):
                    return events
    except socket.timeout:
        return events
    except urllib.error.URLError as exc:
        raise ProbeError(f"GET {url} failed: {exc.reason}") from exc
    return events


def collect_assistant_texts(events: Iterable[SseEvent]) -> list[str]:
    texts: list[str] = []
    for ev in events:
        if ev.name != "content.delta":
            continue
        if ev.data.get("type") != "text":
            continue
        text = str(ev.data.get("text") or ev.data.get("text_delta") or "")
        if text:
            texts.append(text)
    return texts


def merge_card_patch(card: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    merged = {**card}
    for key, value in patch.items():
        if key == "payload" and isinstance(value, dict):
            current = merged.get("payload")
            merged["payload"] = {**(current if isinstance(current, dict) else {}), **value}
        else:
            merged[key] = value
    return merged
