import pytest
from shapely.geometry import box

from damage_dataset.grid import (
    cell_bounds,
    cells_touched,
    chip_object,
    clip_to_chip,
    to_pixels,
)

SIZE = 20.48


def test_object_across_a_cell_edge_touches_both_cells() -> None:
    assert cells_touched(box(20.0, 1.0, 21.0, 2.0), SIZE) == [(0, 0), (1, 0)]


def test_cells_are_counted_from_the_map_origin() -> None:
    assert cells_touched(box(41.0, 41.0, 42.0, 42.0), SIZE) == [(2, 2)]
    assert cell_bounds((2, 2), SIZE) == pytest.approx((40.96, 40.96, 61.44, 61.44))


def test_object_more_than_half_inside_is_kept() -> None:
    assert clip_to_chip(box(-0.2, 0.0, 0.6, 0.5), (0.0, 0.0, SIZE, SIZE)) is not None


def test_small_object_mostly_outside_is_dropped() -> None:
    assert clip_to_chip(box(-0.6, 0.0, 0.2, 0.5), (0.0, 0.0, SIZE, SIZE)) is None


def test_long_object_keeps_its_part_inside_a_chip() -> None:
    edge_break = box(-40.0, 0.0, 22.0, 1.0)
    inside = clip_to_chip(edge_break, (0.0, 0.0, SIZE, SIZE))
    assert inside is not None
    assert inside.bounds == pytest.approx((0.0, 0.0, SIZE, 1.0))


def test_pixels_count_down_from_the_top_left_corner() -> None:
    pixels = to_pixels(box(2.0, 18.48, 4.0, 20.48), (0.0, 0.0, SIZE, SIZE), 0.02)
    assert pixels.bounds == pytest.approx((100.0, 0.0, 200.0, 100.0))


def test_chip_object_box_is_x_y_width_height() -> None:
    damage = chip_object("pothole", ("EdgeTAM",), box(100.0, 50.0, 300.0, 150.0))
    assert damage.bbox == pytest.approx((100.0, 50.0, 200.0, 100.0))
    corners = sorted(zip(damage.obb[::2], damage.obb[1::2]))
    assert [value for corner in corners for value in corner] == pytest.approx(
        [100.0, 50.0, 100.0, 150.0, 300.0, 50.0, 300.0, 150.0]
    )
