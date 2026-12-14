"""Writes opaque home-screen PNGs: a white Cyrillic Н on the site accent blue."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

BACKGROUND: tuple[int, int, int, int] = (37, 99, 235, 255)
FOREGROUND: tuple[int, int, int, int] = (255, 255, 255, 255)
OUTPUT_DIR: Path = Path(__file__).resolve().parent.parent / "public" / "icons"
SIZES: dict[str, int] = {
    "apple-touch-icon.png": 180,
    "icon-192.png": 192,
    "icon-512.png": 512,
}


def _png(width: int, height: int, rows: list[bytes]) -> bytes:
    def chunk(tag: bytes, data: bytes) -> bytes:
        crc: int = zlib.crc32(tag + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", crc)

    raw: bytes = b"".join(b"\x00" + row for row in rows)
    ihdr: bytes = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def _icon_png(size: int) -> bytes:
    pixels: list[tuple[int, int, int, int]] = [BACKGROUND] * (size * size)
    margin: float = size * 0.24
    stem: float = size * 0.13
    top: float = size * 0.22
    bottom: float = size * 0.78
    left: float = margin
    right: float = size - margin - stem
    bar_top: float = (top + bottom - stem) / 2

    def fill(x0: float, y0: float, x1: float, y1: float) -> None:
        start_x: int = max(0, round(x0))
        start_y: int = max(0, round(y0))
        end_x: int = min(size, round(x1))
        end_y: int = min(size, round(y1))
        for y in range(start_y, end_y):
            row: int = y * size
            for x in range(start_x, end_x):
                pixels[row + x] = FOREGROUND

    fill(left, top, left + stem, bottom)
    fill(right, top, right + stem, bottom)
    fill(left, bar_top, right + stem, bar_top + stem)

    rows: list[bytes] = []
    for y in range(size):
        row_bytes: bytearray = bytearray()
        for x in range(size):
            row_bytes.extend(pixels[y * size + x])
        rows.append(bytes(row_bytes))
    return _png(size, size, rows)


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for name, size in SIZES.items():
        target: Path = OUTPUT_DIR / name
        target.write_bytes(_icon_png(size))


if __name__ == "__main__":
    main()
