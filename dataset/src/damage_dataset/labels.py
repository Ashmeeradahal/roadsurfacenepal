import json
import re
from dataclasses import dataclass
from pathlib import Path

from shapely.geometry import Polygon, shape

CLASSES = ["pothole", "edgebreak", "other"]
DAMAGE_TO_CLASS = {"potholes": "pothole", "edge_break": "edgebreak", "other": "other"}
# OpenAerialMap item ids are UUIDs, or 24 hex digits for older uploads.
ITEM_ID = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}|[0-9a-f]{24}")


@dataclass(frozen=True)
class Label:
    category: str
    geometry: Polygon
    tile_id: str
    item_ids: tuple[str, ...]
    source: str


def item_ids_in(imagery_url: str) -> tuple[str, ...]:
    """Item ids in the order the URL lists them, which is the mosaic drawing order."""
    item_ids = tuple(dict.fromkeys(ITEM_ID.findall(imagery_url)))
    if not item_ids:
        raise ValueError(f"imagery URL names no OpenAerialMap item: {imagery_url}")
    return item_ids


def label_from_feature(feature: dict) -> Label:
    properties = feature["properties"]
    damage = properties["damage"]
    if damage not in DAMAGE_TO_CLASS:
        raise ValueError(
            f"unknown damage class {damage!r} in tile {properties['tile_id']}"
        )
    geometry = shape(feature["geometry"])
    if not isinstance(geometry, Polygon) or not geometry.is_valid or geometry.area == 0:
        raise ValueError(f"invalid label geometry in tile {properties['tile_id']}")
    return Label(
        category=DAMAGE_TO_CLASS[damage],
        geometry=geometry,
        tile_id=properties["tile_id"],
        item_ids=item_ids_in(properties["imagery_url"]),
        source=properties["source"],
    )


def read_labels(path: Path) -> list[Label]:
    return [
        label_from_feature(feature)
        for feature in json.loads(path.read_text())["features"]
    ]
