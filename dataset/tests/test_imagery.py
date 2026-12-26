from pathlib import Path

import numpy
import pytest
import rasterio
from datasets import Dataset
from PIL import Image
from rasterio.transform import from_origin
from rasterio.warp import transform_bounds, transform_geom
from shapely.geometry import LineString, box, mapping, shape
from shapely.geometry.base import BaseGeometry

from damage_dataset.build import (
    FEATURES,
    chip_record,
    chips_of_orthophoto,
    keep_uploader,
    labelled_on_other_orthophotos,
    labels_in_footprint,
    negative_chips,
    records_of,
)
from damage_dataset.dissolve import DamageObject
from damage_dataset.imagery import Item, Orthophoto, choose_orthophoto
from damage_dataset.locations import Municipalities

# A 100 x 100 pixel orthophoto at 1 cm in UTM 44N, west edge at 500000 m, north edge at 3100001 m.
WEST, NORTH, RESOLUTION = 500000.0, 3100001.0, 0.01
UTM = "EPSG:32644"


def write_raster(
    path: Path,
    crs: str,
    west: float,
    north: float,
    resolution: float,
    has_data: bool,
    nodata_columns: int = 0,
) -> None:
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=100,
        height=100,
        count=3,
        dtype="uint8",
        crs=crs,
        transform=from_origin(west, north, resolution, resolution),
    ) as raster:
        raster.write(numpy.full((3, 100, 100), 200, dtype="uint8"))
        mask = numpy.full((100, 100), 255 if has_data else 0, dtype="uint8")
        mask[:, :nodata_columns] = 0
        raster.write_mask(mask)


def orthophoto_from(path: Path, name: str, uploader: str = "uploader") -> Orthophoto:
    with rasterio.open(path) as raster:
        footprint = box(*transform_bounds(raster.crs, "EPSG:4326", *raster.bounds))
    return Orthophoto(
        Item(name, name, str(path), "CC-BY-4.0", "someone", uploader, footprint)
    )


def orthophoto(
    tmp_path: Path, name: str, has_data: bool = True, uploader: str = "uploader"
) -> Orthophoto:
    path = tmp_path / f"{name}.tif"
    write_raster(path, UTM, WEST, NORTH, RESOLUTION, has_data)
    return orthophoto_from(path, name, uploader)


def in_degrees(geometry: BaseGeometry) -> BaseGeometry:
    return shape(transform_geom(UTM, "EPSG:4326", mapping(geometry)))


LABEL = box(WEST + 0.4, NORTH - 0.6, WEST + 0.6, NORTH - 0.4)


def damage_at(geometry: BaseGeometry, item_id: str) -> DamageObject:
    return DamageObject(
        "edgebreak", in_degrees(geometry), (item_id,), ("drawn by hand",)
    )


def test_first_orthophoto_with_imagery_under_the_label_is_chosen(
    tmp_path: Path,
) -> None:
    empty, full = orthophoto(tmp_path, "empty", False), orthophoto(tmp_path, "full")
    assert choose_orthophoto(in_degrees(LABEL), [empty, full]) is full


def test_label_without_imagery_in_any_orthophoto_raises(tmp_path: Path) -> None:
    empty = orthophoto(tmp_path, "empty", False)
    with pytest.raises(ValueError, match="lacks imagery"):
        choose_orthophoto(in_degrees(LABEL), [empty])


def test_chip_is_warped_to_the_requested_size_and_black_outside_the_orthophoto(
    tmp_path: Path,
) -> None:
    full = orthophoto(tmp_path, "full")
    pixels = full.read_chip((WEST, NORTH - 2.0, WEST + 2.0, NORTH), 50)
    assert pixels.shape == (50, 50, 3)
    assert pixels[5, 5].tolist() == [200, 200, 200]
    assert pixels[45, 45].tolist() == [0, 0, 0]


def test_web_mercator_orthophoto_is_gridded_and_read_in_its_utm_zone(
    tmp_path: Path,
) -> None:
    path = tmp_path / "mercator.tif"
    # About 83.5 E, 28.2 N, where one Web Mercator unit is about 0.88 ground metres.
    write_raster(path, "EPSG:3857", 9295150.0, 3275500.0, 0.02, True)
    mercator = orthophoto_from(path, "mercator")
    assert mercator.grid_crs.to_epsg() == 32644
    centre = mercator.to_grid_crs(mercator.item.footprint.centroid)
    pixels = mercator.read_chip(
        (centre.x - 0.2, centre.y - 0.2, centre.x + 0.2, centre.y + 0.2), 20
    )
    assert pixels[10, 10].tolist() == [200, 200, 200]


