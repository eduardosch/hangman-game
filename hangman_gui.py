"""Graphic interface (Tkinter + Pillow) for Hangman.

A wooden gallows with a cap hanging on its hook. Every wrong guess attaches a new piece of the kid
(head, torso, arms, legs) with a pop and a puff of smoke, and their face gets more worried each
time. Miss six times and the kid falls apart onto the floor; guess the word and the missing pieces
snap on, the kid jumps off the hook and celebrates under a shower of confetti.

Screens (each one is a full-window animated canvas):
    MenuScreen       - bouncing title, the kid waving on a platform, difficulty cards
    GameScreen       - the gallows and the kid, hint, letter tiles, keyboard, result card
    HighScoresScreen - top 10 leaderboard

The clay-style sprites live in assets/character (drawn by packaging/art/make_character.py).
sprites.json says where each part attaches to the body and the point it turns around; Pillow
scales and rotates them while the game runs.
"""
import ctypes
import json
import math
import os
import random
import sys
import time
import tkinter as tk
import tkinter.font as tkfont
from collections import OrderedDict
from tkinter import messagebox

from PIL import Image, ImageTk

import hangman_core
from hangman_core import (DIFFICULTIES, MAX_ERRORS, Round, load_highscores, load_words,
                          play_sound, resource_path, save_highscore, words_file)

# ---------------------------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------------------------
BASE_W, BASE_H = 980, 680  # Layout units; scaled to the screen's DPI
FPS = 30

BG = "#fcf1e4"           # Cream background
BG_BLOB = "#f9e9d7"
FLOOR_SHADOW = "#eedac3"
INK = "#5b3a29"          # Warm dark brown text
MUTED = "#a3876f"
CARD = "#fffaf3"
WHITE = "#ffffff"
GREEN = "#4eb848"
RED = "#e8453c"
YELLOW = "#f7c23a"
BLUE = "#3a8fd6"
ORANGE = "#f08c2e"
TEAL = "#3f98be"
PURPLE = "#8e6fd8"
CONFETTI = (RED, YELLOW, GREEN, BLUE, ORANGE, TEAL)

DIFFICULTY_COLORS = {"easy": GREEN, "medium": ORANGE, "hard": RED}
KEYBOARD_ROWS = ("QWERTYUIOP", "ASDFGHJKL", "ZXCVBNM")

GALLOWS_AT = (-20, 10)  # Where the gallows' world origin sits on the game screen

# Arm and leg angles (degrees, counter-clockwise) for each pose
WIN_POSE = {"arm_r": -150, "arm_l": 150, "leg_r": -10, "leg_l": 12}
# Where each piece lands after falling apart, in gallows coordinates:
# (x, pivot height above the floor, angle)
REST = {"cap": (432, 25, 22), "head": (345, 58, -14), "torso": (262, 43, 86),
        "arm_r": (292, 14, -150), "arm_l": (405, 14, 150), "leg_r": (205, 40, -84),
        "leg_l": (110, 34, 84)}
PIECE_ORDER = ("torso", "arm_r", "leg_r", "leg_l", "arm_l", "head", "cap")  # Back to front

_ui_scale = 1.0  # Pixels per layout unit, set when the window opens


