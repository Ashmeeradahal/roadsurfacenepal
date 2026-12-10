import csv
from pathlib import Path
from urllib.parse import parse_qs, urlparse


def image_id_from_url(url: str) -> str:
    """The Mapillary image ID carried in a viewer link's pKey parameter."""
    keys = parse_qs(urlparse(url).query).get("pKey", [])
    if len(keys) != 1 or not keys[0].isdigit():
        raise ValueError(f"expected one numeric pKey in Mapillary link: {url}")
    return keys[0]


def read_image_ids(csv_path: Path) -> list[str]:
    with csv_path.open(newline="") as handle:
        return [image_id_from_url(row["url"]) for row in csv.DictReader(handle)]
