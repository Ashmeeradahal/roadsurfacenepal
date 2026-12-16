// Review mode: draw and remove labels and mark flights reviewed, kept in this browser's local storage.
import { TerraDraw, TerraDrawAngledRectangleMode, TerraDrawSelectMode, TerraDrawSessionUndoRedo } from "terra-draw";
import { TerraDrawMapLibreGLAdapter } from "terra-draw-maplibre-gl-adapter";

const STORAGE_KEY = "roadsurfacenepal-review";
const LABEL_REACH = 5; // pixels around the pointer that still count as on a label
// Plain keys, as on a Mac Ctrl-click is a right click and the delete key sends Backspace.
const KEYS = { rotate: ["r"], scale: null, delete: "Backspace", deselect: "Escape" };

// The original label file's own coordinates identify a label, as it carries no unique id.
const labelIdentity = geometry => JSON.stringify(geometry.coordinates);

function loadState() {
  const saved = localStorage.getItem(STORAGE_KEY);
  const state = saved ? JSON.parse(saved) : { added: [], removed: [], reviewed: [] };
  // A saved box without an id gets one, so its class stays linked to it.
  const added = state.added.map(feature => ({ ...feature, id: feature.id ?? crypto.randomUUID() }));
  return { added, removed: new Map(state.removed), removedAt: new Map(state.removedAt ?? []), reviewed: new Set(state.reviewed) };
}

