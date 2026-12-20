use anyhow::Context;
use mona_generate::gen_meta::gen_locale::generate_locale_vec;
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;

#[pyfunction]
pub fn gen_generate_locale_as_json(loc: String) -> PyResult<String> {
    crate::applications::errors::guard("gen_generate_locale_as_json", move || {
        let entries = generate_locale_vec(&loc);
        if entries.is_empty() {
            return Err(PyValueError::new_err(format!("Unsupported locale: {loc}")));
        }
        Ok(serde_json::to_string_pretty(&entries).context("Failed to serialize locale")?)
    })
}
