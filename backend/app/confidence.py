"""Confidence scoring for OCR results."""

import logging

logger = logging.getLogger(__name__)


def calculate_confidence(
    partials: list[dict],
    final_number: str,
    frame_count: int,
) -> dict:
    """Calculate an overall confidence score for the OCR result.

    Combines multiple factors:
    - Average OCR confidence across all partials
    - Frame support: how many frames contributed readings
    - Overlap consistency: whether partials agree with each other
    - Disagreement penalty: reduces confidence when partials conflict

    Args:
        partials: List of dicts with "text" and "confidence" keys.
        final_number: The merged final number string.
        frame_count: Total number of frames that were processed.

    Returns:
        A dict with keys: confidence, confidence_label, review_recommended.
    """
    if not partials or not final_number:
        return {
            "confidence": 0.0,
            "confidence_label": "Low",
            "review_recommended": True,
        }

    # Factor 1: Average OCR confidence (0-1)
    avg_ocr_confidence = sum(p.get("confidence", 0.0) for p in partials) / len(
        partials
    )

    # Factor 2: Frame support ratio (0-1)
    # More frames contributing reads means higher confidence
    support_ratio = min(len(partials) / max(frame_count * 0.3, 1), 1.0)

    # Factor 3: Overlap consistency (0-1)
    # Check how many partials are substrings of the final number
    consistent_count = sum(
        1 for p in partials if p.get("text", "") and p["text"] in final_number
    )
    consistency_ratio = consistent_count / len(partials) if partials else 0.0

    # Factor 4: Disagreement penalty (0-1, where 1 = no disagreement)
    # Count partials that contradict the final number
    disagreement_count = sum(
        1
        for p in partials
        if p.get("text", "") and p["text"] not in final_number and len(p["text"]) >= 3
    )
    disagreement_penalty = 1.0 - min(disagreement_count / max(len(partials), 1), 0.5)

    # Combine factors with weights
    confidence = (
        avg_ocr_confidence * 0.4
        + support_ratio * 0.2
        + consistency_ratio * 0.25
        + disagreement_penalty * 0.15
    )

    # Clamp to [0, 1]
    confidence = max(0.0, min(1.0, confidence))

    # Determine label
    if confidence > 0.85:
        confidence_label = "High"
    elif confidence >= 0.6:
        confidence_label = "Medium"
    else:
        confidence_label = "Low"

    review_recommended = confidence < 0.85

    logger.info(
        "Confidence: %.2f (%s) - OCR avg: %.2f, support: %.2f, "
        "consistency: %.2f, disagreement penalty: %.2f",
        confidence,
        confidence_label,
        avg_ocr_confidence,
        support_ratio,
        consistency_ratio,
        disagreement_penalty,
    )

    return {
        "confidence": round(confidence, 4),
        "confidence_label": confidence_label,
        "review_recommended": review_recommended,
    }