export function startReview({ map, damage, labelFeatures, imageryOf, ui }) {
  const state = loadState();
  let drawing = null; // { flight, damage } while drawing is on
  // Class and flight of each drawn box by its id, kept outside Terra Draw so its undo history holds geometry only.
  const boxLabel = new Map(state.added.map(feature => [feature.id, feature.properties]));
  const colour = ({ id }) => damage[boxLabel.get(id)?.damage ?? drawing?.damage]?.[1] ?? "#141416";
  const boxStyle = { fillColor: colour, fillOpacity: 0.15, outlineColor: colour, outlineWidth: 2.5 };
  const session = new TerraDrawSessionUndoRedo();
  const draw = new TerraDraw({
    adapter: new TerraDrawMapLibreGLAdapter({ map }),
    modes: [
      // A line along the damage, then its width: boxes follow the damage's direction.
      new TerraDrawAngledRectangleMode({ styles: boxStyle }),
      new TerraDrawSelectMode({ keyEvents: KEYS, flags: { "angled-rectangle": { feature: { draggable: true, rotateable: true } } } }),
    ],
    undoRedo: { sessionLevel: session },
  });
  // The store also holds selection guides and the box being drawn; only finished boxes are review work.
  const drawnBoxes = () => draw.getSnapshot().filter(feature => boxLabel.has(feature.id));
  const save = () => localStorage.setItem(STORAGE_KEY, JSON.stringify({
    added: drawnBoxes().map(feature => ({ type: "Feature", id: feature.id, geometry: feature.geometry, properties: boxLabel.get(feature.id) })),
    removed: [...state.removed], removedAt: [...state.removedAt], reviewed: [...state.reviewed] }));

  draw.start();
  draw.setMode("select");
  const rejected = draw.addFeatures(state.added.map(feature => ({ ...feature, properties: { mode: "angled-rectangle" } }))).filter(result => !result.valid);
  if (rejected.length) throw new Error(`Saved review boxes failed to load: ${rejected.map(result => result.reason).join("; ")}`);

  const steps = []; // "box" for a Terra Draw edit, or a label identity for a removal, newest last
  // Terra Draw can announce one edit twice, so a step counts only when its undo history grew.
  let historySize = session.undoSize();
  draw.on("history", () => { if (session.undoSize() > historySize) steps.push("box"); historySize = session.undoSize(); });
  draw.on("finish", (id, context) => {
    if (context.action === "draw") boxLabel.set(id, { ...drawing, at: Date.now() });
    save();
    ui.changed();
  });
  draw.on("change", (ids, type) => {
    if (type === "styling") return;
    save();
    if (type === "delete") ui.changed();
  });

  const indexOf = new Map(labelFeatures.map((feature, index) => [labelIdentity(feature.geometry), index]));
  const markRemoved = (identity, removed) => {
    const index = indexOf.get(identity);
    map.setFeatureState({ source: "labels", id: index }, { removed });
    map.setFeatureState({ source: "label-dots", id: index }, { removed });
  };
  state.removed.forEach((feature, identity) => markRemoved(identity, true));
  const toggleLabel = (identity, feature) => {
    if (state.removed.has(identity)) { state.removed.delete(identity); state.removedAt.delete(identity); }
    else { state.removed.set(identity, feature); state.removedAt.set(identity, Date.now()); }
    markRemoved(identity, state.removed.has(identity));
    save();
    ui.changed();
  };

  const stopDrawing = () => { drawing = null; draw.setMode("select"); };

  return {
    isDrawing: () => drawing !== null,
    // Clicks while drawing, or on a drawn box, belong to Terra Draw, not to street view or the old labels.
    ownsPointer: lngLat => drawing !== null
      || draw.getFeaturesAtLngLat(lngLat, { pointerDistance: LABEL_REACH, includePolygonsWithinPointerDistance: true }).some(feature => boxLabel.has(feature.id)),
    startDrawing(flight, kind) {
      drawing = { flight: flight.number, damage: kind };
      draw.setMode("angled-rectangle");
    },
    setKind(kind) { if (drawing) drawing.damage = kind; },
    // Street view can move to another flight while drawing is on; new boxes follow it.
    setFlight(flight) { if (drawing) drawing.flight = flight.number; },
    stopDrawing,
    canUndo: () => steps.length > 0,
    undo() {
      const step = steps.pop();
      if (step === undefined) return;
      if (step !== "box") toggleLabel(step, state.removed.get(step) ?? labelFeatures[indexOf.get(step)]);
      else if (draw.undo()) ui.changed();
      else steps.push(step); // a box still being drawn cannot be undone yet
    },
    deleteSelected() {
      draw.removeFeatures(drawnBoxes().filter(feature => feature.properties.selected).map(feature => feature.id));
    },
    // A click on one of the open flight's original labels removes it, or brings it back when already removed.
    toggleLabelAt(pointer, flight) {
      const hits = map.queryRenderedFeatures([[pointer.x - LABEL_REACH, pointer.y - LABEL_REACH], [pointer.x + LABEL_REACH, pointer.y + LABEL_REACH]], { layers: ["label-boxes", "label-dots"] })
        .filter(hit => hit.properties.key === String(flight.number));
      if (!hits.length) return false;
      const feature = labelFeatures[hits[0].id], identity = labelIdentity(feature.geometry);
      steps.push(identity);
      toggleLabel(identity, feature);
      return true;
    },
    isReviewed: flight => state.reviewed.has(flight.number),
    setReviewed(flight, reviewed) {
      reviewed ? state.reviewed.add(flight.number) : state.reviewed.delete(flight.number);
      save();
      ui.changed();
    },
    changes(flight) {
      const centre = geometry => {
        const ring = geometry.coordinates[0].slice(0, -1);
        return [ring.reduce((sum, [lng]) => sum + lng, 0) / ring.length, ring.reduce((sum, [, lat]) => sum + lat, 0) / ring.length];
      };
      const added = drawnBoxes().filter(feature => boxLabel.get(feature.id).flight === flight.number)
        .map(feature => ({ change: "added", id: feature.id, damage: boxLabel.get(feature.id).damage, centre: centre(feature.geometry), at: boxLabel.get(feature.id).at ?? 0 }));
      const removed = [...state.removed].filter(([, feature]) => feature.properties.flight === flight.number)
        .map(([identity, feature]) => ({ change: "removed", id: identity, damage: feature.properties.damage, centre: centre(feature.geometry), at: state.removedAt.get(identity) ?? 0 }));
      return [...added, ...removed].sort((a, b) => b.at - a.at); // newest first
    },
    // Drawing stops first, as a half-drawn box would keep these edits out of the undo history.
    showBox(id) { stopDrawing(); draw.selectFeature(id); },
    deleteBox(id) { stopDrawing(); draw.removeFeatures([id]); },
    restoreLabel(identity) { steps.push(identity); toggleLabel(identity, state.removed.get(identity)); },
    reviewedCount: () => state.reviewed.size,
    // One GeoJSON file: added and removed labels, and the reviewed flights as a foreign member (RFC 7946, section 6.1).
    exportCollection() {
      const added = drawnBoxes().map(feature => {
        const { damage: kind, flight } = boxLabel.get(feature.id);
        return { type: "Feature", geometry: feature.geometry, properties: { review: "added", damage: kind, flight, imagery_url: imageryOf(flight),
          object_name: "road_surface_damage", output: "rotated box", source: "drawn in review" } };
      });
      const removed = [...state.removed.values()].map(feature => ({ ...feature, properties: { review: "removed", ...feature.properties } }));
      return { type: "FeatureCollection", reviewed_flights: [...state.reviewed].sort((a, b) => a - b), features: [...added, ...removed] };
    },
  };
}
