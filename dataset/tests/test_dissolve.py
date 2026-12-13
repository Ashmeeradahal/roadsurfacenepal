from shapely.geometry import box

from damage_dataset.dissolve import dissolve, overlapping_in_one_tile
from damage_dataset.labels import Label

ITEM = ("item-a",)


def label(
    xmin: float, xmax: float, tile_id: str, category: str = "pothole", item_ids=ITEM
) -> Label:
    return Label(
        category, box(xmin, 28.0, xmax, 28.0001), tile_id, item_ids, "drawn by hand"
    )


def test_pieces_cut_at_a_tile_edge_become_one_object() -> None:
    objects = dissolve([label(83.0, 83.0001, "t1"), label(83.0001, 83.0002, "t2")])
    assert len(objects) == 1
    assert objects[0].geometry.bounds == (83.0, 28.0, 83.0002, 28.0001)


def test_touching_labels_in_one_tile_stay_separate() -> None:
    assert (
        len(dissolve([label(83.0, 83.0001, "t1"), label(83.0001, 83.0002, "t1")])) == 2
    )


def test_touching_labels_of_different_classes_stay_separate() -> None:
    pieces = [
        label(83.0, 83.0001, "t1"),
        label(83.0001, 83.0002, "t2", category="edgebreak"),
    ]
    assert len(dissolve(pieces)) == 2


def test_touching_labels_on_different_orthophotos_stay_separate() -> None:
    pieces = [
        label(83.0, 83.0001, "t1"),
        label(83.0001, 83.0002, "t2", item_ids=("item-b",)),
    ]
    assert len(dissolve(pieces)) == 2


def test_labels_a_metre_apart_stay_separate() -> None:
    assert (
        len(dissolve([label(83.0, 83.0001, "t1"), label(83.00011, 83.0002, "t2")])) == 2
    )


def test_overlapping_labels_in_one_tile_are_listed() -> None:
    first, second = label(83.0, 83.0001, "t1"), label(83.00005, 83.00015, "t1")
    assert overlapping_in_one_tile([first, second]) == [(first, second)]


def test_labels_sharing_only_an_edge_are_not_listed_as_overlapping() -> None:
    assert (
        overlapping_in_one_tile(
            [label(83.0, 83.0001, "t1"), label(83.0001, 83.0002, "t1")]
        )
        == []
    )
