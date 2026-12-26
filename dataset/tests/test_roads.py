import json
from pathlib import Path

from shapely.geometry import LineString, box, mapping

from damage_dataset.roads import fetch_roads, roads_near_labels


def test_road_within_the_distance_of_a_label_is_kept_and_a_far_one_dropped() -> None:
    near = LineString([(0.0, 10.0), (100.0, 10.0)])
    far = LineString([(0.0, 60.0), (100.0, 60.0)])
    label = box(40.0, 0.0, 41.0, 1.0)
    assert roads_near_labels([near, far], [label], 15.0) == [near]


def test_saved_roads_are_read_back_without_a_new_query(tmp_path: Path) -> None:
    road = LineString([(83.9, 28.2), (83.91, 28.21)])
    path = tmp_path / "roads.geojson"
    features = [{"type": "Feature", "properties": {}, "geometry": mapping(road)}]
    path.write_text(json.dumps({"type": "FeatureCollection", "features": features}))
    # A footprint far from any real road shows the file is read, not the service.
    assert fetch_roads(box(0.0, 0.0, 1.0, 1.0), path) == [road]
