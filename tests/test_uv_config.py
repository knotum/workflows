"""The supply-chain window of uv, invisible in a diff that touches ``pyproject.toml`` for another reason.

``exclude-newer`` keeps uv from resolving a release younger than the window, in Renovate's lock-file maintenance and in
a manual ``uv add`` just the same (knotum/site#332 and knotum/.github#2 do the same for pnpm and Renovate). An urgent
fix goes through ``exclude-newer-package``, never through a shorter or removed global window.
"""

from __future__ import annotations

import re
import tomllib
from datetime import timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MINIMUM_AGE = timedelta(days=3)
UNITS = {"hour": timedelta(hours=1), "day": timedelta(days=1), "week": timedelta(weeks=1)}
FRIENDLY_DURATION = re.compile(r"^(?P<count>\d+) (?P<unit>hour|day|week)s?$")


def _exclude_newer() -> str:
    uv = tomllib.loads((ROOT / "pyproject.toml").read_text())["tool"]["uv"]
    assert "exclude-newer" in uv, "[tool.uv] needs `exclude-newer`: uv must not resolve a release younger than 3 days"
    return uv["exclude-newer"]


def test_uv_resolves_no_release_younger_than_three_days() -> None:
    value = _exclude_newer()
    match = FRIENDLY_DURATION.match(value)
    assert match, f"exclude-newer = {value!r} must be a relative duration such as '3 days': a fixed date ages"
    window = int(match["count"]) * UNITS[match["unit"]]
    assert window >= MINIMUM_AGE, f"exclude-newer = {value!r} is shorter than {MINIMUM_AGE.days} days"
