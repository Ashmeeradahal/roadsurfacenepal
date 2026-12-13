from pathlib import Path

import pytest
from shapely.geometry import box

from damage_dataset.imagery import Item
from damage_dataset.splits import (
    check_overlapping_items_share_a_split,
    read_splits,
    split_of_site,
)


def item(item_id: str, xmin: float) -> Item:
    return Item(
        item_id,
        item_id,
        "unused",
        "CC-BY-4.0",
        "someone",
        box(xmin, 28.0, xmin + 1.0, 29.0),
    )


def test_overlapping_orthophotos_in_different_splits_raise() -> None:
    with pytest.raises(ValueError, match="different splits"):
        check_overlapping_items_share_a_split(
            [item("a", 83.0), item("b", 83.5)], {"a": "train", "b": "test"}
        )


def test_overlap_passed_on_through_a_chain_of_orthophotos_raises() -> None:
    items = [item("a", 83.0), item("b", 83.9), item("c", 84.8)]
    with pytest.raises(ValueError, match="different splits"):
        check_overlapping_items_share_a_split(
            items, {"a": "train", "b": "train", "c": "test"}
        )


def test_separate_orthophotos_may_sit_in_different_splits() -> None:
    check_overlapping_items_share_a_split(
        [item("a", 83.0), item("b", 85.0)], {"a": "train", "b": "test"}
    )


def test_unknown_split_name_raises(tmp_path: Path) -> None:
    path = tmp_path / "splits.csv"
    path.write_text("site,split\nBeni,valid\n")
    with pytest.raises(ValueError, match="expected one of"):
        read_splits(path)


def test_site_missing_from_splits_raises() -> None:
    with pytest.raises(ValueError, match="no split"):
        split_of_site("Beni", {"Kudule": "train"})
