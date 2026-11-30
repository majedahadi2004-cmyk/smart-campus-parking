"""Reads a license plate from a photo (PYTHON_PROMPT.md phase 2).

    image bytes → OpenCV decode/resize → YOLO finds the plate (optional)
                → OpenCV crop + clean-up → EasyOCR reads the text → (plate, confidence)

The photo only ever lives in memory. Nothing is written to disk or logged here.
(main.py keeps a copy in Supabase Storage only for review/inspect checks.)
The models load once, when the service starts.
"""

from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass
from pathlib import Path

# Stop Ultralytics from pip-installing packages by itself at run time;
# everything it needs is listed in requirements-vision.txt.
os.environ.setdefault("YOLO_AUTOINSTALL", "false")

import cv2  # noqa: E402
import numpy as np  # noqa: E402

from .rules import normalize_plate  # noqa: E402

log = logging.getLogger("plate_reader")

MAX_SIDE = 1280  # longest side after resizing
ALLOWED = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-"
MIN_PIECE_CONFIDENCE = 0.10  # ignore OCR crumbs below this
MODELS_DIR = Path(__file__).resolve().parent.parent / "models"
# ONNX is plain model data. A .pt file is a Python pickle that can run code when
# loaded, so only use .pt files you trust.
PLATE_WEIGHTS = MODELS_DIR / "plate_detector.onnx"


class NotAnImage(ValueError):
    pass


@dataclass
class PlateRead:
    plate: str  # "" when nothing was read
    confidence: float  # 0..1; 0 when nothing was read
    found_by: str  # "yolo", "whole-photo" or "none"
    millis: int


def decode(image_bytes: bytes) -> np.ndarray:
    """Bytes → BGR image no larger than MAX_SIDE. Raises NotAnImage."""
    if not image_bytes:
        raise NotAnImage("The photo is empty.")
    image = cv2.imdecode(np.frombuffer(image_bytes, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise NotAnImage("The file is not an image the service can read.")
    height, width = image.shape[:2]
    scale = MAX_SIDE / max(height, width)
    if scale < 1:
        image = cv2.resize(image, (round(width * scale), round(height * scale)), interpolation=cv2.INTER_AREA)
    return image


def review_jpeg(image_bytes: bytes) -> bytes:
    """The photo kept for a security officer: resized like the plate reader's
    copy and re-encoded, which also drops any metadata (EXIF, GPS) the file had."""
    ok, encoded = cv2.imencode(".jpg", decode(image_bytes), [cv2.IMWRITE_JPEG_QUALITY, 85])
    if not ok:
        raise NotAnImage("The photo could not be re-encoded.")
    return encoded.tobytes()


def clean_up(crop: np.ndarray) -> np.ndarray:
    """Grayscale, stronger contrast, and bigger, so EasyOCR reads it better."""
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    gray = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)
    height = gray.shape[0]
    if height < 120:
        factor = 120 / height
        gray = cv2.resize(gray, None, fx=factor, fy=factor, interpolation=cv2.INTER_CUBIC)
    return gray


def join_pieces(pieces: list[tuple[list, str, float]]) -> tuple[str, float]:
    """EasyOCR pieces → one plate string (left to right) and the lowest piece confidence."""
    kept = [(box, text, conf) for box, text, conf in pieces if text.strip() and conf >= MIN_PIECE_CONFIDENCE]
    if not kept:
        return "", 0.0
    kept.sort(key=lambda piece: min(point[0] for point in piece[0]))  # left edge
    plate = normalize_plate(" ".join(text for _, text, _ in kept))
    return plate, float(min(conf for _, _, conf in kept))


class PlateReader:
    def __init__(self, weights: Path = PLATE_WEIGHTS):
        import easyocr  # heavy imports only when the reader is created

        started = time.perf_counter()
        self.ocr = easyocr.Reader(["en"], gpu=False, verbose=False)
        self.detector = None
        if weights.exists():
            from ultralytics import YOLO

            self.detector = YOLO(str(weights), task="detect")
        log.info(
            "Plate reader ready in %.1fs (plate detector: %s)",
            time.perf_counter() - started,
            "YOLO" if self.detector else "none, reading the whole photo",
        )

    def find_plate(self, image: np.ndarray) -> np.ndarray | None:
        """The most confident plate box from YOLO, with a small margin, or None."""
        if self.detector is None:
            return None
        results = self.detector.predict(image, conf=0.25, verbose=False, device="cpu")
        boxes = results[0].boxes if results else None
        if boxes is None or len(boxes) == 0:
            return None
        best = int(boxes.conf.argmax())
        x1, y1, x2, y2 = boxes.xyxy[best].tolist()
        margin_x, margin_y = (x2 - x1) * 0.08, (y2 - y1) * 0.15
        height, width = image.shape[:2]
        x1, y1 = max(0, int(x1 - margin_x)), max(0, int(y1 - margin_y))
        x2, y2 = min(width, int(x2 + margin_x)), min(height, int(y2 + margin_y))
        return image[y1:y2, x1:x2] if x2 > x1 and y2 > y1 else None

    def read(self, image_bytes: bytes) -> PlateRead:
        started = time.perf_counter()
        image = decode(image_bytes)
        crop = self.find_plate(image)
        found_by = "yolo" if crop is not None else "whole-photo"
        target = clean_up(crop if crop is not None else image)
        pieces = self.ocr.readtext(target, allowlist=ALLOWED, detail=1, paragraph=False)
        plate, confidence = join_pieces(pieces)
        if not plate:
            found_by = "none"
        return PlateRead(plate, round(confidence, 3), found_by, int((time.perf_counter() - started) * 1000))
