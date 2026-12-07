from __future__ import annotations

BYTES_PER_LINE = {
    "Python": 30,
    "JavaScript": 32,
    "TypeScript": 32,
    "Java": 30,
    "C": 30,
    "C++": 30,
    "C#": 32,
    "Go": 28,
    "Rust": 30,
    "Ruby": 28,
    "PHP": 30,
    "Swift": 30,
    "Kotlin": 30,
    "Shell": 32,
    "PowerShell": 32,
    "HTML": 40,
    "CSS": 32,
    "XML": 38,
    "JSON": 36,
    "YAML": 34,
    "TOML": 34,
    "Markdown": 46,
    "SQL": 32,
    "Docker": 32,
    "Makefile": 32,
    "CMake": 32,
    "Text": 40,
    "Other": 32,
}

UTF8_BOM = b"\xef\xbb\xbf"
UTF32_LE_BOM = b"\xff\xfe\x00\x00"
UTF32_BE_BOM = b"\x00\x00\xfe\xff"
UTF16_LE_BOM = b"\xff\xfe"
UTF16_BE_BOM = b"\xfe\xff"
SAMPLE_SIZE = 8192


def _sample(data: bytes) -> bytes:
    return data[:SAMPLE_SIZE]


def _control_ratio(sample: bytes) -> float:
    if not sample:
        return 0.0
    allowed = {9, 10, 11, 12, 13, 27}
    controls = sum(
        1 for byte in sample if byte < 32 and byte not in allowed
    )
    return controls / len(sample)


def is_probably_binary(data: bytes) -> bool:
    if not data:
        return False
    sample = _sample(data)
    if data.startswith(
        (UTF32_LE_BOM, UTF32_BE_BOM, UTF16_LE_BOM, UTF16_BE_BOM, UTF8_BOM)
    ):
        return False
    if b"\x00" in sample:
        return True
    return _control_ratio(sample) > 0.30


def decode_text(data: bytes) -> str | None:
    if not data:
        return ""
    try:
        if data.startswith(UTF32_LE_BOM):
            return data.decode("utf-32")
        if data.startswith(UTF32_BE_BOM):
            return data.decode("utf-32")
        if data.startswith(UTF16_LE_BOM) or data.startswith(UTF16_BE_BOM):
            return data.decode("utf-16")
        if data.startswith(UTF8_BOM):
            return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None
    if b"\x00" in _sample(data):
        return None
    if _control_ratio(_sample(data)) > 0.30:
        return None
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        try:
            return data.decode("cp1252")
        except UnicodeDecodeError:
            return None


def count_loc_text(text: str) -> int:
    return sum(1 for line in text.splitlines() if line.strip())


def count_loc_bytes(data: bytes) -> int | None:
    text = decode_text(data)
    if text is None:
        return None
    return count_loc_text(text)


def estimate_loc(size: int, language: str) -> int:
    if size <= 0:
        return 0
    bytes_per_line = BYTES_PER_LINE.get(language, BYTES_PER_LINE["Other"])
    return max(1, round(size / bytes_per_line))


def extract_snippet(
    data: bytes,
    max_lines: int = 80,
    max_chars: int = 6400,
) -> str:
    text = decode_text(data)
    if not text:
        return ""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = normalized.split("\n")[:max_lines]
    snippet = "\n".join(lines).rstrip("\n")
    if len(snippet) > max_chars:
        snippet = snippet[:max_chars].rstrip()
    return snippet
