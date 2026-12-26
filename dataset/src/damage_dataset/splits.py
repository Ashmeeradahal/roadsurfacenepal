import csv
from pathlib import Path

import networkx

from damage_dataset.imagery import Item

SPLITS = ("train", "validation", "test")


def read_splits(path: Path) -> dict[str, str]:
    """Split of each orthophoto, keyed by OpenAerialMap item id; the title column is for reading."""
    with path.open(newline="") as file:
        rows = list(csv.DictReader(file))
    for row in rows:
        if row["split"] not in SPLITS:
            raise ValueError(
                f"orthophoto {row['title']!r} has split {row['split']!r}, expected one of {SPLITS}"
            )
    return {row["item_id"]: row["split"] for row in rows}


def split_of_item(item: Item, splits: dict[str, str]) -> str:
    if item.id not in splits:
        raise ValueError(
            f"orthophoto {item.title!r} ({item.id}) has no split in splits.csv"
        )
    return splits[item.id]


def check_overlapping_items_share_a_split(
    items: list[Item], split_by_item: dict[str, str]
) -> None:
    """Orthophotos whose footprints overlap can show the same damage, so they must sit in one split."""
    graph = networkx.Graph()
    graph.add_nodes_from(item.id for item in items)
    graph.add_edges_from(
        (first.id, second.id)
        for index, first in enumerate(items)
        for second in items[index + 1 :]
        if first.footprint.intersection(second.footprint).area > 0
    )
    for group in networkx.connected_components(graph):
        splits = {split_by_item[item_id] for item_id in group}
        if len(splits) > 1:
            titles = sorted(item.title for item in items if item.id in group)
            raise ValueError(
                f"overlapping orthophotos {titles} are in different splits {sorted(splits)}"
            )
