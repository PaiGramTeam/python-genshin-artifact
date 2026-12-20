import pytest

from python_genshin_artifact import CalculatorConfig, SkillInterface, get_damage_analysis, get_transformative_damage
from python_genshin_artifact.assets import Assets
from python_genshin_artifact.enka.artifacts import artifacts_name_map
from python_genshin_artifact.enka.characters import character_name, characters_map
from python_genshin_artifact.enka.enka_parser import de_equip_list, enka_parser
from python_genshin_artifact.enka.weapon import weapon_name_map
from python_genshin_artifact.error import EnkaParseException
from python_genshin_artifact.skills import skill_index


def weapon(item_id):
    return {"itemId": item_id, "weapon": {"level": 70, "promoteLevel": 4, "affixMap": {}}}


def test_all_mapped_names_are_supported_by_the_engine():
    meta = Assets()
    assert set(characters_map.values()) <= meta.character.keys()
    assert set(weapon_name_map.values()) == meta.weapon.keys()
    assert set(artifacts_name_map.values()) == meta.artifact.keys()


@pytest.mark.parametrize(
    ("avatar", "depot", "name"),
    [
        (10000093, None, "Xianyun"),
        (10000107, None, "Citlali"),
        (10000116, 11601, "Ineffa"),
        (10000005, 504, "AetherAnemo"),
        (10000007, 703, "AetherHydro"),
        (10000117, 11702, "ManekinaPyro"),
        (10000118, 11807, "ManekinaGeo"),
    ],
)
def test_character_forms(avatar, depot, name):
    assert character_name(avatar, depot) == name


@pytest.mark.parametrize("depot", [None, 501, 704])
def test_ambiguous_or_invalid_traveler_is_rejected(depot):
    with pytest.raises(EnkaParseException):
        character_name(10000005, depot)


def test_traveler_uses_skill_order_and_explicit_bonus_once():
    avatar = {
        "avatarId": 10000005,
        "skillDepotId": 504,
        "skillLevelMap": {"10068": 7, "10067": 6, "100543": 5},
        "proudSkillExtraLevelMap": {"739": 3},
        "talentIdList": [71, 72, 73],
        "propMap": {"4001": {"ival": "80"}, "1002": {"ival": "6"}},
        "equipList": [weapon(11101)],
    }
    character, sword, _ = enka_parser({"avatarInfoList": [avatar]}, 10000005)
    assert character.name == "AetherAnemo"
    assert character.ascend
    assert (character.skill1, character.skill2, character.skill3) == (4, 5, 9)
    assert sword.refine == 1


@pytest.mark.parametrize(
    ("item", "name"),
    [
        (15418, "Trawler"),
        (15503, "ElegyOfTheEnd"),
        (15430, "FlowerWreathedFeathers"),
        (15514, "AstralVulturesCrimsonPlumage"),
        (11419, "PrizedIsshinBlade"),
        (11428, "SwordOfNarzissenkreuz"),
        (11429, "SwordOfNarzissenkreuz"),
    ],
)
def test_weapon_identity(item, name):
    parsed, _ = de_equip_list([weapon(item)])
    assert parsed.name == name


@pytest.mark.parametrize("item", [11420, 11421])
def test_unsupported_weapon_does_not_use_a_similarly_named_item(item):
    with pytest.raises(EnkaParseException):
        de_equip_list([weapon(item)])


@pytest.mark.parametrize(
    "item, name", [(15009, "PrayersForIllumination"), (15041, "RealmMirrorNight"), (15042, "SpinMoonSerenade")]
)
def test_set_identity_and_stat_units(item, name):
    piece = {
        "reliquary": {"level": 5},
        "flat": {
            "icon": f"UI_RelicIcon_{item}_3",
            "equipType": "EQUIP_DRESS",
            "rankLevel": 4,
            "reliquaryMainstat": {"mainPropId": "FIGHT_PROP_HP_PERCENT", "statValue": 12.5},
            "reliquarySubstats": [{"appendPropId": "FIGHT_PROP_ATTACK", "statValue": 14}],
        },
    }
    _, (artifact,) = de_equip_list([piece])
    assert artifact.set_name == name
    assert artifact.main_stat == ("HPPercentage", 0.125)
    assert artifact.sub_stats == [("ATKFixed", 14.0)]


def test_flins_direct_lunar_damage_and_reaction_are_available():
    avatar = {
        "avatarId": 10000120,
        "skillLevelMap": {"11201": 10, "11202": 10, "11205": 10},
        "propMap": {"4001": {"ival": "90"}},
        "equipList": [weapon(13101)],
    }
    character, polearm, _ = enka_parser({"avatarInfoList": [avatar]}, 10000120)
    character.params = {"Flins": {"talent1_active": True, "full_moon": True}}
    skill = SkillInterface(index=skill_index(character.name, "Q/最终段月感电伤害"))
    config = CalculatorConfig(character=character, weapon=polearm, skill=skill)
    analysis = get_damage_analysis(config)
    result = analysis.direct_moonelectro
    assert result.critical > result.expectation > 0
    assert analysis.__dict__["direct_moonelectro"]["expectation"] == result.expectation
    assert get_transformative_damage(config).moonelectro > 0
