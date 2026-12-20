use mona::damage::transformative_damage::TransformativeDamage as MonaTransformativeDamage;
use pyo3::prelude::*;
use pyo3::types::PyDict;

#[pyclass(from_py_object, name = "TransformativeDamage")]
#[derive(Clone)]
pub struct PyTransformativeDamage {
    #[pyo3(get, set)]
    swirl_cryo: f64,
    #[pyo3(get, set)]
    swirl_hydro: f64,
    #[pyo3(get, set)]
    swirl_pyro: f64,
    #[pyo3(get, set)]
    swirl_electro: f64,
    #[pyo3(get, set)]
    overload: f64,
    #[pyo3(get, set)]
    electro_charged: f64,
    #[pyo3(get, set)]
    shatter: f64,
    #[pyo3(get, set)]
    super_conduct: f64,
    #[pyo3(get, set)]
    bloom: f64,
    #[pyo3(get, set)]
    hyper_bloom: f64,
    #[pyo3(get, set)]
    burgeon: f64,
    #[pyo3(get, set)]
    burning: f64,
    #[pyo3(get, set)]
    crystallize: f64,
    #[pyo3(get, set)]
    moonelectro: f64,
    #[pyo3(get, set)]
    mooncrystallize: f64,
    #[pyo3(get, set)]
    direct_moonelectro: f64,
    #[pyo3(get, set)]
    direct_mooncrystallize: f64,
    #[pyo3(get, set)]
    direct_moonbloom: f64,
    #[pyo3(get, set)]
    direct_stellarconduct: f64,
    #[pyo3(get, set)]
    direct_stellarswirl: f64,
}

#[pymethods]
impl PyTransformativeDamage {
    #[new]
    fn py_new(
        swirl_cryo: f64,
        swirl_hydro: f64,
        swirl_pyro: f64,
        swirl_electro: f64,
        overload: f64,
        electro_charged: f64,
        shatter: f64,
        super_conduct: f64,
        bloom: f64,
        hyper_bloom: f64,
        burgeon: f64,
        burning: f64,
        crystallize: f64,
    ) -> PyResult<Self> {
        Ok(PyTransformativeDamage {
            swirl_cryo,
            swirl_hydro,
            swirl_pyro,
            swirl_electro,
            overload,
            electro_charged,
            shatter,
            super_conduct,
            bloom,
            hyper_bloom,
            burgeon,
            burning,
            crystallize,
            moonelectro: 0.0,
            mooncrystallize: 0.0,
            direct_moonelectro: 0.0,
            direct_mooncrystallize: 0.0,
            direct_moonbloom: 0.0,
            direct_stellarconduct: 0.0,
            direct_stellarswirl: 0.0,
        })
    }

    #[getter]
    pub fn __dict__<'py>(&self, py: Python<'py>) -> PyResult<Bound<'py, PyDict>> {
        let dict = PyDict::new(py);
        dict.set_item("swirl_cryo", self.swirl_cryo)?;
        dict.set_item("swirl_hydro", self.swirl_hydro)?;
        dict.set_item("swirl_pyro", self.swirl_pyro)?;
        dict.set_item("swirl_electro", self.swirl_electro)?;
        dict.set_item("overload", self.overload)?;
        dict.set_item("electro_charged", self.electro_charged)?;
        dict.set_item("shatter", self.shatter)?;
        dict.set_item("super_conduct", self.super_conduct)?;
        dict.set_item("bloom", self.bloom)?;
        dict.set_item("hyper_bloom", self.hyper_bloom)?;
        dict.set_item("burgeon", self.burgeon)?;
        dict.set_item("burning", self.burning)?;
        dict.set_item("crystallize", self.crystallize)?;
        dict.set_item("moonelectro", self.moonelectro)?;
        dict.set_item("mooncrystallize", self.mooncrystallize)?;
        dict.set_item("direct_moonelectro", self.direct_moonelectro)?;
        dict.set_item("direct_mooncrystallize", self.direct_mooncrystallize)?;
        dict.set_item("direct_moonbloom", self.direct_moonbloom)?;
        dict.set_item("direct_stellarconduct", self.direct_stellarconduct)?;
        dict.set_item("direct_stellarswirl", self.direct_stellarswirl)?;
        Ok(dict)
    }
}

impl From<MonaTransformativeDamage> for PyTransformativeDamage {
    fn from(damage: MonaTransformativeDamage) -> Self {
        Self {
            swirl_cryo: damage.swirl_cryo,
            swirl_hydro: damage.swirl_hydro,
            swirl_pyro: damage.swirl_pyro,
            swirl_electro: damage.swirl_electro,
            overload: damage.overload,
            electro_charged: damage.electro_charged,
            shatter: damage.shatter,
            super_conduct: damage.superconduct,
            bloom: damage.bloom,
            hyper_bloom: damage.hyperbloom,
            burgeon: damage.burgeon,
            burning: damage.burning,
            crystallize: damage.crystallize,
            moonelectro: damage.moonelectro,
            mooncrystallize: damage.mooncrystallize,
            direct_moonelectro: damage.direct_moonelectro,
            direct_mooncrystallize: damage.direct_mooncrystallize,
            direct_moonbloom: damage.direct_moonbloom,
            direct_stellarconduct: damage.direct_stellarconduct,
            direct_stellarswirl: damage.direct_stellarswirl,
        }
    }
}
