import json
import math
import pickle

import pytest

from python_genshin_artifact import (
    Artifact,
    BuffInterface,
    CalculatorConfig,
    CharacterInterface,
    EnemyInterface,
    SkillInterface,
    WeaponInterface,
    gen_generate_locale_as_json,
    get_damage_analysis,
    get_transformative_damage,
)
from python_genshin_artifact.assets import Assets

calculators = pytest.mark.parametrize("calculate", [get_damage_analysis, get_transformative_damage])


def config(level=95, talent=9):
    return CalculatorConfig(
        character=CharacterInterface("Nahida", level, False, 0, talent, talent, talent),
        weapon=WeaponInterface("MagicGuide", 90, False, 5),
        skill=SkillInterface(4),
    )


def test_high_level_reactions_use_the_actual_level():
    spread = []
    bloom = []
    for level in (90, 95, 100):
        build = config(level)
        spread.append(get_damage_analysis(build).spread.expectation)
        bloom.append(get_transformative_damage(build).bloom)
    assert 0 < spread[0] < spread[1] < spread[2]
    assert 0 < bloom[0] < bloom[1] < bloom[2]


@pytest.mark.parametrize(("level", "talent", "refine"), [(1, 0, 1), (90, 14, 5)])
def test_valid_lower_and_upper_bounds(level, talent, refine):
    build = config(level, talent)
    build.weapon = WeaponInterface("MagicGuide", level, False, refine)
    assert get_damage_analysis(build).spread.expectation > 0
    assert get_transformative_damage(build).crystallize > 0


def default_params(name, fields):
    values = {field["name"]: field["default"] for field in map(json.loads, fields)}
    return {name: values} if values else None


@pytest.mark.parametrize(("level", "talent", "constellation"), [(1, 0, 0), (100, 14, 6)])
def test_advertised_hits_at_both_talent_boundaries(level, talent, constellation):
    weapons = {
        "Sword": "DullBlade",
        "Catalyst": "MagicGuide",
        "Bow": "HuntersBow",
        "Polearm": "BeginnersProtector",
        "Claymore": "WasterGreatsword",
    }
    for name, meta in Assets().character.items():
        character = CharacterInterface(
            name, level, False, constellation, talent, talent, talent, default_params(name, meta["config"])
        )
        weapon = WeaponInterface(weapons[meta["weapon"]], 70, False, 1)
        params = default_params(name, meta["config_skill"])
        build = CalculatorConfig(character, weapon, SkillInterface(0))
        assert get_transformative_damage(build).bloom > 0, name
        for group in ("skill_map1", "skill_map2", "skill_map3"):
            for hit in meta[group]:
                build.skill = SkillInterface(hit["index"], params)
                result = get_damage_analysis(build)
                assert math.isfinite(result.normal.expectation), (name, group, hit)


@calculators
@pytest.mark.parametrize(
    ("part", "field", "value"),
    [
        ("character", "level", 0),
        ("character", "level", 101),
        ("character", "constellation", -1),
        ("character", "constellation", 7),
        ("character", "skill1", 15),
        ("character", "skill2", 15),
        ("character", "skill3", 15),
        ("weapon", "level", 0),
        ("weapon", "level", 91),
        ("weapon", "refine", 0),
        ("weapon", "refine", 6),
    ],
)
def test_invalid_build_is_rejected_at_call_time_and_recovery_is_possible(calculate, part, field, value):
    build = config()
    original = getattr(build, part)
    changed = getattr(build, part)
    setattr(changed, field, value)
    setattr(build, part, changed)
    with pytest.raises(ValueError, match=rf"{part}\.{field}"):
        calculate(build)
    setattr(build, part, original)
    assert calculate(build) is not None


