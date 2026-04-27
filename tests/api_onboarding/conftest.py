"""Make sibling modules importable for pytest in this dir without packaging."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
