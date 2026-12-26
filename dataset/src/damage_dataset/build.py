import json
import math
import os
import random
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory

import shapely
from datasets import ClassLabel, Dataset, DatasetDict, Features, Image, List, Value
from PIL import Image as PillowImage
from rasterio.warp import transform
from shapely.geometry import box, mapping
from shapely.geometry.base import BaseGeometry

from damage_dataset.card import class_counts, class_shares
from damage_dataset.dissolve import DamageObject, dissolve, overlapping_in_one_tile
from damage_dataset.grid import (
    CHIP_PIXELS,
    Bounds,
    ChipObject,
    cell_bounds,
    cells_centred_on,
    cells_touched,
    chip_object,
    chip_size,
    clip_to_chip,
    to_pixels,
)
from damage_dataset.imagery import (
    Orthophoto,
    choose_orthophoto,
    fetch_item,
)
from damage_dataset.labels import CLASSES, Label, read_labels
from damage_dataset.locations import Municipalities, download_boundaries, read_sites
from damage_dataset.roads import (
    NEGATIVE_SHARE,
    ROAD_DISTANCE_METRES,
    fetch_roads,
    roads_near_labels,
)
from damage_dataset.splits import (
    SPLITS,
    check_overlapping_items_share_a_split,
    read_splits,
    split_of_item,
)

# OpenAerialMap account whose orthophotos make up the dataset.
UPLOADER = "ashmeeradahal04"

FEATURES = Features(
    {
        "image": Image(),
        "chip_id": Value("string"),
        "view": Value("string"),
        "item_id": Value("string"),
        "item_title": Value("string"),
        "site": Value("string"),
        "province": Value("string"),
        "district": Value("string"),
        "municipality": Value("string"),
        "producer": Value("string"),
        "licence": Value("string"),
        "metres_per_pixel": Value("float32"),
        "crs": Value("string"),
        "bounds": List(Value("float64"), length=4),
        "longitude": Value("float64"),
        "latitude": Value("float64"),
        "objects": List(
            {
                "bbox": List(Value("float32"), length=4),
                "category": ClassLabel(names=CLASSES),
                "obb": List(Value("float32"), length=8),
                "polygon": List(List(Value("float32"))),
                "sources": List(Value("string")),
            }
        ),
    }
)


@dataclass(frozen=True)
class Chip:
    id: str
    orthophoto: Orthophoto
    bounds: Bounds
    objects: list[ChipObject]


def place_objects(
    objects: list[DamageObject], orthophotos: dict[str, Orthophoto]
) -> dict[str, list[tuple[DamageObject, BaseGeometry]]]:
    """Each object with its geometry in the grid projection of the orthophoto it was labelled on."""
    placed = defaultdict(list)
    for damage in objects:
        orthophoto = choose_orthophoto(
            damage.geometry, [orthophotos[item_id] for item_id in damage.item_ids]
        )
        placed[orthophoto.item.id].append(
            (damage, orthophoto.to_grid_crs(damage.geometry))
        )
    return placed


def keep_uploader(
    placed: dict[str, list[tuple[DamageObject, BaseGeometry]]],
    orthophotos: dict[str, Orthophoto],
    uploader: str,
) -> dict[str, list[tuple[DamageObject, BaseGeometry]]]:
    """Objects placed on orthophotos the given OpenAerialMap account uploaded."""
    kept = {}
    for item_id, item_objects in placed.items():
        item = orthophotos[item_id].item
        if item.uploader == uploader:
            kept[item_id] = item_objects
        else:
            print(
                f"left out {len(item_objects)} objects on {item.title!r}, uploaded by {item.uploader}"
            )
    return kept


def labelled_on_other_orthophotos(
    orthophoto: Orthophoto, placed: dict[str, list[tuple[DamageObject, BaseGeometry]]]
) -> list[BaseGeometry]:
    """Objects labelled on another orthophoto that this one also shows, in its grid projection."""
    return [
        orthophoto.to_grid_crs(damage.geometry)
        for item_id, item_objects in placed.items()
        if item_id != orthophoto.item.id
        for damage, _ in item_objects
        if orthophoto.item.footprint.intersects(damage.geometry)
        and orthophoto.has_imagery_under(damage.geometry)
    ]


def labels_in_footprint(
    orthophoto: Orthophoto, placed: dict[str, list[tuple[DamageObject, BaseGeometry]]]
) -> list[BaseGeometry]:
    """Objects labelled on other orthophotos inside this one's footprint, in its grid projection."""
    return [
        orthophoto.to_grid_crs(damage.geometry)
        for item_id, item_objects in placed.items()
        if item_id != orthophoto.item.id
        for damage, _ in item_objects
        if orthophoto.item.footprint.intersects(damage.geometry)
    ]


