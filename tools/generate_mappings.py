"""Build the offline Enka tables from a pinned asset revision and the installed Mona extension."""

from __future__ import annotations

import argparse
import json
import logging
import re
import subprocess
from collections import defaultdict
from pathlib import Path
from urllib.request import urlopen

from python_genshin_artifact.assets import Assets

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "python_genshin_artifact/enka/assets/mappings.json"
ENKA_REVISION = "74f231146585064d61fa2de1227e3d525069abd6"
ELEMENTS = {
    "Wind": "Anemo",
    "Ice": "Cryo",
    "Fire": "Pyro",
    "Water": "Hydro",
    "Rock": "Geo",
    "Electric": "Electro",
    "Grass": "Dendro",
}
WEAPON_TYPES = {11: "Sword", 12: "Claymore", 13: "Polearm", 14: "Catalyst", 15: "Bow"}
SLOTS = {"flower": 4, "feather": 2, "sand": 5, "goblet": 1, "head": 3}
FORMS = {10000005: "Aether", 10000007: "Aether", 10000117: "Manekina", 10000118: "Manekina"}
# A trial avatar duplicates Ineffa's combat metadata. Prune's rarity differs between the two sources.
CHARACTER_IDS = {"Ineffa": 10000116, "Prune": 10000132}
# Both alignments share the same passive. Only the 9% ATK quest blade uses Mona's stat curve.
WEAPON_IDS = {"SwordOfNarzissenkreuz": {11428, 11429}, "PrizedIsshinBlade": {11419}}
log = logging.getLogger(__name__)


class Enka:
    def __init__(self, folder: Path | None):
        self.folder = folder

    def read(self, part: str) -> dict:
        if self.folder:
            return json.loads((self.folder / f"{part}.json").read_bytes())
        base = f"https://raw.githubusercontent.com/PaiGramTeam/EnkaNetwork.py/{ENKA_REVISION}"
        with urlopen(f"{base}/enkanetwork/assets/{part}.json", timeout=30) as response:
            return json.load(response)

    def localized(self, kind: str):
        names = self.read(f"langs/{kind}")
        for key, row in self.read(f"data/{kind}").items():
            title = names[str(row["nameTextMapHash"])]["CHS"]
            if title:
                yield key, title, row


def unique(description: str, candidates: set):
    if len(candidates) != 1:
        raise ValueError(f"{description}: expected one match, got {sorted(candidates)}")
    return next(iter(candidates))


def register(result: dict, key: str, value):
    if key in result:
        raise ValueError(f"Conflicting definitions for {key}: {result[key]} and {value}")
    result[key] = value


def character_record(name: str, avatar: dict, skills: dict, constellations: dict) -> dict:
    order = avatar["skills"]
    if len(order) != 3 or len(set(order)) != 3:
        raise ValueError(f"{name}: invalid combat skill order {order}")
    return {
        "name": name,
        "Element": avatar["costElemType"],
        "SkillOrder": order,
        "ProudMap": {str(i): skills[str(i)]["proudSkillGroupId"] for i in order},
        "Consts": [constellations[str(i)]["icon"] for i in avatar["talents"]],
    }


def characters(source: Enka, mona: Assets) -> dict:
    skills = source.read("data/skills")
    constellations = source.read("data/constellations")
    by_name = defaultdict(set)
    forms = defaultdict(list)
    avatars = {}
    for key, title, row in source.localized("characters"):
        avatars[key] = row
        avatar, _, depot = key.partition("-")
        element = row["costElemType"]
        if depot and int(avatar) in FORMS and element:
            forms[FORMS[int(avatar)] + ELEMENTS[element]].append(key)
        elif not depot and row["skills"]:
            by_name[title, ELEMENTS[element]].add(key)

    result = {}
    for name, meta in mona.character.items():
        if name in forms:
            keys = forms.pop(name)
            expected = {avatar for avatar, prefix in FORMS.items() if name.startswith(prefix)}
            if {int(key.split("-")[0]) for key in keys} != expected:
                raise ValueError(f"{name}: incomplete elemental forms {keys}")
        else:
            title = mona.locale["zh-cn"][meta["name_locale"]]
            options = by_name[title, meta["element"]]
            if name in CHARACTER_IDS:
                options = options & {str(CHARACTER_IDS[name])}
            key = unique(f"Character {name} ({title})", options)
            rarity = {"QUALITY_ORANGE": 5, "QUALITY_ORANGE_SP": 5, "QUALITY_PURPLE": 4}[avatars[key]["qualityType"]]
            if meta["star"] != rarity and name != "Prune":
                raise ValueError(f"{name}: rarity mismatch ({meta['star']} vs {rarity})")
            keys = [key]
        for key in keys:
            register(result, key, character_record(name, avatars[key], skills, constellations))
    if forms:
        raise ValueError(f"Missing Mona forms: {sorted(forms)}")
    return result


