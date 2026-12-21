import argparse
import math
import shutil
from pathlib import Path

import rasterio
from datasets import DatasetDict, load_from_disk

from damage_dataset.build import build
from damage_dataset.card import CONFIG, COUNTS_FIGURE, SAMPLES_FIGURE, card_text
from damage_dataset.figures import SAMPLES, draw_class_counts, draw_class_samples
from damage_dataset.review import merge_review_files

METRES_PER_PIXEL = 0.01
# The default shard size of Dataset.push_to_hub.
MAX_SHARD_BYTES = 500_000_000


def prepare_upload(
    output: Path, repo_id: str, samples: dict[str, tuple[str, int]] = SAMPLES
) -> None:
    """Write the Parquet shards, figures and card to upload into output/hub."""
    dataset = load_from_disk(str(output / "hf"))
    if not isinstance(dataset, DatasetDict):
        raise TypeError(
            f"{output / 'hf'} holds one split, expected a dataset with splits"
        )
    hub = output / "hub"
    if hub.exists():
        shutil.rmtree(hub)
    (hub / CONFIG).mkdir(parents=True)
    (hub / "figures").mkdir()
    for split, data in dataset.items():
        shards = math.ceil(data.data.nbytes / MAX_SHARD_BYTES)
        for index in range(shards):
            data.shard(shards, index, contiguous=True).to_parquet(
                hub / CONFIG / f"{split}-{index:05d}-of-{shards:05d}.parquet"
            )
    draw_class_samples(dataset, samples, hub / SAMPLES_FIGURE)
    draw_class_counts(dataset, hub / COUNTS_FIGURE)
    (hub / "README.md").write_text(card_text(dataset, repo_id))
    print(f"{hub} is ready for upload to {repo_id}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Build the Nepal road surface damage dataset from drone orthophotos."
    )
    parser.add_argument("--output", type=Path, default=Path("output"))
    commands = parser.add_subparsers(dest="command", required=True)
    build_command = commands.add_parser(
        "build", help="cut chips and write the dataset to the output folder"
    )
    build_command.add_argument(
        "--labels", type=Path, default=Path("../roadsurfacedamage_drone.geojson")
    )
    build_command.add_argument("--flights", type=Path, default=Path("../data.geojson"))
    build_command.add_argument("--splits", type=Path, default=Path("splits.csv"))
    build_command.add_argument("--cache", type=Path, default=Path("cache"))
    build_command.add_argument(
        "--metres-per-pixel", type=float, default=METRES_PER_PIXEL
    )
    prepare_command = commands.add_parser(
        "prepare-upload",
        help="write the Parquet shards, figures and card for Hugging Face",
    )
    prepare_command.add_argument(
        "repo_id", help="for example ashmeera/roadsurfacenepal"
    )
    merge_command = commands.add_parser(
        "merge-review",
        help="add the boxes and removals of review exports to the label file",
    )
    merge_command.add_argument("exports", type=Path, nargs="+")
    merge_command.add_argument(
        "--labels", type=Path, default=Path("../roadsurfacedamage_drone.geojson")
    )
    arguments = parser.parse_args()
    if arguments.command == "build":
        # Opening a remote GeoTIFF otherwise lists its S3 folder first.
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
            build(
                arguments.labels,
                arguments.flights,
                arguments.splits,
                arguments.cache,
                arguments.output,
                arguments.metres_per_pixel,
            )
    elif arguments.command == "merge-review":
        merge_review_files(arguments.labels, arguments.exports)
    else:
        prepare_upload(arguments.output, arguments.repo_id)
