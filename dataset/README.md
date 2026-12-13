# Drone dataset

Builds a Hugging Face dataset of road surface damage chips from the drone labels in `../roadsurfacedamage_drone.geojson`. Each chip is 1024 x 1024 pixels at 2 cm per pixel, read from the OpenAerialMap orthophoto the label was drawn on.

## Running

```
just setup
just run
just prepare-upload ashmeera/roadsurfacenepal
just publish ashmeera/roadsurfacenepal
```

`just run` writes the dataset to `output/hf`, readable with `datasets.load_from_disk`. `just prepare-upload` writes `output/hub`: the dataset as Parquet files in `drone/`, the `drone` configuration of the repository, two figures in `figures/` (one sample per class, objects per class and split), and the dataset card `README.md`. `just publish` uploads `output/hub` with the `hf` command line tool, creating the repository as public when it is new and replacing the `drone` Parquet files already on the Hub; it needs a Hugging Face login (`uv run hf auth login`).

To add labels, edit `../roadsurfacedamage_drone.geojson` and run again. Chips sit on a fixed grid in each orthophoto's UTM projection, so existing chips keep their names, and only new chips are downloaded; downloaded chips are kept in `cache/`.

## Steps

1. Labels cut into pieces at the edges of the labelling tiles are joined: pieces of one class, on one orthophoto, in different tiles, that lie within about 10 cm of each other become one object. Same-class labels that overlap inside one tile are written to `output/overlapping_labels.geojson` for checking, and left as they are.
2. Each object is placed on the first orthophoto in its imagery URL that has imagery under it, which is the one a mosaic URL shows.
3. Each orthophoto is divided into a grid of 20.48 m cells in its UTM projection (orthophotos stored in Web Mercator are warped to their UTM zone), and every cell an object touches becomes a chip. An object cut by a chip edge is clipped to the chip and kept when at least half of it, or at least 1 m of it, lies inside; its boxes describe the part inside, so rotated box corners can lie outside the image, mostly for clipped objects. A cell that shows damage labelled on another, overlapping orthophoto is left out, since that damage would be unlabelled in the chip. Chips are warped with cubic resampling.
4. Each chip gets the site from `../data.geojson`, or the orthophoto title for imagery outside the campaign, and the province, district and municipality at its centre from the Survey Department of Nepal boundaries published by OCHA on the Humanitarian Data Exchange (`cod-ab-npl`).
5. Each site's split is read from `splits.csv`. Orthophotos whose footprints overlap can show the same damage, so the build stops if two of them sit in different splits. A site missing from `splits.csv` also stops the build.

## Columns

| Column | Content |
|---|---|
| `image` | the chip |
| `chip_id` | orthophoto id, grid column and grid row |
| `view` | `drone` |
| `item_id`, `item_title`, `producer`, `licence` | the OpenAerialMap orthophoto |
| `site`, `province`, `district`, `municipality`, `longitude`, `latitude` | location of the chip centre |
| `metres_per_pixel`, `crs`, `bounds` | chip footprint in the UTM projection the orthophoto is gridded in |
| `objects` | per object: `bbox` as `[x, y, width, height]` in pixels, `obb` as four corners `x1, y1, ..., x4, y4`, `category`, and `sources` (drawn by hand or EdgeTAM) |

## Checks

`just lint` runs ruff and ty. `just test` runs the tests.
