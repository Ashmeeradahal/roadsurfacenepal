# Drone dataset

Builds a Hugging Face dataset of road surface damage chips from the drone labels in `../roadsurfacedamage_drone.geojson`, on the orthophotos the OpenAerialMap account `ashmeeradahal04` uploaded (`UPLOADER` in `src/damage_dataset/build.py`); labels on other uploaders' orthophotos are left out. Each chip is 2048 x 2048 pixels at 1 cm per pixel, read from the OpenAerialMap orthophoto the label was drawn on.

## Running

```
just setup
just run
just prepare-upload ashmeera/roadsurfacenepal
just publish ashmeera/roadsurfacenepal
```

`just run` writes the dataset to `output/hf`, readable with `datasets.load_from_disk`. `just prepare-upload` writes `output/hub`: the dataset as Parquet files in `drone/`, the `drone` configuration of the repository, two figures in `figures/` (one sample per class, objects per class and split), and the dataset card `README.md`. `just publish` uploads `output/hub` with the `hf` command line tool, creating the repository as public when it is new and replacing the `drone` Parquet files already on the Hub; it needs a Hugging Face login (`uv run hf auth login`).

The sample chips in the class figure are named in `SAMPLES` in `src/damage_dataset/figures.py` and have to be chosen again when the chip grid changes. `uv run damage-dataset --output <folder> build` writes the dataset to another folder.

To add labels, edit `../roadsurfacedamage_drone.geojson` and run again. `uv run damage-dataset merge-review <export>...` adds the files exported from the website's review mode: drawn boxes become labels with `source` set to `drawn in review` and the `tile_id` of the zoom 21 tile under their centre, removed labels are deleted, relabelled labels take the export's `damage` class and keep their other properties, and the reviewed flights are added to the file's `reviewed_flights` list. It stops when a box is already in the file or in more than one export, a removed or relabelled label is missing from it or is both removed and relabelled, a label is relabelled to two classes, or a box lacks a known class, flight or orthophoto. Chips sit on a fixed grid in each orthophoto's UTM projection, so existing chips keep their names, and only new chips are downloaded; downloaded chips are kept in `cache/`.

## Steps

1. Labels cut into pieces at the edges of the labelling tiles are joined: pieces of one class, on one orthophoto, in different tiles, that lie within about 10 cm of each other become one object. Same-class labels that overlap inside one tile are written to `output/overlapping_labels.geojson` for checking, and left as they are.
2. Each object is placed on the first orthophoto in its imagery URL that has imagery under it, which is the one a mosaic URL shows.
3. Each orthophoto is covered by 20.48 m cells that start 10.24 m apart in its UTM projection (orthophotos stored in Web Mercator are warped to their UTM zone), and every cell that keeps at least one object becomes a chip. Neighbouring chips overlap by half, so an object up to 10.24 m long is whole in at least one of them, unless that chip is left out. An object cut by a chip edge is clipped to the chip and kept when at least half of it, or a part at least 1 m long and 0.2 m wide, lies inside; a smaller part stays visible in the chip without a label. Its boxes describe the part inside, so rotated box corners can lie outside the image, mostly for clipped objects. A cell that shows damage labelled on another, overlapping orthophoto is left out, since that damage would be unlabelled in the chip. Chips are warped with cubic resampling and stored as JPEG at quality 95, which keeps the files small. Orthophotos have native pixels of about 0.8 to 5.6 cm, so chips from the coarser ones are enlarged.
4. Chips without damage are added per orthophoto, taking the 10% default share of HOT's fAIr (`backend/datasets/tile_selection.py` in `hotosm/fAIr`), counted here over the orthophoto's chips with damage only, placed on the labelled roads. The road lines come from OpenStreetMap through Geofabrik's Postpass service (`https://postpass.geofabrik.de`): roads for vehicles over the orthophoto's footprint (`ROAD_TYPES` in `src/damage_dataset/roads.py`), saved in `cache/osm_roads/` so later builds reuse them. Roads within `ROAD_DISTANCE_METRES` (15 m) of one of the orthophoto's labels count as labelled roads. Candidates are the cells whose centre lies within half a grid step of such a road, that touch no label of this orthophoto and no label of another orthophoto lying inside this orthophoto's footprint, and that have imagery under their centre and near each corner. The sample is seeded by the orthophoto id and numbers `NEGATIVE_SHARE` in `src/damage_dataset/roads.py` (one tenth) of the orthophoto's chips with damage, rounded up. Their `objects` list is empty.
5. Each chip gets the site from `../data.geojson`, or the orthophoto title for imagery outside the campaign, and the province, district and municipality at its centre from the Survey Department of Nepal boundaries published by OCHA on the Humanitarian Data Exchange (`cod-ab-npl`).
6. Each orthophoto's split is read from `splits.csv`, keyed by OpenAerialMap item id, with the title for reading. The orthophotos are grouped so that each class falls about 70/15/15 across train, validation and test. Orthophotos whose footprints overlap can show the same damage, so the build stops if two of them sit in different splits. An orthophoto missing from `splits.csv` also stops the build. The build prints the count and share of each class per split.

## Columns

| Column | Content |
|---|---|
| `image` | the chip |
| `chip_id` | orthophoto id, grid column and grid row |
| `view` | `drone` |
| `item_id`, `item_title`, `producer`, `licence` | the OpenAerialMap orthophoto |
| `site`, `province`, `district`, `municipality`, `longitude`, `latitude` | location of the chip centre |
| `metres_per_pixel`, `crs`, `bounds` | chip footprint in the UTM projection the orthophoto is gridded in |
| `objects` | per object: `bbox` as `[x, y, width, height]` in pixels, `obb` as four corners `x1, y1, ..., x4, y4`, `polygon` as the labelled outline inside the chip (one list `x1, y1, x2, y2, ...` per part), `category`, and `sources` (drawn by hand, drawn in the website's review mode, or EdgeTAM) |

## Checks

`just lint` runs ruff and ty. `just test` runs the tests.
