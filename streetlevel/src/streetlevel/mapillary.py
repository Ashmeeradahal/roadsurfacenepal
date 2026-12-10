import json
from urllib.parse import urlencode
from urllib.request import Request, urlopen

GRAPH_API = "https://graph.mapillary.com"
# The /images endpoint returns at most 5000 images per request.
IMAGES_LIMIT = 5000


class MapillaryClient:
    def __init__(self, token: str) -> None:
        self.token = token

    def get(self, path: str, params: dict[str, str]) -> dict:
        request = Request(
            f"{GRAPH_API}/{path}?{urlencode(params)}",
            headers={"Authorization": f"OAuth {self.token}"},
        )
        with urlopen(request, timeout=60) as response:
            return json.load(response)

    def sequence_of(self, image_id: str) -> str:
        return self.get(image_id, {"fields": "sequence"})["sequence"]

    def sequence_images(self, sequence_id: str) -> list[dict]:
        """Every image of a sequence with its processed position, heading and capture time."""
        images = self.get(
            "images",
            {
                "sequence_ids": sequence_id,
                "fields": "id,computed_geometry,computed_compass_angle,captured_at,sequence",
                "limit": str(IMAGES_LIMIT),
            },
        )["data"]
        if len(images) >= IMAGES_LIMIT:
            raise RuntimeError(
                f"sequence {sequence_id} reached the {IMAGES_LIMIT} image limit and may be cut short"
            )
        return images
