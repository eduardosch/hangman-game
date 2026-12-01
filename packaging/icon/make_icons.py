"""Draws the Hangman app icon and writes it in every format the installers need.

Run from the project root after changing the design:
    pip install pillow
    python packaging/icon/make_icons.py

Outputs (committed to the repo, so builds don't need Pillow):
    assets/icon.png   512x512, Linux app menu
    assets/icon.ico   Windows exe, installer and uninstaller (16-256 px)
    assets/icon.icns  macOS app (uses Apple's icon grid: artwork inset with transparent padding)
"""
import os

from PIL import Image, ImageDraw

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT_DIR = os.path.join(ROOT, "assets")

SIZE = 1024          # design canvas; every coordinate below is on this grid
SCALE = 4            # draw larger, then shrink, for smooth edges

BG_TOP = (52, 56, 140)
BG_BOTTOM = (24, 25, 66)
WOOD = (244, 227, 193)
FIGURE = (255, 209, 102)

GALLOWS = [  # (x1, y1, x2, y2, width)
    (220, 830, 580, 830, 64),   # base
    (300, 830, 300, 200, 64),   # pole
    (300, 200, 690, 200, 64),   # beam
    (300, 330, 430, 200, 48),   # brace
    (680, 200, 680, 320, 28),   # rope
]
BRACE_FILL = [(300, 200), (430, 200), (300, 330)]  # solid corner between pole, beam and brace
HEAD = (680, 395, 75, 38)  # center x, center y, radius, outline width
BODY = [
    (680, 470, 680, 650, 40),   # torso
    (680, 520, 590, 600, 36),   # left arm
    (680, 520, 770, 600, 36),   # right arm
    (680, 650, 605, 765, 36),   # left leg
    (680, 650, 755, 765, 36),   # right leg
]


def s(value):
    return int(value * SCALE)


def draw_line(draw, x1, y1, x2, y2, width, color):
    """Line with rounded ends"""
    draw.line([(s(x1), s(y1)), (s(x2), s(y2))], fill=color, width=s(width))
    r = s(width) / 2
    for x, y in ((x1, y1), (x2, y2)):
        draw.ellipse([s(x) - r, s(y) - r, s(x) + r, s(y) + r], fill=color)


def render(margin, radius):
    """Renders the icon at SIZE px: a rounded square background inset by `margin`"""
    big = s(SIZE)
    img = Image.new("RGBA", (big, big), (0, 0, 0, 0))

    # Vertical gradient, clipped to a rounded square
    gradient = Image.new("RGBA", (big, big))
    gdraw = ImageDraw.Draw(gradient)
    for y in range(big):
        t = y / (big - 1)
        color = tuple(int(a + (b - a) * t) for a, b in zip(BG_TOP, BG_BOTTOM)) + (255,)
        gdraw.line([(0, y), (big, y)], fill=color)
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [s(margin), s(margin), big - s(margin), big - s(margin)], radius=s(radius), fill=255)
    img.paste(gradient, (0, 0), mask)

    # Artwork, scaled to fit inside the background
    art = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    draw = ImageDraw.Draw(art)
    draw.polygon([(s(x), s(y)) for x, y in BRACE_FILL], fill=WOOD)
    for line in GALLOWS:
        draw_line(draw, *line, WOOD)
    cx, cy, r, w = HEAD
    draw.ellipse([s(cx - r), s(cy - r), s(cx + r), s(cy + r)], outline=FIGURE, width=s(w))
    for line in BODY:
        draw_line(draw, *line, FIGURE)

    inner = big - 2 * s(margin)
    art = art.resize((inner, inner), Image.LANCZOS)
    img.alpha_composite(art, (s(margin), s(margin)))

    return img.resize((SIZE, SIZE), Image.LANCZOS)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)

    # Windows and Linux: background nearly fills the canvas so small sizes stay readable
    full = render(margin=24, radius=200)
    full.resize((512, 512), Image.LANCZOS).save(os.path.join(OUT_DIR, "icon.png"))
    full.save(os.path.join(OUT_DIR, "icon.ico"),
              sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])

    # macOS: Apple's grid puts an 824 px rounded square inside the 1024 px canvas
    mac = render(margin=100, radius=185)
    mac.save(os.path.join(OUT_DIR, "icon.icns"))

    print(f"Icons written to {OUT_DIR}")


if __name__ == "__main__":
    main()
