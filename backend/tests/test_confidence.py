"""Tests for the confidence module."""

from app.confidence import calculate_confidence


class TestCalculateConfidence:
    """Tests for calculate_confidence function."""

    def test_high_confidence_scenario(self) -> None:
        """Consistent reads with high OCR confidence should yield high overall."""
        partials = [
            {"text": "1002532707", "confidence": 0.95},
            {"text": "1002532707", "confidence": 0.93},
            {"text": "1002532707", "confidence": 0.90},
            {"text": "02532707", "confidence": 0.92},
            {"text": "532707", "confidence": 0.91},
        ]
        result = calculate_confidence(
            partials=partials,
            final_number="1002532707",
            frame_count=10,
        )
        assert result["confidence"] > 0.85
        assert result["confidence_label"] == "High"
        assert result["review_recommended"] is False

    def test_low_confidence_scenario(self) -> None:
        """Conflicting reads with low OCR confidence should yield low overall."""
        partials = [
            {"text": "100", "confidence": 0.35},
            {"text": "999888", "confidence": 0.40},
        ]
        result = calculate_confidence(
            partials=partials,
            final_number="100",
            frame_count=30,
        )
        assert result["confidence"] < 0.6
        assert result["confidence_label"] == "Low"
        assert result["review_recommended"] is True

    def test_empty_partials(self) -> None:
        result = calculate_confidence(
            partials=[],
            final_number="",
            frame_count=10,
        )
        assert result["confidence"] == 0.0
        assert result["confidence_label"] == "Low"
        assert result["review_recommended"] is True

    def test_medium_confidence_scenario(self) -> None:
        """Some agreement but not perfect should yield medium confidence."""
        partials = [
            {"text": "1002532707", "confidence": 0.75},
            {"text": "532707", "confidence": 0.70},
            {"text": "9999", "confidence": 0.60},
        ]
        result = calculate_confidence(
            partials=partials,
            final_number="1002532707",
            frame_count=20,
        )
        assert 0.4 <= result["confidence"] <= 0.9
        assert result["review_recommended"] is True

    def test_confidence_clamped_to_unit_interval(self) -> None:
        """Confidence should always be between 0 and 1."""
        partials = [
            {"text": "1002532707", "confidence": 1.0},
        ]
        result = calculate_confidence(
            partials=partials,
            final_number="1002532707",
            frame_count=1,
        )
        assert 0.0 <= result["confidence"] <= 1.0

    def test_empty_final_number(self) -> None:
        partials = [{"text": "123", "confidence": 0.8}]
        result = calculate_confidence(
            partials=partials,
            final_number="",
            frame_count=10,
        )
        assert result["confidence"] == 0.0
        assert result["review_recommended"] is True
