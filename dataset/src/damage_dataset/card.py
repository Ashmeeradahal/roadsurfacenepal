import math
from collections import Counter

from datasets import DatasetDict
from huggingface_hub import DatasetCardData

from damage_dataset.grid import (
    CHIP_PIXELS,
    MIN_INSIDE_METRES,
    MIN_INSIDE_WIDTH_METRES,
    STRIDE_SHARE,
)
from damage_dataset.labels import CLASSES
from damage_dataset.roads import NEGATIVE_SHARE, ROAD_DISTANCE_METRES

LABELS_REPOSITORY = "https://github.com/Ashmeeradahal/roadsurfacenepal"
CLASS_DESCRIPTIONS = {
    "pothole": "Hole or depression in the road surface",
    "edgebreak": "Road surface that has broken away, at the side, over part of the width or over the full width",
    "other": "Cracks",
}
# The drone chips are one configuration of the repository; street-level imagery can be another.
CONFIG = "drone"
SAMPLES_FIGURE = f"figures/{CONFIG}_class_samples.png"
COUNTS_FIGURE = f"figures/{CONFIG}_class_counts.png"
EARTH_RADIUS_KM = 6371.0088


def size_category(images: int) -> str:
    for upper, label in [
        (1_000, "n<1K"),
        (10_000, "1K<n<10K"),
        (100_000, "10K<n<100K"),
    ]:
        if images < upper:
            return label
    raise ValueError(f"{images:,} images is past the size categories the card knows")


def metadata(dataset: DatasetDict, images: int) -> DatasetCardData:
    return DatasetCardData(
        license="cc-by-4.0",
        pretty_name="Road surface damage in Nepal",
        task_categories=["object-detection"],
        tags=["nepal", "pothole", "road-damage", "uav"],
        size_categories=[size_category(images)],
        configs=[
            {
                "config_name": CONFIG,
                "data_files": [
                    {"split": str(split), "path": f"{CONFIG}/{split}-*.parquet"}
                    for split in dataset
                ],
            }
        ],
    )


def class_counts(dataset: DatasetDict) -> dict[str, Counter[str]]:
    return {
        str(split): Counter(
            CLASSES[damage["category"]]
            for objects in data["objects"]
            for damage in objects
        )
        for split, data in dataset.items()
    }


def class_shares(counts: dict[str, Counter[str]], totals: Counter[str]) -> str:
    """Per class, its boxes in each split as whole per cent, for example 'pothole 70/15/15 per cent'."""
    return (
        "; ".join(
            f"{name} "
            + "/".join(
                f"{100 * split_counts[name] / totals[name]:.0f}"
                for split_counts in counts.values()
            )
            + " per cent"
            for name in CLASSES
            if totals[name]
        )
        + f" ({'/'.join(counts)})"
    )


