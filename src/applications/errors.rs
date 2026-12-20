use pyo3::exceptions::{PyRuntimeError, PyValueError};
use pyo3::prelude::*;
use pyo3::pyclass;
use std::fmt;
use std::panic::{catch_unwind, UnwindSafe};
use tracing::{debug, error};

// Contain each request independently without replacing the process-wide panic hook.
pub(super) fn guard<T>(
    operation: &'static str,
    call: impl FnOnce() -> PyResult<T> + UnwindSafe,
) -> PyResult<T> {
    debug!(operation, "Calling Mona");
    catch_unwind(call).unwrap_or_else(|payload| {
        let reason = payload
            .downcast_ref::<String>()
            .map(String::as_str)
            .or_else(|| payload.downcast_ref::<&str>().copied())
            .unwrap_or("unknown panic");
        error!(operation, reason, "Mona panicked");
        Err(PyRuntimeError::new_err(format!(
            "Mona panicked during {operation}"
        )))
    })
}

#[pyclass(from_py_object, extends = PyValueError)]
#[derive(Debug, Clone)]
pub struct ValidationError {
    #[pyo3(get)]
    message: String,
}

#[pymethods]
impl ValidationError {
    #[new]
    pub fn new_err(message: String) -> Self {
        Self { message }
    }
}

impl fmt::Display for ValidationError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "ValidationError: {}", self.message)
    }
}
