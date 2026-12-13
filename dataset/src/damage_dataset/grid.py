import math
from dataclasses import dataclass

import numpy
import shapely
from shapely.geometry import box
from shapely.geometry.base import BaseGeometry

CHIP_PIXELS = 1024
# A clipped object is kept when at least this share of it, or this length in metres, lies inside the chip.
MIN_INSIDE_SHARE = 0.5
MIN_INSIDE_METRES = 1.0

Bounds = tuple[float, float, float, float]


@dataclass(frozen=True)
class ChipObject:
    category: str
    bbox: tuple[float, float, float, float]
    obb: tuple[float, ...]
    sources: tuple[str, ...]


def chip_size(metres_per_pixel: float) -> float:
    return metres_per_pixel * CHIP_PIXELS


def cells_touched(geometry: BaseGeometry, size: float) -> list[tuple[int, int]]:
    """Grid cells, as (column, row) counted from the map origin, that the geometry touches."""
    xmin, ymin, xmax, ymax = geometry.bounds
    return [
        (column, row)
        for column in range(math.floor(xmin / size), math.floor(xmax / size) + 1)
        for row in range(math.floor(ymin / size), math.floor(ymax / size) + 1)
        if geometry.intersects(box(*cell_bounds((column, row), size)))
    ]


def cell_bounds(cell: tuple[int, int], size: float) -> Bounds:
    column, row = cell
    return (column * size, row * size, (column + 1) * size, (row + 1) * size)


def clip_to_chip(geometry: BaseGeometry, bounds: Bounds) -> BaseGeometry | None:
    inside = geometry.intersection(box(*bounds))
    if inside.is_empty or inside.area == 0:
        return None
    xmin, ymin, xmax, ymax = inside.bounds
    if (
        inside.area >= MIN_INSIDE_SHARE * geometry.area
        or max(xmax - xmin, ymax - ymin) >= MIN_INSIDE_METRES
    ):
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
    """Axis-aligned box as [x, y, width, height] and rotated box as four x, y corners, in pixels."""
    xmin, ymin, xmax, ymax = pixel_geometry.bounds
    corners = shapely.oriented_envelope(pixel_geometry).exterior.coords[:4]
    return ChipObject(
        category=category,
        bbox=(xmin, ymin, xmax - xmin, ymax - ymin),
        obb=tuple(value for corner in corners for value in corner),
        sources=sources,
    )