def distance_km(
    longitude_a: float, latitude_a: float, longitude_b: float, latitude_b: float
) -> float:
    """Great-circle distance on a sphere of the mean Earth radius."""
    a = (
        math.sin(math.radians(latitude_b - latitude_a) / 2) ** 2
        + math.cos(math.radians(latitude_a))
        * math.cos(math.radians(latitude_b))
        * math.sin(math.radians(longitude_b - longitude_a) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(a))


def nearest_chips_km(dataset: DatasetDict, first: str, second: str) -> float:
    centres = {
        split: list(
            zip(dataset[split]["longitude"], dataset[split]["latitude"], strict=True)
        )
        for split in (first, second)
    }
    return min(distance_km(*a, *b) for a in centres[first] for b in centres[second])


def single_resolution_centimetres(dataset: DatasetDict) -> float:
    resolutions = {
        round(value * 100, 2)
        for data in dataset.values()
        for value in data["metres_per_pixel"]
    }
    if len(resolutions) != 1:
        raise ValueError(f"chips mix resolutions {sorted(resolutions)} cm per pixel")
    (centimetres,) = resolutions
    return centimetres


def orthophoto_sources(dataset: DatasetDict) -> list[tuple[str, str, str]]:
    sources = sorted(
        {
            source
            for data in dataset.values()
            for source in zip(
                data["item_title"], data["producer"], data["licence"], strict=True
            )
        }
    )
    licences = sorted({licence for _, _, licence in sources})
    if licences != ["CC-BY-4.0"]:
        raise ValueError(
            f"orthophoto licences {licences} differ from the CC-BY-4.0 the card states"
        )
    return sources


def places(dataset: DatasetDict) -> str:
    chips_per_place = Counter(
        place
        for data in dataset.values()
        for place in zip(
            data["municipality"], data["district"], data["province"], strict=True
        )
    )
    return "; ".join(
        f"{municipality} ({district}, {province})"
        for (municipality, district, province), _ in chips_per_place.most_common()
    )


def card_text(dataset: DatasetDict, repo_id: str) -> str:
    centimetres = single_resolution_centimetres(dataset)
    sources = orthophoto_sources(dataset)
    counts = class_counts(dataset)
    totals = sum(counts.values(), Counter())
    splits = [str(split) for split in dataset]
    images = sum(data.num_rows for data in dataset.values())
    chip_metres = CHIP_PIXELS * centimetres / 100
    split_images = ", ".join(f"{split} {dataset[split].num_rows:,}" for split in splits)
    negatives = sum(
        len(objects) == 0 for data in dataset.values() for objects in data["objects"]
    )
    lines = [
        "---",
        metadata(dataset, images).to_yaml(),
        "---",
        "",
        "# Road surface damage in Nepal",
        "",
        (
            "Road surface damage labelled on roads in Nepal. The `drone` configuration holds "
            "chips of drone orthophotos, "
            f"{CHIP_PIXELS} x {CHIP_PIXELS} pixels each, with one box per damage object in each chip."
        ),
        "",
        f"Labels and build code: <{LABELS_REPOSITORY}>. Imagery: OpenAerialMap, listed under Imagery below.",
        "",
        f"## {CONFIG}",
        "",
        "| | |",
        "|---|---|",
        "| View | Aerial, drone orthophotos, nadir |",
        f"| Place | {places(dataset)} |",
        (
            f"| Capture | Orthophotos resampled to {centimetres:g} cm per pixel and cut on a "
            f"{chip_metres:g} m grid with half overlap in each orthophoto's UTM zone |"
        ),
        f"| Image size | {CHIP_PIXELS} x {CHIP_PIXELS} pixels |",
        f"| Images | {images:,} ({split_images}), {negatives:,} of them without damage |",
        f"| Boxes | {sum(totals.values()):,} |",
        "| Format | Parquet with Hugging Face `datasets` features |",
        "",
        f"![One example per class]({SAMPLES_FIGURE})",
        "",
        f"![Boxes per class and split]({COUNTS_FIGURE})",
        "",
        "| Number | Class | Meaning | "
        + " | ".join(split.capitalize() for split in splits)
        + " | Total |",
        "|---|---|---|" + "---|" * len(splits) + "---|",
        *[
            f"| {number} | {name} | {CLASS_DESCRIPTIONS[name]} | "
            + " | ".join(f"{counts[split][name]:,}" for split in splits)
            + f" | {totals[name]:,} |"
            for number, name in enumerate(CLASSES)
        ],
        "",
        "## Usage",
        "",
        "```python",
        "from datasets import load_dataset",
        "",
        f'dataset = load_dataset("{repo_id}", "{CONFIG}")',
        'chip = dataset["train"][0]',
        "```",
        "",
        'Each row is one chip. `chip["image"]` is a PIL image and `chip["objects"]` holds its boxes.',
        "",
        "| Column | Content |",
        "|---|---|",
        "| `image` | The chip |",
        "| `chip_id` | Orthophoto id, grid column and grid row |",
        "| `view` | `drone` |",
        "| `item_id`, `item_title`, `producer`, `licence` | The OpenAerialMap orthophoto |",
        "| `site`, `province`, `district`, `municipality`, `longitude`, `latitude` | Location of the chip centre |",
        "| `metres_per_pixel`, `crs`, `bounds` | Chip footprint in the UTM projection the orthophoto is gridded in |",
        (
            "| `objects` | Per object: `bbox` as `[x, y, width, height]` in pixels from the "
            "top-left corner, `obb` as the four corners of the rotated box "
            "`x1, y1, ..., x4, y4` in pixels, `polygon` as the labelled outline inside the chip, "
            "one list `x1, y1, x2, y2, ...` in pixels per part, `category`, and `sources` (drawn by hand, "
            "drawn in the website's review mode, or with EdgeTAM) |"
        ),
        "",
        "## How the chips are made",
        "",
        "- Labels cut at the edges of the labelling tiles are joined into one object.",
        (
            f"- Each orthophoto is covered by {chip_metres:g} m cells in its UTM zone that "
            f"start {chip_metres * STRIDE_SHARE:g} m apart, so neighbouring chips overlap, and "
            "every cell that keeps at least one object becomes a chip. Orthophotos stored in Web Mercator "
            "are warped to their UTM zone. Chips are resampled with cubic interpolation and stored as JPEG at quality 95."
        ),
        (
            "- An object cut by a chip edge is clipped to each chip and kept there when at least "
            f"half of it, or a part at least {MIN_INSIDE_METRES:g} m long and "
            f"{MIN_INSIDE_WIDTH_METRES:g} m wide, lies inside, so one object can have a box in "
            "several chips. Its boxes describe the part inside, so rotated box corners can lie "
            "outside the image, mostly for clipped objects."
        ),
        (
            "- A chip that would show damage labelled on another, overlapping orthophoto is "
            "left out, since that damage would be unlabelled in the chip."
        ),
        (
            "- Each orthophoto also gives chips without damage, with an empty `objects` list: a "
            "random sample, seeded by the orthophoto id, of cells centred on the labelled roads "
            "that touch no label on this orthophoto or inside its footprint, numbering "
            f"{NEGATIVE_SHARE:.0%} of its chips with damage, rounded up. The labelled roads are "
            f"the OpenStreetMap roads within {ROAD_DISTANCE_METRES:g} m of a label."
        ),
        "",
        "## Split",
        "",
        (
            "Chips are assigned to splits by orthophoto, and orthophotos whose footprints overlap "
            "share a split. The orthophotos are grouped so that each class is spread over the "
            f"splits in similar shares: {class_shares(counts, totals)}. Orthophotos per split:"
        ),
        "",
        *[
            f"- {split}: {'; '.join(sorted(set(data['item_title'])))}"
            for split, data in dataset.items()
        ],
        "",
        "## Limitations",
        "",
        "- The chips come from a few roads in the municipalities listed under Place above.",
        (
            "- The orthophotos have native pixels of about 0.8 to 5.6 cm, so chips from the "
            "coarser ones are enlarged and hold less detail."
        ),
        (
            f"- Classes are unbalanced: {totals['other']:,} of {sum(totals.values()):,} "
            "boxes are `other`."
        ),
        "- Damage is labelled on the orthophotos, so damage hidden by shadow or trees is missing.",
        (
            "- Chips without damage are placed on OpenStreetMap road lines, which can lie a few "
            "metres off the road in the imagery or run under trees. In a check of 20 of these "
            "chips, about 8 showed trees, roofs or fields beside the road."
        ),
        (
            "- The nearest train and validation chips lie "
            f"{nearest_chips_km(dataset, 'train', 'validation'):.1f} km apart, so validation "
            "scores may be higher than on a new road."
        ),
        (
            "- The nearest validation and test chips lie "
            f"{nearest_chips_km(dataset, 'validation', 'test'):.1f} km apart, so validation "
            "and test scores are not fully independent."
        ),
        "",
        "## Imagery",
        "",
        "Orthophotos from OpenAerialMap:",
        "",
        *[
            f"- {title}, by {producer}, {licence}"
            for title, producer, licence in sources
        ],
        "",
        (
            "Province, district and municipality names come from the Nepal administrative "
            "boundaries of the Survey Department of Nepal, published by OCHA on the "
            "Humanitarian Data Exchange (<https://data.humdata.org/dataset/cod-ab-npl>, "
            "CC BY-IGO)."
        ),
        "",
        (
            "Road lines used to place the chips without damage come from OpenStreetMap "
            "(© OpenStreetMap contributors, ODbL, <https://www.openstreetmap.org/copyright>), "
            "read through Geofabrik's Postpass service."
        ),
        "",
        "## Licence",
        "",
        (
            "Shared under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The "
            "labels and chips are provided as they are, with no warranty. Credit the "
            "orthophoto producers listed above and cite the dataset below when using it."
        ),
        "",
        "## Citation",
        "",
        "```bibtex",
        "@misc{dahal_2026_roadsurfacenepal,",
        "  title = {Road surface damage in Nepal},",
        "  author = {Dahal, Ashmeera},",
        "  year = {2026},",
        "  publisher = {Hugging Face},",
        f"  url = {{https://huggingface.co/datasets/{repo_id}}}",
        "}",
        "```",
        "",
    ]
    return "\n".join(lines)
