"""OpenStreetMap road lines for placing chips without damage, read through Geofabrik's Postpass service."""

import json
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import shapely
from shapely.geometry import shape
from shapely.geometry.base import BaseGeometry

POSTPASS_URL = "https://postpass.geofabrik.de/api/interpreter"
# Chips without damage per orthophoto, as a share of its chips with damage (fAIr's default sample is 10%, counted over labelled and ring tiles).
NEGATIVE_SHARE = 0.10
# OpenStreetMap roads within this distance of a label count as the labelled road.
ROAD_DISTANCE_METRES = 15.0
# Highway values for roads that carry vehicles; paths, footways and steps are left out.
ROAD_TYPES = (
    "motorway",
    "motorway_link",
    "trunk",
    "trunk_link",
    "primary",
    "primary_link",
    "secondary",
    "secondary_link",
    "tertiary",
    "tertiary_link",
    "unclassified",
    "residential",
    "living_street",
    "service",
    "track",
)


def roads_query(bounds: tuple[float, float, float, float]) -> str:
    west, south, east, north = (float(value) for value in bounds)
    types = ", ".join(f"'{road_type}'" for road_type in ROAD_TYPES)
    return (
        "SELECT osm_id, tags->>'highway' AS highway, geom FROM postpass_line "
        f"WHERE tags->>'highway' IN ({types}) "
        f"AND geom && ST_MakeEnvelope({west}, {south}, {east}, {north}, 4326)"
    )


def fetch_roads(footprint: BaseGeometry, path: Path) -> list[BaseGeometry]:
    """Road lines in EPSG:4326 over the footprint's bounds, kept in `path` so later builds reuse them."""
    if not path.exists():
        url = f"{POSTPASS_URL}?{urlencode({'data': roads_query(footprint.bounds)})}"
        with urlopen(
            Request(url, headers={"User-Agent": "damage-dataset"}), timeout=300
        ) as response:
            content = response.read()
        # Checked before saving, so an answer that is not GeoJSON is never reused.
        if "features" not in json.loads(content):
            raise ValueError(f"Postpass answered without features: {content[:500]!r}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return [
        shape(feature["geometry"])
        for feature in json.loads(path.read_text())["features"]
    ]


def roads_near_labels(
    roads: list[BaseGeometry], labels: list[BaseGeometry], distance: float
) -> list[BaseGeometry]:
    """Roads that pass within `distance` of a label, all in one projected grid."""
    if not roads or not labels:
        return []
    _, near = shapely.STRtree(roads).query(
        labels, predicate="dwithin", distance=distance
    )
    return [roads[index] for index in sorted(set(near.tolist()))]
