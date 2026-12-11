def point_in_rect(x: int, y: int, left: int, top: int, width: int, height: int) -> bool: ...
def intersection_over_union(
    left_a: int,
    top_a: int,
    width_a: int,
    height_a: int,
    left_b: int,
    top_b: int,
    width_b: int,
    height_b: int,
) -> float | None: ...
def scale_coordinate(value: int, scale: float) -> int: ...
