"""Synthesizes the graphic interface's extra sound effects into sounds/.

    python packaging/sounds/make_sounds.py

pop.wav    - a body part snapping onto the character (wrong guess)
thud.wav   - a body part hitting the wooden floor (game lost)
click.wav  - menu buttons
"""
import math
import os
import random
import struct
import wave

RATE = 22050
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "sounds")


def write(name, samples):
    peak = max(1e-9, max(abs(s) for s in samples))
    data = b"".join(struct.pack("<h", int(s / peak * 0.85 * 32767)) for s in samples)
    with wave.open(os.path.join(OUT_DIR, name), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes(data)
    print("wrote", name)


def pop():
    rng = random.Random(1)
    out, low = [], 0.0
    for i in range(int(RATE * 0.16)):
        t = i / RATE
        low += (rng.uniform(-1, 1) - low) * 0.35  # Softened noise burst
        thump = math.sin(2 * math.pi * (220 - 600 * t) * t) * math.exp(-t * 35)
        out.append(low * math.exp(-t * 55) * 1.6 + thump * 0.7)
    return out


def thud():
    rng = random.Random(3)
    out, low = [], 0.0
    for i in range(int(RATE * 0.35)):
        t = i / RATE
        low += (rng.uniform(-1, 1) - low) * 0.08  # Dull, wooden knock
        body = math.sin(2 * math.pi * (140 - 120 * t) * t) * math.exp(-t * 18)
        knock = math.sin(2 * math.pi * 420 * t) * math.exp(-t * 60) * 0.5
        out.append(body + knock + low * 2.5 * math.exp(-t * 25))
    return out


def click():
    out = []
    for i in range(int(RATE * 0.04)):
        t = i / RATE
        out.append(math.sin(2 * math.pi * 1500 * t) * math.exp(-t * 140)
                   + math.sin(2 * math.pi * 750 * t) * math.exp(-t * 90) * 0.4)
    return out


if __name__ == "__main__":
    write("pop.wav", pop())
    write("thud.wav", thud())
    write("click.wav", click())
