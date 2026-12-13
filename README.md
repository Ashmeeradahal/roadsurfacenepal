# Roadsurfacenepal

A static map and table of the road surface damage drone flights in Nepal, published from `index.html`.

## Data

- `data.json`: flight quality checks and photo positions.
- `data.geojson`: flight footprints.
- `roadsurfacedamage_drone.geojson`: road damage labels.
- `streetlevel.geojson`: Mapillary street-level images, each tagged with the flights whose footprint covers it. The `streetlevel` folder builds this file; see its README.

The `dataset` folder builds a Hugging Face dataset of image chips from the drone labels; see its README.

Clicking a street-level image on the map opens it in a MapillaryJS viewer. The flight table steps aside and the map and image sit side by side, stacked on narrow screens. The map follows the viewer over the orthophoto and labels of the flights covering the image. Exit compare or the Esc key restores the table. In compare mode the map turns so the photo's view points up; untick Align with photo to keep north up and rotate by hand with Shift and two-finger scroll. Leaving compare mode turns the map back to north. Rotation uses the leaflet-rotate plugin (GPL-3.0). The viewer reads Mapillary through the client token in `MAPILLARY_VIEWER_TOKEN` in `index.html`, a website-only token with the READ scope.
