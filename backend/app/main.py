"""FastAPI application for vial OCR processing."""

import logging
import os
import shutil
import tempfile
import time
import uuid
from concurrent.futures import ThreadPoolExecutor

import cv2
import numpy as np
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.config import (
    DEBUG_SAVE_FRAMES,
    EARLY_STOP_CONFIDENCE,
    EARLY_STOP_ENABLED,
    EARLY_STOP_MIN_FRAMES,
    EARLY_STOP_MIN_SUPPORT,
    MAX_DURATION,
    MAX_FILE_SIZE,
    OCR_WORKERS,
    PROCESSING_MODE,
)
from app.confidence import calculate_confidence
from app.frame_selection import select_best_frames
from app.merge import merge_partials
from app.ocr import normalize_text, preprocess_for_ocr, roi_hash, run_ocr
from app.roi import extract_roi
from app.video import extract_frames

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Vial OCR API",
    description="Extract vial numbers from video using OCR",
    version="2.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

ALLOWED_EXTENSIONS = {".mp4", ".mov", ".webm"}
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


class PartialRead(BaseModel):
    text: str
    confidence: float


class MergeReadsRequest(BaseModel):
    partials: list[PartialRead]
    frame_count: int | None = None


def _ms(start: float) -> int:
    """Milliseconds since *start*."""
    return int((time.monotonic() - start) * 1000)


def _process_single_frame(
    frame_idx: int,
    frame,
    seen_hashes: set,
) -> list[dict]:
    """ROI crop → preprocess → OCR for one frame. Returns partials."""
    roi = extract_roi(frame)
    preprocessed = preprocess_for_ocr(roi)

    h = roi_hash(preprocessed)
    if h in seen_hashes:
        return []
    seen_hashes.add(h)

    detections = run_ocr(preprocessed)
    partials: list[dict] = []
    for det in detections:
        normalized = normalize_text(det["text"])
        if normalized and len(normalized) >= 2:
            partials.append({
                "text": normalized,
                "confidence": det["confidence"],
                "raw_text": det["text"],
                "frame_index": frame_idx,
            })
    return partials


@app.get("/health")
async def health() -> dict:
    return {"status": "healthy", "mode": PROCESSING_MODE}


@app.post("/api/process-frame")
async def process_frame(file: UploadFile = File(...)) -> dict:
    """Process a single image frame to extract partial vial number reads."""
    t0 = time.monotonic()

    if file.filename:
        _, ext = os.path.splitext(file.filename.lower())
        if ext not in ALLOWED_IMAGE_EXTENSIONS:
            raise HTTPException(400, f"Invalid image type '{ext}'.")

    contents = await file.read()
    if len(contents) > 10 * 1024 * 1024:
        raise HTTPException(400, "Image too large (max 10 MB).")

    try:
        arr = np.frombuffer(contents, dtype=np.uint8)
        frame = cv2.imdecode(arr, cv2.IMREAD_COLOR)
        if frame is None:
            raise HTTPException(400, "Could not decode image.")

        roi = extract_roi(frame)
        preprocessed = preprocess_for_ocr(roi)
        detections = run_ocr(preprocessed)

        partials: list[dict] = []
        for det in detections:
            normalized = normalize_text(det["text"])
            if normalized and len(normalized) >= 2:
                partials.append({
                    "text": normalized,
                    "confidence": round(det["confidence"], 4),
                })

        logger.info("process-frame: %d partials in %dms", len(partials), _ms(t0))
        return {"partials": partials}

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error processing frame")
        raise HTTPException(500, f"Error processing frame: {e}") from e


