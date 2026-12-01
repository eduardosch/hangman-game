"""Draws the graphic interface's character, gallows and icons as transparent PNG sprites.

Run from the project root after changing the art:
    pip install pillow
    python packaging/art/make_character.py

Outputs (committed, so the game and the builds don't need to run this):
    assets/character/*.png        one sprite per body part, expression, prop and icon
    assets/character/sprites.json each sprite's pivot (the point the game positions and rotates
                                  it around), in pixels
    docs/art-preview.png          every sprite and the game's stages on one sheet

Sprites are drawn in "layout units" (the game's 980x680 design grid) at RES pixels per unit.
"""
import json
import math
import os
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT_DIR = os.path.join(ROOT, "assets", "character")
PREVIEW = os.path.join(ROOT, "docs", "art-preview.png")

RES = 2   # Pixels per layout unit in the saved sprites
SS = 3    # Supersampling while drawing

# --- Palette ---------------------------------------------------------------------------------
SKIN = (248, 200, 162)
SKIN_SHADE = (230, 160, 125)
CHEEK = (244, 140, 130)
HAIR = (110, 64, 36)
HAIR_DARK = (74, 42, 22)
EYE_DARK = (48, 28, 16)
IRIS = (82, 50, 28)
MOUTH = (150, 44, 44)
MOUTH_DARK = (110, 30, 32)
TONGUE = (240, 120, 120)
CAP = (46, 98, 176)
CAP_DARK = (34, 74, 140)
CAP_WHITE = (246, 242, 234)
SHIRT = (63, 152, 190)
SHIRT_DARK = (44, 118, 152)
COLLAR = (236, 244, 246)
JEANS = (47, 93, 165)
JEANS_LIGHT = (70, 118, 190)
JEANS_DARK = (33, 70, 130)
SHOE = (46, 98, 176)
SOLE = (247, 244, 238)
WOOD = (217, 152, 82)
WOOD_LIGHT = (236, 182, 112)
WOOD_DARK = (184, 120, 60)
WOOD_LINE = (176, 112, 54)
METAL = (140, 142, 150)
SWEAT = (150, 214, 245)
WHITE = (255, 255, 255)
BG = (252, 241, 228)
GREEN = (78, 184, 72)
RED = (232, 69, 60)
YELLOW = (247, 194, 58)
GREY = (120, 112, 108)

WARM_SHADOW = (70, 36, 20)
WARM_LIGHT = (255, 250, 240)


def mix(a, b, t):
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b))


# --- Geometry helpers (layout units) ---------------------------------------------------------
def ellipse_pts(cx, cy, rx, ry, n=72, a0=0.0, a1=2 * math.pi):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n), cy + ry * math.sin(a0 + (a1 - a0) * i / n))
            for i in range(n + (0 if a1 - a0 >= 2 * math.pi else 1))]


def chaikin(points, iterations=4):
    """Rounds the corners of a closed polygon"""
    for _ in range(iterations):
        out = []
        for i, (x1, y1) in enumerate(points):
            x2, y2 = points[(i + 1) % len(points)]
            out += [(0.75 * x1 + 0.25 * x2, 0.75 * y1 + 0.25 * y2),
                    (0.25 * x1 + 0.75 * x2, 0.25 * y1 + 0.75 * y2)]
        points = out
    return points


def capsule(x1, y1, x2, y2, r, n=24):
    angle = math.atan2(y2 - y1, x2 - x1)
    pts = []
    for i in range(n + 1):
        a = angle - math.pi / 2 - math.pi * i / n
        pts.append((x1 + r * math.cos(a), y1 + r * math.sin(a)))
    for i in range(n + 1):
        a = angle + math.pi / 2 - math.pi * i / n
        pts.append((x2 + r * math.cos(a), y2 + r * math.sin(a)))
    return pts


def rounded_rect(x1, y1, x2, y2, r):
    return chaikin([(x1, y1), (x2, y1), (x2, y2), (x1, y2)], 1) if r <= 0 else (
        ellipse_pts(x2 - r, y1 + r, r, r, 8, -math.pi / 2, 0) +
        ellipse_pts(x2 - r, y2 - r, r, r, 8, 0, math.pi / 2) +
        ellipse_pts(x1 + r, y2 - r, r, r, 8, math.pi / 2, math.pi) +
        ellipse_pts(x1 + r, y1 + r, r, r, 8, math.pi, 1.5 * math.pi))


def star_pts(cx, cy, r_out, r_in, n=5, rotation=-math.pi / 2):
    pts = []
    for i in range(n * 2):
        r = r_out if i % 2 == 0 else r_in
        a = rotation + math.pi * i / n
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


_GRADIENT = Image.radial_gradient("L")  # 256x256: 0 at the center, brighter outwards


