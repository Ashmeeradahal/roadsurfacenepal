from collections import Counter
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import scienceplots  # noqa: F401  registers the SciencePlots styles
from datasets import DatasetDict
from matplotlib import patheffects
from matplotlib.patches import Rectangle
from matplotlib.ticker import StrMethodFormatter

from damage_dataset.card import class_counts
from damage_dataset.labels import CLASSES

# Chip id and object index of the example shown for each class, picked for clarity.
SAMPLES = {
    "pothole": ("429d7d1d-c2b4-45d3-86fb-9d76eaa662b4_73337_305574", 0),
    "edgebreak": ("69ff1280-fe9e-4e58-a9cb-b623857220f9_72592_305400", 14),
    "other": ("40e923b7-aedd-415b-a600-3e1437ae2cac_73653_305774", 1),
}

plt.style.use(["science", "grayscale", "no-latex"])
plt.rcParams["font.size"] = 10


def draw_class_counts(dataset: DatasetDict, output_path: Path) -> None:
    counts = class_counts(dataset)
    totals = sum(counts.values(), Counter())
    ordered = sorted(CLASSES, key=lambda name: totals[name])
    figure, axes = plt.subplots(figsize=(4.5, 0.35 * len(ordered) + 0.9))
    start = [0] * len(ordered)
    bars = None
    for split, shade in zip(map(str, dataset), ["0.25", "0.55", "0.85"], strict=True):
        values = [counts[split][name] for name in ordered]
        bars = axes.barh(
            range(len(ordered)),
            values,
            left=start,
            color=shade,
            edgecolor="black",
            linewidth=0.5,
            label=split,
        )
        start = [left + value for left, value in zip(start, values, strict=True)]
    if bars is None:
        raise ValueError("dataset has no splits")
    axes.bar_label(bars, labels=[f"{totals[name]:,}" for name in ordered], padding=3)
    axes.set_yticks(range(len(ordered)), ordered)
    axes.set_xlabel("Boxes")
    axes.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    axes.set_xlim(0, max(totals.values()) * 1.25)
    axes.minorticks_off()
    axes.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncols=3, frameon=False)
    figure.tight_layout()
    figure.savefig(output_path, dpi=200)
    plt.close(figure)


def sample_objects(
    dataset: DatasetDict, samples: dict[str, tuple[str, int]]
) -> dict[str, tuple[str, int, list[float]]]:
    """The hand-picked object of each class, as split, row and bbox."""
    rows = {
        chip_id: (str(split), row)
        for split, data in dataset.items()
        for row, chip_id in enumerate(data["chip_id"])
    }
    found = {}
    for name, (chip_id, index) in samples.items():
        if chip_id not in rows:
            raise ValueError(
                f"sample chip {chip_id} for {name} is missing from the dataset"
            )
        split, row = rows[chip_id]
        damage = dataset[split][row]["objects"][index]
        if CLASSES[damage["category"]] != name:
            raise ValueError(f"object {index} of sample chip {chip_id} is not a {name}")
        found[name] = (split, row, damage["bbox"])
    return found


def draw_class_samples(
    dataset: DatasetDict, samples: dict[str, tuple[str, int]], output_path: Path
) -> None:
    samples_found = sample_objects(dataset, samples)
    figure, axes_row = plt.subplots(
        1, len(samples_found), figsize=(1.7 * len(samples_found), 1.9), squeeze=False
    )
    for axes, (name, (split, row, bbox)) in zip(
        axes_row.flat, samples_found.items(), strict=True
    ):
        photo = dataset[split][row]["image"].convert("RGB")
        x, y, width, height = bbox
        side = min(max(width, height, 64) * 2, photo.width, photo.height)
        left = max(0, min(photo.width - side, x + width / 2 - side / 2))
        top = max(0, min(photo.height - side, y + height / 2 - side / 2))
        axes.imshow(photo.crop((left, top, left + side, top + side)))
        outline = Rectangle(
            (x - left, y - top),
            width,
            height,
            fill=False,
            edgecolor="white",
            linewidth=1.5,
        )
        outline.set_path_effects(
            [patheffects.withStroke(linewidth=3, foreground="black")]
        )
        axes.add_patch(outline)
        axes.set_title(name)
        axes.axis("off")
    figure.tight_layout()
    figure.savefig(output_path, dpi=200)
    plt.close(figure)
