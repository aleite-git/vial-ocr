"""Merge partial OCR reads into a complete vial number.

This is the most critical module in the pipeline. It handles combining
multiple partial reads from different frames into a single coherent number.
"""

import logging
from collections import Counter
from typing import Optional

logger = logging.getLogger(__name__)


def find_overlap(a: str, b: str, min_overlap: int = 2) -> int:
    """Find the longest suffix of `a` that matches a prefix of `b`.

    Args:
        a: The first string.
        b: The second string.
        min_overlap: Minimum number of characters that must overlap.

    Returns:
        The length of the longest overlap, or 0 if no valid overlap is found.
    """
    max_possible = min(len(a), len(b))
    for length in range(max_possible, min_overlap - 1, -1):
        if a[-length:] == b[:length]:
            return length
    return 0


def _merge_two(a: str, b: str, min_overlap: int = 2) -> Optional[str]:
    """Try to merge two strings using overlap.

    Checks both orderings: a+b and b+a.

    Args:
        a: First string.
        b: Second string.
        min_overlap: Minimum overlap required.

    Returns:
        The merged string, or None if no overlap is found.
    """
    overlap_ab = find_overlap(a, b, min_overlap)
    overlap_ba = find_overlap(b, a, min_overlap)

    if overlap_ab >= overlap_ba and overlap_ab >= min_overlap:
        return a + b[overlap_ab:]
    elif overlap_ba >= min_overlap:
        return b + a[overlap_ba:]
    return None


def _is_substring(shorter: str, longer: str) -> bool:
    """Check if shorter is a substring of longer."""
    return shorter in longer


def _deduplicate_partials(partials: list[dict]) -> list[dict]:
    """Deduplicate partials by text, keeping max confidence and total count.

    Args:
        partials: Raw list of partial dicts.

    Returns:
        Deduplicated list with count and max confidence per unique text.
    """
    vote_counter: Counter = Counter()
    confidence_max: dict[str, float] = {}
    confidence_sum: dict[str, float] = {}

    for p in partials:
        text = p.get("text", "")
        conf = p.get("confidence", 0.0)
        if not text:
            continue
        vote_counter[text] += 1
        confidence_max[text] = max(confidence_max.get(text, 0.0), conf)
        confidence_sum[text] = confidence_sum.get(text, 0.0) + conf

    deduped: list[dict] = []
    for text, count in vote_counter.items():
        max_conf = confidence_max[text]
        deduped.append({
            "text": text,
            "count": count,
            "avg_confidence": round(confidence_sum[text] / count, 4),
            "max_confidence": max_conf,
            "weighted_score": round(
                min(max_conf * (1.0 + 0.15 * (count - 1)), 1.0), 4
            ),
        })

    return deduped


def _greedy_merge(candidates: list[dict], min_overlap: int = 3) -> str:
    """Greedily merge a sorted list of candidates.

    Args:
        candidates: Sorted list of candidate dicts (best first).
        min_overlap: Minimum overlap required for merging.

    Returns:
        Merged result string.
    """
    if not candidates:
        return ""

    result = candidates[0]["text"]
    used = {result}

    for c in candidates[1:]:
        text = c["text"]
        if text in used:
            continue
        if _is_substring(text, result):
            used.add(text)
            continue

        merged = _merge_two(result, text, min_overlap=min_overlap)
        if merged is not None:
            max_expected = max(len(result), len(text)) * 2
            if len(merged) <= max_expected:
                result = merged
                used.add(text)

    return result


def merge_partials(partials: list[dict]) -> dict:
    """Merge multiple partial OCR reads into a single number.

    Uses a two-pass approach:
    1. First pass: merge only multi-frame reads (count >= 2) for reliability
    2. Second pass: extend with remaining high-confidence single reads

    Args:
        partials: List of dicts with "text" (digits only) and "confidence" keys.

    Returns:
        A dict with keys: final_number, display_number, candidates.
    """
    if not partials:
        return {
            "final_number": "",
            "display_number": "",
            "candidates": [],
        }

    # Deduplicate
    candidates = _deduplicate_partials(partials)

    if not candidates:
        return {
            "final_number": "",
            "display_number": "",
            "candidates": [],
        }

    # Split into multi-frame (count >= 2) and single-frame reads
    multi_frame = [c for c in candidates if c["count"] >= 2]
    single_frame = [c for c in candidates if c["count"] == 1]

    # Filter: drop very short reads (< 3 digits) unless very high confidence
    multi_frame = [c for c in multi_frame if len(c["text"]) >= 3 or c["max_confidence"] >= 0.9]
    single_frame = [
        c for c in single_frame
        if (len(c["text"]) >= 4 and c["max_confidence"] >= 0.5)
        or (len(c["text"]) >= 6 and c["max_confidence"] >= 0.4)
    ]

    # Sort multi-frame: by (length * count, weighted_score) to favor long, repeated reads
    multi_frame.sort(
        key=lambda c: (len(c["text"]) + c["count"] * 3, c["weighted_score"]),
        reverse=True,
    )

    # Sort single-frame: by (length, max_confidence)
    single_frame.sort(
        key=lambda c: (len(c["text"]), c["max_confidence"]),
        reverse=True,
    )

    logger.debug("Multi-frame candidates: %s", [(c["text"], c["count"]) for c in multi_frame])
    logger.debug("Single-frame candidates: %s", [(c["text"], c["max_confidence"]) for c in single_frame])

    # Pass 1: merge multi-frame reads (high reliability)
    if multi_frame:
        result = _greedy_merge(multi_frame, min_overlap=3)
    else:
        # Fall back to single-frame reads (already length-filtered above).
        # Sort by length desc then confidence so longest reads anchor the merge.
        fallback = sorted(
            single_frame,
            key=lambda c: (len(c["text"]), c["max_confidence"]),
            reverse=True,
        )
        result = _greedy_merge(fallback, min_overlap=2) if fallback else ""

    # Pass 2: try extending with single-frame reads
    used_in_result = set()
    for c in single_frame:
        text = c["text"]
        if _is_substring(text, result):
            continue
        if text in used_in_result:
            continue

        merged = _merge_two(result, text, min_overlap=3)
        if merged is not None:
            max_expected = max(len(result), len(text)) * 2
            if len(merged) <= max_expected:
                result = merged
                used_in_result.add(text)

    final_number = result
    display_number = format_display_number(final_number)

    # Sort candidates for display by weighted score
    candidates.sort(key=lambda c: c["weighted_score"], reverse=True)

    logger.info(
        "Merged %d partials into: %s (display: %s)",
        len(partials),
        final_number,
        display_number,
    )

    return {
        "final_number": final_number,
        "display_number": display_number,
        "candidates": candidates,
    }


def format_display_number(number: str) -> str:
    """Format a number string as groups of 2 digits separated by spaces.

    Args:
        number: A string of digits.

    Returns:
        Formatted string like "10 02 53 27 07".
    """
    if not number:
        return ""

    groups = []
    for i in range(0, len(number), 2):
        groups.append(number[i : i + 2])

    return " ".join(groups)
