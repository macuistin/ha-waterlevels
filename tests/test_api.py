"""Tests for reading the times publishers write."""

from __future__ import annotations

from datetime import UTC, datetime

from custom_components.water_levels.api import parse_time


def test_parse_time() -> None:
    assert parse_time("2026-10-19T18:15:00Z") == datetime(2026, 10, 19, 18, 15, tzinfo=UTC)
    # No zone: treated as UTC
    assert parse_time("2026-10-19 18:15") == datetime(2026, 10, 19, 18, 15, tzinfo=UTC)
    assert parse_time("") is None
    assert parse_time("datetime") is None
