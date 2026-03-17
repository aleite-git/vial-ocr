"""Configuration constants for the vial OCR application.

All tunables are exposed as environment variables with sensible defaults.
Two presets are available via PROCESSING_MODE:
  - "fast":     fewer frames, aggressive early stopping, single preprocessing
  - "balanced": more frames, moderate early stopping (default)
"""

import os


def _env_int(key: str, default: int) -> int:
    return int(os.getenv(key, str(default)))


def _env_float(key: str, default: float) -> float:
    return float(os.getenv(key, str(default)))


def _env_bool(key: str, default: bool) -> bool:
    return os.getenv(key, str(default)).lower() in ("true", "1", "yes")


# ---------------------------------------------------------------------------
# Processing mode preset: "fast" or "balanced"
# ---------------------------------------------------------------------------
PROCESSING_MODE = os.getenv("PROCESSING_MODE", "balanced")

_is_fast = PROCESSING_MODE == "fast"

# ---------------------------------------------------------------------------
# Frame extraction
# ---------------------------------------------------------------------------
FRAME_SAMPLE_FPS = _env_int("FRAME_SAMPLE_FPS", 2 if _is_fast else 3)
MAX_FRAMES_FOR_SCORING = _env_int("MAX_FRAMES_FOR_SCORING", 10 if _is_fast else 20)

# ---------------------------------------------------------------------------
# Frame selection / quality
# ---------------------------------------------------------------------------
MIN_SHARPNESS_THRESHOLD = _env_float("MIN_SHARPNESS_THRESHOLD", 10.0)
MIN_BRIGHTNESS = _env_int("MIN_BRIGHTNESS", 30)
MAX_BRIGHTNESS = _env_int("MAX_BRIGHTNESS", 230)
MAX_FRAMES_FOR_OCR = _env_int("MAX_FRAMES_FOR_OCR", 5 if _is_fast else 8)

# ---------------------------------------------------------------------------
# Frame deduplication — reject near-identical crops before OCR
# ---------------------------------------------------------------------------
# Frame dedup compares full-frame ROI pixels.  For slowly-rotating vials the
# pixel diff is tiny even when the *visible text* has changed, so we default
# to a very loose threshold (effectively disabled).  The merge module already
# deduplicates identical OCR *text* results, which is the right layer.
FRAME_DIFFERENCE_THRESHOLD = _env_float("FRAME_DIFFERENCE_THRESHOLD", 0.005)

# ---------------------------------------------------------------------------
# ROI cropping — tighter = faster OCR
# ---------------------------------------------------------------------------
CENTER_CROP_WIDTH_RATIO = _env_float("CENTER_CROP_WIDTH_RATIO", 0.70)
CENTER_CROP_HEIGHT_RATIO = _env_float("CENTER_CROP_HEIGHT_RATIO", 0.60)
LABEL_BAND_TOP_RATIO = _env_float("LABEL_BAND_TOP_RATIO", 0.20)
LABEL_BAND_BOTTOM_RATIO = _env_float("LABEL_BAND_BOTTOM_RATIO", 0.80)

# ---------------------------------------------------------------------------
# Preprocessing
# ---------------------------------------------------------------------------
ENABLE_CLAHE = _env_bool("ENABLE_CLAHE", True)
ENABLE_RESIZE = _env_bool("ENABLE_RESIZE", True)
OCR_RESIZE_HEIGHT = _env_int("OCR_RESIZE_HEIGHT", 64)

# ---------------------------------------------------------------------------
# OCR
# ---------------------------------------------------------------------------
OCR_CONFIDENCE_THRESHOLD = _env_float("OCR_CONFIDENCE_THRESHOLD", 0.3)
OCR_WORKERS = _env_int("OCR_WORKERS", 1)

# ---------------------------------------------------------------------------
# Early stopping
# ---------------------------------------------------------------------------
EARLY_STOP_ENABLED = _env_bool("EARLY_STOP_ENABLED", True)
EARLY_STOP_CONFIDENCE = _env_float("EARLY_STOP_CONFIDENCE", 0.85)
EARLY_STOP_MIN_SUPPORT = _env_int("EARLY_STOP_MIN_SUPPORT", 5)
# Require processing most frames before early-stopping. For short videos
# (4-6 s) this effectively processes all frames, which is fine since the
# whole pipeline runs in ~4 s.  Early stopping mainly helps longer videos.
EARLY_STOP_MIN_FRAMES = _env_int("EARLY_STOP_MIN_FRAMES", 7)

# ---------------------------------------------------------------------------
# Input limits
# ---------------------------------------------------------------------------
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB
MAX_DURATION = 20  # seconds

# ---------------------------------------------------------------------------
# Debug
# ---------------------------------------------------------------------------
DEBUG_SAVE_FRAMES = _env_bool("DEBUG_SAVE_FRAMES", False)
