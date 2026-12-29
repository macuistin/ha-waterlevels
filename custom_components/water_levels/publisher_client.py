"""Asking a publisher directly, for the countries the service may not read."""

from __future__ import annotations

from http import HTTPStatus
from typing import Any

import aiohttp

from .api import StationNotFound, WaterlevelError

TIMEOUT = aiohttp.ClientTimeout(total=30)


async def get_json(
    session: aiohttp.ClientSession,
    url: str,
    params: dict[str, str | int] | None = None,
) -> Any:
    """Read a JSON document. Raises StationNotFound for a 404 and WaterlevelError otherwise."""
    try:
        async with session.get(url, params=params, timeout=TIMEOUT) as resp:
            if resp.status == HTTPStatus.NOT_FOUND:
                raise StationNotFound(f"Not found: {url}")
            resp.raise_for_status()
            return await resp.json(content_type=None)
    except (aiohttp.ClientError, TimeoutError, ValueError) as err:
        raise WaterlevelError(f"Error fetching {url}: {err}") from err
