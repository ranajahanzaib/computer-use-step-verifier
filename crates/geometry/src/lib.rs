//! Deterministic screen-space geometry for StepGuard grounding checks.

/// A physical screen point expressed in integer pixels.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Point {
    pub x: i64,
    pub y: i64,
}

/// A non-empty axis-aligned physical screen rectangle.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Rect {
    pub x: i64,
    pub y: i64,
    pub width: i64,
    pub height: i64,
}

impl Rect {
    /// Reject invalid or overflowing rectangles.
    pub fn is_valid(self) -> bool {
        self.width > 0
            && self.height > 0
            && self.x.checked_add(self.width).is_some()
            && self.y.checked_add(self.height).is_some()
    }

    /// Test a half-open rectangle boundary: left/top inclusive, right/bottom exclusive.
    pub fn contains(self, point: Point) -> bool {
        if !self.is_valid() {
            return false;
        }
        let Some(right) = self.x.checked_add(self.width) else {
            return false;
        };
        let Some(bottom) = self.y.checked_add(self.height) else {
            return false;
        };
        point.x >= self.x && point.x < right && point.y >= self.y && point.y < bottom
    }

    /// Return the bounding-box intersection, or `None` when the boxes do not overlap.
    pub fn intersection(self, other: Self) -> Option<Self> {
        if !self.is_valid() || !other.is_valid() {
            return None;
        }
        let left = self.x.max(other.x);
        let top = self.y.max(other.y);
        let right = (self.x + self.width).min(other.x + other.width);
        let bottom = (self.y + self.height).min(other.y + other.height);
        (right > left && bottom > top).then_some(Self {
            x: left,
            y: top,
            width: right - left,
            height: bottom - top,
        })
    }

    /// Intersection-over-union. Invalid boxes produce `None`.
    pub fn intersection_over_union(self, other: Self) -> Option<f64> {
        let intersection = self.intersection(other)?;
        let intersection_area = (intersection.width as f64) * (intersection.height as f64);
        let area_a = (self.width as f64) * (self.height as f64);
        let area_b = (other.width as f64) * (other.height as f64);
        let union = area_a + area_b - intersection_area;
        (union > 0.0).then_some(intersection_area / union)
    }
}

/// Convert a logical pixel to a physical pixel with a positive finite scale factor.
pub fn logical_to_physical(value: i64, scale: f64) -> Option<i64> {
    if !scale.is_finite() || scale <= 0.0 {
        return None;
    }
    let scaled = (value as f64) * scale;
    if scaled < i64::MIN as f64 || scaled > i64::MAX as f64 {
        return None;
    }
    Some(scaled.round() as i64)
}

#[cfg(test)]
mod tests {
    use super::{Point, Rect, logical_to_physical};

    #[test]
    fn point_in_rectangle_uses_half_open_edges() {
        let rect = Rect {
            x: 10,
            y: 20,
            width: 4,
            height: 6,
        };
        assert!(rect.contains(Point { x: 10, y: 20 }));
        assert!(rect.contains(Point { x: 13, y: 25 }));
        assert!(!rect.contains(Point { x: 14, y: 25 }));
        assert!(!rect.contains(Point { x: 13, y: 26 }));
    }

    #[test]
    fn overlapping_rectangles_return_intersection_and_iou() {
        let a = Rect {
            x: 0,
            y: 0,
            width: 10,
            height: 10,
        };
        let b = Rect {
            x: 5,
            y: 5,
            width: 10,
            height: 10,
        };
        assert_eq!(
            a.intersection(b),
            Some(Rect {
                x: 5,
                y: 5,
                width: 5,
                height: 5
            })
        );
        assert_eq!(a.intersection_over_union(b), Some(1.0 / 7.0));
    }

    #[test]
    fn invalid_and_overflowing_rectangles_are_rejected() {
        assert!(
            !Rect {
                x: 0,
                y: 0,
                width: 0,
                height: 1
            }
            .is_valid()
        );
        assert!(
            !Rect {
                x: i64::MAX,
                y: 0,
                width: 1,
                height: 1
            }
            .is_valid()
        );
    }

    #[test]
    fn coordinate_scale_rejects_invalid_values() {
        assert_eq!(logical_to_physical(11, 2.0), Some(22));
        assert_eq!(logical_to_physical(1, f64::NAN), None);
        assert_eq!(logical_to_physical(1, -1.0), None);
    }
}
