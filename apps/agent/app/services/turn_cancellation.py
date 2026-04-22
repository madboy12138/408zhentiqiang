from __future__ import annotations

import threading


_REGISTRY: dict[str, threading.Event] = {}
_LOCK = threading.Lock()


def register(thread_id) -> threading.Event:
    key = str(thread_id)
    with _LOCK:
        event = _REGISTRY.get(key)
        if event is None:
            event = threading.Event()
            _REGISTRY[key] = event
    return event


def cancel(thread_id) -> bool:
    key = str(thread_id)
    with _LOCK:
        event = _REGISTRY.get(key)
    if event is None:
        return False
    already_set = event.is_set()
    event.set()
    return not already_set


def request_cancel(thread_id) -> bool:
    key = str(thread_id)
    with _LOCK:
        event = _REGISTRY.get(key)
        if event is None:
            event = threading.Event()
            _REGISTRY[key] = event
    already_set = event.is_set()
    event.set()
    return not already_set


def is_cancelled(thread_id) -> bool:
    key = str(thread_id)
    with _LOCK:
        event = _REGISTRY.get(key)
    return bool(event and event.is_set())


def unregister(thread_id) -> None:
    key = str(thread_id)
    with _LOCK:
        _REGISTRY.pop(key, None)


def reset_for_test() -> None:
    with _LOCK:
        _REGISTRY.clear()
