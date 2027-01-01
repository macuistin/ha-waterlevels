"""Checks that keep the Home Assistant quality scale tiers and the HACS standard met.

CLAUDE.md lists the rules for each standard; the ones a machine can check are checked here.
"""

from __future__ import annotations

import importlib
import inspect
import json
from pathlib import Path
import re
import tomllib

from homeassistant.helpers.entity import Entity
import pytest
import yaml

from custom_components.water_levels.entity import WaterlevelEntity
from custom_components.water_levels.measurements import SENSOR_DESCRIPTIONS
from custom_components.water_levels.providers import WITHOUT_AN_OUTLINE

from .conftest import REGISTERED_COUNTRIES

ROOT = Path(__file__).parent.parent
PKG = ROOT / "custom_components" / "water_levels"
WORKFLOWS = ROOT / ".github" / "workflows"
PLATFORMS = ["sensor", "binary_sensor", "number"]

# Every rule of the Home Assistant quality scale, by tier
# https://developers.home-assistant.io/docs/core/integration-quality-scale/rules
TIERS: dict[str, set[str]] = {
    "bronze": {
        "action-setup",
        "appropriate-polling",
        "brands",
        "common-modules",
        "config-flow-test-coverage",
        "config-flow",
        "dependency-transparency",
        "docs-actions",
        "docs-conditions",
        "docs-high-level-description",
        "docs-installation-instructions",
        "docs-removal-instructions",
        "docs-triggers",
        "entity-event-setup",
        "entity-unique-id",
        "has-entity-name",
        "runtime-data",
        "test-before-configure",
        "test-before-setup",
        "unique-config-entry",
    },
    "silver": {
        "action-exceptions",
        "config-entry-unloading",
        "docs-configuration-parameters",
        "docs-installation-parameters",
        "entity-unavailable",
        "integration-owner",
        "log-when-unavailable",
        "parallel-updates",
        "reauthentication-flow",
        "test-coverage",
    },
    "gold": {
        "devices",
        "diagnostics",
        "discovery-update-info",
        "discovery",
        "docs-data-update",
        "docs-examples",
        "docs-known-limitations",
        "docs-supported-devices",
        "docs-supported-functions",
        "docs-troubleshooting",
        "docs-use-cases",
        "dynamic-devices",
        "entity-category",
        "entity-device-class",
        "entity-disabled-by-default",
        "entity-translations",
        "exception-translations",
        "icon-translations",
        "reconfiguration-flow",
        "repair-issues",
        "stale-devices",
    },
    "platinum": {"async-dependency", "inject-websession", "strict-typing"},
}


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _rules() -> dict[str, dict]:
    raw = yaml.safe_load((PKG / "quality_scale.yaml").read_text(encoding="utf-8"))["rules"]
    return {name: r if isinstance(r, dict) else {"status": r} for name, r in raw.items()}


def _held_tier() -> str:
    match = re.search(r"holds the (\w+) tier", (ROOT / "CLAUDE.md").read_text(encoding="utf-8"))
    assert match, "CLAUDE.md must say which quality scale tier the repo holds"
    return match.group(1).lower()


def _doc_headings(name: str) -> set[str]:
    """Headings of the README, or of a page under docs/ (``name`` like ``docs/entities.md``)."""
    text = (ROOT / name).read_text(encoding="utf-8")
    return {m.group(1).strip() for m in re.finditer(r"^#+ (.+)$", text, re.M)}


# ── Every tier ────────────────────────────────────────────────────────────────


def test_quality_scale_lists_every_rule() -> None:
    assert set(_rules()) == set().union(*TIERS.values())


def test_manifest_quality_scale_matches_the_held_tier() -> None:
    assert _load(PKG / "manifest.json")["quality_scale"] == _held_tier()


def test_manifest_has_one_to_three_categories() -> None:
    categories = _load(PKG / "manifest.json")["categories"]
    assert 1 <= len(categories) <= 3
    assert all(isinstance(c, str) and c for c in categories)


def test_held_tiers_have_no_todo() -> None:
    tiers = list(TIERS)
    held = tiers[: tiers.index(_held_tier()) + 1]
    rules = _rules()
    for tier in held:
        for rule in TIERS[tier]:
            assert rules[rule]["status"] in {"done", "exempt"}, f"{tier}: {rule}"


def test_exempt_rules_say_why() -> None:
    for name, rule in _rules().items():
        if rule["status"] == "exempt":
            assert rule.get("comment"), name


