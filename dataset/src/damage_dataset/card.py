from collections import Counter

from datasets import DatasetDict

from damage_dataset.grid import CHIP_PIXELS
from damage_dataset.labels import CLASSES


def card_text(dataset: DatasetDict) -> str:
    columns = ["producer", "licence", "item_title", "metres_per_pixel"]
    rows = [row for split in dataset.values() for row in split.select_columns(columns)]
    resolutions = {round(row["metres_per_pixel"] * 100, 2) for row in rows}
    if len(resolutions) != 1:
        raise ValueError(f"chips mix resolutions {sorted(resolutions)} cm per pixel")
    (centimetres,) = resolutions
    sources = sorted(
        {(row["item_title"], row["producer"], row["licence"]) for row in rows}
    )
    licences = sorted({licence for _, _, licence in sources})
    if licences != ["CC-BY-4.0"]:
        raise ValueError(
            f"orthophoto licences {licences} differ from the CC-BY-4.0 the card states"
        )
    counts = {
        split: Counter(
            damage["category"] for objects in data["objects"] for damage in objects
        )
        for split, data in dataset.items()
    }
    count_lines = "\n".join(
        f"| {split} | {data.num_rows} | "
        + " | ".join(str(counts[split][index]) for index in range(len(CLASSES)))
        + " |"
        for split, data in dataset.items()
    )
    source_lines = "\n".join(
        f"- {title}, by {producer}, {licence}" for title, producer, licence in sources
    )
    return f"""# Road surface damage in Nepal, drone chips

Road surface damage labelled on drone orthophotos in Nepal, cut into chips of {CHIP_PIXELS} x {CHIP_PIXELS} pixels at {centimetres:g} cm per pixel. Classes: {", ".join(CLASSES)}.

## Contents

| Split | Chips | {" | ".join(CLASSES)} |
|---|---|{"---|" * len(CLASSES)}
{count_lines}

Each row is one chip with its location (site, province, district, municipality, chip centre), the orthophoto it was cut from, and its objects. `bbox` is `[x, y, width, height]` in pixels from the top-left corner; `obb` gives the four corners of the rotated box as `x1, y1, ..., x4, y4` in pixels; `sources` says whether the label was drawn by hand or with EdgeTAM. For an object clipped at the chip edge, both boxes describe the part inside the chip; rotated box corners can lie outside the image, mostly for clipped objects.

Labels cut at the edges of the labelling tiles are joined into one object. An object cut by a chip edge is clipped to the chip and kept when at least half of it, or at least 1 m of it, lies inside. Chips are cut on a 20.48 m grid in the orthophoto's UTM zone. A chip that would show damage labelled on another, overlapping orthophoto is left out. Chips are assigned to splits by site, and orthophotos whose footprints overlap share a split.

## Imagery

Orthophotos from OpenAerialMap:

{source_lines}

Province, district and municipality names come from the Nepal administrative boundaries of the Survey Department of Nepal, published by OCHA on the Humanitarian Data Exchange (https://data.humdata.org/dataset/cod-ab-npl, CC BY-IGO).

## Licence

The labels and chips are shared under CC BY 4.0. Credit the orthophoto producers listed above when using the chips.
"""
