import json
import subprocess
import sys

import pytest

from python_genshin_artifact import (
    CalculatorConfig,
    CharacterInterface,
    SkillInterface,
    WeaponInterface,
    get_damage_analysis,
)
from python_genshin_artifact.skills import migrate_rules, skill_index


def damage(name, index, weapon, *, params=None, config=None):
    character = CharacterInterface(name, 90, False, 0, 9, 9, 9, params=params)
    skill = SkillInterface(index=index, config=config)
    return get_damage_analysis(CalculatorConfig(character, WeaponInterface(weapon, 70, False, 1), skill))


@pytest.mark.parametrize(
    ("name", "weapon", "index", "key", "heal"),
    [
        ("Zhongli", "BeginnersProtector", 13, "Q/技能伤害", False),
        ("Diona", "HuntersBow", 12, "Q/领域持续伤害", False),
        ("Diona", "HuntersBow", 13, "Q/持续治疗量", True),
        ("Qiqi", "DullBlade", 17, "Q/治疗量", True),
    ],
)
def test_migrated_hits_retain_their_damage_or_healing_semantics(name, weapon, index, key, heal):
    rules = {name: {"skills": [{"index": index, "damage_key": "normal", "name": "Custom title"}]}}
    updated = migrate_rules(rules, source="1.0.15")
    row = updated[name]["skills"][0]
    assert row["name"] == "Custom title"
    assert row["skill_key"] == key
    result = damage(name, row["index"], weapon).normal
    assert result.expectation > 0
    assert result.is_heal is heal
    assert not result.is_shield
    assert rules[name]["skills"][0]["index"] == index
    assert migrate_rules(updated) == updated


def test_named_hits_can_be_refreshed_without_a_snapshot():
    rules = {"钟离": {"skills": [{"skill_key": "Q/技能伤害", "index": 13, "damage_key": "normal"}]}}
    row = migrate_rules(rules)["钟离"]["skills"][0]
    assert row["index"] == skill_index("Zhongli", "Q/技能伤害")
    assert damage("Zhongli", row["index"], "BeginnersProtector").normal.critical > 0
    shield = skill_index("钟离", "E/护盾吸收量")
    assert damage("Zhongli", shield, "BeginnersProtector").normal.is_shield


def test_preserves_transformative_reaction_and_partial_configuration():
    reaction = {"index": 0, "transformative_damage_key": "bloom", "damage_key": None}
    rules = {"芙宁娜": {"skills": [{"index": 9, "damage_key": "normal"}, reaction], "config": {"c2_overflow": 75.0}}}
    updated = migrate_rules(rules, source="1.0.15")["芙宁娜"]
    assert updated["skills"][1] == reaction
    assert updated["config"]["c2_overflow"] == 75.0
    result = damage("Furina", updated["skills"][0]["index"], "DullBlade", params={"Furina": updated["config"]})
    assert result.normal.expectation > 0


def test_infusion_is_enabled_for_normal_attack_reactions():
    rule = {"skills": [{"index": 0, "damage_key": "vaporize"}], "config_skill": None}
    updated = migrate_rules({"迪卢克": rule}, source="1.0.15")["迪卢克"]
    result = damage(
        "Diluc", updated["skills"][0]["index"], "WasterGreatsword", config={"Diluc": updated["config_skill"]}
    )
    assert result.vaporize.expectation > 0


@pytest.mark.parametrize(
    ("name", "entry", "source"),
    [
        ("Zhongli", {"index": 13}, None),
        ("Zhongli", {"index": 1234}, "1.0.15"),
        ("Zhongli", {"skill_key": "Q/missing", "index": 13}, None),
        ("Faruzan", {"index": 4}, "1.0.15"),
        ("Unknown", {"index": 1}, "current"),
    ],
)
def test_unsafe_skill_remapping_is_rejected(name, entry, source):
    with pytest.raises(ValueError):
        migrate_rules({name: {"skills": [entry]}}, source=source)


def test_cli_migrates_once_and_validates_saved_rules(tmp_path):
    original = tmp_path / "before.json"
    output = tmp_path / "after.json"
    original.write_text(json.dumps({"钟离": {"skills": [{"index": 13, "damage_key": "normal"}]}}), encoding="utf-8")
    cli = [sys.executable, "-I", "-m", "python_genshin_artifact.skills"]
    subprocess.run([*cli, original, "--source", "1.0.15", "-o", output], check=True)
    subprocess.run([*cli, output, "--check"], check=True)
    before = output.read_bytes()
    snapshot = tmp_path / "skills.json"
    subprocess.run([*cli, "--snapshot", snapshot], check=True)
    keyed = json.loads(before)
    del keyed["钟离"]["skills"][0]["skill_key"]
    assert migrate_rules(keyed, source=snapshot) == json.loads(before)
    original.write_text(json.dumps({"Faruzan": {"skills": [{"index": 4}]}}), encoding="utf-8")
    assert subprocess.run([*cli, original, "--source", "1.0.15", "-o", output], check=False).returncode != 0
    assert output.read_bytes() == before
