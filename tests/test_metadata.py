"""Checks that keep the integration's metadata files consistent with the code."""

from __future__ import annotations

import importlib
import json
from pathlib import Path
import re

import pytest

ROOT = Path(__file__).parent.parent
PKG = ROOT / "custom_components" / "water_levels"
PLATFORMS = ["sensor", "binary_sensor", "number"]


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_english_translation_is_a_copy_of_strings() -> None:
    assert (PKG / "translations" / "en.json").read_bytes() == (PKG / "strings.json").read_bytes()


def test_latin_american_spanish_is_a_copy_of_spanish() -> None:
    # Home Assistant has a language of its own for it, and would show English without this file.
    translations = PKG / "translations"
    assert (translations / "es-419.json").read_bytes() == (translations / "es.json").read_bytes()


def _shape(node: object, path: str = "") -> dict[str, frozenset[str]]:
    """Map each string's key path to the {placeholders} it uses."""
    if isinstance(node, dict):
        out: dict[str, frozenset[str]] = {}
        for key, value in node.items():
            out |= _shape(value, f"{path}/{key}")
        return out
    return {path: frozenset(re.findall(r"\{(\w+)\}", str(node)))}


def test_other_translations_match_strings() -> None:
    strings = _shape(_load(PKG / "strings.json"))
    for path in (PKG / "translations").glob("*.json"):
        assert _shape(_load(path)) == strings, path.name


@pytest.mark.parametrize("platform", PLATFORMS)
def test_platforms_set_parallel_updates(platform: str) -> None:
    module = importlib.import_module(f"custom_components.water_levels.{platform}")
    assert hasattr(module, "PARALLEL_UPDATES")


def test_every_entity_has_a_name_and_icon() -> None:
    names = _load(PKG / "strings.json")["entity"]
    icons = _load(PKG / "icons.json")["entity"]
    for platform, entities in names.items():
        assert set(entities) == set(icons[platform]), platform


def test_ci_tests_the_minimum_home_assistant() -> None:
    floor = _load(ROOT / "hacs.json")["homeassistant"]
    workflow = (ROOT / ".github" / "workflows" / "tests.yml").read_text(encoding="utf-8")
    assert re.search(rf'home-assistant: "{re.escape(floor)}"', workflow)


def test_manifest_and_project_versions_match() -> None:
    manifest = _load(PKG / "manifest.json")["version"]
    project = re.search(r'^version = "(.+)"$', (ROOT / "pyproject.toml").read_text(), re.M)
    assert project and project.group(1) == manifest


def _shared_strings(strings: dict) -> list[str]:
    """Strings every source reaches: the options form and the update failure message."""
    options = strings["options"]
    return [
        options["step"]["settings"]["description"],
        options["step"]["settings"]["data_description"]["scan_interval"],
        *options["error"].values(),
        strings["exceptions"]["update_failed"]["message"],
    ]


@pytest.mark.parametrize(
    "name",
    [
        "strings.json",
        *(f"translations/{path.name}" for path in sorted((PKG / "translations").glob("*.json"))),
    ],
)
def test_strings_every_source_reaches_do_not_name_one_publisher(name: str) -> None:
    # England and Scotland stations see these too, so they can't say waterlevel.ie
    strings = json.loads((PKG / name).read_text(encoding="utf-8"))
    for text in _shared_strings(strings):
        assert "waterlevel.ie" not in text
