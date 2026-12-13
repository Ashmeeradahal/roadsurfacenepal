import json
import zipfile
from dataclasses import dataclass
from pathlib import Path
from urllib.request import Request, urlopen

from shapely import STRtree
from shapely.geometry import Point, shape

# Nepal administrative boundaries from the Survey Department of Nepal, published by OCHA on HDX (cod-ab-npl).
BOUNDARIES_URL = (
    "https://data.humdata.org/dataset/07db728a-4f0f-4e98-8eb0-8fa9df61f01c/resource/"
    "96fdfafc-7620-4abb-94f3-ffdfeee3fcfd/download/npl_admin_boundaries.geojson.zip"
)
MUNICIPALITIES = "npl_admin3.geojson"


@dataclass(frozen=True)
class Location:
    province: str
    district: str
    municipality: str


def download_boundaries(cache: Path) -> Path:
    path = cache / "npl_admin_boundaries.geojson.zip"
    if not path.exists():
        with urlopen(
            Request(BOUNDARIES_URL, headers={"User-Agent": "damage-dataset"}),
            timeout=120,
        ) as response:
            content = response.read()
        cache.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    return path


class Municipalities:
    """Province, district and municipality of a point, from the OCHA municipality boundaries."""

    def __init__(self, collection: dict) -> None:
        self.locations = [
            Location(
                province=feature["properties"]["adm1_name"],
                district=feature["properties"]["adm2_name"],
                municipality=feature["properties"]["adm3_name"],
            )
            for feature in collection["features"]
        ]
        self.tree = STRtree(
            [shape(feature["geometry"]) for feature in collection["features"]]
        )

    @classmethod
    def from_zip(cls, path: Path) -> "Municipalities":
        with zipfile.ZipFile(path) as archive:
            return cls(json.loads(archive.read(MUNICIPALITIES)))

    def location_at(self, longitude: float, latitude: float) -> Location:
        matches = self.tree.query(Point(longitude, latitude), predicate="intersects")
        if len(matches) == 0:
            raise ValueError(
                f"point {longitude}, {latitude} lies outside every municipality"
            )
        return self.locations[matches[0]]


def read_sites(flights_path: Path) -> dict[str, str]:
    """Site of each OpenAerialMap item flown in the campaign, from the flight table GeoJSON."""
    features = json.loads(flights_path.read_text())["features"]
    return {
        feature["properties"]["oam_id"]: feature["properties"]["site"]
        for feature in features
        if feature["properties"]["oam_id"]
    }
