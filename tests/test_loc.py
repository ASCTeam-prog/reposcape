from __future__ import annotations

from reposcape.analysis.loc import (
    count_loc_bytes,
    count_loc_text,
    decode_text,
    estimate_loc,
    extract_snippet,
    is_probably_binary,
)


def test_count_loc_handles_line_endings_and_blank_lines() -> None:
    assert count_loc_bytes(b"one\ntwo\n") == 2
    assert count_loc_bytes(b"one\r\ntwo\r\n") == 2
    assert count_loc_bytes(b"one\n\n  \ntwo") == 2
    assert count_loc_bytes(b"") == 0
    assert count_loc_text("") == 0


def test_binary_detection_and_counting() -> None:
    binary = b"\x00\x01\x02\x03"
    assert is_probably_binary(binary)
    assert count_loc_bytes(binary) is None


def test_utf16_text_is_not_binary() -> None:
    data = "first\nsecond\n".encode("utf-16")
    assert not is_probably_binary(data)
    assert count_loc_bytes(data) == 2


def test_invalid_utf8_can_fall_back_without_crashing() -> None:
    data = b"caf\xe9\nsecond\n"
    text = decode_text(data)
    assert text is not None
    assert count_loc_text(text) == 2


def test_estimate_loc() -> None:
    assert estimate_loc(0, "Python") == 0
    assert estimate_loc(300, "Python") == 10
    assert estimate_loc(1, "Python") == 1
    assert estimate_loc(100, "Unknown Language") >= 1


def test_extract_snippet_keeps_first_lines_and_rejects_binary() -> None:
    data = "\n".join(f"line {index}" for index in range(100)).encode("utf-8")
    snippet = extract_snippet(data, max_lines=80)
    lines = snippet.splitlines()
    assert len(lines) == 80
    assert lines[0] == "line 0"
    assert lines[-1] == "line 79"
    assert extract_snippet(b"\x00\x01\x02") == ""
    assert extract_snippet(b"x" * 100, max_lines=80, max_chars=20) == "x" * 20
