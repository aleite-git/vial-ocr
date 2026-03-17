"""Tests for the merge module."""

from app.merge import find_overlap, format_display_number, merge_partials


class TestFindOverlap:
    """Tests for find_overlap function."""

    def test_basic_overlap(self) -> None:
        # "53" suffix of "100253" matches "53" prefix of "532707"
        assert find_overlap("100253", "532707") == 2

    def test_three_char_overlap(self) -> None:
        # "253" suffix of "10253" matches "253" prefix of "2532707"
        assert find_overlap("10253", "2532707") == 3

    def test_no_overlap(self) -> None:
        assert find_overlap("1234", "5678") == 0

    def test_full_overlap(self) -> None:
        assert find_overlap("abc", "abc") == 3

    def test_min_overlap_respected(self) -> None:
        # Single char overlap exists but min_overlap=2 means it's not returned
        assert find_overlap("abc", "cde", min_overlap=2) == 0

    def test_two_char_overlap(self) -> None:
        assert find_overlap("abcd", "cdef", min_overlap=2) == 2

    def test_longer_string_overlap(self) -> None:
        assert find_overlap("02532707", "2707", min_overlap=2) == 4

    def test_empty_strings(self) -> None:
        assert find_overlap("", "abc") == 0
        assert find_overlap("abc", "") == 0
        assert find_overlap("", "") == 0


class TestMergePartials:
    """Tests for merge_partials function."""

    def test_overlapping_reads(self) -> None:
        """The primary use case: overlapping partial reads merge correctly."""
        partials = [
            {"text": "532707", "confidence": 0.85},
            {"text": "02532707", "confidence": 0.90},
            {"text": "100253", "confidence": 0.80},
        ]
        result = merge_partials(partials)
        assert result["final_number"] == "1002532707"

    def test_single_read(self) -> None:
        partials = [{"text": "1002532707", "confidence": 0.95}]
        result = merge_partials(partials)
        assert result["final_number"] == "1002532707"

    def test_no_overlap_concatenation(self) -> None:
        """When there's no overlap, the longest/highest-confidence read wins."""
        partials = [
            {"text": "1234", "confidence": 0.9},
            {"text": "5678", "confidence": 0.8},
        ]
        result = merge_partials(partials)
        # Both are same length; first has higher confidence, so it's the base.
        # No overlap found, so the result should at minimum contain the base.
        assert "1234" in result["final_number"]

    def test_empty_partials(self) -> None:
        result = merge_partials([])
        assert result["final_number"] == ""
        assert result["display_number"] == ""
        assert result["candidates"] == []

    def test_duplicate_reads_aggregated(self) -> None:
        """Duplicate reads should be aggregated and boost confidence."""
        partials = [
            {"text": "100253", "confidence": 0.85},
            {"text": "100253", "confidence": 0.90},
            {"text": "100253", "confidence": 0.80},
        ]
        result = merge_partials(partials)
        assert result["final_number"] == "100253"
        # Should have one candidate with count=3
        assert len(result["candidates"]) == 1
        assert result["candidates"][0]["count"] == 3

    def test_substring_absorbed(self) -> None:
        """A shorter string that is a substring of a longer one should be absorbed."""
        partials = [
            {"text": "1002532707", "confidence": 0.9},
            {"text": "0253", "confidence": 0.85},
        ]
        result = merge_partials(partials)
        assert result["final_number"] == "1002532707"

    def test_candidates_returned(self) -> None:
        partials = [
            {"text": "532707", "confidence": 0.85},
            {"text": "100253", "confidence": 0.80},
        ]
        result = merge_partials(partials)
        assert len(result["candidates"]) >= 1
        assert all("text" in c for c in result["candidates"])
        assert all("count" in c for c in result["candidates"])
        assert all("weighted_score" in c for c in result["candidates"])


class TestFormatDisplayNumber:
    """Tests for format_display_number function."""

    def test_ten_digit_number(self) -> None:
        assert format_display_number("1002532707") == "10 02 53 27 07"

    def test_odd_length_number(self) -> None:
        assert format_display_number("12345") == "12 34 5"

    def test_empty_string(self) -> None:
        assert format_display_number("") == ""

    def test_two_digits(self) -> None:
        assert format_display_number("42") == "42"

    def test_single_digit(self) -> None:
        assert format_display_number("7") == "7"
