use anyhow::{anyhow, Context};
use std::str::FromStr;

use pyo3::prelude::*;
use pyo3::types::PyDict;
use pythonize::depythonize;

use mona::character::{CharacterConfig, CharacterName};
use mona_wasm::applications::common::CharacterInterface as MonaCharacterInterface;

#[pyclass(from_py_object, name = "CharacterInterface")]
#[derive(Clone)]
pub struct PyCharacterInterface {
    #[pyo3(get, set)]
    pub name: String,
    #[pyo3(get, set)]
    pub level: usize,
    #[pyo3(get, set)]
    pub ascend: bool,
    #[pyo3(get, set)]
    pub constellation: i32,
    #[pyo3(get, set)]
    pub skill1: usize,
    #[pyo3(get, set)]
    pub skill2: usize,
    #[pyo3(get, set)]
    pub skill3: usize,
    #[pyo3(get, set)]
    pub params: Option<Py<PyDict>>,
}

#[pymethods]
impl PyCharacterInterface {
    #[new]
    #[pyo3(signature = (name, level, ascend, constellation, skill1, skill2, skill3, params=None))]
    pub fn py_new(
        name: String,
        level: usize,
        ascend: bool,
        constellation: i32,
        skill1: usize,
        skill2: usize,
        skill3: usize,
        params: Option<Py<PyDict>>,
    ) -> PyResult<Self> {
        Ok(Self {
            name,
            level,
            ascend,
            constellation,
            skill1,
            skill2,
            skill3,
            params,
        })
    }

    pub fn __repr__(&self) -> PyResult<String> {
        let params_repr = match &self.params {
            Some(params) => format!("{:?}", params),
            None => "None".to_string(),
        };

        Ok(format!(
            "CharacterInterface(name='{}', level={}, ascend={}, constellation={}, skill1={}, skill2={}, skill3={}, params={})",
            self.name, self.level, self.ascend, self.constellation, self.skill1, self.skill2, self.skill3, params_repr
        ))
    }

    pub fn __dict__<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let dict = PyDict::new(py);

        dict.set_item("name", &self.name)?;
        dict.set_item("level", self.level)?;
        dict.set_item("ascend", self.ascend)?;
        dict.set_item("constellation", self.constellation)?;
        dict.set_item("skill1", self.skill1)?;
        dict.set_item("skill2", self.skill2)?;
        dict.set_item("skill3", self.skill3)?;

        if let Some(params) = &self.params {
            dict.set_item("params", params)?;
        } else {
            dict.set_item("params", py.None())?;
        }

        Ok(dict)
    }
}

impl TryInto<MonaCharacterInterface> for PyCharacterInterface {
    type Error = anyhow::Error;

    fn try_into(self) -> Result<MonaCharacterInterface, Self::Error> {
        let name = CharacterName::from_str(&self.name)
            .context("Failed to name params into mona::character::CharacterName")?;
        let params: CharacterConfig = if let Some(value) = self.params {
            Python::attach(|py| {
                let _dict: &Bound<'_, PyDict> = value.bind(py);
                depythonize(_dict).map_err(|err| {
                    let serialized_data = format!("{:?}", _dict);
                    anyhow!(
                        "Failed to deserialize params into mona::character::CharacterConfig: {}. Serialized data: \n{}",
                        err,
                        serialized_data
                    )
                })
            })?
        } else {
            CharacterConfig::NoConfig
        };
        Ok(MonaCharacterInterface {
            name,
            level: self.level,
            ascend: self.ascend,
            constellation: self.constellation,
            skill1: self.skill1,
            skill2: self.skill2,
            skill3: self.skill3,
            params,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use mona::attribute::{Attribute, AttributeName, ComplicatedAttributeGraph};
    use mona::character::Character;

    #[test]
    fn test_character_interface() {
        Python::initialize();
        Python::attach(|py| {
            let effect = PyDict::new(py);
            effect.set_item("le_50", true).unwrap();
            let params = PyDict::new(py);
            params.set_item("HuTao", effect).unwrap();
            let input: MonaCharacterInterface = PyCharacterInterface {
                name: "HuTao".to_string(),
                level: 90,
                ascend: false,
                constellation: 6,
                skill1: 9,
                skill2: 12,
                skill3: 12,
                params: Some(params.unbind()),
            }
            .try_into()
            .unwrap();

            assert_eq!(input.name, CharacterName::HuTao);
            assert_eq!(input.level, 90);
            assert!(!input.ascend);
            assert_eq!(input.constellation, 6);
            assert_eq!((input.skill1, input.skill2, input.skill3), (9, 12, 12));
            let character: Character<ComplicatedAttributeGraph> = input.to_character();
            let mut attribute = ComplicatedAttributeGraph::default();
            character
                .character_effect
                .unwrap()
                .change_attribute(&mut attribute);
            assert_eq!(attribute.get_value(AttributeName::BonusPyro), 0.33);
        });
    }
}
