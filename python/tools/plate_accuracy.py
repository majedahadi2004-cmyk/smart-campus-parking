r"""Plate reading accuracy on the team's own photos, daylight and low light apart.

    .venv\Scripts\python tools\plate_accuracy.py
    .venv\Scripts\python tools\plate_accuracy.py --photos C:\some\folder --known-from-db

Photos go in accuracy\photos\<condition>\ (daylight, low_light, ...). The true
plate is the start of the file name, before "_" or "__" (TST-1274_01.jpg), or a
labels.csv in the condition folder with columns file,plate. Use NONE as the plate
for a photo with no plate in it.

Each photo goes through the gate service's own reader (app/plate_reader.py), the
same YOLO + EasyOCR path the gate uses. Reported per condition: photos, exact
reads, correct after matching to the registered plates (resolve_plate, as the
gate does), unreadable, and mean read time. Writes accuracy\results.csv,
accuracy\results.json and accuracy\REPORT.md. Reads only; nothing is saved to
the database.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.rules import compact, normalize_plate, resolve_plate  # noqa: E402

PHOTO_TYPES = {".jpg", ".jpeg", ".png"}
OUT = ROOT / "accuracy"


def true_plate(path: Path, labels: dict[str, str]) -> str:
    if path.name in labels:
        return normalize_plate(labels[path.name])
    return normalize_plate(path.stem.split("__")[0].split("_")[0])


def load_labels(folder: Path) -> dict[str, str]:
    file = folder / "labels.csv"
    if not file.exists():
        return {}
    with file.open(newline="", encoding="utf-8") as handle:
        return {row["file"].strip(): row["plate"].strip() for row in csv.DictReader(handle)}


def known_from_db() -> list[str]:
    import asyncio

    import httpx

    from app.db import Database
    from app.settings import get_settings

    async def fetch() -> list[str]:
        async with httpx.AsyncClient(timeout=15) as client:
            return await Database(get_settings(), client).known_plates()

    return asyncio.run(fetch())


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--photos", type=Path, default=OUT / "photos", help="folder with one sub-folder per condition")
    parser.add_argument("--out", type=Path, default=OUT, help="where the results go")
    parser.add_argument("--known-from-db", action="store_true", help="match against the plates registered in Supabase (read only)")
    args = parser.parse_args()

    folders = sorted(p for p in args.photos.iterdir() if p.is_dir()) if args.photos.exists() else []
    photos = [(f.name, p, load_labels(f)) for f in folders for p in sorted(f.iterdir()) if p.suffix.lower() in PHOTO_TYPES]
    if not photos:
        sys.exit(f"No photos found in {args.photos}\\<condition>\\. See accuracy\\README.md.")

    truths = {true_plate(p, labels) for _, p, labels in photos} - {"NONE", ""}
    known = sorted(set(known_from_db()) | truths) if args.known_from_db else sorted(truths)

    from app.plate_reader import PlateReader

    print("Loading the plate reader (YOLO + EasyOCR)...")
    reader = PlateReader()
    rows = []
    for condition, path, labels in photos:
        truth = true_plate(path, labels)
        read = reader.read(path.read_bytes())
        resolved = resolve_plate(read.plate, known) if read.plate else ""
        no_plate = truth == "NONE"
        rows.append({
            "condition": condition,
            "file": path.name,
            "true_plate": truth,
            "read": read.plate,
            "confidence": read.confidence,
            "found_by": read.found_by,
            "millis": read.millis,
            "exact": (not read.plate) if no_plate else compact(read.plate) == compact(truth),
            "after_matching": (not resolved) if no_plate else resolved == truth,
            "unreadable": not read.plate,
        })
        print(f"{condition:10} {path.name:32} {truth:10} read={read.plate or '-':12} conf={read.confidence:.2f} {read.millis} ms")

    summary = {}
    for condition in sorted({r["condition"] for r in rows}):
        part = [r for r in rows if r["condition"] == condition]
        n = len(part)
        summary[condition] = {
            "photos": n,
            "exact": sum(r["exact"] for r in part),
            "after_matching": sum(r["after_matching"] for r in part),
            "unreadable": sum(r["unreadable"] for r in part),
            "mean_millis": round(sum(r["millis"] for r in part) / n),
        }
    total = len(rows)

    args.out.mkdir(parents=True, exist_ok=True)
    with (args.out / "results.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    stamp = datetime.now().strftime("%d %B %Y %H:%M")
    (args.out / "results.json").write_text(json.dumps({"run": stamp, "summary": summary, "rows": rows}, indent=2), encoding="utf-8")

    pct = lambda a, n: f"{100 * a / n:.0f}%" if n else "-"  # noqa: E731
    lines = [
        "# Plate reading accuracy",
        "",
        f"Run {stamp}, {total} photos, reader: the gate service's YOLO + EasyOCR (`app/plate_reader.py`).",
        f"Registered plates used for matching: {len(known)}{' (from Supabase)' if args.known_from_db else ' (the true plates of these photos)'}.",
        "",
        "| Condition | Photos | Exact read | Correct after matching | Unreadable | Mean read time |",
        "|---|---|---|---|---|---|",
    ]
    for condition, s in summary.items():
        n = s["photos"]
        lines.append(f"| {condition} | {n} | {s['exact']} ({pct(s['exact'], n)}) | {s['after_matching']} ({pct(s['after_matching'], n)}) "
                     f"| {s['unreadable']} ({pct(s['unreadable'], n)}) | {s['mean_millis']} ms |")
    lines += [
        "",
        "Exact read: the reader's text equals the true plate, ignoring spaces and dashes.",
        "Correct after matching: what the gate would use after matching the read to a registered plate (`resolve_plate`).",
        "Unreadable: nothing was read; the gate sends these to a security review, it never refuses them.",
        "A photo labelled NONE (no plate) counts as correct when nothing is read.",
        "",
        "Per-photo results: `results.csv`.",
    ]
    (args.out / "REPORT.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n" + "\n".join(lines[5:5 + 2 + len(summary)]))
    print(f"\nWritten: {args.out / 'REPORT.md'}, results.csv, results.json")


if __name__ == "__main__":
    main()
