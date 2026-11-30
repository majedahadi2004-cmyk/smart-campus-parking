"""Plate reader on the synthetic photos from make_test_images.py.

Skipped when the vision libraries (requirements-vision.txt) are not installed.
Prints a small accuracy report with -s:  .venv\\Scripts\\python -m pytest tests/test_plate_reader.py -s
"""

from pathlib import Path

import pytest

pytest.importorskip("cv2")
pytest.importorskip("easyocr")

from app.plate_reader import NotAnImage, PlateReader, decode, join_pieces  # noqa: E402
from app.rules import compact, resolve_plate  # noqa: E402

KNOWN = ["TST-1274", "TST-2233", "TST-2507", "TST-2644", "TST-9001", "TST-5000"]

IMAGES = Path(__file__).resolve().parent / "images"


@pytest.fixture(scope="module")
def reader():
    if not any(IMAGES.glob("*.jpg")):
        from tests.make_test_images import main as make
        make()
    return PlateReader()


def expected(path: Path) -> tuple[str, str]:
    plate, variant = path.stem.split("__")
    return ("" if plate == "NONE" else plate), variant


def test_not_an_image_is_rejected():
    with pytest.raises(NotAnImage):
        decode(b"this is not a photo")
    with pytest.raises(NotAnImage):
        decode(b"")


def test_big_photos_are_shrunk():
    import cv2
    import numpy as np
    ok, jpg = cv2.imencode(".jpg", np.zeros((3000, 4000, 3), np.uint8))
    assert max(decode(jpg.tobytes()).shape[:2]) == 1280


def test_join_pieces_left_to_right_and_lowest_confidence():
    pieces = [([[50, 0], [90, 0], [90, 10], [50, 10]], "1274", 0.9), ([[0, 0], [40, 0], [40, 10], [0, 10]], "TST", 0.8)]
    assert join_pieces(pieces) == ("TST 1274", 0.8)
    assert join_pieces([]) == ("", 0.0)


def test_reads_synthetic_photos(reader):
    rows, correct, total, slowest = [], 0, 0, 0
    for path in sorted(IMAGES.glob("*.jpg")):
        want, variant = expected(path)
        got = reader.read(path.read_bytes())
        # What the service would match it to (it also resolves look-alike characters).
        ok = compact(resolve_plate(got.plate, KNOWN)) == compact(want)
        slowest = max(slowest, got.millis)
        rows.append(f"{path.stem:28} read={got.plate or '-':12} conf={got.confidence:.2f} {got.millis:5} ms {'OK' if ok else 'MISS'}")
        if variant != "heavy-blur":
            total += 1
            correct += ok
    print("\n" + "\n".join(rows))
    print(f"\nRead correctly (excluding heavy blur): {correct}/{total}; slowest read {slowest} ms")
    # Clean photos must all be read exactly.
    for path in IMAGES.glob("*__clean.jpg"):
        want, _ = expected(path)
        assert compact(reader.read(path.read_bytes()).plate) == compact(want), path.name
    assert correct / total >= 0.8


def test_empty_road_reads_nothing(reader):
    got = reader.read((IMAGES / "NONE__empty-road.jpg").read_bytes())
    assert got.plate == "" and got.confidence == 0.0