def test_skill_must_be_listed_for_the_selected_character():
    build = config()
    build.character = CharacterInterface("Keqing", 95, False, 0, 9, 9, 9)
    build.weapon = WeaponInterface("DullBlade", 70, False, 1)
    for index in (17, 10000):
        build.skill = SkillInterface(index)
        with pytest.raises(ValueError, match=r"skill\.index"):
            get_damage_analysis(build)
        assert get_transformative_damage(build).overload > 0
    build.skill = SkillInterface(18)
    assert get_damage_analysis(build).aggravate.expectation > 0


def test_configs_must_belong_to_the_target_and_use_known_options():
    build = config()
    build.character = CharacterInterface("Diona", 95, False, 0, 9, 9, 9)
    build.weapon = WeaponInterface("FadingTwilight", 90, False, 1, {"FadingTwilight": {"state": 3}})
    with pytest.raises(ValueError, match="FadingTwilight.state"):
        get_damage_analysis(build)
    build.weapon = WeaponInterface("FadingTwilight", 90, False, 1, {"FadingTwilight": {"state": 2}})
    build.skill = SkillInterface(0, {"Diluc": {"pyro": True}})
    with pytest.raises(ValueError, match="Diona"):
        get_damage_analysis(build)
    build.skill = SkillInterface(0, {"Diona": {"hold": 1}})
    assert get_damage_analysis(build).normal.expectation > 0


@calculators
def test_buff_levels_are_one_based(calculate):
    build = config()
    for level in (0, 16):
        build.buffs = [BuffInterface("BennettQ", {"BennettQ": {"skill3": level, "base_atk": 700, "c1": True}})]
        with pytest.raises(ValueError, match="BennettQ.skill3"):
            calculate(build)
    build.buffs = [BuffInterface("BennettQ", {"BennettQ": {"skill3": 1, "base_atk": 700, "c1": True}})]
    assert calculate(build) is not None


@calculators
def test_invalid_effects_do_not_enter_the_engine(calculate):
    build = config()
    build.buffs = [BuffInterface("FracturedHalo")]
    with pytest.raises(ValueError, match="FracturedHalo"):
        calculate(build)
    build.buffs = []
    build.artifact_config = {"config_berserker": "bad config"}
    with pytest.raises(ValueError, match="artifact_config"):
        calculate(build)


@calculators
def test_invalid_artifact_and_enemy_stats(calculate):
    build = config()
    build.artifacts = [Artifact("DeepwoodMemories", "Flower", 20, 5, [], ("HPFixed", math.nan), 1)]
    with pytest.raises(ValueError, match="main_stat"):
        calculate(build)
    build.artifacts = []
    build.enemy = EnemyInterface(100, math.inf, *([0.1] * 7))
    with pytest.raises(ValueError, match="resistances"):
        calculate(build)
    build.enemy = EnemyInterface(2**31, *([0.1] * 8))
    with pytest.raises(ValueError, match="enemy.level"):
        calculate(build)


def test_neuvillette_bonus_has_a_zero_floor_and_defaults_to_full_health():
    def expected(hp):
        build = config()
        params = None if hp is None else {"Neuvillette": {"current_hp": hp}}
        build.character = CharacterInterface("Neuvillette", 95, False, 0, 9, 9, 9, params)
        build.skill = SkillInterface(0)
        return get_damage_analysis(build).normal.expectation

    assert 0 < expected(1) == expected(29) == expected(30) < expected(31)
    assert expected(None) == expected(100)
    with pytest.raises(ValueError, match="current_hp"):
        expected(0)


def test_bad_damage_result_state_preserves_the_previous_value():
    result = get_damage_analysis(config()).normal
    before = result.expectation
    with pytest.raises(ValueError):
        result.__setstate__(b"")
    assert pickle.loads(pickle.dumps(result)).expectation == before


def test_unsupported_locale_is_rejected_without_breaking_metadata_access():
    with pytest.raises(ValueError, match="locale"):
        gen_generate_locale_as_json("unsupported")
    assert gen_generate_locale_as_json("chs") == gen_generate_locale_as_json("zh-cn")
