from __future__ import annotations


WRONG_BOOK_CARD_TYPE = "wrong_book_card"
WRONG_BOOK_CARD_VERSION = "1.0"


def build_wrong_book_card(
    *,
    due_today_count: int,
    total_open_count: int,
    recent_added_count: int = 0,
    due_item_ids: list[str] | None = None,
) -> dict:
    from app.generators.wrong_book import WrongBookGenerator, WrongBookInput

    return WrongBookGenerator().generate_card(
        WrongBookInput(
            due_today_count=int(due_today_count or 0),
            total_open_count=int(total_open_count or 0),
            recent_added_count=max(int(recent_added_count or 0), 0),
            due_item_ids=[str(item) for item in (due_item_ids or [])],
        )
    )


def build_wrong_book_card_patch(
    *,
    due_today_count: int,
    total_open_count: int,
    recent_added_count: int = 0,
    current_card: dict | None = None,
    due_item_ids: list[str] | None = None,
) -> dict:
    from app.generators.wrong_book import WrongBookGenerator, WrongBookInput

    return WrongBookGenerator().generate_patch(
        WrongBookInput(
            due_today_count=int(due_today_count or 0),
            total_open_count=int(total_open_count or 0),
            recent_added_count=max(int(recent_added_count or 0), 0),
            due_item_ids=[str(item) for item in (due_item_ids or [])],
        ),
        current_card=current_card,
    )
