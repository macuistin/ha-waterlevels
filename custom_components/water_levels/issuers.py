"""Who issues the official warnings at the stations of a country, as the service describes them."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Issuer:
    """Who warns at the stations of a country."""

    name: str
    page: str
    credit: str
    # What the issuer warns of: "rivers", "larger_rivers" only, or "rain" and no river in flood
    watches: str = "rivers"
    # Who warns of rivers in flood, where this issuer doesn't
    rivers_by: str | None = None
    rivers_page: str | None = None


def parse_issuer(warnings: dict[str, Any]) -> Issuer | None:
    """Who the service reads the warnings of, or None where it only knows a page to link to."""
    if isinstance(picked := warnings.get("picked"), dict):
        warnings = picked
    elif "feed" not in warnings:
        return None
    rivers = warnings.get("rivers") or {}
    watches = "rivers"
    if warnings.get("rainOnly"):
        watches = "rain"
    elif warnings.get("largeRiversOnly"):
        watches = "larger_rivers"
    return Issuer(
        name=str(warnings["by"]),
        page=str(warnings["page"]),
        credit=str(warnings.get("credit", warnings["by"])),
        watches=watches,
        rivers_by=rivers.get("by"),
        rivers_page=rivers.get("page"),
    )
