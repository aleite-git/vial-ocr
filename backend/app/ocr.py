"""OCR processing using PaddleOCR.

Key speed optimisation: recognition-only mode.

The old pipeline used EasyOCR's readtext() which runs *both* the CRAFT text
detector and the CRNN recogniser on every image.  CRAFT detection alone
accounts for ~70 % of per-image latency and is unnecessary here because the
ROI is already tightly cropped to the label region.

PaddleOCR lets us set det=False so only the lightweight SVTR/CRNN recogniser
runs.  For a pre-cropped 64-px-high strip this takes ~30-80 ms on CPU
instead of the 2-3 s that EasyOCR's full pipeline costs.

When the crop may contain multiple text lines (or the label is large) we
fall back to det=True (detection + recognition) but this is still faster
than EasyOCR thanks to PaddlePaddle's CPU-optimised inference.
"""

import hashlib
import logging
import re
from typing import Any

import cv2
import numpy as np

from app.config import (
    ENABLE_CLAHE,
    ENABLE_RESIZE,
    OCR_CONFIDENCE_THRESHOLD,
    OCR_RESIZE_HEIGHT,
)

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Lazy singletons — one for recognition-only, one for det+rec fallback
# ---------------------------------------------------------------------------
_rec_only: Any = None
_det_rec: Any = None


def _init_rec_only() -> Any:
    global _rec_only
    if _rec_only is None:
        from paddleocr import PaddleOCR
        logger.info("Initializing PaddleOCR (recognition-only)…")
        _rec_only = PaddleOCR(
            use_angle_cls=False,
            lang="en",
            use_gpu=False,
            det=False,          # <-- skip text detection
            rec=True,
            show_log=False,
        )
        logger.info("PaddleOCR rec-only ready.")
    return _rec_only


def _init_det_rec() -> Any:
    global _det_rec
    if _det_rec is None:
        from paddleocr import PaddleOCR
        logger.info("Initializing PaddleOCR (det+rec)…")
        _det_rec = PaddleOCR(
            use_angle_cls=False,
            lang="en",
            use_gpu=False,
            det=True,
            rec=True,
            show_log=False,
        )
        logger.info("PaddleOCR det+rec ready.")
    return _det_rec


# ---------------------------------------------------------------------------
# Preprocessing — single variant, lightweight
# ---------------------------------------------------------------------------
def preprocess_for_ocr(image: np.ndarray) -> np.ndarray:
    """Cheap preprocessing: grayscale → optional CLAHE → optional resize.

    Returns a single image (not a list of variants) to minimise OCR calls.
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if len(image.shape) == 3 else image.copy()

    if ENABLE_CLAHE:
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        gray = clahe.apply(gray)

    if ENABLE_RESIZE and gray.shape[0] > 0:
        scale = OCR_RESIZE_HEIGHT / gray.shape[0]
        if 0.3 < scale < 3.0:  # only resize within a reasonable range
            gray = cv2.resize(
                gray,
                (int(gray.shape[1] * scale), OCR_RESIZE_HEIGHT),
                interpolation=cv2.INTER_LINEAR,
            )

    return gray


# ---------------------------------------------------------------------------
# Text normalisation
# ---------------------------------------------------------------------------
def normalize_text(text: str) -> str:
    """Strip all non-digit characters."""
    return re.sub(r"\D", "", text)


# ---------------------------------------------------------------------------
# ROI hashing for deduplication
# ---------------------------------------------------------------------------
def roi_hash(image: np.ndarray) -> str:
    """Fast perceptual hash: down-scale to 16x16 gray and MD5."""
    small = cv2.resize(image if len(image.shape) == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY), (16, 16))
    return hashlib.md5(small.tobytes()).hexdigest()


# ---------------------------------------------------------------------------
# Core OCR
# ---------------------------------------------------------------------------
def run_ocr(image: np.ndarray) -> list[dict]:
    """Run PaddleOCR on a preprocessed image.

    Uses recognition-only mode first (fast).  If that yields nothing useful,
    falls back to full detection + recognition.
    """
    detections: list[dict] = []

    # --- Attempt 1: recognition-only (fast, ~30-80 ms) ---
    rec = _init_rec_only()
    result = rec.ocr(image, det=False, cls=False)

    if result and result[0]:
        for item in result[0]:
            text, conf = item if isinstance(item, (list, tuple)) else (item, 0.0)
            if isinstance(text, (list, tuple)):
                text, conf = text  # handle nested format
            conf = float(conf)
            if conf >= OCR_CONFIDENCE_THRESHOLD:
                detections.append({"text": str(text), "confidence": conf, "bbox": []})

    # --- Attempt 2: if rec-only found nothing, try full det+rec ---
    if not detections:
        dr = _init_det_rec()
        result = dr.ocr(image, cls=False)
        if result and result[0]:
            for line in result[0]:
                bbox, (text, conf) = line
                conf = float(conf)
                if conf >= OCR_CONFIDENCE_THRESHOLD:
                    detections.append({
                        "text": str(text),
                        "confidence": conf,
                        "bbox": bbox,
                    })

    return detections
