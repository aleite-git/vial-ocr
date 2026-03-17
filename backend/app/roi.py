"""Tighter ROI extraction for vial label detection.

Two-stage crop:
1. Center crop — remove background edges (vial is roughly centered).
2. Label band crop — keep only the horizontal band where digits appear.
"""

import logging

import numpy as np

from app.config import (
    CENTER_CROP_HEIGHT_RATIO,
    CENTER_CROP_WIDTH_RATIO,
    LABEL_BAND_BOTTOM_RATIO,
    LABEL_BAND_TOP_RATIO,
)

logger = logging.getLogger(__name__)


def extract_roi(frame: np.ndarray) -> np.ndarray:
    """Two-stage crop: center crop then label band."""
    h, w = frame.shape[:2]

    # Stage 1: center crop
    cw = int(w * CENTER_CROP_WIDTH_RATIO)
    ch = int(h * CENTER_CROP_HEIGHT_RATIO)
    cx, cy = w // 2, h // 2
    x1 = max(cx - cw // 2, 0)
    x2 = min(cx + cw // 2, w)
    y1 = max(cy - ch // 2, 0)
    y2 = min(cy + ch // 2, h)
    center = frame[y1:y2, x1:x2]

    # Stage 2: label band within the center crop
    ch2, cw2 = center.shape[:2]
    ly1 = int(ch2 * LABEL_BAND_TOP_RATIO)
    ly2 = int(ch2 * LABEL_BAND_BOTTOM_RATIO)
    roi = center[ly1:ly2, :]

    logger.debug(
        "ROI: %dx%d -> center %dx%d -> label band %dx%d",
        w, h, cw2, ch2, roi.shape[1], roi.shape[0],
    )
    return roi
