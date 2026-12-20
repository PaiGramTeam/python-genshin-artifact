from __future__ import annotations

import re

from python_genshin_artifact import Artifact, CharacterInterface, WeaponInterface
from python_genshin_artifact.enka.artifacts import artifacts_name_map, equip_type_map
from python_genshin_artifact.enka.assets import assets
from python_genshin_artifact.enka.fight import fight_map, to_float
from python_genshin_artifact.enka.weapon import weapon_name_map
from python_genshin_artifact.error import EnkaParseException


def is_ascend(level: int, promote_level: int) -> bool:
    if level < 20:
        return False
    if level < 40:
        return promote_level >= 1
    return promote_level >= level // 10 - 2


def _talents(info: dict, avatar: dict) -> list[int]:
    levels = avatar["skillLevelMap"]
    bonuses = avatar.get("proudSkillExtraLevelMap")
    values = []
    for skill in info["SkillOrder"]:
        key = str(skill)
        if key not in levels:
            raise EnkaParseException(f"Missing skill {skill} for {info['name']}")
        group = str(info["ProudMap"][key])
        values.append(levels[key] - 1 + (bonuses or {}).get(group, 0))

    # Older Enka payloads omit the explicit skill bonuses.
    if bonuses is None:
        for icon in info["Consts"][: len(avatar.get("talentIdList", []))]:
            if icon.startswith("UI_Talent_U_") and icon.endswith(("01", "02")):
                values[int(icon[-1])] += 3
    if not all(0 <= value < 15 for value in values):
        raise EnkaParseException(f"Invalid talent levels for {info['name']}")
    return values


def enka_parser(data: dict, avatar_id: int) -> tuple[CharacterInterface, WeaponInterface, list[Artifact]]:
    avatar = next((row for row in data["avatarInfoList"] if row["avatarId"] == avatar_id), None)
    if avatar is None:
        raise EnkaParseException(f"Missing avatarId={avatar_id}")
    depot = avatar.get("skillDepotId")
    info = assets.get_character(avatar_id, depot)
    if info is None:
        raise EnkaParseException(f"Unknown avatarId={avatar_id}, skillDepotId={depot}")
    props = avatar.get("propMap", {})
    level = int(props.get("4001", {}).get("ival", 0))
    promote = int(props.get("1002", {}).get("ival", 0))
    skill1, skill2, skill3 = _talents(info, avatar)
    character = CharacterInterface(
        name=info["name"],
        level=level,
        constellation=len(avatar.get("talentIdList", [])),
        ascend=is_ascend(level, promote),
        skill1=skill1,
        skill2=skill2,
        skill3=skill3,
    )
    weapon, artifacts = de_equip_list(avatar["equipList"])
    if weapon is None:
        raise EnkaParseException(f"Missing weapon for avatarId={avatar_id}")
    return character, weapon, artifacts


def de_equip_list(equip_list: list[dict]) -> tuple[WeaponInterface | None, list[Artifact]]:
    weapon: WeaponInterface | None = None
    artifacts: list[Artifact] = []
    for _equip in equip_list:
        _weapon = _equip.get("weapon")
        _reliquary = _equip.get("reliquary")
        if _reliquary:
            sub_stats: list[tuple[str, float]] = []
            _flat = _equip["flat"]
            icon = _flat.get("icon", "")
            match = re.fullmatch(r"UI_RelicIcon_(\d+)_[1-5]", icon)
            if not match:
                raise EnkaParseException(f"Invalid artifact icon: {icon}")
            artifact_id = int(match[1])
            set_name = artifacts_name_map.get(artifact_id)
            if set_name is None:
                raise EnkaParseException(f"artifact_id={artifact_id} is not found in assets")
            _level = _reliquary["level"] - 1
            _reliquary_main_stat = _flat["reliquaryMainstat"]
            _main_prop_id = _reliquary_main_stat["mainPropId"]
            stat_name = fight_map[_main_prop_id]
            stat_value = to_float(_main_prop_id, _reliquary_main_stat["statValue"])
            _main_stat = (stat_name, stat_value)
            reliquary_sub_stats = _flat.get("reliquarySubstats")
            if reliquary_sub_stats is not None:
                for _reliquary_sub_stats in reliquary_sub_stats:
                    _append_prop_id = _reliquary_sub_stats["appendPropId"]
                    stat_name = fight_map[_append_prop_id]
                    stat_value = to_float(_append_prop_id, _reliquary_sub_stats["statValue"])
                    _sub_stats = (stat_name, stat_value)
                    sub_stats.append(_sub_stats)
            slot = equip_type_map[_flat["equipType"]]
            star = _flat["rankLevel"]
            artifacts.append(
                Artifact(
                    set_name=set_name,
                    id=artifact_id,
                    level=_level,
                    main_stat=_main_stat,
                    sub_stats=sub_stats,
                    slot=slot,
                    star=star,
                )
            )
        if _weapon:
            weapon_id = _equip["itemId"]
            weapon_name = weapon_name_map.get(weapon_id)
            if weapon_name is None:
                raise EnkaParseException(f"weapon_id={weapon_id} is not found in assets")
            _level = _weapon["level"]
            affixes = _weapon.get("affixMap") or {}
            refinement_level = next(iter(affixes.values()), 0) + 1
            _promote_level = _weapon.get("promoteLevel")
            ascend = False
            if _promote_level is not None:
                ascend = is_ascend(_level, _promote_level)
            weapon = WeaponInterface(level=_level, refine=refinement_level, ascend=ascend, name=weapon_name)
    return weapon, artifacts
