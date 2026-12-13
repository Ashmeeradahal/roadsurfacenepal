import pytest

from damage_dataset.labels import item_ids_in, label_from_feature

MOSAIC_URL = (
    "https://api.imagery.hotosm.org/raster/collections/openaerialmap/tiles/WebMercatorQuad/{z}/{x}/{y}"
    "?ids=9cc572af-94d0-43a1-b3e5-0d6af2ed726e,e4045a46-7921-4566-92b4-ce7e9aff3115&assets=visual"
)


def feature(
    damage: str, ring: list[list[float]], imagery_url: str = MOSAIC_URL
) -> dict:
    return {
        "type": "Feature",
        "properties": {
            "damage": damage,
            "tile_id": "21-1-1",
            "imagery_url": imagery_url,
            "source": "drawn by hand",
        },
        "geometry": {"type": "Polygon", "coordinates": [ring]},
    }


SQUARE = [
    [83.0, 28.0],
    [83.0001, 28.0],
    [83.0001, 28.0001],
    [83.0, 28.0001],
    [83.0, 28.0],
]


def test_mosaic_url_gives_item_ids_in_listed_order() -> None:
    assert item_ids_in(MOSAIC_URL) == (
        "9cc572af-94d0-43a1-b3e5-0d6af2ed726e",
        "e4045a46-7921-4566-92b4-ce7e9aff3115",
    )


def test_older_24_digit_item_id_is_found() -> None:
    url = "https://tiles.imagery.hotosm.org/raster/collections/openaerialmap/items/6ae9fcc688ca8f95682d46bb/tiles/x"
    assert item_ids_in(url) == ("6ae9fcc688ca8f95682d46bb",)


def test_url_without_item_id_raises() -> None:
    with pytest.raises(ValueError, match="no OpenAerialMap item"):
        item_ids_in("https://example.org/tiles/{z}/{x}/{y}.png")


def test_damage_names_map_to_dataset_classes() -> None:
    assert label_from_feature(feature("edge_break", SQUARE)).category == "edgebreak"


def test_unknown_damage_class_raises() -> None:
    with pytest.raises(ValueError, match="unknown damage class"):
        label_from_feature(feature("crack", SQUARE))


def test_self_crossing_polygon_raises() -> None:
    bow_tie = [
        [83.0, 28.0],
        [83.0001, 28.0001],
        [83.0001, 28.0],
        [83.0, 28.0001],
        [83.0, 28.0],
    ]
    with pytest.raises(ValueError, match="invalid label geometry"):
        label_from_feature(feature("potholes", bow_tie))
