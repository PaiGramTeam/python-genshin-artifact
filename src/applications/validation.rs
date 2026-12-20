use anyhow::{ensure, Result};
use mona::artifacts::Artifact;
use mona::buffs::{buff_name::BuffName, BuffConfig};
use mona::character::{skill_config::CharacterSkillConfig, CharacterConfig, CharacterName};
use mona::common::item_config_type::{ItemConfig, ItemConfigType};
use mona::damage::level_coefficient::{CRYSTALLIZE_BASE, LEVEL_MULTIPLIER};
use mona::enemies::Enemy;
use mona::weapon::WeaponConfig;
use mona_wasm::applications::common::{
    BuffInterface, CharacterInterface, SkillInterface, WeaponInterface,
};
use serde::Serialize;

pub(super) fn character(c: &CharacterInterface) -> Result<()> {
    let max_level = LEVEL_MULTIPLIER.len().min(CRYSTALLIZE_BASE.len());
    ensure!(
        (1..=max_level).contains(&c.level),
        "character.level must be in 1..={max_level}, got {}",
        c.level
    );
    ensure!(
        (0..=6).contains(&c.constellation),
        "character.constellation must be in 0..=6, got {}",
        c.constellation
    );
    // Mona uses zero-based offsets into 15-entry talent tables.
    for (slot, level) in [c.skill1, c.skill2, c.skill3].into_iter().enumerate() {
        ensure!(
            level < 15,
            "character.skill{} must be in 0..=14, got {level}",
            slot + 1
        );
    }
    if !matches!(c.params, CharacterConfig::NoConfig) {
        parameters(&c.name.to_string(), &c.params, c.name.get_config_data())?;
    }

    Ok(())
}

pub(super) fn weapon(w: &WeaponInterface) -> Result<()> {
    // Weapon substats have their own level table, independent of reaction levels.
    ensure!(
        (1..=90).contains(&w.level),
        "weapon.level must be in 1..=90, got {}",
        w.level
    );
    ensure!(
        (1..=5).contains(&w.refine),
        "weapon.refine must be in 1..=5, got {}",
        w.refine
    );
    if !matches!(w.params, WeaponConfig::NoConfig) {
        parameters(&w.name.to_string(), &w.params, w.name.get_config_data())?;
    }
    Ok(())
}

pub(super) fn skill(name: CharacterName, skill: &SkillInterface) -> Result<()> {
    let map = name.get_skill_map();
    let valid = [map.skill1, map.skill2, map.skill3]
        .into_iter()
        .flatten()
        .flatten()
        .any(|entry| entry.index == skill.index);
    ensure!(
        valid,
        "skill.index {} is not listed for {name}",
        skill.index
    );
    if !matches!(skill.config, CharacterSkillConfig::NoConfig) {
        parameters(&name.to_string(), &skill.config, name.get_config_skill())?;
    }
    Ok(())
}

pub(super) fn buff(buff: &BuffInterface) -> Result<()> {
    if matches!(buff.config, BuffConfig::NoConfig) {
        // These effects require explicit parameters even when the other effects have defaults.
        ensure!(
            !matches!(
                buff.name,
                BuffName::FracturedHalo | BuffName::SymphonistOfScents
            ),
            "{} requires a buff config",
            buff.name
        );
        return Ok(());
    }
    parameters(&buff.name.to_string(), &buff.config, buff.name.get_config())
}

// Check the deserialized variant and its declared bounds, including one-based buff talents.
fn parameters(owner: &str, config: &impl Serialize, fields: Option<&[ItemConfig]>) -> Result<()> {
    let tagged = serde_json::to_value(config)?;
    if let Some(tag) = tagged.as_str() {
        ensure!(tag == owner, "Expected parameters for {owner}, got {tag}");
        return Ok(());
    }
    let values = tagged
        .get(owner)
        .ok_or_else(|| anyhow::anyhow!("Expected parameters for {owner}"))?;
    for field in fields.unwrap_or_default() {
        let Some(value) = values.get(field.name) else {
            continue;
        };
        ensure!(!value.is_null(), "{owner}.{} must be finite", field.name);
        let (min, max) = match field.config {
            ItemConfigType::Int { min, max, .. } | ItemConfigType::IntInput { min, max, .. } => {
                (min as f64, max as f64)
            }
            ItemConfigType::Float { min, max, .. } => (min, max),
            ItemConfigType::Option { options, .. } => (0.0, options.matches(',').count() as f64),
            _ => continue,
        };
        if let Some(number) = value.as_f64() {
            ensure!(
                (min..=max).contains(&number),
                "{owner}.{} must be in {min}..={max}, got {number}",
                field.name
            );
        }
    }
    Ok(())
}

pub(super) fn artifact(item: &Artifact) -> Result<()> {
    ensure!(
        (1..=5).contains(&item.star),
        "artifact.star must be in 1..=5, got {}",
        item.star
    );
    ensure!(
        (0..=20).contains(&item.level),
        "artifact.level must be in 0..=20, got {}",
        item.level
    );
    ensure!(
        item.main_stat.1.is_finite(),
        "artifact.main_stat must be finite"
    );
    ensure!(
        item.sub_stats.iter().all(|(_, v)| v.is_finite()),
        "artifact.sub_stats must be finite"
    );
    Ok(())
}

pub(super) fn enemy(enemy: &Enemy) -> Result<()> {
    ensure!(
        enemy.level > 0,
        "enemy.level must be positive, got {}",
        enemy.level
    );
    ensure!(
        [
            enemy.electro_res,
            enemy.pyro_res,
            enemy.hydro_res,
            enemy.cryo_res,
            enemy.geo_res,
            enemy.anemo_res,
            enemy.dendro_res,
            enemy.physical_res
        ]
        .into_iter()
        .all(f64::is_finite),
        "Enemy resistances must be finite"
    );
    Ok(())
}
