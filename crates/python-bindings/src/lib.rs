//! PyO3 bridge exposing deterministic geometry to the Python gateway.

use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use stepguard_geometry::{Point, Rect, logical_to_physical};

#[pyfunction]
fn point_in_rect(x: i64, y: i64, left: i64, top: i64, width: i64, height: i64) -> bool {
    Rect {
        x: left,
        y: top,
        width,
        height,
    }
    .contains(Point { x, y })
}

#[pyfunction]
#[allow(clippy::too_many_arguments)]
fn intersection_over_union(
    left_a: i64,
    top_a: i64,
    width_a: i64,
    height_a: i64,
    left_b: i64,
    top_b: i64,
    width_b: i64,
    height_b: i64,
) -> PyResult<Option<f64>> {
    let first = Rect {
        x: left_a,
        y: top_a,
        width: width_a,
        height: height_a,
    };
    let second = Rect {
        x: left_b,
        y: top_b,
        width: width_b,
        height: height_b,
    };
    if !first.is_valid() || !second.is_valid() {
        return Err(PyValueError::new_err(
            "rectangles must have positive dimensions and valid bounds",
        ));
    }
    Ok(first.intersection_over_union(second))
}

#[pyfunction]
fn scale_coordinate(value: i64, scale: f64) -> PyResult<i64> {
    logical_to_physical(value, scale)
        .ok_or_else(|| PyValueError::new_err("scale must be finite, positive, and in range"))
}

#[pymodule]
fn _native(module: &Bound<'_, PyModule>) -> PyResult<()> {
    module.add_function(wrap_pyfunction!(point_in_rect, module)?)?;
    module.add_function(wrap_pyfunction!(intersection_over_union, module)?)?;
    module.add_function(wrap_pyfunction!(scale_coordinate, module)?)?;
    Ok(())
}
