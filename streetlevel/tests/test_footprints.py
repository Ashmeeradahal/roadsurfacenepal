import pytest

from streetlevel.footprints import FlightFootprints


def square(flight: int, west: float, south: float, size: float) -> dict:
    ring = [
        [west, south],
        [west + size, south],
        [west + size, south + size],
        [west, south + size],
        [west, south],
    ]
    return {
        "type": "Feature",
        "properties": {"flight": flight},
        "geometry": {"type": "MultiPolygon", "coordinates": [[ring]]},
    }


@pytest.fixture
def footprints() -> FlightFootprints:
    return FlightFootprints(
        {
            "type": "FeatureCollection",
            "features": [square(7, 83.0, 28.0, 0.01), square(3, 83.005, 28.0, 0.01)],
        }
    )


def test_point_inside_one_footprint_returns_that_flight(
    footprints: FlightFootprints,
) -> None:
    assert footprints.flights_covering(83.001, 28.001) == [7]


def test_point_outside_every_footprint_returns_no_flight(
    footprints: FlightFootprints,
) -> None:
    assert footprints.flights_covering(84.0, 28.001) == []


def test_point_where_footprints_overlap_returns_both_flights_sorted(
    footprints: FlightFootprints,
) -> None:
    assert footprints.flights_covering(83.007, 28.001) == [3, 7]


def test_point_inside_bounding_box_but_outside_polygon_returns_no_flight() -> None:
    triangle = {
        "type": "Feature",
        "properties": {"flight": 1},
        "geometry": {
            "type": "MultiPolygon",
            "coordinates": [
                [[[83.0, 28.0], [83.01, 28.0], [83.0, 28.01], [83.0, 28.0]]]
            ],
        },
    }
    assert (
        FlightFootprints({"features": [triangle]}).flights_covering(83.009, 28.009)
        == []
    )
