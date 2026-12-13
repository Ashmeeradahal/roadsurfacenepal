import argparse
from pathlib import Path

import rasterio
from datasets import DatasetDict, load_from_disk
from huggingface_hub import DatasetCard

from damage_dataset.build import build
from damage_dataset.card import card_text

METRES_PER_PIXEL = 0.02


def publish(output: Path, repo_id: str) -> None:
    dataset = load_from_disk(str(output / "hf"))
    if not isinstance(dataset, DatasetDict):
        raise TypeError(
            f"{output / 'hf'} holds one split, expected a dataset with splits"
        )
    dataset.push_to_hub(repo_id, private=True)
    card = DatasetCard.load(repo_id)
    card.data.license = "cc-by-4.0"
    card.text = card_text(dataset)
    card.push_to_hub(repo_id)
    print(
        f"published to https://huggingface.co/datasets/{repo_id}; a new repository is created private"
    )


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
    publish_command = commands.add_parser(
        "publish", help="upload the built dataset to Hugging Face"
    )
    publish_command.add_argument(
        "repo_id", help="for example ashmeera/roadsurfacenepal-drone"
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
    else:
        publish(arguments.output, arguments.repo_id)