# ---------------------------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------------------------
def mix(color_a, color_b, amount):
    """Blends two #rrggbb colors (amount 0 = a, 1 = b)"""
    amount = max(0.0, min(1.0, amount))
    a = [int(color_a[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(color_b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * amount):02x}" for x, y in zip(a, b))


def shade(color, amount=0.25):
    return mix(color, "#46241a", amount)


def ease_out_back(t):
    t = max(0.0, min(1.0, t))
    c1 = 1.70158
    return 1 + (c1 + 1) * (t - 1) ** 3 + c1 * (t - 1) ** 2


def ease_out_cubic(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_in_out(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def rotate(x, y, degrees):
    """Rotates a screen point (y pointing down) counter-clockwise around the origin"""
    a = math.radians(degrees)
    c, s = math.cos(a), math.sin(a)
    return x * c + y * s, -x * s + y * c


def star_points(cx, cy, r_out, r_in, rotation=0.0):
    points = []
    for i in range(10):
        a = rotation - math.pi / 2 + i * math.pi / 5
        r = r_out if i % 2 == 0 else r_in
        points += [cx + math.cos(a) * r, cy + math.sin(a) * r]
    return points


def _pick_family(candidates, fallback):
    available = set(tkfont.families())
    return next((name for name in candidates if name in available), fallback)


class Fonts:
    """Font tuples sized in layout units (negative Tk sizes are pixels)"""

    def __init__(self):
        self.sans = _pick_family(("Segoe UI", "Helvetica Neue", "SF Pro Text", "Ubuntu",
                                  "DejaVu Sans", "Cantarell", "Arial"), "Helvetica")
        self.display = _pick_family(("Segoe UI Black", "Arial Black", "Helvetica Neue",
                                     "Ubuntu", "DejaVu Sans"), self.sans)
        self._measure = {}

    @staticmethod
    def _size(size):
        return -max(1, round(size * _ui_scale))

    def f(self, size, weight="bold"):
        return (self.sans, self._size(size), weight)

    def big(self, size):
        return (self.display, self._size(size), "bold")

    def width(self, font, text):
        """Width of a text in layout units"""
        if font not in self._measure:
            self._measure[font] = tkfont.Font(family=font[0], size=font[1], weight=font[2])
        return self._measure[font].measure(text) / _ui_scale


# ---------------------------------------------------------------------------------------------
# Sprites
# ---------------------------------------------------------------------------------------------
class SpriteBank:
    """Loads the clay sprites and hands out scaled and rotated copies as Tk images.

    Every copy is cached, so a pose that repeats (the kid swaying on the hook) costs nothing
    after the first time.
    """

    CACHE_SIZE = 420
    RENDERS_PER_FRAME = 2

    def __init__(self):
        self.folder = resource_path(os.path.join("assets", "character"))
        with open(os.path.join(self.folder, "sprites.json"), encoding="utf-8") as file:
            meta = json.load(file)
        self.res = meta["res"]  # Sprite pixels per layout unit
        self.info = meta["sprites"]
        self.anchors = {k: tuple(v) for k, v in meta["anchors"].items()}
        self.draw_order = tuple(meta["draw_order"])
        self.build_order = tuple(meta["build_order"])
        self.stage_faces = tuple(meta["stage_faces"])
        self.feet = meta["feet"]
        self.figure_scale = meta["figure_scale"]
        self.hook = tuple(meta["hook"])
        self._sources = {}
        self._scaled = OrderedDict()
        self._cache = OrderedDict()
        self._angles = {}  # (name, factor) -> cached angles, to find a stand-in quickly
        self._budget = self.RENDERS_PER_FRAME
        for name in self.info:  # Fail now (and fall back to the CLI) if a file is missing
            self._source(name)

    def _source(self, name):
        if name not in self._sources:
            path = os.path.join(self.folder, self.info[name]["file"])
            self._sources[name] = Image.open(path).convert("RGBA")
        return self._sources[name]

    def _scaled_copy(self, name, factor):
        key = (name, factor)
        if key in self._scaled:
            self._scaled.move_to_end(key)
            return self._scaled[key]
        source = self._source(name)
        size = (max(1, round(source.width * factor)), max(1, round(source.height * factor)))
        image = source.resize(size, Image.LANCZOS)
        px, py = self.info[name]["pivot"]
        self._scaled[key] = (image, (px * factor, py * factor))
        if len(self._scaled) > 160:
            self._scaled.popitem(last=False)
        return self._scaled[key]

    def new_frame(self):
        """Allows a few new renders per frame; past that, the nearest cached angle stands in"""
        self._budget = self.RENDERS_PER_FRAME

    def _nearest(self, name, factor, angle):
        angles = self._angles.get((name, factor))
        if not angles:
            return None
        best = min(angles, key=lambda a: abs((a - angle + 180) % 360 - 180))
        return self._cache.get((name, factor, best))

    def get(self, name, scale, angle=0.0):
        """Returns (photo, dx, dy): the image and its top-left corner relative to the pivot (px).

        `scale` is the size in layout units relative to the drawn size; `angle` is degrees CCW.
        """
        factor = max(0.02, round(scale * _ui_scale / self.res * 40) / 40)
        angle %= 360
        fine = angle < 25 or angle > 335  # Small sways need fine steps to look smooth
        step = 1 if fine else 3
        angle = round(angle / step) * step % 360
        key = (name, factor, angle)
        if key in self._cache:
            self._cache.move_to_end(key)
            return self._cache[key]
        if self._budget <= 0:
            nearest = self._nearest(name, factor, angle)
            if nearest:
                return nearest
        self._budget -= 1

        image, (px, py) = self._scaled_copy(name, factor)
        if angle:
            w, h = image.size
            rotated = image.rotate(angle, resample=Image.BILINEAR, expand=True)
            rx, ry = rotate(px - w / 2, py - h / 2, angle)  # The pivot moves with the image
            dx, dy = -(rotated.width / 2 + rx), -(rotated.height / 2 + ry)
            image = rotated
        else:
            dx, dy = -px, -py
        entry = (ImageTk.PhotoImage(image), dx, dy)
        self._cache[key] = entry
        self._angles.setdefault((name, factor), set()).add(angle)
        if len(self._cache) > self.CACHE_SIZE:
            (old_name, old_factor, old_angle), _ = self._cache.popitem(last=False)
            self._angles[(old_name, old_factor)].discard(old_angle)
        return entry


# ---------------------------------------------------------------------------------------------
# Animated scene (base class of every screen)
# ---------------------------------------------------------------------------------------------
class Scene(tk.Canvas):
    """A full-window canvas with a cream background, sprites and particles.

    Layers, bottom to top:
        "bg"  - background and static props, redrawn only when the window is resized
        "dyn" - redrawn every frame: the kid, effects, particles
        "ui"  - redrawn only when something changed or a UI animation is running
    Subclasses override draw_static(), draw_actors(), build_ui() and friends.
    """

    def __init__(self, app):
        super().__init__(app, highlightthickness=0, bg=BG)
        self.app = app
        self.fonts = app.fonts
        self.sprites = app.sprites
        self.t = 0.0
        self.particles = []
        self.puffs = []
        self.ox = self.oy = 0.0
        self._after = None
        self._last = 0.0
        self.running = False
        self._images = {"bg": [], "dyn": [], "ui": []}  # Keeps the Tk images on screen alive

        # UI state
        self.ui_dirty = True
        self.bg_dirty = True
        self.ui_anim_until = 0.0
        self.hits = []      # (name, x1, y1, x2, y2) in layout units
        self.actions = {}
        self.hover = None
        self.pressed = {}

        self.bind("<Configure>", self._on_configure)
        self.bind("<Motion>", self._on_motion)
        self.bind("<Leave>", lambda e: self._set_hover(None))
        self.bind("<Button-1>", self._on_click)

    # --- coordinates -------------------------------------------------------------------------
    def X(self, x):
        return self.ox + x * _ui_scale

    def Y(self, y):
        return self.oy + y * _ui_scale

    @staticmethod
    def W(value):
        return value * _ui_scale

    def pts(self, *coords):
        return [self.X(v) if i % 2 == 0 else self.Y(v) for i, v in enumerate(coords)]

    def _on_configure(self, event):
        self.ox = max(0.0, (event.width - BASE_W * _ui_scale) / 2)
        self.oy = max(0.0, (event.height - BASE_H * _ui_scale) / 2)
        self.bg_dirty = True
        self.ui_dirty = True

    # --- animation loop ----------------------------------------------------------------------
    def start(self):
        if not self.running:
            self.running = True
            self._last = time.perf_counter()
            self._tick()

    def stop(self):
        self.running = False
        if self._after:
            self.after_cancel(self._after)
            self._after = None

    def _tick(self):
        if not self.running:
            return
        now = time.perf_counter()
        dt = min(0.05, now - self._last)
        self._last = now
        self.t += dt
        self.sprites.new_frame()
        try:
            if self.bg_dirty:
                self._draw_bg()
            self.update_scene(dt)
            self._update_particles(dt)
            self.delete("dyn")
            self._images["dyn"] = []
            self.draw_actors()
            self._draw_puffs()
            self._draw_particles()
            if self.ui_dirty or self.t < self.ui_anim_until:
                self._draw_ui()
            self.tag_raise("ui")
        except tk.TclError:
            return  # Window closed mid-frame
        spent = time.perf_counter() - now
        self._after = self.after(max(1, int(1000 / FPS - spent * 1000)), self._tick)

    def _draw_bg(self):
        self.delete("bg")
        self._images["bg"] = []
        width, height = self.winfo_width(), self.winfo_height()
        self.create_rectangle(0, 0, width, height, fill=BG, outline="", tags="bg")
        for x, y, r in ((60, 80, 150), (930, 620, 190), (880, 40, 90), (420, 700, 140)):
            self.create_oval(*self.pts(x - r, y - r, x + r, y + r), fill=BG_BLOB, outline="",
                             tags="bg")
        self.draw_static()
        self.tag_lower("bg")
        self.bg_dirty = False

    def _draw_ui(self):
        self.delete("ui")
        self._images["ui"] = []
        self.hits = []
        self.actions = {}
        self.build_ui()
        self.ui_dirty = False

    # Hooks for subclasses
    def update_scene(self, dt):
        pass

    def draw_static(self):
        pass

    def draw_actors(self):
        pass

    def build_ui(self):
        pass

    def on_show(self, **kwargs):
        pass

    def on_key(self, event):
        pass

    # --- sprites -----------------------------------------------------------------------------
    def sprite(self, name, x, y, scale=1.0, angle=0.0, tags="dyn"):
        """Draws a sprite with its pivot on the layout point (x, y)"""
        photo, dx, dy = self.sprites.get(name, scale, angle)
        self._images[tags].append(photo)
        self.create_image(self.X(x) + dx, self.Y(y) + dy, image=photo, anchor="nw", tags=tags)

    def icon(self, name, x, y, size=28, tags="ui"):
        """Draws one of the round 60-unit icons at `size` layout units"""
        self.sprite(f"icon_{name}", x, y, size / 60, tags=tags)

    def figure_parts(self, origin, parts, face, angles=None, arm="relaxed", sway=0.0, pops=None):
        """Where each body part goes: [(part, sprite name, x, y, angle, scale)] in drawing order.

        The whole figure turns `sway` degrees around `origin` (the top of the cap).
        """
        bank = self.sprites
        angles = angles or {}
        pops = pops or {}
        scale = bank.figure_scale
        ox, oy = origin
        placed = []
        for part in bank.draw_order:
            if part not in parts:
                continue
            name = {"head": f"head_{face}", "arm_r": f"arm_r_{arm}",
                    "arm_l": f"arm_l_{arm}"}.get(part, part)
            ax, ay = bank.anchors[part]
            rx, ry = rotate(ax * scale, ay * scale, sway)
            placed.append((part, name, ox + rx, oy + ry, angles.get(part, 0.0) + sway,
                           scale * pops.get(part, 1.0)))
        return placed

    def draw_figure(self, origin, parts, face, angles=None, arm="relaxed", sway=0.0, pops=None):
        for _, name, x, y, angle, scale in self.figure_parts(origin, parts, face, angles, arm,
                                                             sway, pops):
            if scale > 0.03:
                self.sprite(name, x, y, scale, angle)

    def stand_origin(self, x, floor_y):
        """Figure origin that puts the kid's soles on floor_y"""
        return x, floor_y - self.sprites.feet * self.sprites.figure_scale + 4

    # --- effects -----------------------------------------------------------------------------
    def puff(self, x, y, count=4, spread=34):
        for i in range(count):
            a = i * 2 * math.pi / count + random.uniform(-0.4, 0.4)
            self.puffs.append({"x": x, "y": y, "vx": math.cos(a) * spread * 2.2,
                               "vy": math.sin(a) * spread * 1.4 - 20, "t0": self.t,
                               "s": random.uniform(0.45, 0.7)})

    def _draw_puffs(self):
        alive = []
        for p in self.puffs:
            age = self.t - p["t0"]
            if age > 0.5:
                continue
            alive.append(p)
            k = math.sin(math.pi * age / 0.5)
            self.sprite("puff", p["x"] + p["vx"] * age, p["y"] + p["vy"] * age, p["s"] * k)
        self.puffs = alive

    def burst(self, x, y, color, count=12, speed=(140, 260), gravity=500, life=0.5, size=4):
        for _ in range(count):
            angle = random.uniform(0, 2 * math.pi)
            v = random.uniform(*speed)
            self.particles.append({"x": x, "y": y, "vx": math.cos(angle) * v,
                                   "vy": math.sin(angle) * v, "g": gravity, "life": life,
                                   "max": life, "color": color, "size": size, "kind": "dot",
                                   "a": 0, "spin": 0})

    def confetti(self, count=110):
        width = self.winfo_width() / _ui_scale
        for _ in range(count):
            self.particles.append({"x": random.uniform(0, width) - self.ox / _ui_scale,
                                   "y": random.uniform(-260, -10), "vx": random.uniform(-40, 40),
                                   "vy": random.uniform(70, 170), "g": 40, "life": 4.5, "max": 4.5,
                                   "color": random.choice(CONFETTI), "size": 7,
                                   "kind": "confetti", "a": random.uniform(0, 6.28),
                                   "spin": random.uniform(-8, 8)})

    def float_text(self, x, y, text, color, size=24):
        self.particles.append({"x": x, "y": y, "vx": 0, "vy": -70, "g": 0, "life": 0.8,
                               "max": 0.8, "color": color, "size": size, "kind": "text",
                               "text": text, "a": 0, "spin": 0})

    def _update_particles(self, dt):
        alive = []
        for p in self.particles:
            p["vy"] += p["g"] * dt
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
            p["a"] += p["spin"] * dt
            p["life"] -= dt
            if p["life"] > 0 and p["y"] < BASE_H + 100:
                alive.append(p)
        self.particles = alive

    def _draw_particles(self):
        for p in self.particles:
            x, y = self.X(p["x"]), self.Y(p["y"])
            fade = p["life"] / p["max"]
            if p["kind"] == "text":
                font = self.fonts.big(p["size"])
                self.create_text(x + self.W(2), y + self.W(3), text=p["text"], font=font,
                                 fill=shade(p["color"], 0.45), tags="dyn")
                self.create_text(x, y, text=p["text"], font=font, fill=p["color"], tags="dyn")
            elif p["kind"] == "confetti":
                w, h = self.W(p["size"]), self.W(p["size"] * 0.5) * abs(math.cos(p["a"] * 1.7))
                ca, sa = math.cos(p["a"]), math.sin(p["a"])
                points = []
                for cx, cy in ((-w, -h), (w, -h), (w, h), (-w, h)):
                    points += [x + cx * ca - cy * sa, y + cx * sa + cy * ca]
                self.create_polygon(points, fill=p["color"], outline="", tags="dyn")
            else:
                r = self.W(p["size"]) * (0.4 + 0.6 * fade)
                self.create_oval(x - r, y - r, x + r, y + r, fill=p["color"], outline="", tags="dyn")

    def dizzy_stars(self, x, y):
        """Three stars circling above a dizzy head"""
        for i in range(3):
            a = self.t * 3 + i * 2 * math.pi / 3
            sx, sy = x + math.cos(a) * 34, y + math.sin(a) * 9
            r = 10 + math.sin(a) * 2
            self.create_polygon(*self.pts(*star_points(sx, sy, r, r * 0.45, self.t * 2)),
                                fill=YELLOW, outline=shade(YELLOW, 0.3), width=self.W(1.5),
                                tags="dyn")

    def floor_shadow(self, x, y, rx, ry, tags="bg"):
        self.create_oval(*self.pts(x - rx, y - ry, x + rx, y + ry), fill=FLOOR_SHADOW, outline="",
                         tags=tags)

    # --- UI widgets drawn on the canvas ------------------------------------------------------
    def rrect(self, x1, y1, x2, y2, r, tags="ui", **kw):
        X1, Y1, X2, Y2 = self.X(x1), self.Y(y1), self.X(x2), self.Y(y2)
        R = min(self.W(r), (X2 - X1) / 2, (Y2 - Y1) / 2)
        points = [X1 + R, Y1, X2 - R, Y1, X2, Y1, X2, Y1 + R, X2, Y2 - R, X2, Y2, X2 - R, Y2,
                  X1 + R, Y2, X1, Y2, X1, Y2 - R, X1, Y1 + R, X1, Y1]
        return self.create_polygon(points, smooth=True, tags=tags, **kw)

    def clay(self, x1, y1, x2, y2, r, color, depth=5, lift=0, shadow=True, gloss=True):
        """A soft, chunky block: drop shadow, darker base and a glossy top"""
        if shadow:
            self.rrect(x1 + 2, y1 + depth + 4, x2 + 2, y2 + depth + 4, r, fill=FLOOR_SHADOW,
                       outline="")
        self.rrect(x1, y1 + depth, x2, y2 + depth, r, fill=shade(color, 0.22), outline="")
        self.rrect(x1, y1 + lift, x2, y2 + lift, r, fill=color, outline="")
        if gloss and y2 - y1 > 30:
            inset = max(r, (x2 - x1) * 0.18)
            self.rrect(x1 + inset, y1 + lift + 4, x2 - inset, y1 + lift + 9, 3,
                       fill=mix(color, WHITE, 0.16), outline="")

    def card(self, x1, y1, x2, y2, r=22, depth=7):
        self.clay(x1, y1, x2, y2, r, CARD, depth=depth, gloss=False)

    def text(self, x, y, text, font, fill=INK, anchor="center", shadow=None, d=3, width=0,
             justify="center", tags="ui"):
        if shadow:
            self.create_text(self.X(x), self.Y(y) + self.W(d), text=text, font=font, fill=shadow,
                             anchor=anchor, width=self.W(width), justify=justify, tags=tags)
        return self.create_text(self.X(x), self.Y(y), text=text, font=font, fill=fill,
                                anchor=anchor, width=self.W(width), justify=justify, tags=tags)

    def button(self, name, x1, y1, x2, y2, text, color, action, fg=WHITE, size=17, r=16,
               sound=True, icon=None):
        """A chunky clay button that lifts on hover and sinks when pressed"""
        hover = self.hover == name
        pressed = self.t - self.pressed.get(name, -1) < 0.12
        depth = 6
        dy = depth - 1 if pressed else (-2 if hover else 0)
        fill = mix(color, WHITE, 0.15) if hover else color
        self.clay(x1, y1, x2, y2, r, fill, depth=depth, lift=dy)
        font = self.fonts.f(size)
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2 + dy
        if icon:
            w = self.fonts.width(font, text)
            self.icon(icon, cx - w / 2 - 4, cy, size + 9)
            cx += 12
        self.text(cx, cy, text, font, fill=fg)
        self.hits.append((name, x1, y1, x2, y2 + depth))
        self.actions[name] = (action, sound)

    def sound_button(self, x, y):
        """Round speaker button that mutes and unmutes every sound"""
        name = "sound"
        hover = self.hover == name
        self.clay(x - 22, y - 22, x + 22, y + 22, 22, WHITE if hover else CARD, depth=5,
                  gloss=False)
        self.icon("sound_on" if hangman_core.sound_enabled else "sound_off", x, y, 34)
        self.hits.append((name, x - 22, y - 22, x + 22, y + 27))
        self.actions[name] = (self._toggle_sound, False)

    def _toggle_sound(self):
        hangman_core.sound_enabled = not hangman_core.sound_enabled
        play_sound("click")
        self.ui_dirty = True

    def _to_layout(self, event):
        return (event.x - self.ox) / _ui_scale, (event.y - self.oy) / _ui_scale

    def _hit(self, event):
        x, y = self._to_layout(event)
        for name, x1, y1, x2, y2 in reversed(self.hits):
            if x1 <= x <= x2 and y1 <= y <= y2:
                return name
        return None

    def _set_hover(self, name):
        if name != self.hover:
            self.hover = name
            self.ui_dirty = True
            self.configure(cursor="hand2" if name else "")

    def _on_motion(self, event):
        self._set_hover(self._hit(event))

    def _on_click(self, event):
        self.focus_set()
        name = self._hit(event)
        if name and name in self.actions:
            action, sound = self.actions[name]
            self.pressed[name] = self.t
            self.ui_anim_until = max(self.ui_anim_until, self.t + 0.15)
            if sound:
                play_sound("click")
            action()


# ---------------------------------------------------------------------------------------------
# Screen 1: Menu
# ---------------------------------------------------------------------------------------------
class MenuScreen(Scene):
    """
    +---------------------------------------------------------------+
    |               H A N G M A N   (letters bouncing)          (()) |
    |          Guess the word before the kid falls apart!            |
    |    \\o            +--------+ +--------+ +--------+             |
    |     |\\  (waving) |  Easy  | | Medium | |  Hard  |             |
    |    / \\           +--------+ +--------+ +--------+             |
    |  [platform]           [ * High Scores ]  [ Quit ]              |
    |        Keyboard: 1 / 2 / 3 to play  -  H for high scores       |
    +---------------------------------------------------------------+
    """

    TITLE = "HANGMAN"
    KID_X, FLOOR_Y = 215, 600

    def __init__(self, app):
        super().__init__(app)
        self._title_widths = None

    def draw_static(self):
        self.floor_shadow(self.KID_X, self.FLOOR_Y + 30, 150, 18)
        self.sprite("platform", self.KID_X, self.FLOOR_Y, tags="bg")

    def draw_actors(self):
        wave = 148 + math.sin(self.t * 7) * 18
        blink = (self.t % 4.0) < 0.12
        self.draw_figure(self.stand_origin(self.KID_X, self.FLOOR_Y), self.sprites.draw_order,
                         "cheerful" if blink else "happy",
                         {"arm_r": -12, "arm_l": wave, "leg_r": -3, "leg_l": 3}, arm="open",
                         sway=math.sin(self.t * 1.6) * 1.5)
        self._draw_title()

    def _draw_title(self):
        font = self.fonts.big(80)
        if self._title_widths is None:
            self._title_widths = [self.fonts.width(font, ch) + 4 for ch in self.TITLE]
        x = 490 - sum(self._title_widths) / 2
        for i, (ch, w) in enumerate(zip(self.TITLE, self._title_widths)):
            y = 92 + math.sin(self.t * 3 + i * 0.6) * 7
            color = CONFETTI[i % len(CONFETTI)]
            cx = x + w / 2
            self.text(cx, y, ch, font, fill=color, shadow=shade(color, 0.35), d=6, tags="dyn")
            x += w

    def build_ui(self):
        self.text(490, 170, "Guess the word before the kid falls apart!", self.fonts.f(21),
                  fill=INK)
        self.sound_button(938, 40)

        self.text(712, 222, "CHOOSE DIFFICULTY", self.fonts.f(14), fill=MUTED)
        for i, key in enumerate(DIFFICULTIES):
            self._difficulty_card(i, key, 472 + i * 168, 248)

        self.button("scores", 548, 470, 758, 522, "High Scores", PURPLE,
                    lambda: self.app.show("scores"), icon="star")
        self.button("quit", 776, 470, 880, 522, "Quit", MUTED, self.app.destroy)
        self.text(712, 600, "Keyboard:  1 / 2 / 3 to play   ·   H for high scores",
                  self.fonts.f(14, "normal"), fill=MUTED)

    def _difficulty_card(self, index, key, x, y):
        level = DIFFICULTIES[key]
        color = DIFFICULTY_COLORS[key]
        name = f"level:{key}"
        hover = self.hover == name
        lift = -8 if hover else 0
        w, h = 150, 180
        self.clay(x, y, x + w, y + h, 22, WHITE if hover else CARD, depth=7, lift=lift,
                  gloss=False)
        cy = y + lift
        self.clay(x + w / 2 - 19, cy + 14, x + w / 2 + 19, cy + 52, 19, color, depth=4,
                  shadow=False)
        self.text(x + w / 2, cy + 33, str(index + 1), self.fonts.f(18), fill=WHITE)
        self.text(x + w / 2, cy + 86, level["label"], self.fonts.big(26), fill=color,
                  shadow=shade(color, 0.3), d=2)
        self.text(x + w / 2, cy + 124, level["description"], self.fonts.f(14, "normal"))
        self.text(x + w / 2, cy + 154, f"×{level['multiplier']} points", self.fonts.f(13),
                  fill=MUTED)
        self.hits.append((name, x, y - 8, x + w, y + h + 7))
        self.actions[name] = (lambda: self.app.start_game(key), True)

    def on_key(self, event):
        keys = {"1": "easy", "2": "medium", "3": "hard"}
        if event.char in keys:
            play_sound("click")
            self.app.start_game(keys[event.char])
        elif event.char.lower() == "h":
            play_sound("click")
            self.app.show("scores")


# ---------------------------------------------------------------------------------------------
# Screen 2: Game (with the result card)
# ---------------------------------------------------------------------------------------------
class GameScreen(Scene):
    """
    +---------------------------------------------------------------+
    | [<- Menu] [MEDIUM]                             [* 90]   (())   |
    |   +========+         +------------------------------------+   |
    |   |       |          | HINT  Insect with colorful wings   |   |
    |   |      (cap)       +------------------------------------+   |
    |   |      (head)       [B][ ][T][T][E][R][ ][ ][ ]              |
    |   |     /(torso)\\      (v) Nice! 'T' is in the word           |
    |   |      /    \\      [Q][W][E][R][T][Y][U][I][O][P]            |
    |   |                   [A][S][D][F][G][H][J][K][L]               |
    |  =====[ wooden base ]=  [Z][X][C][V][B][N][M]                   |
    |                       MISSES  (x)(x)( )( )( )( )               |
    +---------------------------------------------------------------+
    Result card (slides in from the right when the round ends):
        YOU WON! / OH NO!  -  the word  -  score counting up
        [ your name ] [Save]  -  [Play again] [Menu] [* Scores]
    """

    PANEL_X = 730  # Center of the right-hand panel

    def __init__(self, app):
        super().__init__(app)
        self.game = None
        gx, gy = GALLOWS_AT
        hook_x, hook_y = self.sprites.hook
        self.hook_origin = (hook_x + gx, hook_y + gy - 3)
        self.floor_y = 540 + gy        # Top of the gallows' wooden base
        self.floor_x = (75 + gx, 445 + gx)  # Where the falling pieces can land
        self.name_entry = tk.Entry(self, font=self.fonts.f(20, "normal"), width=14, bg=WHITE,
                                   fg=INK, insertbackground=INK, relief="flat", justify="center",
                                   highlightthickness=2, highlightbackground="#e3cdb4",
                                   highlightcolor=ORANGE)
        self.name_entry.bind("<Return>", lambda e: self._save())
        self.entry_item = self.create_window(-1000, -1000, window=self.name_entry, tags="uiwin")

    # --- round state -------------------------------------------------------------------------
    def on_show(self, game=None, **kwargs):
        if game is None:  # Coming back from the high scores screen: keep everything as it was
            return
        self.game = game
        self.parts = ["cap"]
        self.pop_t = {}
        self.phase = "play"  # play -> assemble -> jump -> celebrate  |  play -> break -> fallen
        self.phase_t = 0.0
        self.queue = []
        self.next_pop = 0.0
        self.pieces = []
        self.react, self.react_until = None, 0.0
        self.shake_until = 0.0
        self.revealed_at = {}
        self.key_state = {}
        self.missed = set()
        self.card_at = self.card_t0 = None
        self.saved_name = None
        self.particles = []
        self.puffs = []
        self.message = ("Type a letter or click the keyboard", MUTED, None)
        self.name_entry.delete(0, "end")
        self.coords(self.entry_item, -1000, -1000)
        self.ui_dirty = True

    def draw_static(self):
        gx, gy = GALLOWS_AT
        self.floor_shadow(260 + gx, self.floor_y + 52, 215, 20)
        self.sprite("gallows", gx, gy, tags="bg")

    # --- the kid -----------------------------------------------------------------------------
    def _attach(self, part, sound=True):
        self.parts.append(part)
        self.pop_t[part] = self.t
        ax, ay = self.sprites.anchors[part]
        scale = self.sprites.figure_scale
        x, y = self.hook_origin
        self.puff(x + ax * scale, y + ay * scale)
        if sound:
            play_sound("pop")

    def _hanging_pose(self):
        errors = self.game.errors
        spread = 6 if errors >= 5 else 0
        jitter = math.sin(self.t * 26) * 3 if errors >= 5 else math.sin(self.t * 2) * 2
        return {"arm_r": -10 - spread + jitter, "arm_l": 10 + spread - jitter,
                "leg_r": -4 + jitter * 0.5, "leg_l": 4 - jitter * 0.5}

    def _sway(self):
        sway = math.sin(self.t * 1.3) * (2 + self.game.errors * 0.5)
        if self.t < self.shake_until:
            sway += math.sin(self.t * 38) * 7 * (self.shake_until - self.t) / 0.45
        return sway

    def _face(self):
        if self.phase in ("jump", "celebrate", "assemble"):
            return "excited"
        if self.react and self.t < self.react_until:
            return self.react
        return self.sprites.stage_faces[min(self.game.errors, len(self.sprites.stage_faces) - 1)]

    def _pops(self):
        return {part: max(0.0, ease_out_back((self.t - t0) / 0.35))
                for part, t0 in self.pop_t.items() if self.t - t0 < 0.35}

    def update_scene(self, dt):
        if self.game is None:
            return
        if self.phase == "assemble":
            if self.queue and self.t >= self.next_pop:
                self._attach(self.queue.pop(0), sound=len(self.queue) % 2 == 0)
                self.next_pop = self.t + 0.13
            elif not self.queue and self.t >= self.next_pop + 0.3:
                self.phase, self.phase_t = "jump", self.t
        elif self.phase == "jump" and self.t - self.phase_t >= 0.75:
            self.phase, self.phase_t = "celebrate", self.t
            x, y = self.stand_origin(self.hook_origin[0] - 10, self.floor_y)
            self.puff(x, self.floor_y - 4, count=6, spread=50)
            self.confetti()
            play_sound("win")
            self.card_at = self.t + 1.1
        elif self.phase == "play" and self.game.lost and self.t - self.phase_t >= 0.8:
            self._break_apart()
        elif self.phase == "break":
            self._update_pieces(dt)

        if self.card_at is not None and self.card_t0 is None and self.t >= self.card_at:
            self.card_t0 = self.t
            self.ui_dirty = True
        if self.card_t0 is not None and self.t - self.card_t0 < 1.5:
            self.ui_anim_until = self.t + 0.05

    def draw_actors(self):
        if self.game is None:
            return
        if self.phase in ("break", "fallen"):
            self._draw_pieces()
            return
        if self.phase in ("jump", "celebrate"):
            self._draw_winner()
            return
        self.draw_figure(self.hook_origin, self.parts, self._face(), self._hanging_pose(),
                         arm="open" if self.game.errors >= 5 else "relaxed", sway=self._sway(),
                         pops=self._pops())

    def _draw_winner(self):
        start = self.hook_origin
        end = self.stand_origin(self.hook_origin[0] - 10, self.floor_y)
        hang = self._hanging_pose()
        if self.phase == "jump":
            u = ease_in_out((self.t - self.phase_t) / 0.75)
            origin = (start[0] + (end[0] - start[0]) * u,
                      start[1] + (end[1] - start[1]) * u - math.sin(math.pi * u) * 90)
            angles = {k: hang[k] + (WIN_POSE[k] - hang[k]) * u for k in WIN_POSE}
        else:
            hop = abs(math.sin((self.t - self.phase_t) * 5.5)) * 22
            origin = (end[0], end[1] - hop)
            wiggle = math.sin(self.t * 11) * 12
            angles = dict(WIN_POSE, arm_r=WIN_POSE["arm_r"] + wiggle,
                          arm_l=WIN_POSE["arm_l"] - wiggle)
        self.draw_figure(origin, self.parts, "excited", angles, arm="fist",
                         sway=math.sin(self.t * 4) * 3, pops=self._pops())

    # --- falling apart -----------------------------------------------------------------------
    def _break_apart(self):
        self.phase, self.phase_t = "break", self.t
        placed = self.figure_parts(self.hook_origin, self.parts, "scared", self._hanging_pose(),
                                   arm="open", sway=self._sway())
        gravity = 1500
        for part, name, x, y, angle, scale in placed:
            if part == "head":
                name = "head_dizzy"
            target_x, height, rest = REST[part]
            vy = random.uniform(-280, -120)
            drop = self.floor_y - height - y
            flight = (-vy + math.sqrt(vy * vy + 2 * gravity * max(0.0, drop))) / gravity
            turn = (rest - angle + 180) % 360 - 180  # Shortest way round to its resting angle
            self.pieces.append({"part": part, "name": name, "x": x, "y": y, "a": angle,
                                "vx": (target_x + GALLOWS_AT[0] - x) / flight, "vy": vy,
                                "spin": turn / flight, "rest": None, "still": False})
        self.pieces.sort(key=lambda p: PIECE_ORDER.index(p["part"]))
        play_sound("wrong")
        self.after(1100, lambda: self.running and self.game.lost and play_sound("lose"))
        self.card_at = self.t + 2.0
        self.message = ("Oh no! The kid fell apart", RED, "cross")
        for i, ch in enumerate(self.game.word):
            if ch not in self.game.used_letters:
                self.missed.add(i)
                self.revealed_at[i] = self.t + 0.6
        self.ui_anim_until = self.t + 1.2
        self.ui_dirty = True

    def _update_pieces(self, dt):
        left, right = self.floor_x
        last_thud = getattr(self, "_last_thud", -1)
        for p in self.pieces:
            if p["still"]:
                continue
            _, height, rest_angle = REST[p["part"]]
            ground = self.floor_y - height
            p["vy"] += 1500 * dt
            p["x"] = max(left, min(right, p["x"] + p["vx"] * dt))
            p["y"] += p["vy"] * dt
            if p["rest"] is None:
                p["a"] += p["spin"] * dt
            if p["y"] >= ground:
                p["y"] = ground
                if p["rest"] is None:  # First touch: settle on the nearest equivalent angle
                    p["rest"] = rest_angle + round((p["a"] - rest_angle) / 360) * 360
                if p["vy"] > 160:
                    if self.t - last_thud > 0.09:
                        play_sound("thud")
                        last_thud = self.t
                    self.puff(p["x"], self.floor_y - 6, count=2, spread=22)
                    p["vy"] *= -0.3
                    p["vx"] *= 0.25
                else:
                    p["vy"] = 0
                    p["vx"] *= max(0.0, 1 - dt * 8)
                    if abs(p["vx"]) < 4 and abs(p["a"] - p["rest"]) < 1:
                        p["still"] = True
            if p["rest"] is not None:
                p["a"] += (p["rest"] - p["a"]) * min(1.0, dt * 9)
        self._last_thud = last_thud
        if all(p["still"] for p in self.pieces) or self.t - self.phase_t > 3:
            self.phase = "fallen"

    def _draw_pieces(self):
        scale = self.sprites.figure_scale
        for p in self.pieces:
            self.sprite(p["name"], p["x"], p["y"], scale, p["a"])
        head = next((p for p in self.pieces if p["part"] == "head"), None)
        if head and head["rest"] is not None:
            self.dizzy_stars(head["x"], head["y"] - 72)

    # --- guessing ----------------------------------------------------------------------------
    def guess(self, letter):
        game = self.game
        if game is None or game.over:
            return
        result = game.guess(letter)
        if result == "invalid":
            return
        self.pressed[f"key:{letter}"] = self.t
        self.ui_anim_until = max(self.ui_anim_until, self.t + 0.15)
        self.ui_dirty = True
        if result == "repeated":
            self.message = (f"You already tried '{letter}'", MUTED, None)
            return

        if result == "correct":
            self.key_state[letter] = "correct"
            for i, ch in enumerate(game.word):
                if ch == letter:
                    self.revealed_at[i] = self.t
                    tx, ty = self._tile_center(i)
                    self.burst(tx, ty, YELLOW, count=8, speed=(60, 160), gravity=200, life=0.6,
                               size=3.5)
            self.ui_anim_until = self.t + 0.5
            if "head" in self.parts:
                self.react, self.react_until = "cheerful", self.t + 0.8
            self.message = (random.choice(("Nice!", "Great!", "Yes!", "Phew!")) +
                            f"  '{letter}' is in the word", GREEN, "check")
            if game.won:
                self._win()
            else:
                play_sound("correct")
        else:
            self.key_state[letter] = "wrong"
            part = self.sprites.build_order[game.errors - 1]
            self._attach(part)
            self.react, self.react_until = "wince", self.t + 0.5
            self.shake_until = self.t + 0.45
            self.message = (f"Oh no!  '{letter}' is not in the word", RED, "cross")
            if game.lost:
                self.phase_t = self.t  # Falls apart a moment after the last piece snaps on
                self.react, self.react_until = None, 0.0
                self.message = ("That was the last piece...", RED, "cross")

    def _win(self):
        self.phase = "assemble"
        self.queue = [p for p in self.sprites.build_order if p not in self.parts]
        self.next_pop = self.t + 0.25
        play_sound("correct")
        self.message = ("You did it! The kid is free!", GREEN, "star")

    def _back_to_menu(self):
        game = self.game
        if game and not game.over and game.used_letters:
            if not messagebox.askyesno("Leave game?", "Leave this game? Your progress will be lost.",
                                       parent=self):
                return
        self.app.show("menu")

    # --- UI ----------------------------------------------------------------------------------
    def _tile_geometry(self):
        n = len(self.game.word)
        gap = 6
        size = min(48, (460 - gap * (n - 1)) / n)
        left = self.PANEL_X - (n * size + (n - 1) * gap) / 2
        return size, gap, left, 196

    def _tile_center(self, i):
        size, gap, left, top = self._tile_geometry()
        return left + i * (size + gap) + size / 2, top + size * 0.6

    def build_ui(self):
        game = self.game
        if game is None:
            return
        self._build_hud()
        if self.card_t0 is not None:
            self._build_result_card()
            return
        self.coords(self.entry_item, -1000, -1000)

        # Hint
        self.card(500, 84, 960, 166, r=20, depth=6)
        self.text(522, 100, "HINT", self.fonts.f(12), fill=MUTED, anchor="w")
        self.text(522, 136, game.hint, self.fonts.f(20), anchor="w", width=420, justify="left")

        # Letter tiles
        size, gap, left, top = self._tile_geometry()
        height = size * 1.2
        for i, ch in enumerate(game.word):
            x = left + i * (size + gap)
            age = self.t - self.revealed_at.get(i, self.t + 10)
            shown = age >= 0
            missed = i in self.missed
            bounce = -10 * math.sin(min(1.0, age / 0.3) * math.pi) if shown else 0
            fill = "#ffe3dc" if missed and shown else (WHITE if shown else "#f1e2d0")
            self.clay(x, top, x + size, top + height, 10, fill, depth=5, lift=bounce, gloss=False)
            if shown:
                grow = ease_out_back(age / 0.35)
                font = self.fonts.big(max(1.0, size * 0.58 * grow))
                self.text(x + size / 2, top + height / 2 + bounce, ch, font,
                          fill=RED if missed else INK)

        # Feedback line
        text, color, icon = self.message
        font = self.fonts.f(18)
        if icon:
            w = self.fonts.width(font, text)
            self.icon(icon, self.PANEL_X - w / 2 - 6, 290, 30)
            self.text(self.PANEL_X + 14, 290, text, font, fill=color)
        else:
            self.text(self.PANEL_X, 290, text, font, fill=color)

        self._build_keyboard()
        self._build_misses()
        self.text(self.PANEL_X, 640, "Type letters on your keyboard   ·   Esc for the menu",
                  self.fonts.f(13, "normal"), fill=MUTED)

    def _build_hud(self):
        game = self.game
        self.button("menu", 20, 18, 132, 60, "←  Menu", CARD, self._back_to_menu, fg=INK, size=16)
        level = DIFFICULTIES[game.difficulty]
        color = DIFFICULTY_COLORS[game.difficulty]
        self.clay(148, 20, 270, 58, 19, color, depth=4)
        self.text(209, 39, level["label"].upper(), self.fonts.f(16), fill=WHITE)

        self.card(780, 18, 896, 60, r=21, depth=5)
        self.icon("star", 806, 39, 30)
        self.text(882, 40, str(game.score), self.fonts.big(21), fill=ORANGE, anchor="e")
        self.sound_button(936, 40)

    def _build_keyboard(self):
        size, gap = 42, 5
        for row_index, row in enumerate(KEYBOARD_ROWS):
            width = len(row) * size + (len(row) - 1) * gap
            x = self.PANEL_X - width / 2
            y = 330 + row_index * (size + gap + 6)
            for letter in row:
                self._key(letter, x, y, size)
                x += size + gap

    def _key(self, letter, x, y, size):
        name = f"key:{letter}"
        state = self.key_state.get(letter)
        playing = not self.game.over
        hover = self.hover == name and state is None and playing
        pressed = self.t - self.pressed.get(name, -1) < 0.12
        depth = 5
        if state:
            dy = depth - 2
        elif pressed:
            dy = depth - 1
        else:
            dy = -2 if hover else 0
        fill = {"correct": GREEN, "wrong": "#e9a79c"}.get(state, WHITE if hover else CARD)
        self.clay(x, y, x + size, y + size, 11, fill, depth=depth, lift=dy, shadow=state is None,
                  gloss=state == "correct")
        fg = WHITE if state else INK
        self.text(x + size / 2, y + size / 2 + dy, letter, self.fonts.big(19), fill=fg)
        if state is None and playing:
            self.hits.append((name, x, y, x + size, y + size + depth))
            self.actions[name] = (lambda l=letter: self.guess(l), False)

    def _build_misses(self):
        errors = self.game.errors
        self.card(560, 510, 900, 566, r=24, depth=6)
        self.text(582, 538, "MISSES", self.fonts.f(13), fill=MUTED, anchor="w")
        for i in range(MAX_ERRORS):
            cx = 680 + i * 38
            if i < errors:
                self.icon("cross", cx, 538, 30)
            else:
                self.create_oval(*self.pts(cx - 12, 538 - 12, cx + 12, 538 + 12),
                                 fill="#f1e2d0", outline="", tags="ui")

    def _build_result_card(self):
        game = self.game
        age = self.t - self.card_t0
        dx = (1 - ease_out_back(age / 0.55)) * 520
        x1, x2, top, bottom = 500 + dx, 960 + dx, 84, 612
        cx = (x1 + x2) / 2
        self.card(x1, top, x2, bottom, r=28, depth=8)

        won = game.won
        title = "YOU WON!" if won else "OH NO!"
        color = GREEN if won else RED
        title_font = self.fonts.big(44)
        w = self.fonts.width(title_font, title)
        self.text(cx, top + 56, title, title_font, fill=color, shadow=shade(color, 0.3), d=4)
        for side in (-1, 1):
            self.icon("star" if won else "cross", cx + side * (w / 2 + 34), top + 56, 40)
        self.text(cx, top + 104, "The kid jumped down safe and sound!" if won
                  else "Six misses and the kid fell apart...", self.fonts.f(15, "normal"),
                  fill=MUTED)
        self.text(cx, top + 146, "THE WORD WAS", self.fonts.f(12), fill=MUTED)
        self.text(cx, top + 180, game.word, self.fonts.big(30))

        count = ease_out_cubic((age - 0.45) / 0.8)
        self.text(cx, top + 226, "SCORE", self.fonts.f(12), fill=MUTED)
        score_font = self.fonts.big(40)
        score = str(int(game.score * count))
        self.icon("star", cx - self.fonts.width(score_font, score) / 2 - 26, top + 268, 38)
        self.text(cx + 10, top + 268, score, score_font, fill=ORANGE, shadow=shade(ORANGE, 0.3),
                  d=3)

        row_y = top + 340
        if won and self.saved_name is None:
            self.coords(self.entry_item, self.X(cx - 60), self.Y(row_y))
            self.itemconfigure(self.entry_item, width=self.W(250), height=self.W(44))
            self.button("save", cx + 75, row_y - 22, cx + 185, row_y + 20, "Save", ORANGE,
                        self._save, size=16)
            if age < 0.7:
                self.after_idle(self.name_entry.focus_set)
        else:
            self.coords(self.entry_item, -1000, -1000)
            if self.saved_name:
                self.icon("check", cx - 130, row_y, 30)
                self.text(cx + 14, row_y, f"Score saved for {self.saved_name}!", self.fonts.f(17),
                          fill=GREEN)
            else:
                self.text(cx, row_y, "Win a round to get on the leaderboard",
                          self.fonts.f(15, "normal"), fill=MUTED)

        y = top + 410
        self.button("again", x1 + 22, y, x1 + 172, y + 48, "Play again", GREEN,
                    lambda: self.app.start_game(game.difficulty), size=16)
        self.button("tomenu", x1 + 184, y, x1 + 284, y + 48, "Menu", BLUE,
                    lambda: self.app.show("menu"), size=16)
        self.button("toscores", x1 + 296, y, x2 - 22, y + 48, "Scores", PURPLE,
                    lambda: self.app.show("scores", back_to="game"), size=16, icon="star")
        self.text(cx, bottom - 26, "Enter: play again   ·   Esc: menu", self.fonts.f(13, "normal"),
                  fill=MUTED)

    def _save(self):
        name = self.name_entry.get().strip()[:20]
        if not name:
            self.name_entry.configure(highlightbackground=RED)
            self.name_entry.focus_set()
            return
        try:
            save_highscore(name, self.game.score, self.game.difficulty)
        except OSError as error:
            messagebox.showerror("Could not save", f"The score could not be saved:\n{error}",
                                 parent=self)
            return
        self.name_entry.configure(highlightbackground="#e3cdb4")
        self.saved_name = name
        self.confetti(50)
        self.focus_set()
        self.ui_dirty = True

    def on_key(self, event):
        if event.widget is self.name_entry:
            return  # Typing a name; Enter saves through the Entry's own binding
        if self.card_t0 is not None:
            if event.keysym == "Return":
                self.app.start_game(self.game.difficulty)
            elif event.keysym == "Escape":
                self.app.show("menu")
            return
        if event.keysym == "Escape":
            self._back_to_menu()
        elif len(event.char) == 1 and event.char.isalpha():
            self.guess(event.char.upper())


# ---------------------------------------------------------------------------------------------
# Screen 3: High scores
# ---------------------------------------------------------------------------------------------
class HighScoresScreen(Scene):
    """
    +---------------------------------------------------------------+
    | [<- Back]              HIGH SCORES                      (())   |
    |               +-------------------------------------------+   |
    |   \\o/         |  #   NAME        SCORE  LEVEL    DATE      |   |
    |    |  (kid    | (1)  Ana           280  [Hard]   ...       |   |
    |   / \\ cheers) | (2)  Bruno         210  [Medium] ...       |   |
    | [platform]    +-------------------------------------------+   |
    +---------------------------------------------------------------+
    """

    MEDALS = ("#f7c23a", "#c9cfd6", "#d9905a")
    KID_X, FLOOR_Y = 150, 600

    def __init__(self, app):
        super().__init__(app)
        self.back_to = "menu"
        self.scores = []

    def on_show(self, back_to=None, **kwargs):
        self.back_to = back_to or "menu"
        self.scores = load_highscores()
        self.ui_dirty = True

    def draw_static(self):
        self.floor_shadow(self.KID_X, self.FLOOR_Y + 30, 140, 16)
        self.sprite("platform", self.KID_X, self.FLOOR_Y, scale=0.9, tags="bg")

    def draw_actors(self):
        x, y = self.stand_origin(self.KID_X, self.FLOOR_Y)
        if self.scores:
            hop = abs(math.sin(self.t * 4)) * 14
            wiggle = math.sin(self.t * 8) * 10
            self.draw_figure((x, y - hop), self.sprites.draw_order, "excited",
                             dict(WIN_POSE, arm_r=WIN_POSE["arm_r"] + wiggle,
                                  arm_l=WIN_POSE["arm_l"] - wiggle), arm="fist")
        else:
            self.draw_figure((x, y), self.sprites.draw_order, "uneasy",
                             {"arm_r": -8, "arm_l": 8}, sway=math.sin(self.t * 1.5) * 1.5)

    def build_ui(self):
        self.button("back", 20, 18, 132, 60, "←  Back", CARD, lambda: self.app.show(self.back_to),
                    fg=INK, size=16)
        self.sound_button(936, 40)
        title_font = self.fonts.big(36)
        w = self.fonts.width(title_font, "HIGH SCORES")
        self.text(627, 46, "HIGH SCORES", title_font, fill=YELLOW, shadow=shade(YELLOW, 0.35), d=4)
        for side in (-1, 1):
            self.icon("star", 627 + side * (w / 2 + 30), 46, 40)
        self.card(300, 92, 955, 610, r=26, depth=8)

        if not self.scores:
            self.text(627, 330, "No high scores yet!\nBe the first!", self.fonts.f(26), fill=MUTED)
            return

        header_y = 122
        for x, label, anchor in ((335, "#", "center"), (370, "NAME", "w"), (640, "SCORE", "e"),
                                 (715, "LEVEL", "center"), (790, "DATE", "w")):
            self.text(x, header_y, label, self.fonts.f(12), fill=MUTED, anchor=anchor)
        for rank, entry in enumerate(self.scores[:10], 1):
            y = header_y + 2 + rank * 46
            if rank % 2:
                self.rrect(316, y - 20, 939, y + 20, 14, fill="#f7ecdf", outline="")
            medal = self.MEDALS[rank - 1] if rank <= 3 else "#eadccb"
            self.clay(321, y - 14, 349, y + 14, 14, medal, depth=3, shadow=False, gloss=False)
            self.text(335, y, str(rank), self.fonts.f(14), fill=WHITE if rank <= 3 else INK)
            self.text(370, y, str(entry.get("name", ""))[:20], self.fonts.f(17), anchor="w")
            self.text(640, y, str(entry.get("score", 0)), self.fonts.big(18), fill=ORANGE,
                      anchor="e")
            key = entry.get("difficulty")
            if key in DIFFICULTIES:
                self.rrect(668, y - 13, 762, y + 13, 13, fill=DIFFICULTY_COLORS[key], outline="")
                self.text(715, y, DIFFICULTIES[key]["label"], self.fonts.f(13), fill=WHITE)
            self.text(790, y, entry.get("date", ""), self.fonts.f(14, "normal"), fill=MUTED,
                      anchor="w")

    def on_key(self, event):
        if event.keysym in ("Escape", "BackSpace"):
            self.app.show(self.back_to)


# ---------------------------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------------------------
class HangmanApp(tk.Tk):
    def __init__(self):
        _enable_dpi_awareness()
        super().__init__()
        global _ui_scale
        _ui_scale = max(1.0, self.winfo_fpixels("1i") / 96)
        self.title("Hangman")
        self.configure(bg=BG)
        width = min(round(BASE_W * _ui_scale), self.winfo_screenwidth())
        height = min(round(BASE_H * _ui_scale), self.winfo_screenheight() - round(60 * _ui_scale))
        x = max(0, (self.winfo_screenwidth() - width) // 2)
        y = max(0, (self.winfo_screenheight() - height) // 3)
        self.geometry(f"{width}x{height}+{x}+{y}")
        self.minsize(width, height)
        self._set_icon()

        try:
            self.sprites = SpriteBank()
        except Exception:
            self.destroy()
            raise
        self.fonts = Fonts()
        self.screens = {
            "menu": MenuScreen(self),
            "game": GameScreen(self),
            "scores": HighScoresScreen(self),
        }
        self.current = None
        self.bind("<Key>", self._on_key)
        self.show("menu")

    def _set_icon(self):
        try:
            self._icon = tk.PhotoImage(file=resource_path("assets/icon.png"))
            self.iconphoto(True, self._icon)
        except tk.TclError:
            pass  # The icon is optional

    def show(self, name, **kwargs):
        if self.current:
            old = self.screens[self.current]
            old.stop()
            old.pack_forget()
        self.current = name
        screen = self.screens[name]
        screen.pack(fill="both", expand=True)
        screen.on_show(**kwargs)
        screen.ui_dirty = True
        screen.focus_set()
        screen.start()

    def start_game(self, difficulty):
        try:
            words = load_words(difficulty)
        except (OSError, json.JSONDecodeError) as error:
            messagebox.showerror("Word list missing",
                                 f"Could not read {words_file(difficulty)}:\n{error}", parent=self)
            return
        self.show("game", game=Round(difficulty, words))

    def _on_key(self, event):
        if self.current:
            self.screens[self.current].on_key(event)


def _enable_dpi_awareness():
    """Renders sharp text on scaled Windows screens instead of a blurry stretched window"""
    if sys.platform == "win32":
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass


def create_app():
    """Opens the window. Raises tk.TclError when no display or Tk is available, ImportError
    when Pillow is missing and OSError when the sprites can't be read."""
    return HangmanApp()


def run():
    create_app().mainloop()


if __name__ == "__main__":
    run()
