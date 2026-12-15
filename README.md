# Roadsurfacenepal

A static map and table of the road surface damage drone flights in Nepal, published from `index.html`.

## Data

- `data.json`: flight quality checks, photo positions and each flight's OpenAerialMap orthophoto, which has to be the one its labels were drawn on.
- `data.geojson`: flight footprints.
- `roadsurfacedamage_drone.geojson`: road damage labels. The `flight` property holds the number of the flight whose orthophoto a label was drawn on, and is null for labels on orthophotos outside these flights.
- `streetlevel.geojson`: Mapillary street-level images, each tagged with the flights whose footprint covers it. The `streetlevel` folder builds this file; see its README.

The `dataset` folder builds a Hugging Face dataset of image chips from the drone labels; see its README.

Clicking a street-level image on the map opens it in a MapillaryJS viewer. The flight table steps aside and the map and image sit side by side, stacked on narrow screens. The map follows the viewer over one orthophoto and the labels drawn on it, since overlapping orthophotos can lie several metres apart: the selected flight if it covers the image and has an orthophoto, otherwise the orthophoto already shown, otherwise the nearest flight, labelled flights first. Street-level positions can also be metres off, so the camera marker can be dragged to where the photo was taken; the following photos move by the same amount until compare mode closes or another orthophoto comes up. The shift is not saved. Picking another flight on the map closes compare mode. In the overview, the orthophoto of the flight with more labels is drawn on top, so the labels of a flight below it can look shifted until that flight is selected. Exit compare or the Esc key restores the table. In compare mode the map turns so the photo's view points up; untick Align with photo to keep north up and rotate by hand with Shift and two-finger scroll. Leaving compare mode turns the map back to north. Rotation uses the leaflet-rotate plugin (GPL-3.0). The viewer reads Mapillary through the client token in `MAPILLARY_VIEWER_TOKEN` in `index.html`, a website-only token with the READ scope.