def weapons(source: Enka, mona: Assets) -> dict:
    by_name = defaultdict(set)
    for key, title, row in source.localized("weapons"):
        by_name[title, WEAPON_TYPES.get(int(key) // 1000), row["rankLevel"]].add(int(key))

    result = {}
    for name, meta in mona.weapon.items():
        title = mona.locale["zh-cn"][meta["name_index"]]
        options = by_name[title, meta["t"], meta["star"]]
        if name == "PrizedIsshinBlade":
            options = options - {11420, 11421}
        if name not in WEAPON_IDS:
            unique(f"Weapon {name} ({title})", options)
        elif options != WEAPON_IDS[name]:
            raise ValueError(f"Unexpected variants for {name}: {sorted(options)}")
        for item_id in options:
            register(result, str(item_id), name)
    return result


def artifacts(source: Enka, mona: Assets) -> dict:
    pieces = defaultdict(set)
    for _, title, row in source.localized("artifacts"):
        match = re.fullmatch(r"UI_RelicIcon_(\d+)_(\d)", row["icon"])
        if match:
            pieces[int(match[2]), title].add(match[1])

    # Both effect tiers share the same five-digit set ID. Mona's internal_id can be unrelated.
    by_title = defaultdict(set)
    for affix, title, _ in source.localized("artifact_sets"):
        match = re.fullmatch(r"2(\d{5})[01]", affix)
        if match:
            by_title[title].add(match[1])

    result = {}
    locale = mona.locale["zh-cn"]
    for name, meta in mona.artifact.items():
        title = locale[meta["name_locale"]]
        candidates = by_title[title].copy()
        for part, slot in SLOTS.items():
            if meta[part] is not None:
                candidates &= pieces[slot, locale[meta[part]]]
        register(result, unique(f"Artifact {name} ({title})", candidates), name)
    return result


def render(source: Enka) -> str:
    mona = Assets()
    revision = subprocess.check_output(
        ["git", "-C", str(ROOT / "genshin_artifact"), "rev-parse", "HEAD"], text=True
    ).strip()
    tables = {
        "characters": characters(source, mona),
        "weapons": weapons(source, mona),
        "artifacts": artifacts(source, mona),
    }
    lines = ["{", f'  "mona": "{revision}",', f'  "enka": "{ENKA_REVISION}",']
    for kind, data in tables.items():
        log.info("Mapped %d %s", len(data), kind)
        lines.append(f'  "{kind}": {{')
        lines.append(",\n".join(f'    "{key}": {json.dumps(data[key], sort_keys=True)}' for key in sorted(data)))
        lines.append("  },")
    lines[-1] = "  }"
    return "\n".join([*lines, "}", ""])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, help="Read a local Enka assets directory instead of downloading it")
    parser.add_argument("--check", action="store_true", help="Fail if the packaged mappings need an update")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    try:
        text = render(Enka(args.assets))
        if args.check:
            if OUTPUT.read_text(encoding="utf-8") != text:
                parser.error("Stale Enka mappings. Rebuild the extension and regenerate the tables.")
        else:
            OUTPUT.write_bytes(text.encode("utf-8"))
    except (ValueError, KeyError, OSError, subprocess.CalledProcessError) as exc:
        log.error("Mapping generation failed: %s", exc)
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
