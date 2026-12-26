import pytest
from shapely.geometry import LineString, MultiPolygon, Polygon, box

from damage_dataset.grid import (
    cell_bounds,
    cells_centred_on,
    cells_touched,
    chip_object,
    clip_to_chip,
    to_pixels,
)

SIZE = 20.48


def test_object_touches_every_overlapping_cell_around_it() -> None:
    assert cells_touched(box(11.0, 11.0, 12.0, 12.0), SIZE) == [
        (0, 0),
        (0, 1),
        (1, 0),
        (1, 1),
    ]


def test_cells_centred_on_a_line_follow_it_and_no_further() -> None:
    # Cell centres sit at multiples of 10.24 m plus 10.24 m; only row 0 lies within 5.12 m of y = 15.
    line = LineString([(0.0, 15.0), (60.0, 15.0)])
    assert cells_centred_on(line, SIZE) == [(column, 0) for column in range(-1, 6)]


def test_object_up_to_half_a_chip_long_is_whole_in_one_cell() -> None:
    for start in (0.0, 5.0, 10.3, 15.0, 20.4):
        damage = box(start, start, start + SIZE / 2, start + SIZE / 2)
        cells = cells_touched(damage, SIZE)
        assert any(box(*cell_bounds(cell, SIZE)).covers(damage) for cell in cells)


def test_cells_are_counted_from_the_map_origin() -> None:
    assert cell_bounds((4, 4), SIZE) == pytest.approx((40.96, 40.96, 61.44, 61.44))
    assert cell_bounds((5, 4), SIZE) == pytest.approx((51.2, 40.96, 71.68, 61.44))


def test_object_more_than_half_inside_is_kept() -> None:
    assert clip_to_chip(box(-0.2, 0.0, 0.6, 0.5), (0.0, 0.0, SIZE, SIZE)) is not None


def test_small_object_mostly_outside_is_dropped() -> None:
    assert clip_to_chip(box(-0.6, 0.0, 0.2, 0.5), (0.0, 0.0, SIZE, SIZE)) is None


def test_long_object_keeps_its_part_inside_a_chip() -> None:
    edge_break = box(-40.0, 0.0, 22.0, 1.0)
    inside = clip_to_chip(edge_break, (0.0, 0.0, SIZE, SIZE))
    assert inside is not None
    assert inside.bounds == pytest.approx((0.0, 0.0, SIZE, 1.0))


def test_thin_sliver_of_a_long_object_is_dropped() -> None:
    edge_break = box(0.0, -2.0, 15.0, 0.1)
    assert clip_to_chip(edge_break, (0.0, 0.0, SIZE, SIZE)) is None


def test_thin_diagonal_sliver_is_dropped() -> None:
    diagonal = Polygon([(-10, 12), (12, -10), (12.1, -9.9), (-9.9, 12.1)])
    assert clip_to_chip(diagonal, (0.0, 0.0, 20.0, 1.5)) is None


def test_object_in_two_parts_keeps_both_outlines() -> None:
    parts = MultiPolygon([box(0, 0, 10, 10), box(20, 0, 30, 10)])
    damage = chip_object("edgebreak", ("drawn by hand",), parts)
    assert len(damage.polygon) == 2
    assert damage.bbox == pytest.approx((0.0, 0.0, 30.0, 10.0))


def test_outline_keeps_the_corners_of_a_cut_object() -> None:
    cut_box = Polygon([(0, 10), (10, 0), (30, 20), (20, 30), (0, 20)])
    damage = chip_object("pothole", ("drawn by hand",), cut_box)
    assert len(damage.polygon) == 1
    outline = damage.polygon[0]
    assert set(zip(outline[::2], outline[1::2])) == set(cut_box.exterior.coords)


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
