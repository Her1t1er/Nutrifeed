"""Draws the NutriFeed app icons (PNG) from the logo's shapes. Run: python scripts/make_icons.py"""
from pathlib import Path

from PIL import Image, ImageDraw

GREEN, ORANGE, WHITE = (47, 125, 79, 255), (242, 140, 40, 255), (255, 255, 255, 255)
OUT = Path(__file__).resolve().parent.parent / "public"
SS = 4  # supersampling for smooth edges


def bezier(p0, p1, p2, p3, n=60):
    return [tuple((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t ** 2 * c + t ** 3 * d
                  for a, b, c, d in zip(p0, p1, p2, p3)) for t in (i / n for i in range(n + 1))]


def draw(size: int, *, rounded: bool, content_scale: float) -> Image.Image:
    big = size * SS
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if rounded:
        d.rounded_rectangle((0, 0, big - 1, big - 1), radius=int(big * 18 / 64), fill=GREEN)
    else:
        d.rectangle((0, 0, big, big), fill=GREEN)
    # Logo coordinates are on a 64x64 grid; scale around the centre so maskable icons keep a safe margin.
    s = big / 64 * content_scale
    off = big / 2 - 32 * s
    P = lambda pts: [(off + x * s, off + y * s) for x, y in pts]  # noqa: E731
    leaf = bezier((18, 42), (18, 30), (26, 21), (40, 19)) + bezier((40, 19), (39, 33), (31, 42), (18, 42))
    d.polygon(P(leaf), fill=WHITE)
    # Vein: a round-capped stroke, drawn as overlapping dots along the curve (smooth at any size).
    w = 1.2 * s
    for x, y in P(bezier((19, 41), (24, 35), (29, 31), (36, 27), n=400)):
        d.ellipse((x - w, y - w, x + w, y + w), fill=GREEN)
    cx, cy, r = off + 44 * s, off + 43 * s, 7 * s
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=ORANGE)
    return img.resize((size, size), Image.LANCZOS)


def main():
    draw(192, rounded=True, content_scale=1.0).save(OUT / "pwa-192.png")
    draw(512, rounded=True, content_scale=1.0).save(OUT / "pwa-512.png")
    # Android crops maskable icons to a circle/squircle: full-bleed background, logo inside the 80% safe zone.
    draw(512, rounded=False, content_scale=0.78).save(OUT / "maskable-512.png")
    # iOS adds its own rounded corners and does not allow transparency.
    draw(180, rounded=False, content_scale=0.9).convert("RGB").save(OUT / "apple-touch-icon.png")
    print("icons written to", OUT)


if __name__ == "__main__":
    main()
