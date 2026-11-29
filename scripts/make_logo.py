"""Generate the Amintire pixel-art logo (SVG + PNGs) from a single ASCII map.

Run: python3 scripts/make_logo.py   (stdlib only)
Outputs: public/logo.svg, docs/assets/logo.svg, docs/assets/logo-512.png, frontend/icons/app-icon.png
"""
import struct
import zlib
from pathlib import Path

# 16x16 pet floppy disk. Shutter on top, the label is its face, little feet below.
PIXELS = [
    "DDDDDDDDDDDDD...",
    "DOOOSSSSSSSOODD.",
    "DOOOSSKKSSSOOOOD",
    "DOOOSSKKSSSOOOOD",
    "DOOOSSSSSSSOOOOD",
    "DOOOOOOOOOOOOOOD",
    "DOLLLLLLLLLLLLOD",
    "DOLLLLLLLLLLLLOD",
    "DOLLLELLLLELLLOD",
    "DOLLLELLLLELLLOD",
    "DOLLCLLLLLLCLLOD",
    "DOLLLLLMMLLLLLOD",
    "DOOOOOOOOOOOOOOD",
    "DDDDDDDDDDDDDDDD",
    "...DD......DD...",
    "...DD......DD...",
]

PALETTE = {
    "D": "#b3500f",  # outline / deep shade
    "O": "#ff8a1f",  # body orange
    "S": "#ffd9b0",  # metal shutter
    "K": "#7a3608",  # shutter slot
    "L": "#fff3e6",  # label (face)
    "E": "#1a1210",  # eyes
    "C": "#ff9e7a",  # cheeks
    "M": "#c4560c",  # mouth
}

ROOT = Path(__file__).resolve().parent.parent


def svg() -> str:
    rects = []
    for y, row in enumerate(PIXELS):
        x = 0
        while x < len(row):
            ch = row[x]
            if ch == ".":
                x += 1
                continue
            run = 1
            while x + run < len(row) and row[x + run] == ch:
                run += 1
            rects.append(f'<rect x="{x}" y="{y}" width="{run}" height="1" fill="{PALETTE[ch]}"/>')
            x += run
    body = "\n  ".join(rects)
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16" width="256" height="256" '
        'shape-rendering="crispEdges" role="img" aria-label="Amintire">\n'
        "  <title>Amintire</title>\n  " + body + "\n</svg>\n"
    )


def hex_rgb(h: str) -> tuple[int, int, int]:
    return int(h[1:3], 16), int(h[3:5], 16), int(h[5:7], 16)


def png(path: Path, size: int, bg: str | None = None, pad: float = 0.0, radius: float = 0.0) -> None:
    """Rasterise the map to an RGBA PNG. Optional rounded-square background (for the app icon)."""
    inner = int(size * (1 - 2 * pad))
    cell = inner // 16
    off = (size - cell * 16) // 2
    bg_rgb = hex_rgb(bg) if bg else None
    r = int(size * radius)
    rows = []
    for py in range(size):
        line = bytearray([0])
        for px in range(size):
            gx, gy = (px - off) // cell, (py - off) // cell
            ch = PIXELS[gy][gx] if 0 <= gx < 16 and 0 <= gy < 16 and px >= off and py >= off else "."
            if ch != ".":
                line += bytes(hex_rgb(PALETTE[ch]) + (255,))
            elif bg_rgb and _in_rounded(px, py, size, r):
                line += bytes(bg_rgb + (255,))
            else:
                line += b"\x00\x00\x00\x00"
        rows.append(bytes(line))
    raw = zlib.compress(b"".join(rows), 9)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", raw) + chunk(b"IEND", b""))


def _in_rounded(x: int, y: int, size: int, r: int) -> bool:
    if r == 0:
        return True
    cx = min(max(x, r), size - 1 - r)
    cy = min(max(y, r), size - 1 - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


if __name__ == "__main__":
    s = svg()
    for p in (ROOT / "public/logo.svg", ROOT / "docs/assets/logo.svg"):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(s)
    png(ROOT / "docs/assets/logo-512.png", 512)
    # macOS app icon: dark rounded square, pet centred with breathing room.
    png(ROOT / "frontend/icons/app-icon.png", 1024, bg="#16120f", pad=0.2, radius=0.225)
    print("logo generated")
