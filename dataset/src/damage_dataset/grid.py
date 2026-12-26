import math
from dataclasses import dataclass

import numpy
import shapely
from shapely.geometry import Polygon, box
from shapely.geometry.base import BaseGeometry

CHIP_PIXELS = 2048
# Neighbouring chips start half a chip apart, so an object up to half a chip long is whole in one of them.
STRIDE_SHARE = 0.5
# A clipped object is kept when at least this share of it lies inside the chip, or a part of this length and width.
MIN_INSIDE_SHARE = 0.5
MIN_INSIDE_METRES = 1.0
MIN_INSIDE_WIDTH_METRES = 0.2

Bounds = tuple[float, float, float, float]


@dataclass(frozen=True)
class ChipObject:
    category: str
    bbox: tuple[float, float, float, float]
    obb: tuple[float, ...]
    polygon: tuple[tuple[float, ...], ...]
    sources: tuple[str, ...]


def chip_size(metres_per_pixel: float) -> float:
    return metres_per_pixel * CHIP_PIXELS


def cells_touched(geometry: BaseGeometry, size: float) -> list[tuple[int, int]]:
    """Overlapping grid cells, as (column, row) counted from the map origin, that the geometry touches."""
    stride = size * STRIDE_SHARE
    xmin, ymin, xmax, ymax = geometry.bounds
    return [
        (column, row)
        for column in range(
            math.floor((xmin - size) / stride) + 1, math.floor(xmax / stride) + 1
        )
        for row in range(
            math.floor((ymin - size) / stride) + 1, math.floor(ymax / stride) + 1
        )
        if geometry.intersects(box(*cell_bounds((column, row), size)))
    ]


def cells_centred_on(line: BaseGeometry, size: float) -> list[tuple[int, int]]:
    """Grid cells whose centre lies within half a grid step of the line, so the line crosses their middle."""
    stride = size * STRIDE_SHARE
    xmin, ymin, xmax, ymax = line.bounds
    columns = numpy.arange(
        math.floor((xmin - size / 2) / stride),
        math.ceil((xmax - size / 2) / stride) + 1,
    )
    rows = numpy.arange(
        math.floor((ymin - size / 2) / stride),
        math.ceil((ymax - size / 2) / stride) + 1,
    )
    column_grid, row_grid = numpy.meshgrid(columns, rows)
    centres = shapely.points(
        column_grid.ravel() * stride + size / 2, row_grid.ravel() * stride + size / 2
    )
    near = shapely.dwithin(centres, line, stride / 2)
    return list(
        zip(
            column_grid.ravel()[near].tolist(),
            row_grid.ravel()[near].tolist(),
            strict=True,
        )
    )


def cell_bounds(cell: tuple[int, int], size: float) -> Bounds:
    xmin, ymin = (index * size * STRIDE_SHARE for index in cell)
    return (xmin, ymin, xmin + size, ymin + size)


def rotated_sides(geometry: BaseGeometry) -> tuple[float, float]:
    """Short and long side of the smallest rotated rectangle around the geometry."""
    corners = shapely.get_coordinates(shapely.oriented_envelope(geometry))
    first, second = numpy.linalg.norm(numpy.diff(corners[:3], axis=0), axis=1)
    return min(first, second), max(first, second)


def clip_to_chip(geometry: BaseGeometry, bounds: Bounds) -> BaseGeometry | None:
    inside = geometry.intersection(box(*bounds))
    if inside.is_empty or inside.area == 0:
        return None
    if inside.area >= MIN_INSIDE_SHARE * geometry.area:
        return inside
    width, length = rotated_sides(inside)
    if length >= MIN_INSIDE_METRES and width >= MIN_INSIDE_WIDTH_METRES:
        return inside
    return None


def to_pixels(
    geometry: BaseGeometry, bounds: Bounds, metres_per_pixel: float
) -> BaseGeometry:
    xmin, _, _, ymax = bounds
    return shapely.transform(
        geometry,
        lambda xy: numpy.column_stack(
            ((xy[:, 0] - xmin) / metres_per_pixel, (ymax - xy[:, 1]) / metres_per_pixel)
        ),
    )


def chip_object(
    category: str, sources: tuple[str, ...], pixel_geometry: BaseGeometry
) -> ChipObject:
    """Axis-aligned box as [x, y, width, height], rotated box as four x, y corners, and outline, in pixels."""
    xmin, ymin, xmax, ymax = pixel_geometry.bounds
    corners = shapely.oriented_envelope(pixel_geometry).exterior.coords[:4]
    parts = [
        part for part in shapely.get_parts(pixel_geometry) if isinstance(part, Polygon)
    ]
    return ChipObject(
        category=category,
        bbox=(xmin, ymin, xmax - xmin, ymax - ymin),
        obb=tuple(value for corner in corners for value in corner),
        polygon=tuple(
            tuple(shapely.get_coordinates(part.exterior)[:-1].ravel().tolist())
            for part in parts
        ),
        sources=sources,
    )