def chips_of_orthophoto(
    orthophoto: Orthophoto,
    placed: list[tuple[DamageObject, BaseGeometry]],
    labelled_elsewhere: list[BaseGeometry],
    metres_per_pixel: float,
) -> list[Chip]:
    """Chips around this orthophoto's objects, leaving out chips that show damage labelled elsewhere."""
    size = chip_size(metres_per_pixel)
    cells = sorted(
        {cell for _, geometry in placed for cell in cells_touched(geometry, size)}
    )
    chips = []
    for cell in cells:
        bounds = cell_bounds(cell, size)
        if any(geometry.intersects(box(*bounds)) for geometry in labelled_elsewhere):
            continue
        chip_objects = []
        for damage, geometry in placed:
            inside = clip_to_chip(geometry, bounds)
            if inside is not None:
                pixels = to_pixels(inside, bounds, metres_per_pixel)
                chip_objects.append(
                    chip_object(damage.category, damage.sources, pixels)
                )
        if chip_objects:
            chip_id = f"{orthophoto.item.id}_{cell[0]}_{cell[1]}"
            chips.append(Chip(chip_id, orthophoto, bounds, chip_objects))
    return chips


def negative_chips(
    orthophoto: Orthophoto,
    roads: list[BaseGeometry],
    labels: list[BaseGeometry],
    metres_per_pixel: float,
    count: int,
) -> list[Chip]:
    """Seeded sample of cells centred on the roads that touch no label and have imagery under them."""
    size = chip_size(metres_per_pixel)
    candidates = sorted(
        {cell for road in roads for cell in cells_centred_on(road, size)}
    )
    if candidates and labels:
        boxes = [box(*cell_bounds(cell, size)) for cell in candidates]
        _, touched = shapely.STRtree(boxes).query(labels, predicate="intersects")
        touched_cells = set(touched.tolist())
        candidates = [
            cell for index, cell in enumerate(candidates) if index not in touched_cells
        ]
    random.Random(orthophoto.item.id).shuffle(candidates)
    picked = []
    for cell in candidates:
        if len(picked) == count:
            break
        if orthophoto.has_imagery_over(cell_bounds(cell, size)):
            picked.append(cell)
    return [
        Chip(
            f"{orthophoto.item.id}_{cell[0]}_{cell[1]}",
            orthophoto,
            cell_bounds(cell, size),
            [],
        )
        for cell in sorted(picked)
    ]


def chip_image(chip: Chip, folder: Path) -> Path:
    """JPEG of the chip, read from the orthophoto once and kept for later builds."""
    path = folder / f"{chip.id}.jpg"
    if not path.exists():
        folder.mkdir(parents=True, exist_ok=True)
        pixels = chip.orthophoto.read_chip(chip.bounds, CHIP_PIXELS)
        # Written under a temporary name, so a stopped build leaves no half-written chip behind.
        partial = path.with_suffix(".part")
        PillowImage.fromarray(pixels).save(partial, format="JPEG", quality=95)
        partial.replace(path)
    return path


def download_chips(chips: list[Chip], folder: Path) -> None:
    """Read the chips not yet in the folder, one thread per processor core, since reads wait on the network."""
    missing = [chip for chip in chips if not (folder / f"{chip.id}.jpg").exists()]
    print(f"{len(missing)} of {len(chips)} chips to download")

    with ThreadPoolExecutor(max_workers=os.cpu_count()) as pool:
        for number, _ in enumerate(
            pool.map(lambda chip: chip_image(chip, folder), missing), start=1
        ):
            if number % 50 == 0:
                print(f"{number} of {len(missing)} chips downloaded")


def chip_record(
    chip: Chip,
    image_path: Path,
    site: str,
    municipalities: Municipalities,
    metres_per_pixel: float,
) -> dict:
    grid_crs = chip.orthophoto.grid_crs
    xmin, ymin, xmax, ymax = chip.bounds
    longitudes, latitudes = transform(
        grid_crs, "EPSG:4326", [(xmin + xmax) / 2], [(ymin + ymax) / 2]
    )
    longitude, latitude = longitudes[0], latitudes[0]
    location = municipalities.location_at(longitude, latitude)
    item = chip.orthophoto.item
    return {
        "image": image_path,
        "chip_id": chip.id,
        "view": "drone",
        "item_id": item.id,
        "item_title": item.title,
        "site": site,
        "province": location.province,
        "district": location.district,
        "municipality": location.municipality,
        "producer": item.producer,
        "licence": item.licence,
        "metres_per_pixel": metres_per_pixel,
        "crs": grid_crs.to_string(),
        "bounds": list(chip.bounds),
        "longitude": longitude,
        "latitude": latitude,
        "objects": [
            {
                "bbox": list(o.bbox),
                "category": o.category,
                "obb": list(o.obb),
                "polygon": [list(part) for part in o.polygon],
                "sources": list(o.sources),
            }
            for o in chip.objects
        ],
    }


