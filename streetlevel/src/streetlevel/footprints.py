import json
from pathlib import Path

from shapely import Point, STRtree
from shapely.geometry import shape


class FlightFootprints:
    """Drone flight footprints, queried by which flights cover a point."""

    def __init__(self, feature_collection: dict) -> None:
        features = feature_collection["features"]
        self.flights = [feature["properties"]["flight"] for feature in features]
        self.tree = STRtree([shape(feature["geometry"]) for feature in features])

    @classmethod
    def from_file(cls, path: Path) -> "FlightFootprints":
        return cls(json.loads(path.read_text()))

    def flights_covering(self, longitude: float, latitude: float) -> list[int]:
        indices = self.tree.query(Point(longitude, latitude), predicate="intersects")
        return sorted(self.flights[index] for index in indices)
