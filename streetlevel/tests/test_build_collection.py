from streetlevel import build_collection
from streetlevel.footprints import FlightFootprints

FOOTPRINT = {
    "type": "Feature",
    "properties": {"flight": 5},
    "geometry": {
        "type": "MultiPolygon",
        "coordinates": [
            [[[83.0, 28.0], [83.01, 28.0], [83.01, 28.01], [83.0, 28.01], [83.0, 28.0]]]
        ],
    },
}


class RecordedClient:
    """Answers from fixed sequences and counts sequence downloads."""

    def __init__(self) -> None:
        self.sequence_by_image = {"1": "seqA", "2": "seqA", "3": "seqB"}
        self.images = {
            "seqA": [
                {
                    "id": "2",
                    "sequence": "seqA",
                    "captured_at": 200,
                    "computed_compass_angle": 90.04,
                    "computed_geometry": {"coordinates": [84.0, 28.005]},
                },
                {
                    "id": "1",
                    "sequence": "seqA",
                    "captured_at": 100,
                    "computed_compass_angle": 90.04,
                    "computed_geometry": {"coordinates": [83.005, 28.005]},
                },
            ],
            "seqB": [
                {
                    "id": "3",
                    "sequence": "seqB",
                    "captured_at": 50,
                    "computed_compass_angle": 90.04,
                    "computed_geometry": {"coordinates": [83.001, 28.001]},
                }
            ],
        }
        self.downloads: list[str] = []

    def sequence_of(self, image_id: str) -> str:
        return self.sequence_by_image[image_id]

    def sequence_images(self, sequence_id: str) -> list[dict]:
        self.downloads.append(sequence_id)
        return self.images[sequence_id]


def test_each_sequence_is_downloaded_once_when_links_share_it() -> None:
    client = RecordedClient()
    build_collection(
        client, ["1", "2", "3"], FlightFootprints({"features": [FOOTPRINT]})
    )
    assert client.downloads == ["seqA", "seqB"]


def test_images_are_ordered_by_capture_time_and_tagged_with_covering_flights() -> None:
    collection = build_collection(
        RecordedClient(), ["1", "3"], FlightFootprints({"features": [FOOTPRINT]})
    )
    summary = [
        (f["properties"]["image_id"], f["properties"]["flights"])
        for f in collection["features"]
    ]
    assert summary == [("1", [5]), ("2", []), ("3", [5])]


def test_image_heading_is_carried_rounded_to_one_decimal() -> None:
    collection = build_collection(
        RecordedClient(), ["3"], FlightFootprints({"features": [FOOTPRINT]})
    )
    assert collection["features"][0]["properties"]["compass_angle"] == 90.0