# ── Bronze ────────────────────────────────────────────────────────────────────


def test_docs_rules_name_a_readme_heading() -> None:
    text = (PKG / "quality_scale.yaml").read_text(encoding="utf-8")
    for name, rule in _rules().items():
        if not name.startswith("docs-") or rule["status"] != "done":
            continue
        # "# README: Heading" or "# docs/page.md: Heading"
        match = re.search(rf"^\s*{name}: done\s+# (README|docs/[\w-]+\.md): ([^(\n]+)", text, re.M)
        assert match, f"{name} must name its page and heading"
        page = "README.md" if match.group(1) == "README" else match.group(1)
        assert match.group(2).strip() in _doc_headings(page), name


@pytest.mark.parametrize("flow", ["config", "options"])
def test_every_flow_field_has_a_description(flow: str) -> None:
    for step_id, step in _load(PKG / "strings.json")[flow]["step"].items():
        assert set(step.get("data", {})) == set(step.get("data_description", {})), step_id


def test_every_config_flow_step_is_tested() -> None:
    tests = (ROOT / "tests" / "test_config_flow.py").read_text(encoding="utf-8")
    for step_id in _load(PKG / "strings.json")["config"]["step"]:
        # Every flow starts at the user step
        if step_id != "user":
            assert f'"{step_id}"' in tests, step_id


@pytest.mark.parametrize("platform", PLATFORMS)
def test_entities_use_the_shared_base(platform: str) -> None:
    # Home Assistant turns _attr_ class attributes into properties, so read the source
    assert "_attr_has_entity_name = True" in inspect.getsource(WaterlevelEntity)
    module = importlib.import_module(f"custom_components.water_levels.{platform}")
    entities = [
        cls
        for _, cls in inspect.getmembers(module, inspect.isclass)
        if cls.__module__ == module.__name__ and issubclass(cls, Entity)
    ]
    assert entities
    for cls in entities:
        assert issubclass(cls, WaterlevelEntity), cls.__name__


def test_requirements_are_pinned_pypi_packages() -> None:
    for requirement in _load(PKG / "manifest.json")["requirements"]:
        assert re.fullmatch(r"[A-Za-z0-9._-]+==[\w.]+", requirement), requirement


def test_brand_assets_exist() -> None:
    for name in [
        "icon.png",
        "icon@2x.png",
        "logo.png",
        "logo@2x.png",
        "dark_logo.png",
        "dark_logo@2x.png",
    ]:
        assert (PKG / "brand" / name).is_file(), name


# ── Silver ────────────────────────────────────────────────────────────────────


def test_readme_documents_every_setup_field_and_option() -> None:
    readme = (ROOT / "docs" / "configuration.md").read_text(encoding="utf-8")
    strings = _load(PKG / "strings.json")
    steps = [*strings["config"]["step"].values(), *strings["options"]["step"].values()]
    for step in steps:
        for label in step.get("data", {}).values():
            assert f"| {label} |" in readme, label


def test_every_measurement_is_in_the_sensor_table() -> None:
    entities = (ROOT / "docs" / "entities.md").read_text(encoding="utf-8")
    names = _load(PKG / "strings.json")["entity"]["sensor"]
    # One row may name several, as "Phosphorus, Phosphate"
    cells = ", ".join(re.findall(r"^\| ([^|]+) \|", entities, re.MULTILINE))
    documented = set(re.split(r", | and ", cells))
    for description in SENSOR_DESCRIPTIONS.values():
        # The three vegetation covers share a row and their last words
        if description.key.endswith("vegetation_cover"):
            continue
        assert names[description.translation_key]["name"] in documented


def test_integration_has_an_owner() -> None:
    assert _load(PKG / "manifest.json")["codeowners"]


# ── Gold ──────────────────────────────────────────────────────────────────────


def test_raised_exceptions_are_translated() -> None:
    code = "\n".join(path.read_text(encoding="utf-8") for path in PKG.rglob("*.py"))
    raised = set(re.findall(r'translation_domain=DOMAIN,\s*translation_key="(\w+)"', code))
    assert raised == set(_load(PKG / "strings.json")["exceptions"])


# ── Platinum ──────────────────────────────────────────────────────────────────


def test_mypy_is_strict_and_runs_in_ci() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    assert pyproject["tool"]["mypy"]["strict"] is True
    assert re.search(r"^\s+- run: mypy$", (WORKFLOWS / "tests.yml").read_text(), re.M)


