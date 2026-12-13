import pytest
from shapely.geometry import box, mapping

from damage_dataset.locations import Location, Municipalities


def municipality(name: str, district: str, xmin: float) -> dict:
    return {
        "properties": {
            "adm1_name": "Gandaki",
            "adm2_name": district,
            "adm3_name": name,
        },
        "geometry": mapping(box(xmin, 28.0, xmin + 0.5, 28.5)),
    }


def municipalities() -> Municipalities:
    return Municipalities(
        {
            "features": [
                municipality("Baglung", "Baglung", 83.0),
                municipality("Pokhara", "Kaski", 83.5),
            ]
        }
    )


def test_point_gets_province_district_and_municipality_of_one_area() -> None:
    assert municipalities().location_at(83.7, 28.2) == Location(
        "Gandaki", "Kaski", "Pokhara"
    )


def test_point_outside_every_municipality_raises() -> None:
    with pytest.raises(ValueError, match="outside every municipality"):
        municipalities().location_at(85.0, 28.2)
