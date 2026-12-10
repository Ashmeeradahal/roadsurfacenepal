# Street-level imagery

Builds `../streetlevel.geojson` for the website. It reads the Mapillary links in `links.csv`, downloads every image of each link's sequence from the Mapillary Graph API, and tags each image with the drone flights whose footprint in `../data.geojson` covers its position. Positions and headings are Mapillary's `computed_geometry` and `computed_compass_angle`, the values after its image processing.

## Running

The Mapillary API needs a client token from https://www.mapillary.com/dashboard/developers with the READ scope. Pass it through the `MAPILLARY_TOKEN` environment variable.

```
just setup
MAPILLARY_TOKEN="$(cat ~/.config/mapillary/token)" just run
```

To add imagery, append the image's Mapillary link to `links.csv` and run again. The link must carry the image ID as its `pKey` parameter.

## Checks

`just lint` runs ruff and ty. `just test` runs the tests.
