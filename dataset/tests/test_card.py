from pathlib import Path

import pytest
from datasets import Dataset, DatasetDict, load_dataset
from huggingface_hub import DatasetCard
from PIL import Image

from damage_dataset import prepare_upload
from damage_dataset.build import FEATURES
from damage_dataset.card import nearest_chips_km, single_resolution_centimetres


def chip(category: str, longitude: float, metres_per_pixel: float = 0.02) -> dict:
    return {name: "x" for name in FEATURES} | {
        "chip_id": f"{category}_{longitude}",
        "image": Image.new("RGB", (1024, 1024)),
        "licence": "CC-BY-4.0",
        "metres_per_pixel": metres_per_pixel,
        "bounds": [0.0, 0.0, 20.48, 20.48],
        "longitude": longitude,
        "latitude": 28.0,
        "objects": [
            {
                "bbox": [10.0, 10.0, 40.0, 40.0],
                "category": category,
                "obb": [0.0] * 8,
                "polygon": [[10.0, 10.0, 50.0, 10.0, 50.0, 50.0]],
                "sources": ["hand"],
            }
        ],
    }


def splits(*rows_per_split: list[dict]) -> DatasetDict:
    return DatasetDict(
        {
            name: Dataset.from_list(rows, features=FEATURES)
            for name, rows in zip(
                ["train", "validation", "test"], rows_per_split, strict=True
            )
        }
    )


def test_uploaded_folder_loads_back_with_the_card_configs(tmp_path: Path) -> None:
    splits(
        [chip("pothole", 83.0), chip("other", 83.0)],
        [chip("edgebreak", 83.1)],
        [chip("pothole", 83.2)],
    ).save_to_disk(str(tmp_path / "hf"))

    prepare_upload(
        tmp_path,
        "someone/example",
        {"pothole": ("pothole_83.0", 0), "edgebreak": ("edgebreak_83.1", 0)},
    )

    hub = tmp_path / "hub"
    card = DatasetCard.load(hub / "README.md")
    data_files = {
        entry["split"]: str(hub / entry["path"])
        for entry in card.data.configs[0]["data_files"]
    }
    loaded = load_dataset("parquet", data_files=data_files)
    assert {split: data.num_rows for split, data in loaded.items()} == {
        "train": 2,
        "validation": 1,
        "test": 1,
    }
    assert loaded["train"].features["objects"].feature["category"].names == [
        "pothole",
        "edgebreak",
        "other",
    ]
    assert (
        "| 0 | pothole | Hole or depression in the road surface | 1 | 0 | 1 | 2 |"
        in card.text
    )
    assert "pothole 50/0/50 per cent; edgebreak 0/100/0 per cent" in card.text


def test_mixed_resolutions_stop_the_card() -> None:
    dataset = splits(
        [chip("pothole", 83.0)], [chip("pothole", 83.0, 0.03)], [chip("pothole", 83.0)]
    )
    with pytest.raises(ValueError, match="mix resolutions"):
        single_resolution_centimetres(dataset)


def test_nearest_chips_are_measured_between_the_closest_pair() -> None:
    dataset = splits(
        [chip("pothole", 90.0)],
        [chip("pothole", 83.0), chip("pothole", 84.0)],
        [chip("pothole", 83.01), chip("pothole", 85.0)],
    )
    # 0.01 degrees of longitude at 28 degrees north is about 0.982 km.
    assert nearest_chips_km(dataset, "validation", "test") == pytest.approx(
        0.982, abs=0.002
    )
