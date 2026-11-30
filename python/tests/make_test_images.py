"""Draws synthetic gate photos for testing the plate reader.

There are no real photos yet, so this makes simple ones: a white plate with dark
text on a car-coloured background, in several harder variants. Plates come from
the sample data, so results can be checked against the database.

    .venv\\Scripts\\python tests\\make_test_images.py
"""

from pathlib import Path

import cv2
import numpy as np

OUT = Path(__file__).resolve().parent / "images"

PLATES = {
    "TST-1274": "permit",
    "TST-2233": "suspended",
    "TST-2507": "revoked",
    "TST-2644": "expired",
    "TST-9001": "visitor",
    "TST-5000": "unknown",
}
CAR_COLOURS = [(150, 80, 40), (40, 40, 160), (90, 90, 90), (30, 110, 60), (200, 200, 205), (40, 40, 40)]


def draw(plate: str, colour: tuple[int, int, int], seed: int) -> np.ndarray:
    """A 960x640 'photo': road, car front, headlights, and the plate."""
    rng = np.random.default_rng(seed)
    image = np.full((640, 960, 3), (175, 180, 185), np.uint8)
    cv2.rectangle(image, (0, 430), (960, 640), (110, 115, 120), -1)  # road
    cv2.rectangle(image, (180, 170), (780, 520), colour, -1)  # car body
    cv2.rectangle(image, (250, 90), (710, 200), tuple(int(c * 0.7) for c in colour), -1)  # windscreen frame
    cv2.rectangle(image, (275, 110), (685, 190), (200, 215, 225), -1)  # glass
    for x in (230, 690):
        cv2.circle(image, (x + 20, 290), 34, (190, 235, 250), -1)  # headlights
    cv2.rectangle(image, (210, 520), (300, 570), (30, 30, 30), -1)  # tyres
    cv2.rectangle(image, (660, 520), (750, 570), (30, 30, 30), -1)
    # The plate
    cv2.rectangle(image, (330, 360), (630, 440), (245, 245, 245), -1)
    cv2.rectangle(image, (330, 360), (630, 440), (20, 20, 20), 3)
    font, scale, thick = cv2.FONT_HERSHEY_DUPLEX, 1.6, 4
    (tw, th), _ = cv2.getTextSize(plate, font, scale, thick)
    cv2.putText(image, plate, (480 - tw // 2, 400 + th // 2), font, scale, (20, 20, 20), thick, cv2.LINE_AA)
    noise = rng.normal(0, 6, image.shape)
    return np.clip(image + noise, 0, 255).astype(np.uint8)


def rotate(image: np.ndarray, degrees: float) -> np.ndarray:
    h, w = image.shape[:2]
    matrix = cv2.getRotationMatrix2D((w / 2, h / 2), degrees, 1)
    return cv2.warpAffine(image, matrix, (w, h), borderMode=cv2.BORDER_REPLICATE)


VARIANTS = {
    "clean": lambda img: img,
    "tilted": lambda img: rotate(img, 6),
    "far": lambda img: cv2.resize(cv2.resize(img, None, fx=0.45, fy=0.45, interpolation=cv2.INTER_AREA), None, fx=1 / 0.45, fy=1 / 0.45),
    "dark": lambda img: cv2.convertScaleAbs(img, alpha=0.45, beta=0),
    "soft-blur": lambda img: cv2.GaussianBlur(img, (5, 5), 0),
    "heavy-blur": lambda img: cv2.GaussianBlur(img, (31, 31), 0),
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    count = 0
    for i, plate in enumerate(PLATES):
        base = draw(plate, CAR_COLOURS[i % len(CAR_COLOURS)], seed=i)
        for name, change in VARIANTS.items():
            cv2.imwrite(str(OUT / f"{plate}__{name}.jpg"), change(base), [cv2.IMWRITE_JPEG_QUALITY, 85])
            count += 1
    # A photo with no plate at all.
    empty = np.full((640, 960, 3), (175, 180, 185), np.uint8)
    cv2.rectangle(empty, (0, 430), (960, 640), (110, 115, 120), -1)
    cv2.imwrite(str(OUT / "NONE__empty-road.jpg"), empty)
    print(f"Wrote {count + 1} images to {OUT}")


if __name__ == "__main__":
    main()
