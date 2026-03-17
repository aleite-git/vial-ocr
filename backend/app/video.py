"""Frame extraction from video files using OpenCV."""

import logging
import time

import cv2
import numpy as np

from app.config import FRAME_SAMPLE_FPS, MAX_FRAMES_FOR_SCORING

logger = logging.getLogger(__name__)


def extract_frames(
    video_path: str,
    fps: int = FRAME_SAMPLE_FPS,
    max_frames: int = MAX_FRAMES_FOR_SCORING,
) -> tuple[list[np.ndarray], float]:
    """Extract frames from a video at the configured sample rate.

    Handles browser-recorded WebM files that lack reliable fps/frame-count
    metadata by falling back to timestamp-based sampling.

    Args:
        video_path: Path to the video file.
        fps: Target frames per second to sample.
        max_frames: Maximum number of frames to return.

    Returns:
        (list of BGR frames, video duration in seconds).
    """
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError(f"Cannot open video file: {video_path}")

    try:
        video_fps = cap.get(cv2.CAP_PROP_FPS)
        total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

        # Browser-recorded WebM files often report fps=0 or frame_count=0.
        # Fall back to timestamp-based sampling in that case.
        if video_fps <= 0 or total_frames <= 0:
            logger.info(
                "Video metadata unavailable (fps=%.1f, frames=%d) — using timestamp-based sampling",
                video_fps, total_frames,
            )
            return _extract_by_timestamp(cap, fps, max_frames)

        duration = total_frames / video_fps
        frame_interval = max(1, int(video_fps / fps))

        logger.info(
            "Video: %.1fs, %.0f fps, %d total frames — sampling every %d (target %d fps, max %d)",
            duration, video_fps, total_frames, frame_interval, fps, max_frames,
        )

        frames: list[np.ndarray] = []
        idx = 0
        while True:
            ret, frame = cap.read()
            if not ret:
                break
            if idx % frame_interval == 0:
                frames.append(frame)
                if len(frames) >= max_frames:
                    break
            idx += 1

        if not frames:
            raise ValueError("No frames could be extracted from the video.")

        logger.info("Extracted %d frames", len(frames))
        return frames, duration

    finally:
        cap.release()


def _extract_by_timestamp(
    cap: cv2.VideoCapture,
    fps: int,
    max_frames: int,
) -> tuple[list[np.ndarray], float]:
    """Extract frames using timestamp seeking when metadata is missing.

    Reads all frames, tracks timestamps via CAP_PROP_POS_MSEC, and samples
    at the target fps interval.
    """
    interval_ms = 1000.0 / fps
    frames: list[np.ndarray] = []
    last_sampled_ms = -interval_ms  # ensure first frame is always taken
    last_ts_ms = 0.0

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        ts_ms = cap.get(cv2.CAP_PROP_POS_MSEC)
        last_ts_ms = ts_ms

        if ts_ms - last_sampled_ms >= interval_ms:
            frames.append(frame)
            last_sampled_ms = ts_ms
            if len(frames) >= max_frames:
                break

    if not frames:
        raise ValueError("No frames could be extracted from the video.")

    duration = last_ts_ms / 1000.0
    logger.info(
        "Timestamp-based extraction: %d frames over %.1fs (target %d fps)",
        len(frames), duration, fps,
    )
    return frames, duration