def test_type_ignores_name_their_error() -> None:
    for path in PKG.rglob("*.py"):
        for line in path.read_text(encoding="utf-8").splitlines():
            assert not re.search(r"type: ignore(?!\[)", line), f"{path.name}: {line.strip()}"


def test_no_dependency_while_async_dependency_is_exempt() -> None:
    if _rules()["async-dependency"]["status"] == "exempt":
        assert _load(PKG / "manifest.json")["requirements"] == []


# ── HACS ──────────────────────────────────────────────────────────────────────


def test_hacs_manifest_keys() -> None:
    manifest = _load(PKG / "manifest.json")
    for key in ["domain", "name", "documentation", "issue_tracker", "codeowners", "version"]:
        assert manifest.get(key), key
    hacs = _load(ROOT / "hacs.json")
    assert hacs["name"] == manifest["name"]
    assert hacs["homeassistant"]
    # The service gains countries with no new version, so a list here would be out of date
    assert "country" not in hacs


def test_hacs_json_uses_only_keys_hacs_knows() -> None:
    # A misspelt key is ignored by HACS, so the setting silently does nothing.
    known = {
        "name",
        "content_in_root",
        "zip_release",
        "filename",
        "hide_default_branch",
        "country",
        "homeassistant",
        "persistent_directory",
        "hacs",
        "render_readme",
    }
    assert set(_load(ROOT / "hacs.json")) <= known


def test_readme_says_the_integration_is_unofficial() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "**Unofficial.**" in readme
    for source in [
        "waterlevel.ie",
        "Environment Agency",
        "SEPA",
        "PEGELONLINE",
        "IMGW-PIB",
        "Environment and Climate Change Canada",
    ]:
        assert source in readme.split("## ", 1)[0], source


def test_one_integration_in_the_repo() -> None:
    dirs = [p.name for p in (ROOT / "custom_components").iterdir() if p.is_dir()]
    assert [d for d in dirs if d != "__pycache__"] == ["water_levels"]


@pytest.mark.parametrize("workflow", ["hacs.yml", "hassfest.yml", "tests.yml"])
def test_validation_runs_on_every_pull_request(workflow: str) -> None:
    on = yaml.safe_load((WORKFLOWS / workflow).read_text(encoding="utf-8"))[True]
    assert "pull_request" in on


def test_actions_are_named_by_their_commit() -> None:
    """A tag or a branch can be moved to other code; a commit can't. Dependabot offers new ones."""
    for workflow in WORKFLOWS.glob("*.yml"):
        for line in workflow.read_text(encoding="utf-8").splitlines():
            if used := line.partition("uses: ")[2]:
                assert re.fullmatch(r"[^@]+@[0-9a-f]{40} # \S+", used), f"{workflow.name}: {used}"


def test_every_country_without_an_outline_is_in_the_overview_picture() -> None:
    """The service gives no outline of these; `scripts/draw_country_map.py` makes them."""
    drawn = _load(ROOT / "custom_components/water_levels/static/backdrop.json")["read_directly"]
    assert set(drawn) == {provider.source for provider in WITHOUT_AN_OUTLINE}
    assert all(outline.startswith("M") for outline in drawn.values())


def test_every_country_is_in_the_readme() -> None:
    """A country with a country entry is named, with its licence, in the docs pages."""
    supported = (ROOT / "docs" / "countries.md").read_text(encoding="utf-8")
    opening = supported.split("\n## ", 1)[0]
    attribution = (ROOT / "docs" / "attribution.md").read_text(encoding="utf-8")
    for provider in REGISTERED_COUNTRIES.values():
        assert provider.publisher in opening, provider.source
        # Supported stations has a section per country
        assert f"\n## {provider.country_name}\n" in supported, provider.source
        # Data & Attribution is a table with a row per country
        assert f"| **{provider.country_name}**" in attribution, provider.source
        assert provider.licence.split(" 2")[0] in attribution, provider.source


def test_no_binary_sensor_says_that_a_river_is_safe() -> None:
    """Home Assistant writes "Safe" for one of the safety class, unless it has words of its own."""
    texts = _load(PKG / "strings.json")
    for key in ("flood_alert", "official_warning"):
        assert set(texts["entity"]["binary_sensor"][key]["state"]) == {"on", "off"}