def test_object_across_a_chip_edge_is_clipped_there_and_whole_in_the_next_chip(
    tmp_path: Path,
) -> None:
    full = orthophoto(tmp_path, "full")
    metres_per_pixel = 0.01
    stride = 10.24
    edge = stride * (WEST // stride + 1)
    geometry = box(edge - 1.5, NORTH - 0.7, edge + 1.5, NORTH - 0.3)
    damage = damage_at(geometry, "full")
    chips = chips_of_orthophoto(full, [(damage, geometry)], [], metres_per_pixel)
    column, row = int(WEST // stride), int((NORTH - 0.7) // stride)
    widths = {chip.id: chip.objects[0].bbox[2] for chip in chips}
    assert [
        widths[f"full_{column + step}_{row}"] for step in (-1, 0, 1)
    ] == pytest.approx([150.0, 300.0, 150.0])


def test_chip_showing_damage_labelled_on_an_overlapping_orthophoto_is_left_out(
    tmp_path: Path,
) -> None:
    first = orthophoto(tmp_path, "first")
    other_label = LABEL.buffer(0.1)
    placed = {
        "first": [(damage_at(LABEL, "first"), LABEL)],
        "second": [(damage_at(other_label, "second"), other_label)],
    }
    elsewhere = labelled_on_other_orthophotos(first, placed)
    assert len(elsewhere) == 1
    assert (
        chips_of_orthophoto(first, placed["first"], elsewhere, metres_per_pixel=0.02)
        == []
    )


def test_chip_record_carries_the_outline_of_the_damage(tmp_path: Path) -> None:
    full = orthophoto(tmp_path, "full")
    chip = chips_of_orthophoto(full, [(damage_at(LABEL, "full"), LABEL)], [], 0.01)[0]
    around = {
        "type": "Feature",
        "properties": {"adm1_name": "P", "adm2_name": "D", "adm3_name": "M"},
        "geometry": mapping(in_degrees(LABEL.buffer(1000))),
    }
    municipalities = Municipalities({"features": [around]})
    record = chip_record(chip, tmp_path / "chip.jpg", "site", municipalities, 0.01)
    (outline,) = record["objects"][0]["polygon"]
    x, y, width, height = record["objects"][0]["bbox"]
    assert len(outline) == 8
    assert (min(outline[::2]), max(outline[::2])) == pytest.approx((x, x + width))
    assert (min(outline[1::2]), max(outline[1::2])) == pytest.approx((y, y + height))


def test_record_encodes_class_names_and_the_chip_image(tmp_path: Path) -> None:
    image_path = tmp_path / "chip.png"
    Image.new("RGB", (1024, 1024)).save(image_path)
    record = {name: None for name in FEATURES} | {
        "image": image_path,
        "bounds": [0.0, 0.0, 20.48, 20.48],
        "objects": [
            {
                "bbox": [1.0, 2.0, 3.0, 4.0],
                "category": "edgebreak",
                "obb": [0.0] * 8,
                "polygon": [[1.0, 2.0, 4.0, 2.0, 4.0, 6.0]],
                "sources": ["EdgeTAM"],
            }
        ],
    }
    dataset = Dataset.from_generator(
        records_of,
        features=FEATURES,
        gen_kwargs={"records": [record]},
        cache_dir=str(tmp_path / "arrow"),
    )
    row = dataset[0]
    assert row["objects"][0]["category"] == 1
    assert row["image"].size == (1024, 1024)


def test_objects_on_another_uploaders_orthophoto_are_left_out(tmp_path: Path) -> None:
    own = orthophoto(tmp_path, "own", uploader="me")
    other = orthophoto(tmp_path, "other", uploader="someone else")
    placed = {
        "own": [(damage_at(LABEL, "own"), LABEL)],
        "other": [(damage_at(LABEL, "other"), LABEL)],
    }
    kept = keep_uploader(placed, {"own": own, "other": other}, "me")
    assert list(kept) == ["own"]


# Chips of about 0.2 m, so the 1 m test orthophoto holds several of them.
SMALL = 0.0001
STRIDE = 2048 * SMALL / 2
# A road crossing the test orthophoto from west to east, through LABEL.
ROAD = LineString([(WEST, NORTH - 0.5), (WEST + 1.0, NORTH - 0.5)])


def test_negative_chips_are_centred_on_the_road_and_touch_no_label(
    tmp_path: Path,
) -> None:
    full = orthophoto(tmp_path, "full")
    negatives = negative_chips(full, [ROAD], [LABEL], SMALL, count=1000)
    assert negatives
    for chip in negatives:
        assert chip.objects == []
        assert not box(*chip.bounds).intersects(LABEL)
        assert box(*chip.bounds).centroid.distance(ROAD) <= STRIDE / 2


def test_negative_chip_needs_imagery_near_every_corner(tmp_path: Path) -> None:
    # The west 30 cm of the orthophoto has no data, so cells reaching into it are left out.
    path = tmp_path / "edge.tif"
    write_raster(path, UTM, WEST, NORTH, RESOLUTION, True, nodata_columns=30)
    edge = orthophoto_from(path, "edge")
    negatives = negative_chips(edge, [ROAD], [LABEL], SMALL, count=1000)
    assert negatives
    inset = 2048 * SMALL / 100
    assert all(chip.bounds[0] + inset >= WEST + 0.30 for chip in negatives)


def test_negative_sample_is_capped_by_count_and_repeats_between_runs(
    tmp_path: Path,
) -> None:
    full = orthophoto(tmp_path, "full")
    first = negative_chips(full, [ROAD], [LABEL], SMALL, count=2)
    second = negative_chips(full, [ROAD], [LABEL], SMALL, count=2)
    assert len(first) == 2
    assert [chip.id for chip in first] == [chip.id for chip in second]


def test_labels_of_other_orthophotos_count_only_inside_this_footprint(
    tmp_path: Path,
) -> None:
    first = orthophoto(tmp_path, "first")
    inside = LABEL
    outside = box(WEST + 50.0, NORTH - 50.5, WEST + 50.2, NORTH - 50.3)
    placed = {
        "first": [(damage_at(LABEL, "first"), LABEL)],
        "second": [
            (damage_at(inside, "second"), inside),
            (damage_at(outside, "second"), outside),
        ],
    }
    found = labels_in_footprint(first, placed)
    assert len(found) == 1
    assert found[0].equals_exact(inside, tolerance=1e-6)
