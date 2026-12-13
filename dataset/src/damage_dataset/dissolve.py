from dataclasses import dataclass

import networkx
from shapely import STRtree, unary_union
from shapely.geometry.base import BaseGeometry

from damage_dataset.labels import Label

# About 10 cm at these latitudes; pieces of one object cut at a label tile edge lie within it.
TOUCH_DEGREES = 1e-6
# Share of the smaller label that two labels in one tile must overlap to be listed for checking.
OVERLAP_SHARE = 0.01


@dataclass(frozen=True)
class DamageObject:
    category: str
    geometry: BaseGeometry
    item_ids: tuple[str, ...]
    sources: tuple[str, ...]


def are_tile_edge_pieces(first: Label, second: Label) -> bool:
    return (
        first.category == second.category
        and first.item_ids == second.item_ids
        and first.tile_id != second.tile_id
    )


def touching_pairs(labels: list[Label]) -> list[tuple[int, int]]:
    tree = STRtree([label.geometry for label in labels])
    return [
        (first, second)
        for first, label in enumerate(labels)
        for second in tree.query(
            label.geometry, predicate="dwithin", distance=TOUCH_DEGREES
        )
        if first < second
    ]


def dissolve(labels: list[Label]) -> list[DamageObject]:
    """Joins labels that were cut into pieces at label tile edges into one object each."""
    graph = networkx.Graph()
    graph.add_nodes_from(range(len(labels)))
    graph.add_edges_from(
        (first, second)
        for first, second in touching_pairs(labels)
        if are_tile_edge_pieces(labels[first], labels[second])
    )
    objects = []
    for component in networkx.connected_components(graph):
        pieces = [labels[index] for index in sorted(component)]
        objects.append(
            DamageObject(
                category=pieces[0].category,
                geometry=unary_union([piece.geometry for piece in pieces]),
                item_ids=pieces[0].item_ids,
                sources=tuple(sorted({piece.source for piece in pieces})),
            )
        )
    return objects


def overlapping_in_one_tile(labels: list[Label]) -> list[tuple[Label, Label]]:
    """Same-class labels in one tile that overlap, which are possible double labels."""
    pairs = []
    for first, second in touching_pairs(labels):
        one, other = labels[first], labels[second]
        if one.category != other.category or one.tile_id != other.tile_id:
            continue
        smaller_area = min(one.geometry.area, other.geometry.area)
        if (
            one.geometry.intersection(other.geometry).area
            > OVERLAP_SHARE * smaller_area
        ):
            pairs.append((one, other))
    return pairs
