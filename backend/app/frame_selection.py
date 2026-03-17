"""Score, deduplicate, and select the best frames for OCR."""

import logging

import cv2
import numpy as np

from app.config import (
    FRAME_DIFFERENCE_THRESHOLD,
    MAX_BRIGHTNESS,
    MAX_FRAMES_FOR_OCR,
    MIN_BRIGHTNESS,
    MIN_SHARPNESS_THRESHOLD,
)

logger = logging.getLogger(__name__)


def score_frame(frame: np.ndarray) -> dict:
    """Compute sharpness and brightness for a frame."""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    brightness = float(gray.mean())

    usable = (
        sharpness >= MIN_SHARPNESS_THRESHOLD
        and MIN_BRIGHTNESS <= brightness <= MAX_BRIGHTNESS
    )

    penalty = 0.0
    if brightness < MIN_BRIGHTNESS:
        penalty = (MIN_BRIGHTNESS - brightness) / max(MIN_BRIGHTNESS, 1)
    elif brightness > MAX_BRIGHTNESS:
        penalty = (brightness - MAX_BRIGHTNESS) / max(255 - MAX_BRIGHTNESS, 1)

    return {
        "sharpness": sharpness,
        "brightness": brightness,
        "score": sharpness * (1.0 - penalty * 0.5),
        "usable": usable,
    }


def _frames_are_similar(a: np.ndarray, b: np.ndarray, threshold: float) -> bool:
    """Fast similarity check using mean absolute difference on down-scaled grays."""
    small_size = (64, 64)
    ga = cv2.resize(cv2.cvtColor(a, cv2.COLOR_BGR2GRAY), small_size)
    gb = cv2.resize(cv2.cvtColor(b, cv2.COLOR_BGR2GRAY), small_size)
    diff = np.mean(np.abs(ga.astype(float) - gb.astype(float))) / 255.0
    return diff < threshold


def select_best_frames(
    frames: list[np.ndarray],
    top_n: int = MAX_FRAMES_FOR_OCR,
    dedup_threshold: float = FRAME_DIFFERENCE_THRESHOLD,
) -> list[tuple[int, np.ndarray]]:
    """Select top diverse, high-quality frames.

    1. Score every frame by sharpness + brightness.
    2. Sort by score descending.
    3. Walk the sorted list and keep only frames that are visually different
       from all previously selected frames (deduplication).
    4. Return at most *top_n* frames.
    """
    # Score all frames
    scored: list[tuple[int, np.ndarray, float]] = []
    for i, frame in enumerate(frames):
        m = score_frame(frame)
        if m["usable"]:
            scored.append((i, frame, m["score"]))

    # Fallback: if nothing is "usable", take all sorted by score
    if not scored:
        logger.warning("No frames passed quality filter — using all by score.")
        for i, frame in enumerate(frames):
            scored.append((i, frame, score_frame(frame)["score"]))

    scored.sort(key=lambda x: x[2], reverse=True)

    # Deduplicate: greedily pick frames that differ from already-selected ones
    selected: list[tuple[int, np.ndarray]] = []
    for idx, frame, _ in scored:
        if len(selected) >= top_n:
            break
        if any(_frames_are_similar(frame, prev, dedup_threshold) for _, prev in selected):
            continue
        selected.append((idx, frame))

    # Restore chronological order so the merge logic sees left-to-right reads
    selected.sort(key=lambda x: x[0])

    logger.info(
        "Selected %d diverse frames out of %d scored (top_n=%d, dedup=%.3f)",
        len(selected), len(scored), top_n, dedup_threshold,
    )
    return selected
