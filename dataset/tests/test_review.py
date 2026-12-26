import pytest

from damage_dataset.review import merge_review, tile_id_of

URL = (
    "https://tiles.imagery.hotosm.org/raster/collections/openaerialmap/items/"
    "facc51c2-2073-42f0-ab4d-c08625bde426/tiles/WebMercatorQuad/{z}/{x}/{y}?assets=visual"
)


def ring_at(longitude: float, latitude: float) -> list[list[float]]:
    side = 0.00001
    return [
        [longitude, latitude],
        [longitude + side, latitude],
        [longitude + side, latitude + side],
        [longitude, latitude + side],
        [longitude, latitude],
    ]


def label(longitude: float, flight: int | None = 56) -> dict:
    return {
        "type": "Feature",
        "properties": {"damage": "potholes", "flight": flight, "imagery_url": URL},
        "geometry": {"type": "Polygon", "coordinates": [ring_at(longitude, 28.25)]},
    }


def change(feature: dict, review: str) -> dict:
    return {**feature, "properties": {"review": review, **feature["properties"]}}


def export(*features: dict, reviewed: list[int] | None = None) -> dict:
    return {
        "type": "FeatureCollection",
        "reviewed_flights": reviewed or [],
        "features": list(features),
    }


def label_file(*features: dict) -> dict:
    return {"type": "FeatureCollection", "name": "labels", "features": list(features)}


def test_tile_id_matches_the_labelling_tile_of_a_hand_drawn_label() -> None:
    hand_drawn = [
        [83.55169502112221, 28.26462403618465],
        [83.55171203613281, 28.26463325852843],
        [83.55171203613281, 28.26463773436311],
        [83.55168676331044, 28.26462403618465],
        [83.55169502112221, 28.26462403618465],
    ]
    assert tile_id_of(hand_drawn) == "21-1535299-876806"


def test_merge_adds_boxes_from_every_export_with_label_file_properties() -> None:
    merged = merge_review(
        label_file(label(83.1)),
        [
            export(change(label(83.2), "added")),
            export(change(label(83.3, flight=37), "added")),
        ],
    )
    added = merged["features"][1:]
    assert [feature["properties"]["flight"] for feature in added] == [56, 37]
    assert added[0]["properties"]["source"] == "drawn in review"
    assert added[0]["properties"]["tile_id"] == tile_id_of(ring_at(83.2, 28.25))
    assert "review" not in added[0]["properties"]


def test_merge_drops_a_removed_label_and_keeps_the_others() -> None:
    kept, dropped = label(83.1), label(83.2)
    merged = merge_review(
        label_file(kept, dropped), [export(change(dropped, "removed"))]
    )
    assert merged["features"] == [kept]


def test_merge_relabels_a_label_and_keeps_its_other_properties() -> None:
    edge, kept = label(83.1), label(83.2)
    edge["properties"]["damage"] = "edge_break"
    pothole = {**edge, "properties": {**edge["properties"], "damage": "potholes"}}
    merged = merge_review(
        label_file(edge, kept), [export(change(pothole, "relabelled"))]
    )
    assert merged["features"] == [pothole, kept]


def test_merge_refuses_a_relabelled_label_missing_from_the_label_file() -> None:
    with pytest.raises(ValueError, match="relabelled label is not in the label file"):
        merge_review(label_file(), [export(change(label(83.1), "relabelled"))])


def test_merge_refuses_a_relabel_to_an_unknown_damage_class() -> None:
    box = label(83.1)
    crack = {**box, "properties": {**box["properties"], "damage": "crack"}}
    with pytest.raises(ValueError, match="unknown damage class"):
        merge_review(label_file(box), [export(change(crack, "relabelled"))])


def test_merge_refuses_a_label_relabelled_to_two_classes() -> None:
    box = label(83.1)
    edge = {**box, "properties": {**box["properties"], "damage": "edge_break"}}
    other = {**box, "properties": {**box["properties"], "damage": "other"}}
    with pytest.raises(ValueError, match="relabelled to two classes"):
        merge_review(
            label_file(box),
            [export(change(edge, "relabelled")), export(change(other, "relabelled"))],
        )


def test_merge_refuses_a_label_both_removed_and_relabelled() -> None:
    box = label(83.1)
    edge = {**box, "properties": {**box["properties"], "damage": "edge_break"}}
    with pytest.raises(ValueError, match="both removed and relabelled"):
        merge_review(
            label_file(box),
            [export(change(box, "removed"), change(edge, "relabelled"))],
        )


def test_merge_joins_reviewed_flights_with_those_already_recorded() -> None:
    labels = {**label_file(), "reviewed_flights": [4]}
    merged = merge_review(
        labels, [export(reviewed=[37, 41]), export(reviewed=[41, 56])]
    )
    assert merged["reviewed_flights"] == [4, 37, 41, 56]
    assert merged["name"] == "labels"


def test_merge_refuses_a_box_already_in_the_label_file() -> None:
    box = label(83.1)
    with pytest.raises(ValueError, match="already in the label file"):
        merge_review(label_file(box), [export(change(box, "added"))])


def test_merge_refuses_a_removed_label_missing_from_the_label_file() -> None:
    with pytest.raises(ValueError, match="not in the label file"):
        merge_review(label_file(), [export(change(label(83.1), "removed"))])


def test_merge_refuses_a_box_without_a_flight() -> None:
    with pytest.raises(TypeError, match="without a flight"):
        merge_review(label_file(), [export(change(label(83.1, flight=None), "added"))])


def test_merge_refuses_a_box_found_in_two_exports() -> None:
    box = change(label(83.1), "added")
    with pytest.raises(ValueError, match="more than one export"):
        merge_review(label_file(), [export(box), export(box)])


def test_merge_refuses_an_unknown_damage_class() -> None:
    crack = label(83.1)
    crack["properties"]["damage"] = "crack"
    with pytest.raises(ValueError, match="unknown damage class"):
        merge_review(label_file(), [export(change(crack, "added"))])


def test_merge_refuses_an_unknown_review_change() -> None:
    with pytest.raises(ValueError, match="unknown review change"):
        merge_review(label_file(), [export(change(label(83.1), "moved"))])
