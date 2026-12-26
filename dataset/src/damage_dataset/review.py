import json
import math
from pathlib import Path

from damage_dataset.labels import DAMAGE_TO_CLASS, item_ids_in

TILE_ZOOM = 21
REVIEW_SOURCE = "drawn in review"


def tile_id_of(ring: list[list[float]]) -> str:
    """The zoom 21 Web Mercator tile holding the centre of a box, named as the labelling tiles are."""
    corners = ring[:-1]
    longitude = sum(point[0] for point in corners) / len(corners)
    latitude = sum(point[1] for point in corners) / len(corners)
    tiles = 2**TILE_ZOOM
    column = int((longitude + 180) / 360 * tiles)
    row = int((1 - math.asinh(math.tan(math.radians(latitude))) / math.pi) / 2 * tiles)
    return f"{TILE_ZOOM}-{column}-{row}"


def identity(feature: dict) -> str:
    return json.dumps(feature["geometry"]["coordinates"])


def label_from_review(feature: dict) -> dict:
    """A box drawn in review mode, with the properties every label in the label file carries."""
    properties = feature["properties"]
    if properties["damage"] not in DAMAGE_TO_CLASS:
        raise ValueError(f"unknown damage class {properties['damage']!r} in review")
    if not isinstance(properties["flight"], int):
        raise TypeError(f"review box without a flight number: {properties}")
    item_ids_in(properties["imagery_url"])
    ring = feature["geometry"]["coordinates"][0]
    return {
        "type": "Feature",
        "properties": {
            "tile_id": tile_id_of(ring),
            "object_name": "road_surface_damage",
            "damage": properties["damage"],
            "output": "rotated box",
            "source": REVIEW_SOURCE,
            "marked_cells": 0,
            "imagery_url": properties["imagery_url"],
            "layer": None,
            "path": None,
            "flight": properties["flight"],
        },
        "geometry": feature["geometry"],
    }


def relabel(feature: dict, damage: str) -> dict:
    return {**feature, "properties": {**feature["properties"], "damage": damage}}


def merge_review(labels: dict, exports: list[dict]) -> dict:
    """Adds the exports' drawn boxes, drops their removed labels, sets the class of relabelled ones
    and records their reviewed flights."""
    by_identity = {identity(feature): feature for feature in labels["features"]}
    removed: set[str] = set()
    relabelled: dict[str, str] = {}
    added: dict[str, dict] = {}
    for export in exports:
        for feature in export["features"]:
            key = identity(feature)
            if feature["properties"]["review"] == "removed":
                if key not in by_identity:
                    raise ValueError(
                        f"removed label is not in the label file: {feature['properties']}"
                    )
                removed.add(key)
            elif feature["properties"]["review"] == "relabelled":
                if key not in by_identity:
                    raise ValueError(
                        f"relabelled label is not in the label file: {feature['properties']}"
                    )
                damage = feature["properties"]["damage"]
                if damage not in DAMAGE_TO_CLASS:
                    raise ValueError(f"unknown damage class {damage!r} in review")
                if relabelled.get(key, damage) != damage:
                    raise ValueError(
                        f"label relabelled to two classes: {feature['properties']}"
                    )
                relabelled[key] = damage
            elif feature["properties"]["review"] == "added":
                if key in added:
                    raise ValueError(
                        f"review box is in more than one export: {feature['properties']}"
                    )
                if key in by_identity:
                    raise ValueError(
                        f"review box is already in the label file: {feature['properties']}"
                    )
                added[key] = label_from_review(feature)
            else:
                raise ValueError(
                    f"unknown review change {feature['properties']['review']!r}"
                )
    if conflicting := removed & relabelled.keys():
        raise ValueError(f"{len(conflicting)} labels are both removed and relabelled")
    reviewed = set(labels.get("reviewed_flights", []))
    for export in exports:
        reviewed.update(export["reviewed_flights"])
    kept = [
        relabel(feature, relabelled[key])
        if (key := identity(feature)) in relabelled
        else feature
        for feature in labels["features"]
        if identity(feature) not in removed
    ]
    merged = {key: value for key, value in labels.items() if key != "features"}
    # A foreign member (RFC 7946, section 6.1), read by the review page.
    merged["reviewed_flights"] = sorted(reviewed)
    merged["features"] = kept + list(added.values())
    return merged


def merge_review_files(labels_path: Path, export_paths: list[Path]) -> None:
    labels = json.loads(labels_path.read_text())
    exports = [json.loads(path.read_text()) for path in export_paths]
    before = len(labels["features"])
    merged = merge_review(labels, exports)
    labels_path.write_text(json.dumps(merged))
    print(
        f"{labels_path}: {before} labels before, {len(merged['features'])} after, "
        f"{len(merged['reviewed_flights'])} flights reviewed"
    )
