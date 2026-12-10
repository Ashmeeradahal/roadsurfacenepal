import argparse
import json
import os
from pathlib import Path
from typing import Protocol

from streetlevel.footprints import FlightFootprints
from streetlevel.links import read_image_ids
from streetlevel.mapillary import MapillaryClient

VIEWER = "https://www.mapillary.com/app/?pKey={}&focus=photo"


class SequenceSource(Protocol):
    def sequence_of(self, image_id: str) -> str: ...

    def sequence_images(self, sequence_id: str) -> list[dict]: ...


def image_feature(image: dict, footprints: FlightFootprints) -> dict:
    longitude, latitude = image["computed_geometry"]["coordinates"]
    return {
        "type": "Feature",
        "geometry": {
            "type": "Point",
            "coordinates": [round(longitude, 6), round(latitude, 6)],
        },
        "properties": {
            "image_id": image["id"],
            "sequence_id": image["sequence"],
            "captured_at": image["captured_at"],
            "compass_angle": round(image["computed_compass_angle"], 1),
            "url": VIEWER.format(image["id"]),
            "flights": footprints.flights_covering(longitude, latitude),
        },
    }


def build_collection(
    client: SequenceSource, image_ids: list[str], footprints: FlightFootprints
) -> dict:
    sequence_ids = list(
        dict.fromkeys(client.sequence_of(image_id) for image_id in image_ids)
    )
    images = [
        image
        for sequence_id in sequence_ids
        for image in client.sequence_images(sequence_id)
    ]
    images.sort(key=lambda image: (image["sequence"], image["captured_at"]))
    return {
        "type": "FeatureCollection",
        "features": [image_feature(image, footprints) for image in images],
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Match Mapillary sequences to drone flight footprints."
    )
    parser.add_argument("--links", type=Path, default=Path("links.csv"))
    parser.add_argument("--footprints", type=Path, default=Path("../data.geojson"))
    parser.add_argument("--output", type=Path, default=Path("../streetlevel.geojson"))
    arguments = parser.parse_args()
    client = MapillaryClient(os.environ["MAPILLARY_TOKEN"])
    collection = build_collection(
        client,
        read_image_ids(arguments.links),
        FlightFootprints.from_file(arguments.footprints),
    )
    arguments.output.write_text(json.dumps(collection, separators=(",", ":")))
    matched = sum(
        1 for feature in collection["features"] if feature["properties"]["flights"]
    )
    print(
        f"{len(collection['features'])} images written to {arguments.output}, {matched} inside a drone footprint"
    )
