import json
from dataclasses import dataclass
from urllib.request import urlopen

import numpy
import rasterio
from rasterio import CRS
from rasterio.enums import Resampling
from rasterio.io import DatasetReader
from rasterio.transform import from_origin
from rasterio.vrt import WarpedVRT
from rasterio.warp import transform, transform_geom
from rasterio.windows import Window
from shapely.geometry import mapping, shape
from shapely.geometry.base import BaseGeometry

STAC_ITEMS = "https://api.imagery.hotosm.org/stac/collections/openaerialmap/items"
# Opening a remote GeoTIFF otherwise lists its S3 folder first.
GDAL_OPTIONS = {"GDAL_DISABLE_READDIR_ON_OPEN": "EMPTY_DIR"}


@dataclass(frozen=True)
class Item:
    id: str
    title: str
    cog_url: str
    licence: str
    producer: str
    uploader: str
    footprint: BaseGeometry


def item_from_stac(stac_item: dict) -> Item:
    properties = stac_item["properties"]
    return Item(
        id=stac_item["id"],
        title=properties["title"],
        cog_url=stac_item["assets"]["visual"]["href"],
        licence=properties["license"],
        producer=properties["oam:producer_name"],
        uploader=properties["oam:uploader_name"],
        footprint=shape(stac_item["geometry"]),
    )


def fetch_item(item_id: str) -> Item:
    with urlopen(f"{STAC_ITEMS}/{item_id}", timeout=60) as response:
        return item_from_stac(json.load(response))


def utm_crs(longitude: float, latitude: float) -> CRS:
    zone = int((longitude + 180) // 6) + 1
    return CRS.from_epsg((32600 if latitude >= 0 else 32700) + zone)


def is_utm(crs: CRS) -> bool:
    code = crs.to_epsg()
    return code is not None and (32601 <= code <= 32660 or 32701 <= code <= 32760)


class Orthophoto:
    """One item's Cloud-Optimised GeoTIFF, read over HTTP and gridded in UTM metres."""

    def __init__(self, item: Item) -> None:
        self.item = item
        self.raster: DatasetReader = rasterio.open(item.cog_url)
        # Web Mercator units shrink with latitude, so such orthophotos are gridded in their UTM zone.
        centre = item.footprint.centroid
        self.grid_crs = (
            self.raster.crs if is_utm(self.raster.crs) else utm_crs(centre.x, centre.y)
        )

    def to_grid_crs(self, geometry: BaseGeometry) -> BaseGeometry:
        return shape(transform_geom("EPSG:4326", self.grid_crs, mapping(geometry)))

    def has_imagery_under(self, geometry: BaseGeometry) -> bool:
        point = shape(
            transform_geom("EPSG:4326", self.raster.crs, mapping(geometry))
        ).representative_point()
        return self.has_imagery_at(point.x, point.y)

    def has_imagery_over(self, bounds: tuple[float, float, float, float]) -> bool:
        """Imagery under the centre and near each corner of grid bounds."""
        xmin, ymin, xmax, ymax = bounds
        inset = (xmax - xmin) / 100
        xs = [xmin + inset, xmin + inset, xmax - inset, xmax - inset, (xmin + xmax) / 2]
        ys = [ymin + inset, ymax - inset, ymin + inset, ymax - inset, (ymin + ymax) / 2]
        raster_xs, raster_ys = transform(self.grid_crs, self.raster.crs, xs, ys)
        return all(
            self.has_imagery_at(x, y) for x, y in zip(raster_xs, raster_ys, strict=True)
        )

    def has_imagery_at(self, x: float, y: float) -> bool:
        """Whether the pixel at x, y in the raster's own projection holds data."""
        row, column = self.raster.index(x, y)
        if not (0 <= row < self.raster.height and 0 <= column < self.raster.width):
            return False
        window = Window.from_slices((row, row + 1), (column, column + 1))
        return bool(self.raster.read_masks(1, window=window)[0, 0])

    def read_chip(
        self, bounds: tuple[float, float, float, float], pixels: int
    ) -> numpy.ndarray:
        """RGB pixels of grid bounds warped to pixels x pixels, black where the orthophoto has no data.

        Opens its own handle on the GeoTIFF, so several threads can read chips at once.
        """
        xmin, _, xmax, ymax = bounds
        size = (xmax - xmin) / pixels
        with (
            rasterio.open(self.item.cog_url) as raster,
            WarpedVRT(
                raster,
                crs=self.grid_crs,
                transform=from_origin(xmin, ymax, size, size),
                width=pixels,
                height=pixels,
                resampling=Resampling.cubic,
            ) as warped,
        ):
            chip = warped.read([1, 2, 3], masked=True)
        return numpy.ma.filled(chip, 0).transpose(1, 2, 0)


def choose_orthophoto(
    geometry: BaseGeometry, orthophotos: list[Orthophoto]
) -> Orthophoto:
    """First orthophoto, in mosaic order, with imagery under the label, as the mosaic tiler draws it."""
    for orthophoto in orthophotos:
        if orthophoto.has_imagery_under(geometry):
            return orthophoto
    raise ValueError(
        f"label at {geometry.centroid} lacks imagery in orthophotos {[o.item.id for o in orthophotos]}"
    )
