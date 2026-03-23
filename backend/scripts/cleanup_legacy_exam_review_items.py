from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import text

backend_root = Path(__file__).resolve().parents[1]
if str(backend_root) not in sys.path:
    sys.path.insert(0, str(backend_root))

from app.db.session import engine


def main() -> None:
    with engine.begin() as connection:
        connection.execute(text("DROP TABLE IF EXISTS exam_review_items"))
    print("Legacy table `exam_review_items` has been removed if it existed.")


if __name__ == "__main__":
    main()
