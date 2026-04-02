from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class ResetCodeRecord:
    code: str
    expires_at: datetime


_reset_code_store: dict[str, ResetCodeRecord] = {}


def save_reset_code(account: str, code: str, expires_at: datetime) -> None:
    _reset_code_store[str(account or "").strip()] = ResetCodeRecord(code=str(code or "").strip(), expires_at=expires_at)


def load_reset_code(account: str) -> ResetCodeRecord | None:
    return _reset_code_store.get(str(account or "").strip())


def delete_reset_code(account: str) -> None:
    _reset_code_store.pop(str(account or "").strip(), None)


def clear_reset_codes() -> None:
    _reset_code_store.clear()
