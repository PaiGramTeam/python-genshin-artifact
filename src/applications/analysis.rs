use std::panic::UnwindSafe;

use anyhow::{Context, Result};
use mona::artifacts::effect_config::{ArtifactConfigInterface, ArtifactEffectConfig};
use mona::artifacts::{Artifact, ArtifactList};
use mona::attribute::{
    Attribute, AttributeUtils, ComplicatedAttributeGraph, SimpleAttributeGraph2,
};
use mona::buffs::Buff;
use mona::character::{Character, CharacterConfig, CharacterName};
use mona::damage::DamageContext;
use mona::enemies::Enemy;
use mona::weapon::Weapon;
use mona_wasm::applications::common::{
    BuffInterface, CharacterInterface, SkillInterface, WeaponInterface,
};
use mona_wasm::CalculatorInterface;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pythonize::depythonize;
use tracing::warn;

use super::errors::guard;
use super::input::calculator::PyCalculatorConfig;
use super::input::skill::PySkillInterface;
use super::output::damage_analysis::PyDamageAnalysis;
use super::output::transformative_damage::PyTransformativeDamage;
use super::validation;

struct Calculation<A: Attribute> {
    character: Character<A>,
    weapon: Weapon<A>,
    artifacts: Vec<Artifact>,
    artifact_config: ArtifactEffectConfig,
    buffs: Vec<Box<dyn Buff<A>>>,
    enemy: Enemy,
    skill: PySkillInterface,
}

fn build_character<A: Attribute>(mut input: CharacterInterface) -> Character<A> {
    match input.name {
        CharacterName::Neuvillette => {
            // Only the passive reads this percentage. Its unsigned subtraction
            // underflows below 30%, where the bonus is zero.
            let current_hp = match input.params {
                CharacterConfig::Neuvillette { current_hp } => current_hp.max(30),
                _ => 100,
            };
            input.params = CharacterConfig::Neuvillette { current_hp };
        }
        CharacterName::Jahoda => {
            // All three damage tables subtract one from the supplied talent.
            input.skill1 += 1;
            input.skill2 += 1;
            input.skill3 += 1;
        }
        CharacterName::Illuga => {
            // Only the buff constructor uses a one-based burst level.
            let burst_index = input.skill3;
            input.skill3 += 1;
            let mut character = input.to_character();
            character.common_data.skill3 = burst_index;
            return character;
        }
        _ => {}
    }
    input.to_character()
}

impl<A: Attribute> Calculation<A> {
    fn prepare(config: PyCalculatorConfig) -> Result<Self> {
        let character = config.character.try_into()?;
        validation::character(&character)?;
        let weapon: WeaponInterface = config.weapon.try_into()?;
        validation::weapon(&weapon)?;
        let enemy: Enemy = config
            .enemy
            .map(TryInto::try_into)
            .transpose()?
            .unwrap_or_default();
        validation::enemy(&enemy)?;

        let mut artifacts = Vec::with_capacity(config.artifacts.len());
        for item in config.artifacts {
            let artifact = item.try_into()?;
            validation::artifact(&artifact)?;
            artifacts.push(artifact);
        }
        let artifact_config = if let Some(data) = config.artifact_config {
            let params: ArtifactConfigInterface = Python::attach(|py| depythonize(data.bind(py)))
                .context("Invalid artifact_config")?;
            params.to_config()
        } else {
            ArtifactEffectConfig::default()
        };
        let mut buffs = Vec::with_capacity(config.buffs.len());
        for item in config.buffs {
            let buff: BuffInterface = item.try_into()?;
            validation::buff(&buff)?;
            buffs.push(buff.to_buff());
        }

        let character = build_character(character);
        let weapon = weapon.to_weapon(&character);
        Ok(Self {
            character,
            weapon,
            artifacts,
            artifact_config,
            buffs,
            enemy,
            skill: config.skill,
        })
    }
}

fn run<T>(
    operation: &'static str,
    calculate: impl FnOnce() -> Result<T> + UnwindSafe,
) -> PyResult<T> {
    guard(operation, move || {
        calculate().map_err(|err| {
            warn!(operation, "Rejected invalid Mona input");
            PyValueError::new_err(format!("{err:#}"))
        })
    })
}

#[pyfunction]
pub fn get_damage_analysis(calculator_config: PyCalculatorConfig) -> PyResult<PyDamageAnalysis> {
    run("get_damage_analysis", move || {
        let data = Calculation::<ComplicatedAttributeGraph>::prepare(calculator_config)?;
        let skill: SkillInterface = data.skill.try_into()?;
        validation::skill(data.character.common_data.name, &skill)?;
        let result = CalculatorInterface::get_damage_analysis_internal(
            &data.character,
            &data.weapon,
            &data.buffs,
            data.artifacts.iter().collect(),
            &data.artifact_config,
            skill.index,
            &skill.config,
            &data.enemy,
            None,
        );
        Ok(result.into())
    })
}

#[pyfunction]
pub fn get_transformative_damage(
    calculator_config: PyCalculatorConfig,
) -> PyResult<PyTransformativeDamage> {
    run("get_transformative_damage", move || {
        let data = Calculation::<SimpleAttributeGraph2>::prepare(calculator_config)?;
        let artifacts: Vec<_> = data.artifacts.iter().collect();
        let attribute = AttributeUtils::create_attribute_from_big_config(
            &ArtifactList {
                artifacts: &artifacts,
            },
            &data.artifact_config,
            &data.character,
            &data.weapon,
            &data.buffs,
        );
        let context = DamageContext {
            character_common_data: &data.character.common_data,
            enemy: &data.enemy,
            attribute: &attribute,
        };
        Ok(context.transformative().into())
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use pyo3::exceptions::{PyException, PyRuntimeError};

    #[test]
    fn unwinding_engine_error_is_catchable_and_does_not_poison_the_next_request() {
        Python::initialize();
        Python::attach(|py| {
            let err = run::<()>("analysis", || panic!("engine failure")).unwrap_err();
            assert!(err.is_instance_of::<PyRuntimeError>(py));
            assert!(err.is_instance_of::<PyException>(py));
            assert_eq!(run("analysis", || Ok(42)).unwrap(), 42);
        });
    }
}
