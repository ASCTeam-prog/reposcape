from __future__ import annotations

import colorsys
import hashlib

ACCENTS = {
    "Python": "#00f5d4",
    "JavaScript": "#f7ff00",
    "TypeScript": "#00a8ff",
    "Java": "#ff6b00",
    "C": "#a855f7",
    "C++": "#ff2bd6",
    "C#": "#b388ff",
    "Go": "#00e5ff",
    "Rust": "#ff7a00",
    "Ruby": "#ff2e63",
    "PHP": "#7c4dff",
    "Swift": "#ffa400",
    "Kotlin": "#d500f9",
    "Scala": "#ff1744",
    "Shell": "#b6ff00",
    "PowerShell": "#00b8ff",
    "HTML": "#ff6d00",
    "CSS": "#00b0ff",
    "Vue": "#00e676",
    "Svelte": "#ff3d00",
    "Dart": "#00e5ff",
    "Lua": "#7c4dff",
    "R": "#00b4ff",
    "SQL": "#ffc400",
    "JSON": "#b6ff00",
    "YAML": "#ff2bd6",
    "TOML": "#ff8a00",
    "XML": "#ffc400",
    "Markdown": "#7df9ff",
    "Text": "#8fa6c4",
    "Other": "#00f0ff",
}

BACKGROUND = "#05070e"
GROUND = "#03040b"
PLATFORM_EDGES = {
    1: "#00f0ff",
    2: "#ff2bd6",
    3: "#b6ff00",
}
PLATFORM_TOPS = {
    1: "#0a1a2f",
    2: "#1a0f2e",
    3: "#14200a",
}
PLATFORM_SIDES = {
    1: "#04101f",
    2: "#0b0618",
    3: "#071003",
}


def _clamp(value: float) -> int:
    return int(max(0, min(255, round(value))))


def _hex_to_rgb(value: str) -> tuple[int, int, int]:
    value = value.lstrip("#")
    return int(value[0:2], 16), int(value[2:4], 16), int(value[4:6], 16)


def _rgb_to_hex(rgb: tuple[int, int, int]) -> str:
    return "#" + "".join(f"{_clamp(component):02x}" for component in rgb)


def mix(color: str, target: str, amount: float) -> str:
    amount = max(0.0, min(1.0, amount))
    src = _hex_to_rgb(color)
    dst = _hex_to_rgb(target)
    return _rgb_to_hex(
        tuple(
            source * (1.0 - amount) + destination * amount
            for source, destination in zip(src, dst)
        )
    )


def rgba(color: str, alpha: float) -> str:
    red, green, blue = _hex_to_rgb(color)
    alpha = max(0.0, min(1.0, alpha))
    return f"rgba({red}, {green}, {blue}, {alpha:.3f})"


def accent_for(language: str) -> str:
    if language in ACCENTS:
        return ACCENTS[language]
    digest = hashlib.blake2b(language.encode("utf-8"), digest_size=8).digest()
    hue = int.from_bytes(digest[:2], "big") / 65535.0
    red, green, blue = colorsys.hsv_to_rgb(hue, 0.96, 1.0)
    return _rgb_to_hex((red * 255, green * 255, blue * 255))


def wall_for(language: str) -> str:
    return mix(accent_for(language), "#05070e", 0.36)


def roof_for(language: str) -> str:
    return accent_for(language)


def platform_top_color(level: int = 1) -> str:
    return PLATFORM_TOPS.get(level, PLATFORM_TOPS[3])


def platform_side_color(level: int = 1) -> str:
    return PLATFORM_SIDES.get(level, PLATFORM_SIDES[3])


def platform_edge_color(level: int = 1) -> str:
    return PLATFORM_EDGES.get(level, PLATFORM_EDGES[3])


def ground_color() -> str:
    return GROUND
