# Road Surface Damage Mapping, Nepal

A static map of road surface damage labels in Nepal, with the drone flights they were drawn on and Mapillary street-level images of the same roads, published from `index.html`. It shows the flights whose orthophoto carries labels, and three orthophotos by other makers with labels (Kirtipur Rooftop Tanks, Suryabinayak ward 1 and 2, Suryabinayak ward 10), listed in `OTHER_ORTHOPHOTOS` in `index.html` and credited under the CC BY 4.0 licence.

## Data

- `data.json`: every flight with its photo statistics, photo positions and OpenAerialMap orthophoto, which has to be the one its labels were drawn on. The page lists a flight when the label file has labels for it.
- `data.geojson`: flight footprints, drawn on the map as outlines.
- `roadsurfacedamage_drone.geojson`: all road damage labels, the single label file. Each label's `imagery_url` names the orthophoto it was drawn on. The `flight` property holds the number of the flight whose orthophoto a label was drawn on, and is null for labels on the other makers' orthophotos.
- `aois.geojson`: the extent of each orthophoto with labels, with its title, OpenAerialMap id, flights, site, label count, capture date, maker, licence, TMS link and OpenAerialMap page, for use in QGIS or similar. The page itself reads other files; `flights` and `site` are null for the other makers' orthophotos.
- `streetlevel.geojson`: Mapillary street-level images, each tagged with the flights whose footprint covers it. The `streetlevel` folder builds this file; see its README.

The Data menu in the header offers the label file, the flight footprints, and a TMS link that merges every orthophoto shown, for use in QGIS or similar. Where orthophotos overlap, the merged tiles show one of them, so a label's own `imagery_url` is the reliable view for review.

The `dataset` folder builds a Hugging Face dataset of image chips from the drone labels; see its README.

## Page

The page uses MapLibre GL JS 6.22.0 (BSD-3-Clause) for the map, Shoelace 2.20.1 (MIT) for the controls and Lucide icons (ISC), all loaded from CDNs. MapLibre draws the map with WebGL2, which the browser must support.

The header gives the number of drone flights, orthophotos, damage labels and street photos, the range of ground resolution, and the dates flown. Clicking the label total shows the count and share of each damage class. The map shows each orthophoto's footprint with its flight numbers; several flights can share one orthophoto. Zoomed out, the numbers shrink to dots. The panel beside the map lists the flights and the other orthophotos with their label counts per class, and a search box filters them by road, place, folder or flight number. A small camera mark beside a flight number means street-level photos cover that flight.

Every orthophoto and label stays on the map; labels show as dots from zoom 12 and as boxes from zoom 19, above the orthophotos. Where flight orthophotos overlap, the one with more labels is drawn on top. Picking a flight zooms to it, marks its outline and badge, and draws its orthophoto on top so its labels line up with the imagery under them. The panel then shows its label counts, orthophoto links, ground resolution, height, gimbal, overlap, camera, street-level coverage and folders.

Pinching on a trackpad, two-finger scrolling and a mouse wheel all zoom; dragging moves the map; right-drag or Ctrl-drag rotates it. The address bar keeps the view as `#map=zoom/latitude/longitude/bearing`, the bearing only when the map is turned, so a copied link opens at the same place.

Labels and street-level images are shown from the start. Clicking a blue street dot, or Street view in a flight's panel, opens the photo in a MapillaryJS viewer, with the map and the photo side by side in equal halves, and the photo above the map on narrow screens. Street view starts at the flight's photo with the most labels within 20 m and zooms the map to at least zoom 20, so the orthophoto and the photo can be compared. The viewer draws the labels within 50 m of the camera on the ground of the photo as rows of circles in their class colours, through its marker component. The marker component places them 2 m below the camera, so on slopes they can sit off the road surface.

The map follows the viewer over one orthophoto and its labels, since overlapping orthophotos can lie several metres apart: the selected flight if it covers the photo, otherwise the orthophoto already shown, otherwise the flight whose drone photos were nearest. Street-level positions can also be metres off, so the camera marker can be dragged to where the photo was taken, which also moves the labels in the photo; the following photos move by the same amount until street view closes or another orthophoto comes up. The shift is not saved. In street view the map turns so the photo's view points up; switch off Align map to keep north up. With Follow map on, the map stays where it is put and stops turning, and dragging it moves the photo to the street photo nearest the map's centre, within 50 m and on the same orthophoto; zooming or turning the map leaves the photo where it is. Align map is off while Follow map is on. The close button or the Esc key closes street view and turns the map back to north. The viewer reads Mapillary through the client token in `MAPILLARY_VIEWER_TOKEN` in `index.html`, a website-only token with the READ scope.

## Review mode

Opening the page with `#review` in its address starts review mode. It loads Terra Draw 1.40.0 (MIT) and its MapLibre adapter 1.5.0 (MIT) from a CDN, and its code sits in `review.js`.

When a flight is open, or in street view, a toolbar floats on the map for that flight; in street view it follows the flight beside the photo. Keys 1, 2 and 3, or the buttons, pick Pothole, Edge break or Other, and D or the Draw switch turns drawing on. With drawing on, clicking the start and the end of the damage draws a line along it, and a third click sets the box's width; drawing stays on for the next one; D or Esc turns it off so the map can be dragged again. Clicking a drawn box selects it; it can then be dragged to move it, turned by holding R while dragging it, and deleted with Backspace, Delete or the bin button. Clicking one of the flight's existing labels marks it as removed and turns it grey; clicking it again brings it back. Undo, or Cmd+Z (Ctrl+Z elsewhere), reverses the last box or label change. The count of added and removed labels in the toolbar opens a list of them for the flight; clicking a row zooms to its box or label and selects the box, and its button deletes the box or brings the label back. The Reviewed switch marks the flight, which then shows a check in the list, and the header counts the reviewed flights.

Review work is kept in the browser's local storage, also after export, and clearing the site's data deletes it. Export review in the Data menu downloads `review_<date>.geojson`: the added and removed labels, each with a `review` property of `added` or `removed`, and a top-level `reviewed_flights` list. Removed labels keep all their fields from `roadsurfacedamage_drone.geojson` and are identified by their exact coordinates, as labels carry no unique id. Added labels carry `damage`, `flight`, `imagery_url` (the orthophoto most of that flight's labels name), `object_name`, `output` and `source`.