# --- Sprite canvas ---------------------------------------------------------------------------
class Sprite:
    """A transparent canvas covering a box in layout units, relative to the sprite's pivot"""

    def __init__(self, x1, y1, x2, y2):
        self.x1, self.y1 = x1, y1
        self.w = round((x2 - x1) * RES * SS)
        self.h = round((y2 - y1) * RES * SS)
        self.img = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))

    def p(self, x, y):
        return ((x - self.x1) * RES * SS, (y - self.y1) * RES * SS)

    @staticmethod
    def s(v):
        return v * RES * SS

    def _layer_from(self, pts, fill, blur=0):
        layer = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        ImageDraw.Draw(layer).polygon([self.p(x, y) for x, y in pts], fill=fill)
        if blur:
            layer = layer.filter(ImageFilter.GaussianBlur(self.s(blur)))
        return layer

    def blob(self, pts, color, light=0.55, shade=0.5, edge=0.55, spec=0.5, light_at=(0.32, 0.25),
             spec_at=None, spec_size=(0.24, 0.16)):
        """A clay-like shape: soft light from the upper left, shadow and rim on the far side"""
        screen = [self.p(x, y) for x, y in pts]
        xs, ys = [p[0] for p in screen], [p[1] for p in screen]
        pad = 4
        bx, by = int(min(xs)) - pad, int(min(ys)) - pad
        w, h = int(max(xs)) - bx + pad, int(max(ys)) - by + pad
        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).polygon([(x - bx, y - by) for x, y in screen], fill=255)

        lx, ly = light_at
        colored = Image.new("RGB", (w, h), color)
        # Light pool
        glow = ImageOps.invert(_GRADIENT).resize((max(1, int(w * 1.3)), max(1, int(h * 1.3))))
        light_map = Image.new("L", (w, h), 0)
        light_map.paste(glow, (int(w * lx - w * 0.65), int(h * ly - h * 0.65)))
        colored = Image.composite(Image.new("RGB", (w, h), mix(color, WARM_LIGHT, 0.5)), colored,
                                  light_map.point(lambda v: int(v * light)))
        # Shadow away from the light
        dark = _GRADIENT.resize((max(1, int(w * 2.1)), max(1, int(h * 2.1))))
        dark_map = Image.new("L", (w, h), 255)
        dark_map.paste(dark, (int(w * lx - w * 1.05), int(h * ly - h * 1.05)))
        colored = Image.composite(Image.new("RGB", (w, h), mix(color, WARM_SHADOW, 0.42)), colored,
                                  dark_map.point(lambda v: int(max(0, v - 90) * shade * 1.5)))
        # Rim darkening (ambient occlusion along the edge)
        radius = max(2, min(w, h) * 0.07)
        rim = ImageChops.subtract(mask, mask.filter(ImageFilter.GaussianBlur(radius)))
        colored = Image.composite(Image.new("RGB", (w, h), mix(color, WARM_SHADOW, 0.35)), colored,
                                  rim.point(lambda v: min(255, int(v * 2.4 * edge))))
        # Specular highlight
        if spec:
            sx, sy = spec_at or (lx * 0.9, ly * 0.8)
            hl = Image.new("L", (w, h), 0)
            sw, sh = w * spec_size[0], h * spec_size[1]
            ImageDraw.Draw(hl).ellipse((w * sx - sw / 2, h * sy - sh / 2, w * sx + sw / 2, h * sy + sh / 2),
                                       fill=int(255 * spec))
            hl = hl.filter(ImageFilter.GaussianBlur(min(w, h) * 0.05))
            colored = Image.composite(Image.new("RGB", (w, h), WHITE), colored,
                                      ImageChops.multiply(hl, mask))
        out = colored.convert("RGBA")
        out.putalpha(mask)
        self.img.alpha_composite(out, (bx, by))

    def flat(self, pts, color, alpha=255, blur=0):
        self.img.alpha_composite(self._layer_from(pts, color + (alpha,), blur))

    def ellipse(self, cx, cy, rx, ry, color, alpha=255, blur=0):
        self.flat(ellipse_pts(cx, cy, rx, ry), color, alpha, blur)

    def ball(self, cx, cy, rx, ry, color, **kw):
        self.blob(ellipse_pts(cx, cy, rx, ry), color, **kw)

    def line(self, pts, color, width, alpha=255, blur=0):
        layer = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(layer)
        screen = [self.p(x, y) for x, y in pts]
        draw.line(screen, fill=color + (alpha,), width=round(self.s(width)), joint="curve")
        r = self.s(width) / 2
        for x, y in (screen[0], screen[-1]):
            draw.ellipse((x - r, y - r, x + r, y + r), fill=color + (alpha,))
        if blur:
            layer = layer.filter(ImageFilter.GaussianBlur(self.s(blur)))
        self.img.alpha_composite(layer)

    def save(self, name, registry):
        img = self.img.resize((self.w // SS, self.h // SS), Image.LANCZOS)
        img.save(os.path.join(OUT_DIR, f"{name}.png"), optimize=True)
        registry[name] = {"file": f"{name}.png", "pivot": [round(-self.x1 * RES, 1), round(-self.y1 * RES, 1)]}
        return img


def smooth_curve(pts, steps=10):
    """Catmull-Rom through the points (open curve)"""
    out = []
    pts = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(1, len(pts) - 2):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[i + 1], pts[i + 2]
        for s in range(steps):
            t = s / steps
            out.append(tuple(0.5 * (2 * b + (-a + c) * t + (2 * a - 5 * b + 4 * c - d) * t * t +
                                    (-a + 3 * b - 3 * c + d) * t ** 3) for a, b, c, d in zip(p0, p1, p2, p3)))
    out.append(pts[-2])
    return out


# --- Character parts -------------------------------------------------------------------------
def draw_cap():
    s = Sprite(-56, -40, 56, 26)
    dome = ellipse_pts(0, 8, 44, 38, 40, math.pi, 2 * math.pi) + [(44, 12), (-44, 12)]
    s.blob(chaikin(dome, 2), CAP, light_at=(0.35, 0.3))
    panel = ellipse_pts(5, 9, 24, 36, 30, math.pi, 2 * math.pi) + [(29, 12), (-19, 12)]
    s.blob(chaikin(panel, 2), CAP_WHITE, light=0.35, shade=0.3, edge=0.35, spec=0.25,
           light_at=(0.4, 0.3))
    s.line(smooth_curve([(-18, -21), (-25, -5), (-28, 10)]), CAP_DARK, 1.2, alpha=150)
    s.line(smooth_curve([(31, -12), (34, 2), (36, 10)]), CAP_DARK, 1.2, alpha=150)
    for x, y in ((-30, -10), (-36, 0)):
        s.ellipse(x, y, 1.8, 1.8, CAP_DARK)
    s.ball(0, -29.5, 6.5, 3.8, CAP, spec=0.4)
    # Visor
    s.ellipse(-6, 15, 47, 9, CAP_DARK, alpha=120, blur=1.5)
    s.blob(ellipse_pts(-7, 11, 48, 10.5), CAP, light=0.45, shade=0.55, light_at=(0.3, 0.2),
           spec_at=(0.25, 0.3), spec_size=(0.3, 0.3))
    s.line(smooth_curve([(-50, 11), (-7, 18), (38, 13)]), CAP_DARK, 1.2, alpha=120)
    return s


def draw_head(expr, t=0.0):
    s = Sprite(-60, -56, 60, 50)
    for side in (-1, 1):
        s.ball(side * 42, 6, 10, 12.5, SKIN, light_at=(0.5 - side * 0.15, 0.3), spec=0.2)
        s.ellipse(side * 43, 7, 4.5, 7, SKIN_SHADE, alpha=200, blur=0.6)
    s.blob(ellipse_pts(0, 0, 44, 42), SKIN, light=0.6, shade=0.45, edge=0.45, spec=0.35,
           light_at=(0.36, 0.3), spec_at=(0.3, 0.26), spec_size=(0.25, 0.14))
    # Hair: top with bangs, side tufts
    hair = [(-44, -2), (-47, -22), (-38, -41), (-16, -52), (12, -52), (35, -43), (47, -24), (44, -2),
            (39, -13), (31, -21), (22, -18), (14, -25), (4, -20), (-6, -26), (-17, -19), (-27, -23),
            (-36, -13)]
    s.blob(chaikin(hair, 3), HAIR, light=0.5, shade=0.5, edge=0.5, spec=0.35, light_at=(0.35, 0.25))
    for side in (-1, 1):
        s.blob(chaikin([(side * 37, -26), (side * 47, -16), (side * 45, 2), (side * 38, -6)], 3), HAIR,
               spec=0.15)
    for side in (-1, 1):
        s.ellipse(side * 27, 15, 9, 6, CHEEK, alpha=150, blur=2.2)
    s.ball(0, 10, 6.5, 5.2, mix(SKIN, CHEEK, 0.25), light=0.6, shade=0.6, spec=0.45, edge=0.3)
    draw_face(s, expr, t)
    return s


def draw_face(s, expr, t):
    def eye(cx, cy=-3.0, big=1.0, look=(0.0, 1.0), iris=1.0, lid=0.0):
        s.ellipse(cx, cy + 1, 10.2 * big, 12.2 * big, SKIN_SHADE, alpha=110, blur=1.0)
        s.ellipse(cx, cy, 9.6 * big, 11.6 * big, WHITE)
        ix, iy = cx + look[0], cy + look[1]
        s.ellipse(ix, iy, 7.2 * iris, 8.6 * iris, IRIS)
        s.ellipse(ix, iy + 0.8, 4.4 * iris, 5.4 * iris, EYE_DARK)
        s.ellipse(ix - 2.6 * iris, iy - 3.4 * iris, 2.6, 3.0, WHITE)
        s.ellipse(ix + 2.4 * iris, iy + 2.6 * iris, 1.2, 1.2, WHITE, alpha=220)
        if lid:  # Upper eyelid drooping over the eye
            lid_pts = ellipse_pts(cx, cy, 10.6 * big, 12.6 * big, 30, math.pi, 2 * math.pi)
            lid_pts = [(x, min(y, cy - 12.6 * big + 25.2 * big * lid)) for x, y in lid_pts]
            s.flat(lid_pts + [(cx + 10.6 * big, cy - 12.6 * big + 25.2 * big * lid),
                              (cx - 10.6 * big, cy - 12.6 * big + 25.2 * big * lid)], SKIN)
            s.line([(cx - 10 * big, cy - 12.6 * big + 25.2 * big * lid),
                    (cx + 10 * big, cy - 12.6 * big + 25.2 * big * lid)], EYE_DARK, 1.6)
        else:
            s.line(smooth_curve([(cx - 9.5 * big, cy - 3 * big), (cx, cy - 12 * big),
                                 (cx + 9.5 * big, cy - 3 * big)]), EYE_DARK, 1.5)

    def eyes(**kw):
        for side in (-1, 1):
            look = kw.pop("look_each", None)
            eye(side * 16, **kw)

    def brows(inner, outer=0.0, y=-20.0):
        for side in (-1, 1):
            s.line(smooth_curve([(side * 26, y - outer), (side * 17, y - (inner + outer) / 2 - 2.2),
                                 (side * 7, y - inner)]), HAIR_DARK, 3.6)

    def happy_eyes(y=-2.0):
        for side in (-1, 1):
            cx = side * 16
            s.line(smooth_curve([(cx - 8.5, y + 2), (cx, y - 6), (cx + 8.5, y + 2)]), EYE_DARK, 3.4)

    def squeezed_eyes():
        for side in (-1, 1):
            cx = side * 16
            s.line([(cx + side * 7, -9), (cx - side * 5, -3), (cx + side * 7, 3)], EYE_DARK, 3.2)

    def x_eyes():
        for side in (-1, 1):
            cx = side * 16
            s.line([(cx - 6, -9), (cx + 6, 3)], EYE_DARK, 3.2)
            s.line([(cx - 6, 3), (cx + 6, -9)], EYE_DARK, 3.2)

    def open_smile(w, h, y=19.0, teeth=True, tongue=True):
        mouth = ellipse_pts(0, y, w, h, 30, 0, math.pi)
        s.flat(chaikin(mouth, 1), MOUTH_DARK)
        if tongue:
            s.ellipse(0, y + h * 0.72, w * 0.55, h * 0.32, TONGUE)
        if teeth:
            s.flat(chaikin([(-w * 0.78, y + 0.6), (w * 0.78, y + 0.6), (w * 0.66, y + h * 0.24),
                            (-w * 0.66, y + h * 0.24)], 2), WHITE)
        s.line([(-w, y), (w, y)], MOUTH_DARK, 1.2)

    def frown_open(w, h, y=19.0, teeth=False):
        mouth = ellipse_pts(0, y + h, w, h, 30, math.pi, 2 * math.pi)
        s.flat(chaikin(mouth, 1), MOUTH_DARK)
        if teeth:
            s.flat(chaikin([(-w * 0.55, y + h * 0.22), (w * 0.55, y + h * 0.22), (w * 0.62, y + h * 0.45),
                            (-w * 0.62, y + h * 0.45)], 2), WHITE)
        s.ellipse(0, y + h * 0.85, w * 0.45, h * 0.18, TONGUE, alpha=200)

    def sweat(x, y):
        drop = [(x, y - 9), (x + 5.5, y + 2), (x, y + 7.5), (x - 5.5, y + 2)]
        s.blob(chaikin(drop, 3), SWEAT, light=0.6, shade=0.3, edge=0.3, spec=0.8, spec_at=(0.35, 0.55))

    def tear(x, y):
        s.blob(chaikin([(x, y - 5), (x + 3.5, y + 2), (x, y + 6), (x - 3.5, y + 2)], 3), SWEAT, spec=0.7)

    if expr == "happy":
        eyes()
        brows(1.5, 1.5)
        open_smile(13, 12)
    elif expr == "uneasy":
        eyes(look=(0.0, 1.5))
        brows(4, 0)
        s.line(smooth_curve([(-10, 24), (-4, 22.5), (3, 23.5), (10, 21)]), MOUTH_DARK, 2.6)
    elif expr == "surprised":
        eyes(big=1.08, iris=0.88)
        brows(6, 5, y=-22)
        s.ellipse(0, 25, 6, 7.5, MOUTH_DARK)
        s.ellipse(0, 28, 3.5, 2.5, TONGUE, alpha=200)
    elif expr == "worried":
        eyes(look=(1.5, 2.5), iris=0.9)
        brows(9, -1)
        frown_open(8.5, 5.5, 20)
    elif expr == "sad":
        eyes(look=(0.0, 3.5), iris=0.92)
        brows(11, -3)
        s.line(smooth_curve([(-10, 28), (0, 22), (10, 28)]), MOUTH_DARK, 2.8)
        tear(-19, 13)
    elif expr == "scared":
        eyes(big=1.15, iris=0.7, look=(0.0, 0.0))
        brows(12, 4, y=-22)
        frown_open(13, 11, 17, teeth=True)
        sweat(36, -24)
        sweat(-38, -14)
    elif expr == "cheerful":
        happy_eyes()
        brows(1.5, 1.5)
        open_smile(14, 13)
    elif expr == "excited":
        happy_eyes()
        brows(3, 3, y=-22)
        open_smile(17, 17, 17)
    elif expr == "wince":
        squeezed_eyes()
        brows(7, -2)
        s.flat(chaikin(rounded_rect(-11, 18, 11, 27, 3), 1), WHITE)
        s.line([(-11, 22.5), (11, 22.5)], MOUTH_DARK, 1.0)
        for x in (-5.5, 0, 5.5):
            s.line([(x, 18.5), (x, 26.5)], MOUTH_DARK, 0.8)
    elif expr == "dizzy":
        x_eyes()
        brows(2, 2)
        s.line(smooth_curve([(-11, 24), (-6, 21), (0, 25), (6, 21), (11, 24)]), MOUTH_DARK, 2.6)


def draw_torso():
    s = Sprite(-58, -50, 58, 46)
    s.ball(0, -36, 14, 11, mix(SKIN, SKIN_SHADE, 0.35), spec=0, edge=0.3)
    body = [(-33, -35), (33, -35), (49, -24), (44, 29), (33, 38), (-33, 38), (-44, 29), (-49, -24)]
    s.blob(chaikin(body, 3), SHIRT, light=0.5, shade=0.55, light_at=(0.35, 0.22),
           spec_at=(0.3, 0.2), spec_size=(0.3, 0.14))
    s.line(smooth_curve([(-33, 32), (0, 35), (33, 32)]), SHIRT_DARK, 1.5, alpha=150)
    s.line(smooth_curve([(-15, -4), (-10, 10), (-15, 24)]), SHIRT_DARK, 1.3, alpha=60, blur=0.6)
    s.line(smooth_curve([(17, 2), (12, 16), (18, 28)]), SHIRT_DARK, 1.3, alpha=60, blur=0.6)
    s.blob(ellipse_pts(0, -33, 17, 7.5), COLLAR, light=0.3, shade=0.3, edge=0.4, spec=0.2)
    s.blob(ellipse_pts(0, -34.5, 12.5, 4.6), mix(SKIN, SKIN_SHADE, 0.45), light=0.1, shade=0.4,
           edge=0.3, spec=0)
    return s


def draw_arm(side, hand="relaxed"):
    """side -1 = the character's right arm (on the viewer's left), +1 = the other one"""
    s = Sprite(-34, -22, 34, 84)
    inward = -side  # Thumbs point towards the body
    s.blob(capsule(0, 12, 0, 50, 10.5), SKIN, light=0.5, shade=0.5, spec=0.25, light_at=(0.3, 0.3))
    if hand == "fist":
        s.ball(0, 59, 14.5, 13.5, SKIN, spec=0.35)
        for i in range(3):
            s.line(smooth_curve([(-9 + i * 6.5, 52), (-8 + i * 6.5, 56)]), SKIN_SHADE, 1.2)
        s.ball(inward * 10.5, 56, 6, 7.5, SKIN, spec=0.2)
    elif hand == "open":
        for a in (-0.55, -0.18, 0.18, 0.5):
            s.blob(capsule(math.sin(a) * 5, 60, math.sin(a) * 19, 58 + math.cos(a) * 18, 4.2), SKIN,
                   spec=0.15, edge=0.4)
        s.ball(0, 58, 13, 11.5, SKIN, spec=0.3)
        s.blob(capsule(inward * 7, 55, inward * 19, 48, 4.4), SKIN, spec=0.15)
    else:
        s.ball(0, 59, 13.5, 14, SKIN, spec=0.3)
        for i in range(3):
            s.line(smooth_curve([(-8 + i * 6, 65), (-7 + i * 6, 70)]), SKIN_SHADE, 1.2, alpha=200)
        s.ball(inward * 10, 54, 5.8, 8.5, SKIN, spec=0.2)
    sleeve = [(-16 - side * 2, -10), (16 - side * 2, -10), (21, 22), (0, 25), (-21, 22)]
    s.blob(chaikin(sleeve, 3), SHIRT, light=0.5, shade=0.5, light_at=(0.35, 0.2))
    s.line(smooth_curve([(-20, 19), (0, 22.5), (20, 19)]), SHIRT_DARK, 1.8, alpha=170)
    return s


def draw_leg(side):
    s = Sprite(-38, -12, 38, 90)
    out = side * 6  # Feet point slightly outwards
    s.blob(chaikin([(-17, -10), (17, -10), (18.5, 34), (19, 50), (-19, 50), (-18.5, 34)], 3), JEANS,
           light=0.45, shade=0.55, light_at=(0.4 - side * 0.1, 0.2))
    s.line(smooth_curve([(side * -5, 2), (side * -4, 26), (side * -5, 44)]), JEANS_DARK, 1.3, alpha=110)
    s.blob(chaikin(rounded_rect(-20.5, 43, 20.5, 58, 6), 1), JEANS_LIGHT, light=0.5, shade=0.4, spec=0.3)
    s.line(smooth_curve([(-20, 50.5), (0, 51.5), (20, 50.5)]), JEANS_DARK, 1.1, alpha=140)
    # Sneaker
    s.ellipse(out, 84, 26, 4.5, WARM_SHADOW, alpha=60, blur=1.5)
    sole = [(-27 + out, 69), (23 + out, 69), (29 + out, 75), (24 + out, 82), (-25 + out, 82), (-30 + out, 76)]
    s.blob(chaikin(sole, 3), SOLE, light=0.3, shade=0.35, edge=0.4, spec=0.2)
    s.blob(ellipse_pts(out - side * 1, 66, 23, 13), SHOE, light=0.5, shade=0.5, spec=0.45,
           light_at=(0.35, 0.25))
    s.blob(ellipse_pts(out + side * 15, 71, 10, 7), SOLE, light=0.3, shade=0.3, spec=0.3)
    for i in range(3):
        y = 58 + i * 4
        s.line([(out - side * 3 - 5, y), (out - side * 3 + 5, y)], WHITE, 1.7)
    s.line(smooth_curve([(out - side * 20, 70), (out - side * 8, 67), (out + side * 5, 72)]), WHITE, 1.4,
           alpha=170)
    return s


# --- Props and icons -------------------------------------------------------------------------
def draw_slab(s, x1, x2, top, depth=40, plank=46):
    s.ellipse((x1 + x2) / 2, top + depth + 6, (x2 - x1) / 2 + 6, 9, WARM_SHADOW, alpha=55, blur=5)
    front = rounded_rect(x1, top + 6, x2, top + depth, 7)
    s.blob(front, WOOD, light=0.35, shade=0.55, edge=0.5, spec=0.12, light_at=(0.3, 0.1))
    s.blob(chaikin([(x1 + 12, top - 10), (x2 - 12, top - 10), (x2 + 1, top + 8), (x1 - 1, top + 8)], 2),
           WOOD_LIGHT, light=0.45, shade=0.3, edge=0.35, spec=0.2, light_at=(0.3, 0.3))
    x = x1 + plank
    while x < x2 - 10:
        s.line([(x, top + 9), (x, top + depth - 3)], WOOD_LINE, 1.1, alpha=170)
        s.line([(x + 6 * (x - (x1 + x2) / 2) / (x2 - x1), top - 8), (x, top + 6)], WOOD_LINE, 0.9,
               alpha=130)
        x += plank
    s.line([(x1 + 4, top + 7), (x2 - 4, top + 7)], WOOD_LIGHT, 1.0, alpha=200)


def wood_grain(s, x1, y1, x2, y2, vertical, seed):
    rng = random.Random(seed)
    for _ in range(4):
        if vertical:
            x = rng.uniform(x1 + 4, x2 - 4)
            y = rng.uniform(y1 + 10, y2 - 60)
            s.line(smooth_curve([(x, y), (x + rng.uniform(-1.5, 1.5), y + 25), (x, y + 50)]), WOOD_LINE,
                   0.9, alpha=110)
        else:
            y = rng.uniform(y1 + 4, y2 - 4)
            x = rng.uniform(x1 + 10, x2 - 60)
            s.line(smooth_curve([(x, y), (x + 25, y + rng.uniform(-1.5, 1.5)), (x + 50, y)]), WOOD_LINE,
                   0.9, alpha=110)


GALLOWS_BOX = (40, 90, 480, 610)  # World area the gallows sprite covers (layout units)
HOOK_TIP = (318, 168)             # Where the cap hangs


def draw_gallows():
    x0, y0, x1, y1 = GALLOWS_BOX
    s = Sprite(x0, y0, x1, y1)  # Pivot = world (0, 0), so the game places it at the origin
    draw_slab(s, 70, 450, 540)
    # Post (front + side face)
    s.blob(rounded_rect(172, 118, 184, 538, 3), WOOD_DARK, light=0.2, shade=0.5, spec=0)
    s.blob(rounded_rect(138, 116, 174, 540, 6), WOOD, light=0.45, shade=0.4, edge=0.45, spec=0.15,
           light_at=(0.3, 0.15))
    wood_grain(s, 138, 116, 174, 540, True, 1)
    # Brace
    s.blob(capsule(160, 282, 264, 132, 12, 10), WOOD, light=0.45, shade=0.45, spec=0.15)
    s.line([(168, 270), (252, 146)], WOOD_LINE, 1.0, alpha=110)
    # Beam (top face + front)
    s.blob(chaikin([(132, 100), (352, 100), (360, 108), (128, 108)], 1), WOOD_LIGHT, light=0.3,
           shade=0.2, spec=0.1)
    s.blob(rounded_rect(126, 106, 358, 138, 6), WOOD, light=0.45, shade=0.4, edge=0.45, spec=0.15,
           light_at=(0.2, 0.2))
    wood_grain(s, 126, 106, 358, 138, False, 2)
    for x, y in ((156, 122), (156, 260), (250, 122)):
        s.ball(x, y, 3.4, 3.4, WOOD_DARK, spec=0.3)
    # Hook
    hx, hy = HOOK_TIP
    hook = smooth_curve([(hx, 137), (hx, 155), (hx + 5, 163), (hx, 170), (hx - 6, 165)])
    s.line(hook, mix(METAL, WARM_SHADOW, 0.3), 4.2)
    s.line(hook, METAL, 2.8)
    s.line(hook[:12], (210, 212, 218), 1.0)
    s.ball(hx, 140, 6, 3.5, METAL, spec=0.5)
    return s


def draw_platform():
    s = Sprite(-130, -20, 130, 60)
    draw_slab(s, -120, 120, 0, depth=34, plank=48)
    return s


def draw_badge(color, symbol):
    s = Sprite(-30, -30, 30, 32)
    s.ellipse(0, 4, 26, 25, mix(color, WARM_SHADOW, 0.45))
    s.blob(ellipse_pts(0, 0, 26, 26), color, light=0.55, shade=0.45, spec=0.55, light_at=(0.35, 0.3),
           spec_at=(0.36, 0.26), spec_size=(0.45, 0.22))
    if symbol == "check":
        s.line([(-11, 1), (-3, 9), (12, -8)], (190, 230, 185), 7.5)
        s.line([(-11, 0), (-3, 8), (12, -9)], WHITE, 6)
    elif symbol == "cross":
        for a, b in (((-9, -9), (9, 9)), ((-9, 9), (9, -9))):
            s.line([a, b], WHITE, 6.5)
    elif symbol == "star":
        s.blob(chaikin(star_pts(0, 1, 16, 7), 1), WHITE, light=0.2, shade=0.25, edge=0.3, spec=0.3)
    return s


def draw_speaker(on):
    s = Sprite(-30, -30, 30, 30)
    s.blob(chaikin([(-17, -6), (-7, -6), (4, -15), (4, 15), (-7, 6), (-17, 6)], 1), GREY, light=0.45,
           shade=0.4, spec=0.4)
    if on:
        for r in (9, 16):
            s.line(smooth_curve([(6 + r * math.cos(a), r * math.sin(a)) for a in (-0.8, -0.4, 0, 0.4, 0.8)]),
                   GREY, 3.6)
    else:
        s.line([(10, -8), (22, 8)], RED, 4.2)
        s.line([(10, 8), (22, -8)], RED, 4.2)
    return s


def draw_puff():
    s = Sprite(-40, -30, 40, 26)
    for x, y, r in ((-20, 6, 15), (20, 6, 15), (0, -6, 20), (-6, 10, 14), (12, 10, 13)):
        s.blob(ellipse_pts(x, y, r, r * 0.92), (250, 250, 252), light=0.3, shade=0.5, edge=0.35, spec=0.3,
               light_at=(0.35, 0.3))
    return s


# --- Assembling poses (also documents how the game should place the parts) ---------------------
# Where each part's pivot sits relative to the figure origin (the hook / top of the cap)
ANCHORS = {"cap": (0, 34), "head": (0, 76), "torso": (0, 150), "arm_r": (-43, 124), "arm_l": (43, 124),
           "leg_r": (-17, 182), "leg_l": (17, 182)}
DRAW_ORDER = ("leg_r", "leg_l", "torso", "arm_r", "arm_l", "head", "cap")
BUILD_ORDER = ("head", "torso", "arm_r", "arm_l", "leg_r", "leg_l")
STAGE_FACES = ("happy", "uneasy", "surprised", "worried", "sad", "scared", "scared")
FEET = 264  # Figure-local y of the soles
FIGURE_SCALE = 1.2  # How much bigger than drawn the game shows the figure


def place(canvas, sprite, pivot, at, angle=0.0, scale=1.0):
    """Pastes a sprite (PIL image) so its pivot lands on `at` (pixels), rotated `angle` degrees CCW"""
    if scale != 1.0:
        sprite = sprite.resize((round(sprite.width * scale), round(sprite.height * scale)), Image.LANCZOS)
        pivot = (pivot[0] * scale, pivot[1] * scale)
    w, h = sprite.size
    px, py = pivot
    r = math.ceil(max(math.hypot(px, py), math.hypot(w - px, py), math.hypot(px, h - py),
                      math.hypot(w - px, h - py)))
    square = Image.new("RGBA", (2 * r, 2 * r), (0, 0, 0, 0))
    square.paste(sprite, (round(r - px), round(r - py)))
    if angle:
        square = square.rotate(angle, resample=Image.BICUBIC)
    canvas.alpha_composite(square, (round(at[0] - r), round(at[1] - r)))


def compose(canvas, sprites, registry, origin, parts, face, angles=None, arm="relaxed", scale=FIGURE_SCALE):
    angles = angles or {}
    ox, oy = origin
    for part in DRAW_ORDER:
        if part not in parts:
            continue
        name = {"head": f"head_{face}", "arm_r": f"arm_r_{arm}", "arm_l": f"arm_l_{arm}"}.get(part, part)
        ax, ay = ANCHORS[part]
        place(canvas, sprites[name], registry[name]["pivot"],
              (ox + ax * RES * scale, oy + ay * RES * scale), angles.get(part, 0.0), scale)


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    registry = {}
    sprites = {}

    def add(name, sprite):
        sprites[name] = sprite.save(name, registry)
        print("drew", name)

    add("cap", draw_cap())
    expressions = ("happy", "uneasy", "surprised", "worried", "sad", "scared", "cheerful", "excited",
                   "wince", "dizzy")
    for expr in expressions:
        add(f"head_{expr}", draw_head(expr))
    add("torso", draw_torso())
    for hand in ("relaxed", "fist", "open"):
        add(f"arm_r_{hand}", draw_arm(-1, hand))
        add(f"arm_l_{hand}", draw_arm(1, hand))
    add("leg_r", draw_leg(-1))
    add("leg_l", draw_leg(1))
    add("gallows", draw_gallows())
    add("platform", draw_platform())
    add("icon_check", draw_badge(GREEN, "check"))
    add("icon_cross", draw_badge(RED, "cross"))
    add("icon_star", draw_badge(YELLOW, "star"))
    add("icon_sound_on", draw_speaker(True))
    add("icon_sound_off", draw_speaker(False))
    add("puff", draw_puff())

    meta = {"res": RES, "anchors": ANCHORS, "draw_order": DRAW_ORDER, "build_order": BUILD_ORDER,
            "stage_faces": STAGE_FACES, "feet": FEET, "figure_scale": FIGURE_SCALE, "hook": HOOK_TIP, "gallows_box": GALLOWS_BOX,
            "sprites": registry}
    with open(os.path.join(OUT_DIR, "sprites.json"), "w", encoding="utf-8") as file:
        json.dump(meta, file, indent=2)

    make_preview(sprites, registry)


# --- Preview sheet ---------------------------------------------------------------------------
def make_preview(sprites, registry):
    width, height = 3000, 2400
    sheet = Image.new("RGBA", (width, height), BG + (255,))
    draw = ImageDraw.Draw(sheet)

    def font(size, bold=True):
        for name in (("segoeuib.ttf" if bold else "segoeui.ttf"), "DejaVuSans-Bold.ttf", "Arial.ttf"):
            try:
                return ImageFont.truetype(name, size)
            except OSError:
                continue
        return ImageFont.load_default()

    label_font, title_font = font(30), font(44)

    def label(x, y, text, f=None, fill=(120, 92, 70)):
        f = f or label_font
        w = draw.textlength(text, font=f)
        draw.text((x - w / 2, y), text, font=f, fill=fill)

    def sway(n, i):
        return {"arm_r": -10 - (6 if n >= 5 else 0), "arm_l": 10 + (6 if n >= 5 else 0),
                "leg_r": -4, "leg_l": 4}

    # Row 1: the seven stages on the gallows
    label(width / 2, 20, "Stages: 0 misses (cap on the hook) to 6 misses", title_font, (90, 62, 44))
    gallows = sprites["gallows"]
    stage_scale = 0.5
    small_g = gallows.resize((round(gallows.width * stage_scale), round(gallows.height * stage_scale)),
                             Image.LANCZOS)
    for n in range(7):
        stage = Image.new("RGBA", (gallows.width, gallows.height), (0, 0, 0, 0))
        stage.alpha_composite(gallows)
        x0, y0 = GALLOWS_BOX[0], GALLOWS_BOX[1]
        origin = ((HOOK_TIP[0] - x0) * RES, (HOOK_TIP[1] - y0) * RES - 6)
        parts = ("cap",) + BUILD_ORDER[:n]
        compose(stage, sprites, registry, origin, parts, STAGE_FACES[n], sway(n, 0),
                arm="open" if n >= 5 else "relaxed")
        stage = stage.resize(small_g.size, Image.LANCZOS)
        x = 30 + n * 420
        sheet.alpha_composite(stage, (x, 90))
        label(x + small_g.width / 2, 90 + small_g.height + 4, f"{n} miss" + ("" if n == 1 else "es"))

    # Row 2: expressions with the cap on
    y_row = 720
    label(width / 2, y_row - 10, "Expressions", title_font, (90, 62, 44))
    for i, expr in enumerate(("happy", "uneasy", "surprised", "worried", "sad", "scared", "cheerful",
                              "excited", "wince", "dizzy")):
        cell = Image.new("RGBA", (260, 260), (0, 0, 0, 0))
        place(cell, sprites[f"head_{expr}"], registry[f"head_{expr}"]["pivot"], (130, 150))
        if expr != "dizzy":
            place(cell, sprites["cap"], registry["cap"]["pivot"], (130, 150 - 42 * RES))
        x = 40 + i * 292
        sheet.alpha_composite(cell, (x, y_row + 50))
        label(x + 130, y_row + 300, expr.capitalize())

    # Row 3: parts
    y_row = 1110
    label(width / 2, y_row, "Parts", title_font, (90, 62, 44))
    items = [("cap", None), ("torso", None), ("arm_r_relaxed", None), ("arm_l_relaxed", None),
             ("arm_r_fist", None), ("arm_l_fist", None), ("arm_r_open", None), ("arm_l_open", None),
             ("leg_r", None), ("leg_l", None), ("puff", None)]
    x = 50
    for name, _ in items:
        img = sprites[name]
        sheet.alpha_composite(img, (x, y_row + 80 + (220 - img.height) // 2))
        label(x + img.width / 2, y_row + 320, name.replace("_relaxed", "").replace("_", " "),
              font(24, False))
        x += img.width + 50

    # Row 4: win pose, fall apart, scared pose, icons
    y_row = 1520
    label(width / 2, y_row, "Endings and icons", title_font, (90, 62, 44))
    # Win pose on a platform with confetti
    win = Image.new("RGBA", (700, 800), (0, 0, 0, 0))
    plat = sprites["platform"]
    place(win, plat, registry["platform"]["pivot"], (350, 700))
    rng = random.Random(4)
    cdraw = ImageDraw.Draw(win)
    for _ in range(46):
        cx, cy = rng.uniform(40, 660), rng.uniform(30, 600)
        if 230 < cx < 470 and cy > 160:
            continue
        r = rng.uniform(7, 12)
        a = rng.uniform(0, math.pi)
        color = rng.choice(((232, 69, 60), (247, 194, 58), (78, 184, 72), (58, 143, 214), (240, 140, 46)))
        cdraw.polygon([(cx + r * math.cos(a + k * math.pi / 2), cy + r * math.sin(a + k * math.pi / 2) * 0.8)
                       for k in range(4)], fill=color)
    compose(win, sprites, registry, (350, 700 - FEET * RES * FIGURE_SCALE + 8),
            ("cap", "head", "torso", "arm_r", "arm_l", "leg_r", "leg_l"), "excited",
            {"arm_r": -150, "arm_l": 150, "leg_r": -10, "leg_l": 12}, arm="fist")
    sheet.alpha_composite(win.resize((490, 560), Image.LANCZOS), (40, y_row + 70))
    label(285, y_row + 640, "Win pose")

    # Fall apart: pieces on the floor of the gallows
    fall = Image.new("RGBA", (gallows.width, gallows.height), (0, 0, 0, 0))
    fall.alpha_composite(gallows)
    gx, gy = GALLOWS_BOX[0], GALLOWS_BOX[1]

    def at(x, y):
        return ((x - gx) * RES, (y - gy) * RES)

    pieces = [("leg_r", (196, 500), 82), ("leg_l", (420, 505), -84), ("torso", (300, 497), 86),
              ("arm_r_relaxed", (236, 512), 95), ("arm_l_relaxed", (440, 520), -100),
              ("head_dizzy", (352, 482), -14), ("cap", (205, 515), 22)]
    for name, pos, angle in pieces:
        place(fall, sprites[name], registry[name]["pivot"], at(*pos), angle, FIGURE_SCALE)
    for (sx, sy), r in (((352, 412), 11), ((326, 426), 9), ((380, 422), 10)):
        ImageDraw.Draw(fall).polygon([(px * RES, py * RES) for px, py in
                                      [(x - gx, y - gy) for x, y in star_pts(sx, sy, r, r * 0.45)]],
                                     fill=(247, 194, 58))
    fall = fall.resize((small_g.width + 120, round((small_g.width + 120) * gallows.height / gallows.width)),
                       Image.LANCZOS)
    sheet.alpha_composite(fall, (560, y_row + 60))
    label(560 + fall.width / 2, y_row + 60 + fall.height + 4, "Lose: falls apart")

    # Scared pose (last stage), standalone
    scared = Image.new("RGBA", (600, 700), (0, 0, 0, 0))
    place(scared, plat, registry["platform"]["pivot"], (300, 640))
    compose(scared, sprites, registry, (300, 640 - FEET * RES * FIGURE_SCALE + 8),
            ("cap", "head", "torso", "arm_r", "arm_l", "leg_r", "leg_l"), "scared",
            {"arm_r": -125, "arm_l": 125, "leg_r": -12, "leg_l": 14}, arm="open")
    scared = scared.resize((420, 490), Image.LANCZOS)
    sheet.alpha_composite(scared, (1140, y_row + 120))
    label(1350, y_row + 640, "Scared (last miss)")

    # Icons
    x = 1640
    for name in ("icon_check", "icon_cross", "icon_star", "icon_sound_on", "icon_sound_off"):
        img = sprites[name].resize((150, 155), Image.LANCZOS)
        sheet.alpha_composite(img, (x, y_row + 260))
        label(x + 75, y_row + 430, name.replace("icon_", "").replace("_", " "), font(24, False))
        x += 190
    puff = sprites["puff"]
    sheet.alpha_composite(puff, (x + 10, y_row + 280))
    label(x + 10 + puff.width / 2, y_row + 430, "puff", font(24, False))

    sheet.convert("RGB").save(PREVIEW, optimize=True)
    print("wrote", PREVIEW)


if __name__ == "__main__":
    main()