def write_overlaps(pairs: list[tuple[Label, Label]], path: Path) -> None:
    features = [
        {
            "type": "Feature",
            "properties": {
                "pair": index,
                "tile_id": label.tile_id,
                "class": label.category,
                "source": label.source,
            },
            "geometry": mapping(label.geometry),
        }
        for index, pair in enumerate(pairs)
        for label in pair
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}))


def records_of(records: list[dict]):
    """Records with the chip image read in, one at a time so the images never all sit in memory."""
    for record in records:
        image_path = record["image"]
        yield {
            **record,
            "image": {"path": image_path.name, "bytes": image_path.read_bytes()},
        }


def build(
    labels_path: Path,
    flights_path: Path,
    splits_path: Path,
    cache: Path,
    output: Path,
    metres_per_pixel: float,
) -> None:
    labels = read_labels(labels_path)
    objects = dissolve(labels)
    overlaps = overlapping_in_one_tile(labels)
    write_overlaps(overlaps, output / "overlapping_labels.geojson")
    print(
        f"{len(labels)} labels joined into {len(objects)} objects; {len(overlaps)} overlapping pairs to check"
    )

    item_ids = list(
        dict.fromkeys(item_id for damage in objects for item_id in damage.item_ids)
    )
    orthophotos = {item_id: Orthophoto(fetch_item(item_id)) for item_id in item_ids}
    sites = read_sites(flights_path)
    site_of_item = {
        item_id: sites.get(item_id, orthophotos[item_id].item.title)
        for item_id in item_ids
    }
    splits = read_splits(splits_path)
    # Damage on other uploaders' orthophotos still keeps chips that show it out of the dataset.
    all_placed = place_objects(objects, orthophotos)
    placed = keep_uploader(all_placed, orthophotos, UPLOADER)
    split_by_item = {
        item_id: split_of_item(orthophotos[item_id].item, splits) for item_id in placed
    }
    check_overlapping_items_share_a_split(
        [orthophotos[item_id].item for item_id in placed], split_by_item
    )

    chips: list[Chip] = []
    negatives = 0
    for item_id, item_objects in placed.items():
        orthophoto = orthophotos[item_id]
        elsewhere = labelled_on_other_orthophotos(orthophoto, all_placed)
        labelled = chips_of_orthophoto(
            orthophoto, item_objects, elsewhere, metres_per_pixel
        )
        own_labels = [geometry for _, geometry in item_objects]
        roads = [
            orthophoto.to_grid_crs(road)
            for road in fetch_roads(
                orthophoto.item.footprint, cache / "osm_roads" / f"{item_id}.geojson"
            )
        ]
        empty = negative_chips(
            orthophoto,
            roads_near_labels(roads, own_labels, ROAD_DISTANCE_METRES),
            # Footprint alone decides here, so a label on a data edge still keeps negatives away.
            own_labels + labels_in_footprint(orthophoto, all_placed),
            metres_per_pixel,
            math.ceil(len(labelled) * NEGATIVE_SHARE),
        )
        chips += labelled + empty
        negatives += len(empty)
    print(
        f"{len(chips)} chips of {CHIP_PIXELS} x {CHIP_PIXELS} pixels at {metres_per_pixel} m per pixel, "
        f"{negatives} of them without damage"
    )

    municipalities = Municipalities.from_zip(download_boundaries(cache))
    image_folder = cache / "chips" / f"{metres_per_pixel}m_{CHIP_PIXELS}px"
    download_chips(chips, image_folder)
    records_by_split: dict[str, list[dict]] = {split: [] for split in SPLITS}
    for number, chip in enumerate(chips, start=1):
        item_id = chip.orthophoto.item.id
        record = chip_record(
            chip,
            chip_image(chip, image_folder),
            site_of_item[item_id],
            municipalities,
            metres_per_pixel,
        )
        records_by_split[split_by_item[item_id]].append(record)
        if number % 100 == 0:
            print(f"{number} of {len(chips)} chips read")

    # The intermediate Arrow files are only needed until save_to_disk has copied them.
    with TemporaryDirectory() as temporary:
        dataset = DatasetDict(
            {
                split: Dataset.from_generator(
                    records_of,
                    features=FEATURES,
                    gen_kwargs={"records": records},
                    cache_dir=temporary,
                )
                for split, records in records_by_split.items()
                if records
            }
        )
        dataset.save_to_disk(output / "hf")
        counts = class_counts(dataset)
    print(
        {split: len(records) for split, records in records_by_split.items()},
        "chips per split",
    )
    print(
        "boxes per class and split:",
        class_shares(counts, sum(counts.values(), Counter())),
    )
