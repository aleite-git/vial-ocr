"""Tests for OCR text normalization."""

from app.ocr import normalize_text


class TestNormalizeText:
    """Tests for normalize_text function."""

    def test_removes_non_digits(self) -> None:
        assert normalize_text("abc123def456") == "123456"

    def test_with_spaces(self) -> None:
        assert normalize_text("10 02 53 27 07") == "1002532707"

    def test_with_special_chars(self) -> None:
        assert normalize_text("10-02.53/27@07") == "1002532707"

    def test_pure_digits_unchanged(self) -> None:
        assert normalize_text("1002532707") == "1002532707"

    def test_empty_string(self) -> None:
        assert normalize_text("") == ""

    def test_no_digits(self) -> None:
        assert normalize_text("abcdef!@#") == ""

    def test_mixed_unicode(self) -> None:
        assert normalize_text("10\u200b02\u00a053") == "100253"

    def test_newlines_and_tabs(self) -> None:
        assert normalize_text("100\n253\t2707") == "1002532707"
