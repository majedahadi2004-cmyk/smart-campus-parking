r"""Takes accuracy photos from the ESP32-CAM, one plate card at a time.

    .venv\Scripts\python tools\capture_accuracy_photos.py TST-1274 daylight --count 10
    .venv\Scripts\python tools\capture_accuracy_photos.py TST-2644 low_light --count 10 --pause 4

Saves accuracy\photos\<condition>\<PLATE>_<nn>.jpg, numbering after any photos
already there. Between shots it waits --pause seconds so you can move the card
(angle, distance, position). The camera address is CAMERA_URL in python\.env.

Point the camera at the model only: delete any photo that shows a face or
anything personal before running plate_accuracy.py. The photos folder is not
meant to be committed.
"""

from __future__ import annotations

import argparse
import re
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.rules import normalize_plate  # noqa: E402
from app.settings import get_settings  # noqa: E402

PHOTOS = ROOT / "accuracy" / "photos"


def next_number(folder: Path, plate: str) -> int:
    numbers = [int(m.group(1)) for p in folder.glob(f"{plate}_*.jpg") if (m := re.search(r"_(\d+)$", p.stem))]
    return max(numbers, default=0) + 1


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("plate", help="the plate on the card, e.g. TST-1274 (NONE for no card)")
    parser.add_argument("condition", help="daylight or low_light (any folder name works)")
    parser.add_argument("--count", type=int, default=10)
    parser.add_argument("--pause", type=float, default=3.0, help="seconds between shots")
    args = parser.parse_args()

    url = get_settings().camera_url
    if not url:
        sys.exit("CAMERA_URL is not set in python\\.env.")
    plate = normalize_plate(args.plate).replace(" ", "-")
    if not re.fullmatch(r"[A-Z0-9-]{2,16}", plate):
        sys.exit("Use the plate as printed, e.g. TST-1274.")
    folder = PHOTOS / args.condition
    folder.mkdir(parents=True, exist_ok=True)
    number = next_number(folder, plate)

    print(f"{args.count} photos of {plate} ({args.condition}), {args.pause:g} s apart. Ctrl+C stops.")
    saved = 0
    with httpx.Client(timeout=10) as client:
        for i in range(args.count):
            if i:
                time.sleep(args.pause)
            try:
                response = client.get(url)
            except httpx.HTTPError as error:
                print(f"  shot {i + 1}: the camera did not answer ({type(error).__name__}); press RST on it if this repeats")
                continue
            if response.status_code != 200 or not response.content:
                print(f"  shot {i + 1}: camera answered HTTP {response.status_code}")
                continue
            path = folder / f"{plate}_{number:02d}.jpg"
            path.write_bytes(response.content)
            print(f"  saved {path.relative_to(ROOT)} - move the card now")
            number += 1
            saved += 1
    print(f"Done: {saved} saved in {folder.relative_to(ROOT)}. Check them for faces before using them.")


if __name__ == "__main__":
    main()
