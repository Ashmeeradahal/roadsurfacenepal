import pytest

from streetlevel.links import image_id_from_url


def test_image_id_is_read_from_pkey_among_other_parameters() -> None:
    url = "https://www.mapillary.com/app/user/someone?lat=28.19&lng=84.02&z=17&pKey=1906567964042278&focus=photo"
    assert image_id_from_url(url) == "1906567964042278"


@pytest.mark.parametrize(
    "url",
    [
        "https://www.mapillary.com/app/?lat=28.19",
        "https://www.mapillary.com/app/?pKey=abc",
    ],
)
def test_link_without_numeric_pkey_raises(url: str) -> None:
    with pytest.raises(ValueError, match="pKey"):
        image_id_from_url(url)