@app.post("/api/merge-reads")
async def merge_reads(request: MergeReadsRequest) -> dict:
    """Merge accumulated partial reads into a final number with confidence."""
    t0 = time.monotonic()

    partials_dicts = [{"text": p.text, "confidence": p.confidence} for p in request.partials]

    merge_result = merge_partials(partials_dicts)
    frame_count = request.frame_count or max(len(partials_dicts) // 2, 1)
    confidence_result = calculate_confidence(
        partials=partials_dicts,
        final_number=merge_result["final_number"],
        frame_count=frame_count,
    )

    logger.info("merge-reads: %d partials -> '%s' (conf=%.2f) in %dms",
                len(partials_dicts), merge_result["final_number"],
                confidence_result["confidence"], _ms(t0))

    return {
        "final_number": merge_result["final_number"],
        "display_number": merge_result["display_number"],
        "confidence": confidence_result["confidence"],
        "confidence_label": confidence_result["confidence_label"],
        "candidates": [
            {
                "text": c["text"],
                "count": c["count"],
                "avg_confidence": c["avg_confidence"],
                "weighted_score": c["weighted_score"],
            }
            for c in merge_result["candidates"]
        ],
    }


@app.post("/api/process-video")
async def process_video(file: UploadFile = File(...)) -> dict:
    """Process an uploaded video to extract the vial number."""
    t_total = time.monotonic()
    timings: dict[str, int] = {}

    # --- Validate ----------------------------------------------------------
    if file.filename:
        _, ext = os.path.splitext(file.filename.lower())
        if ext not in ALLOWED_EXTENSIONS:
            raise HTTPException(400, f"Invalid file type '{ext}'.")

    contents = await file.read()
    if len(contents) > MAX_FILE_SIZE:
        raise HTTPException(400, f"File too large (max {MAX_FILE_SIZE // (1024*1024)} MB).")

    temp_dir = tempfile.mkdtemp(prefix=f"vial_{uuid.uuid4().hex[:8]}_")

    try:
        # --- Save to disk --------------------------------------------------
        video_ext = os.path.splitext(file.filename)[1] if file.filename else ".mp4"
        video_path = os.path.join(temp_dir, f"input{video_ext}")
        with open(video_path, "wb") as f:
            f.write(contents)

        logger.info("Processing %s (%d bytes, mode=%s)", file.filename, len(contents), PROCESSING_MODE)

        # --- 1. Extract frames ---------------------------------------------
        t0 = time.monotonic()
        frames, duration = extract_frames(video_path)
        timings["frame_extraction"] = _ms(t0)

        if duration > MAX_DURATION:
            raise HTTPException(400, f"Video too long ({duration:.1f}s, max {MAX_DURATION}s).")

        # --- 2. Select best diverse frames ---------------------------------
        t0 = time.monotonic()
        selected_frames = select_best_frames(frames)
        timings["frame_scoring"] = _ms(t0)

        # --- 3. OCR pipeline with early stopping ---------------------------
        all_partials: list[dict] = []
        debug_frames: list[dict] = []
        seen_hashes: set[str] = set()
        t_ocr_start = time.monotonic()
        ocr_calls = 0

        if OCR_WORKERS > 1 and len(selected_frames) > 1:
            # Parallel OCR across frames
            with ThreadPoolExecutor(max_workers=OCR_WORKERS) as pool:
                futures = [
                    pool.submit(_process_single_frame, idx, frame, seen_hashes)
                    for idx, frame in selected_frames
                ]
                for fut in futures:
                    partials = fut.result()
                    ocr_calls += 1
                    all_partials.extend(partials)
        else:
            # Sequential with early stopping
            for frame_idx, frame in selected_frames:
                partials = _process_single_frame(frame_idx, frame, seen_hashes)
                ocr_calls += 1
                all_partials.extend(partials)

                # Early stopping: if we already have a confident answer, stop.
                # Require minimum frames processed so we don't stop before
                # seeing the full rotated label.
                if (
                    EARLY_STOP_ENABLED
                    and ocr_calls >= EARLY_STOP_MIN_FRAMES
                    and len(all_partials) >= EARLY_STOP_MIN_SUPPORT
                ):
                    interim = merge_partials(all_partials)
                    if interim["final_number"]:
                        interim_conf = calculate_confidence(
                            all_partials, interim["final_number"], ocr_calls,
                        )
                        if interim_conf["confidence"] >= EARLY_STOP_CONFIDENCE:
                            logger.info(
                                "Early stop after %d/%d frames (conf=%.2f)",
                                ocr_calls, len(selected_frames),
                                interim_conf["confidence"],
                            )
                            break

                if DEBUG_SAVE_FRAMES:
                    debug_frames.append({"frame_index": frame_idx})

        timings["ocr"] = _ms(t_ocr_start)

        logger.info(
            "OCR: %d calls, %d partials from %d frames",
            ocr_calls, len(all_partials), len(selected_frames),
        )

        # --- 4. Merge ------------------------------------------------------
        t0 = time.monotonic()
        merge_result = merge_partials(all_partials)
        timings["merge"] = _ms(t0)

        # --- 5. Confidence -------------------------------------------------
        t0 = time.monotonic()
        confidence_result = calculate_confidence(
            partials=all_partials,
            final_number=merge_result["final_number"],
            frame_count=ocr_calls,
        )
        timings["confidence"] = _ms(t0)

        timings["total"] = _ms(t_total)

        logger.info("Timings (ms): %s", timings)

        return {
            "success": True,
            "final_number": merge_result["final_number"],
            "display_number": merge_result["display_number"],
            "confidence": confidence_result["confidence"],
            "confidence_label": confidence_result["confidence_label"],
            "review_recommended": confidence_result["review_recommended"],
            "candidates": [
                {
                    "text": c["text"],
                    "count": c["count"],
                    "avg_confidence": c["avg_confidence"],
                    "weighted_score": c["weighted_score"],
                }
                for c in merge_result["candidates"]
            ],
            "partials": [
                {
                    "text": p["text"],
                    "confidence": round(p["confidence"], 4),
                    "raw_text": p["raw_text"],
                    "frame_index": p["frame_index"],
                }
                for p in all_partials
            ],
            "debug_frames": debug_frames,
            "timings_ms": timings,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.exception("Error processing video")
        raise HTTPException(500, f"Error processing video: {e}") from e
    finally:
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir, ignore_errors=True)
            logger.info("Cleaned up %s", temp_dir)
