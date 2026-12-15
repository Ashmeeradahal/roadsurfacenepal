# Roadsurfacenepal

A static map of the road surface damage labels in Nepal and the drone flights they were drawn on, published from `index.html`. It shows the flights whose orthophoto carries labels, and three orthophotos by other makers with labels (Kirtipur Rooftop Tanks, Suryabinayak ward 1 and 2, Suryabinayak ward 10), listed in `OTHER_ORTHOPHOTOS` in `index.html` and credited under the CC BY 4.0 licence.

## Data

- `data.json`: every flight with its photo statistics, photo positions and OpenAerialMap orthophoto, which has to be the one its labels were drawn on. The page lists a flight when the label file has labels for it.
- `data.geojson`: flight footprints, drawn on the map as outlines.
- `roadsurfacedamage_drone.geojson`: all road damage labels, the single label file. Each label's `imagery_url` names the orthophoto it was drawn on. The `flight` property holds the number of the flight whose orthophoto a label was drawn on, and is null for labels on the other makers' orthophotos.
- `streetlevel.geojson`: Mapillary street-level images, each tagged with the flights whose footprint covers it. The `streetlevel` folder builds this file; see its README.

The Data menu in the header offers the label file, the flight footprints, and a TMS link that merges every orthophoto shown, for use in QGIS or similar. Where orthophotos overlap, the merged tiles show one of them, so a label's own `imagery_url` is the reliable view for review.

The `dataset` folder builds a Hugging Face dataset of image chips from the drone labels; see its README.

## Page

The header gives the number of flights, orthophotos and labels, and the range of ground resolution. The map shows each orthophoto's footprint with its flight numbers; several flights can share one orthophoto. The panel beside the map lists the flights and the other orthophotos with their label counts per class, and a search box filters them by road, place, folder or flight number. Every orthophoto and label stays on the map; labels show as dots from zoom 12 and as boxes from zoom 19. Where flight orthophotos overlap, the one with more labels is drawn on top. Picking a flight zooms to it, marks its outline and badge, and draws its orthophoto on top so its labels line up with the imagery under them. The panel then shows its label counts, orthophoto links, ground resolution, height, gimbal, overlap, camera, street-level coverage and folders.

Labels and street-level images are shown from the start. Clicking a blue street dot, or Open street view in a flight's panel, opens the photo in a MapillaryJS viewer beside the map, with the photo above the map on narrow screens. Open street view starts at the flight's photo with the most labels within 20 m. The viewer draws the labels within 50 m of the camera on the ground of the photo as rows of circles in their class colours, through its marker component. The marker component places them 2 m below the camera, so on slopes they can sit off the road surface.

The map follows the viewer over one orthophoto and its labels, since overlapping orthophotos can lie several metres apart: the selected flight if it covers the photo, otherwise the orthophoto already shown, otherwise the flight whose drone photos were nearest. Street-level positions can also be metres off, so the camera marker can be dragged to where the photo was taken, which also moves the labels in the photo; the following photos move by the same amount until street view closes or another orthophoto comes up. The shift is not saved. In street view the map turns so the photo's view points up; untick Align map with photo to keep north up and rotate by hand with Shift and two-finger scroll. Exit street view or the Esc key closes it and turns the map back to north. Rotation uses the leaflet-rotate plugin (GPL-3.0). The viewer reads Mapillary through the client token in `MAPILLARY_VIEWER_TOKEN` in `index.html`, a website-only token with the READ scope.
