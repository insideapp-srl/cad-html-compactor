"""Render assets/icon.ico (Windows executable and window icon) from the icon.svg design.

Pillow cannot read SVG, so the same shapes are drawn here at high resolution and
downsampled. Run after changing the design:  python assets/make_icon.py  (needs Pillow).
"""
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).parent
SCALE = 1024 / 48  # icon.svg uses a 48-unit viewBox
START, END = (0x33, 0x5E, 0xEA), (0x46, 0xCD, 0xCF)
STROKE = 2.6


def gradient(size: int) -> Image.Image:
    img = Image.new("RGB", (size, size))
    px = img.load()
    for y in range(size):
        for x in range(size):
            t = (x + y) / (2 * (size - 1))
            px[x, y] = tuple(round(a + (b - a) * t) for a, b in zip(START, END))
    return img


def polyline(draw: ImageDraw.ImageDraw, points, closed=False) -> None:
    pts = [(x * SCALE, y * SCALE) for x, y in points]
    if closed:
        pts.append(pts[0])
    width = round(STROKE * SCALE)
    draw.line(pts, fill="white", width=width, joint="curve")
    r = width / 2
    for x, y in pts:
        draw.ellipse((x - r, y - r, x + r, y + r), fill="white")


def render() -> Image.Image:
    size = 1024
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size - 1, size - 1), radius=10 * SCALE, fill=255)
    icon = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    icon.paste(gradient(size), (0, 0), mask)

    draw = ImageDraw.Draw(icon)
    polyline(draw, [(24, 15.5), (32, 20), (32, 29), (24, 33.5), (16, 29), (16, 20)], closed=True)
    polyline(draw, [(16, 20), (24, 24.5), (32, 20)])
    polyline(draw, [(24, 24.5), (24, 33.5)])
    polyline(draw, [(5.5, 24), (11, 24)])
    polyline(draw, [(8.5, 21), (11, 24), (8.5, 27)])
    polyline(draw, [(42.5, 24), (37, 24)])
    polyline(draw, [(39.5, 21), (37, 24), (39.5, 27)])
    return icon


if __name__ == "__main__":
    image = render()
    sizes = [(s, s) for s in (16, 24, 32, 48, 64, 128, 256)]
    image.resize((256, 256), Image.LANCZOS).save(HERE / "icon.ico", sizes=sizes)
