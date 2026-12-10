from pathlib import Path

import pytest

from streetlevel.links import read_image_ids
from streetlevel.mapillary import IMAGES_LIMIT, MapillaryClient


def test_image_ids_are_read_from_csv_in_order(tmp_path: Path) -> None:
    csv_path = tmp_path / "links.csv"
    csv_path.write_text(
        "url\nhttps://www.mapillary.com/app/?pKey=22\nhttps://www.mapillary.com/app/?pKey=11\n"
    )
    assert read_image_ids(csv_path) == ["22", "11"]


class FullPageClient(MapillaryClient):
    """Returns a full page of images, as the API does when a sequence may be cut short."""

    def get(self, path: str, params: dict[str, str]) -> dict:
        return {"data": [{"id": str(index)} for index in range(IMAGES_LIMIT)]}


def test_sequence_filling_the_image_limit_raises() -> None:
    with pytest.raises(RuntimeError, match="limit"):
        FullPageClient("unused").sequence_images("seq")
