"""Resolve Mona skill keys and migrate panel rules without guessing the meaning of a numeric index."""

from __future__ import annotations

import argparse
import json
import logging
from copy import deepcopy
from functools import cache
from pathlib import Path
from typing import Any

from python_genshin_artifact.assets import Assets

log = logging.getLogger(__name__)
Catalog = dict[str, dict[str, Any]]


@cache
def _current() -> Catalog:
    assets = Assets()
    labels = assets.locale["zh-cn"]
    return {
        name: {
            "title": labels[meta["name_locale"]],
            "skills": [
                [item["index"], f"{group}/{labels[item['locale_index']]}"]
                for number, group in enumerate("AEQ", start=1)
                for item in meta[f"skill_map{number}"]
            ],
        }
        for name, meta in assets.character.items()
    }


@cache
def _legacy() -> Catalog:
    return json.loads(Path(__file__).with_name("skills-1.0.15.json").read_bytes())


def _unique(values: set, description: str):
    if len(values) != 1:
        raise ValueError(f"{description}: expected one match, got {sorted(values)}")
    return next(iter(values))


def _character(catalog: Catalog, name: str) -> str:
    if name in catalog:
        return name
    return _unique({key for key, item in catalog.items() if item["title"] == name}, f"Character {name}")


def _key(catalog: Catalog, character: str, index: int) -> str:
    if type(index) is not int or index < 0:
        raise ValueError(f"{character}: invalid skill index {index!r}")
    return _unique(
        {key for i, key in catalog[character]["skills"] if i == index},
        f"{character} skill index {index}",
    )


def skill_index(character: str, key: str) -> int:
    """Look up an exact group and label, e.g. skill_index("Zhongli", "Q/技能伤害")."""
    catalog = _current()
    name = _character(catalog, character)
    matches = {i for i, label in catalog[name]["skills"] if label == key}
    index = _unique(matches, f"{name} skill {key!r}")
    # Some upstream entries share an index despite describing different hits.
    _key(catalog, name, index)
    return index


def _fill_defaults(values: dict, fields: list[str], description: str) -> None:
    params = [json.loads(field) for field in fields]
    unknown = values.keys() - {param["name"] for param in params}
    if unknown:
        raise ValueError(f"{description}: unknown settings {sorted(unknown)}")
    for param in params:
        key = param["name"]
        if key not in values:
            if "default" not in param:
                raise ValueError(f"{description}: no default for {key}")
            values[key] = param["default"]


def _migrate_settings(name: str, rule: dict) -> None:
    assets = Assets()
    meta = assets.character[name]
    # Only the infused attacks can trigger the reactions requested by these Diluc presets.
    if (
        name == "Diluc"
        and not rule.get("config_skill")
        and any(
            row.get("damage_key") in {"melt", "vaporize"} and row.get("skill_key", "").startswith("A/")
            for row in rule["skills"]
        )
    ):
        rule["config_skill"] = {"pyro": True}
    for field in ("config", "config_skill"):
        if rule.get(field):
            _fill_defaults(rule[field], meta[field], f"{name} {field}")
    for weapon, params in (rule.get("config_weapon") or {}).items():
        if weapon not in assets.weapon:
            raise ValueError(f"{name}: unknown weapon {weapon}")
        _fill_defaults(params, assets.weapon[weapon]["configs"], f"{name} {weapon}")


def migrate_rules(rules: dict, *, source: str | Path | None = None) -> dict:
    """Return a migrated copy. Bare indices require an explicit source, keyed rows are safe to refresh."""
    if isinstance(source, Path):
        origin = json.loads(source.read_bytes())
    elif source == "1.0.15":
        origin = _legacy()
    elif source in (None, "current"):
        origin = _current()
    else:
        raise ValueError(f"Unknown skill source {source!r}")
    result = deepcopy(rules)
    for title, rule in result.items():
        name = _character(origin, title)
        if name not in _current():
            raise ValueError(f"Character {name} is no longer supported")
        for row in rule["skills"]:
            if row.get("transformative_damage_key") and not row.get("damage_key"):
                continue
            if "skill_key" not in row:
                if source is None:
                    raise ValueError(f"{title}: numeric skills require a source version")
                row["skill_key"] = _key(origin, name, row["index"])
            row["index"] = skill_index(name, row["skill_key"])
        _migrate_settings(name, rule)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rules", type=Path, nargs="?")
    parser.add_argument("--source", help="Origin of bare indices: 1.0.15, current or an exported catalog path")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", "-o", type=Path, help="Write migrated JSON")
    mode.add_argument("--check", action="store_true", help="Fail on unmigrated or stale rules")
    mode.add_argument("--snapshot", type=Path, help="Export the active engine's skill catalog")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        if args.snapshot:
            if args.rules or args.source:
                parser.error("--snapshot does not take rules or a source")
            rows = [f"  {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)}" for k, v in sorted(_current().items())]
            args.snapshot.write_bytes(("{\n" + ",\n".join(rows) + "\n}\n").encode("utf-8"))
            return
        if not args.rules:
            parser.error("A rules file is required")
        original = json.loads(args.rules.read_bytes())
        source = args.source if args.source in (None, "1.0.15", "current") else Path(args.source)
        result = migrate_rules(original, source=source)
        if args.check:
            if original != result:
                parser.error("The rules require migration")
        else:
            args.output.write_bytes((json.dumps(result, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
        log.info("Resolved %d character rules", len(result))
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        log.error("Skill migration failed: %s", exc)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
