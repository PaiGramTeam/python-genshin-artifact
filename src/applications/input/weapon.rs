use anyhow::anyhow;

use pyo3::prelude::*;
use pyo3::types::{PyDict, PyString};
use pythonize::depythonize;

use mona::weapon::{WeaponConfig, WeaponName};
use mona_wasm::applications::common::WeaponInterface as MonaWeaponInterface;

#[pyclass(from_py_object, name = "WeaponInterface")]
#[derive(Clone)]
pub struct PyWeaponInterface {
    #[pyo3(get, set)]
    pub name: Py<PyString>,
    #[pyo3(get, set)]
    pub level: i32,
    #[pyo3(get, set)]
    pub ascend: bool,
    #[pyo3(get, set)]
    pub refine: i32,
    #[pyo3(get, set)]
    pub params: Option<Py<PyDict>>,
}

#[pymethods]
impl PyWeaponInterface {
    #[new]
    #[pyo3(signature = (name, level, ascend, refine, params=None))]
    pub fn py_new(
        name: Py<PyString>,
        level: i32,
        ascend: bool,
        refine: i32,
        params: Option<Py<PyDict>>,
    ) -> PyResult<Self> {
        Ok(Self {
            name,
            level,
            ascend,
            refine,
            params,
        })
    }

    pub fn __repr__(&self, py: Python) -> PyResult<String> {
        let name = self.name.bind(py).to_str()?;
        let params_repr = match &self.params {
            Some(params) => params.bind(py).repr()?.to_str()?.to_string(),
            None => "None".to_string(),
        };

        Ok(format!(
            "WeaponInterface(name='{}', level={}, ascend={}, refine={}, params={})",
            name, self.level, self.ascend, self.refine, params_repr
        ))
    }

    #[getter]
    pub fn __dict__<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let dict = PyDict::new(py);
        dict.set_item("name", self.name.bind(py))?;
        dict.set_item("level", self.level)?;
        dict.set_item("ascend", self.ascend)?;
        dict.set_item("refine", self.refine)?;
        if let Some(params) = &self.params {
            dict.set_item("params", params.bind(py))?;
        } else {
            dict.set_item("params", py.None())?;
        }
        Ok(dict)
    }
}

impl TryInto<MonaWeaponInterface> for PyWeaponInterface {
    type Error = anyhow::Error;

    fn try_into(self) -> Result<MonaWeaponInterface, Self::Error> {
        let name: WeaponName = Python::attach(|py| {
            let _string: &Bound<'_, PyString> = self.name.bind(py);
            depythonize(_string).map_err(|err| {
                let serialized_data = format!("{:?}", _string);
                anyhow!(
                    "Failed to deserialize name into mona::weapon::WeaponName: {}. Serialized data: \n{}",
                    err,
                    serialized_data
                )
            })
        })?;

        let params: WeaponConfig = if let Some(value) = self.params {
            Python::attach(|py| {
                let _dict: &Bound<'_, PyDict> = value.bind(py);
                depythonize(_dict).map_err(|err| {
                    let serialized_data = format!("{:?}", _dict);
                    anyhow!(
                        "Failed to deserialize params into mona::weapon::WeaponConfig: {}. Serialized data: \n{}",
                        err,
                        serialized_data
                    )
                })
            })?
        } else {
            WeaponConfig::NoConfig
        };
        Ok(MonaWeaponInterface {
            name,
            level: self.level,
            ascend: self.ascend,
            refine: self.refine,
            params,
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_weapon_interface() {
        Python::initialize();
        Python::attach(|py| {
            let effect = PyDict::new(py);
            effect.set_item("be50_rate", 1.0).unwrap();
            let params = PyDict::new(py);
            params.set_item("StaffOfHoma", effect).unwrap();
            let weapon: MonaWeaponInterface = PyWeaponInterface {
                name: PyString::new(py, "StaffOfHoma").unbind(),
                level: 90,
                ascend: true,
                refine: 5,
                params: Some(params.unbind()),
            }
            .try_into()
            .unwrap();

            assert_eq!(weapon.name, WeaponName::StaffOfHoma);
            assert_eq!(weapon.level, 90);
            assert!(weapon.ascend);
            assert_eq!(weapon.refine, 5);
            let WeaponConfig::StaffOfHoma { be50_rate } = weapon.params else {
                panic!("Expected StaffOfHoma parameters");
            };
            assert_eq!(be50_rate, 1.0);
        });
    }
}
