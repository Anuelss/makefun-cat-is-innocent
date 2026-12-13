#!/usr/bin/env python3
"""One Image: The Cat Is Innocent.

A single-frame visual gag drawn with pure Python stdlib only:
a charcoal cat sits primly under a tilted halo, looking away,
beside a tipped-over fishbowl. A trail of wet pawprints leads
from the puddle straight to the cat's one wet paw.

Writes /output/entry.png (1024x1024 PNG). Falls back to
./output/entry.png when /output is not writable (local runs).
Deterministic: same bytes on every run.
"""

import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor for anti-aliasing
CW, CH = W * SS, H * SS

# Palette (bold, thumbnail-readable)
WALL = (247, 232, 201)
WALL_SHADE = (238, 218, 178)
FLOOR = (201, 141, 94)
FLOOR_DARK = (183, 124, 78)
RUG = (46, 111, 122)
RUG_RING = (36, 90, 100)
CAT = (43, 43, 51)
CAT_LIGHT = (74, 74, 88)
CREAM = (250, 244, 230)
PINK = (240, 150, 160)
NOSE = (226, 110, 130)
EYE_GREEN = (120, 200, 130)
HALO = (245, 190, 60)
GLASS = (178, 224, 238)
GLASS_EDGE = (110, 180, 205)
WATER = (86, 170, 220)
WATER_DARK = (46, 111, 142)
FISH = (245, 130, 40)
FISH_DARK = (214, 100, 24)
WHITE = (255, 255, 255)
BLACK = (20, 20, 24)

canvas = bytearray(CW * CH * 3)


def _set(x, y, color, alpha=1.0):
    if 0 <= x < CW and 0 <= y < CH:
        i = (y * CW + x) * 3
        if alpha >= 1.0:
            canvas[i], canvas[i + 1], canvas[i + 2] = color
        else:
            canvas[i] = int(canvas[i] * (1 - alpha) + color[0] * alpha)
            canvas[i + 1] = int(canvas[i + 1] * (1 - alpha) + color[1] * alpha)
            canvas[i + 2] = int(canvas[i + 2] * (1 - alpha) + color[2] * alpha)


def rect(x0, y0, x1, y1, color):
    x0, y0, x1, y1 = (int(v * SS) for v in (x0, y0, x1, y1))
    row = bytes(color) * max(0, x1 - x0)
    for y in range(max(0, y0), min(CH, y1)):
        i = (y * CW + max(0, x0)) * 3
        canvas[i:i + len(row)] = row


def ellipse(cx, cy, rx, ry, color, alpha=1.0, rot=0.0):
    """Filled ellipse, optionally rotated (radians)."""
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    ext = math.hypot(rx, ry)
    cosr, sinr = math.cos(rot), math.sin(rot)
    for y in range(int(cy - ext), int(cy + ext) + 1):
        for x in range(int(cx - ext), int(cx + ext) + 1):
            dx, dy = x - cx, y - cy
            u = (dx * cosr + dy * sinr) / rx
            v = (-dx * sinr + dy * cosr) / ry
            if u * u + v * v <= 1.0:
                _set(x, y, color, alpha)


def ring(cx, cy, rx, ry, thick, color, rot=0.0):
    """Ellipse outline of given thickness (in output pixels)."""
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    inner = 1.0 - (thick * SS) / min(rx, ry) if min(rx, ry) > thick * SS else 0.0
    # use normalized-radius band so thickness looks even enough
    band = thick * SS / ((rx + ry) / 2.0)
    ext = math.hypot(rx, ry) + thick * SS
    cosr, sinr = math.cos(rot), math.sin(rot)
    for y in range(int(cy - ext), int(cy + ext) + 1):
        for x in range(int(cx - ext), int(cx + ext) + 1):
            dx, dy = x - cx, y - cy
            u = (dx * cosr + dy * sinr) / rx
            v = (-dx * sinr + dy * cosr) / ry
            r = math.hypot(u, v)
            if 1.0 - band <= r <= 1.0:
                _set(x, y, color)


def polygon(points, color):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            for x in range(int(nodes[i]), int(nodes[i + 1]) + 1):
                _set(x, y, color)


def capsule(x1, y1, x2, y2, width, color, alpha=1.0):
    """Thick round-capped line."""
    x1, y1, x2, y2 = x1 * SS, y1 * SS, x2 * SS, y2 * SS
    r = width * SS / 2.0
    dx, dy = x2 - x1, y2 - y1
    length2 = dx * dx + dy * dy or 1.0
    for y in range(int(min(y1, y2) - r), int(max(y1, y2) + r) + 1):
        for x in range(int(min(x1, x2) - r), int(max(x1, x2) + r) + 1):
            t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / length2))
            px, py = x1 + t * dx, y1 + t * dy
            if (x - px) ** 2 + (y - py) ** 2 <= r * r:
                _set(x, y, color, alpha)


def pawprint(cx, cy, size, rot, color):
    """One pawprint: main pad plus four toes, rotated as a group."""
    cosr, sinr = math.cos(rot), math.sin(rot)

    def place(ox, oy, rx, ry):
        ellipse(cx + ox * cosr - oy * sinr, cy + ox * sinr + oy * cosr,
                rx, ry, color, rot=rot)

    place(0, size * 0.18, size * 0.52, size * 0.42)
    for ox, oy in ((-0.62, -0.38), (-0.22, -0.58), (0.22, -0.58), (0.62, -0.38)):
        place(ox * size, oy * size, size * 0.20, size * 0.27)


def draw_scene():
    # Room: wall, baseboard, floor planks
    rect(0, 0, W, 770, WALL)
    rect(0, 740, W, 775, WALL_SHADE)
    rect(0, 775, W, H, FLOOR)
    for i, y in enumerate((830, 890, 955)):
        rect(0, y, W, y + 6, FLOOR_DARK)
    # soft wall shadow behind the cat
    ellipse(675, 560, 270, 330, WALL_SHADE, alpha=0.55)

    # Rug under the cat
    ellipse(675, 920, 300, 78, RUG)
    ring(675, 920, 262, 62, 7, RUG_RING)

    # ---- Evidence: tipped fishbowl on the left ----
    # puddle spilling toward the cat
    ellipse(360, 905, 265, 52, WATER, alpha=0.85)
    ellipse(300, 895, 180, 38, WATER_DARK, alpha=0.35)
    ellipse(520, 925, 120, 30, WATER, alpha=0.7)
    # bowl body (on its side, mouth facing right)
    ellipse(235, 745, 165, 165, GLASS, alpha=0.75)
    # water left inside, sloshed to the low side
    ellipse(215, 800, 135, 105, WATER, alpha=0.8)
    ellipse(235, 745, 165, 165, GLASS, alpha=0.25)
    ring(235, 745, 165, 165, 10, GLASS_EDGE)
    # mouth rim (vertical ellipse on the right of the bowl)
    ellipse(382, 745, 34, 108, WALL, alpha=0.0)  # no-op keeps order clear
    ring(382, 745, 34, 108, 11, GLASS_EDGE)
    ellipse(382, 745, 26, 96, WATER, alpha=0.45)
    # flat base now on the left
    capsule(82, 660, 82, 830, 16, GLASS_EDGE)
    # glass shine
    capsule(150, 640, 205, 600, 20, WHITE, alpha=0.75)
    capsule(140, 690, 165, 665, 13, WHITE, alpha=0.6)
    # splashes
    for sx, sy, sr in ((430, 845, 13), (468, 872, 10), (405, 880, 9),
                       (500, 905, 8), (350, 845, 8)):
        ellipse(sx, sy, sr, sr * 1.35, WATER)

    # goldfish flopping in the puddle, very much alive, clear of the cat
    polygon([(420, 892), (482, 848), (482, 934)], FISH_DARK)  # tail
    ellipse(392, 892, 64, 44, FISH, rot=-0.12)                # body
    ellipse(408, 877, 31, 18, FISH_DARK, alpha=0.55, rot=-0.5)  # fin
    ellipse(358, 879, 12, 12, WHITE)                          # eye
    ellipse(356, 879, 6, 6, BLACK)
    ring(340, 902, 10, 10, 4, FISH_DARK)                      # gasping mouth


    # ---- The suspect: prim, calm, blameless ----
    cx = 700
    # tail curled neatly around the base, tip tucked in front
    for i in range(25):
        t = i / 24.0
        ang = math.radians(195 - 215 * t)
        tx = cx + 205 * math.cos(ang)
        ty = 905 + 52 * math.sin(ang)
        ellipse(tx, ty, 34, 26, CAT)
    ellipse(cx - 195, 878, 36, 27, CAT_LIGHT)  # tail tip

    # haunches and pear-shaped body
    ellipse(cx - 150, 835, 95, 105, CAT)
    ellipse(cx + 150, 835, 95, 105, CAT)
    ellipse(cx, 705, 185, 235, CAT)
    # cream chest bib
    ellipse(cx, 720, 92, 165, CREAM)

    # front legs pressed together, paws side by side
    capsule(cx - 42, 760, cx - 42, 905, 62, CAT)
    capsule(cx + 42, 760, cx + 42, 905, 62, CAT)
    ellipse(cx - 42, 918, 46, 30, CAT)   # left paw (toward the bowl)
    ellipse(cx + 42, 918, 46, 30, CAT)   # right paw, spotless
    # toe lines on the clean paw
    capsule(cx + 28, 902, cx + 28, 928, 5, CAT_LIGHT)
    capsule(cx + 56, 902, cx + 56, 928, 5, CAT_LIGHT)
    # the guilty paw: still wet, dripping
    ellipse(cx - 42, 922, 44, 27, WATER, alpha=0.75)
    capsule(cx - 56, 900, cx - 56, 924, 5, WATER_DARK)
    capsule(cx - 28, 900, cx - 28, 924, 5, WATER_DARK)
    ellipse(cx - 42, 958, 9, 13, WATER)  # drip
    ellipse(cx - 42, 978, 16, 6, WATER, alpha=0.7)

    # ears
    polygon([(cx - 138, 330), (cx - 118, 168), (cx - 28, 268)], CAT)
    polygon([(cx + 138, 330), (cx + 118, 168), (cx + 28, 268)], CAT)
    polygon([(cx - 112, 300), (cx - 102, 205), (cx - 48, 268)], PINK)
    polygon([(cx + 112, 300), (cx + 102, 205), (cx + 48, 268)], PINK)

    # head
    ellipse(cx, 375, 158, 142, CAT)
    ellipse(cx, 445, 88, 62, CREAM)  # muzzle/chin patch

    # halo, tilted just a little too casually
    ring(cx + 6, 158, 96, 30, 17, HALO, rot=-0.10)
    ring(cx + 6, 158, 96, 30, 6, (255, 220, 130), rot=-0.10)

    # eyes: half-lidded, glancing firmly away from the bowl (to the right)
    for ex in (cx - 62, cx + 62):
        ellipse(ex, 368, 34, 30, WHITE)
        ellipse(ex + 15, 370, 17, 24, EYE_GREEN)
        ellipse(ex + 17, 370, 8, 17, BLACK)
        ellipse(ex + 12, 360, 5, 5, WHITE)
        # serene upper lid
        ellipse(ex, 342, 38, 20, CAT)
        capsule(ex - 34, 356, ex + 34, 350, 7, BLACK)
    # raised innocent brows
    capsule(cx - 96, 318, cx - 34, 306, 8, CAT_LIGHT)
    capsule(cx + 34, 306, cx + 96, 318, 8, CAT_LIGHT)

    # nose and small prim mouth
    polygon([(cx - 15, 428), (cx + 15, 428), (cx, 448)], NOSE)
    capsule(cx, 448, cx, 458, 5, BLACK)
    capsule(cx, 458, cx - 16, 470, 5, BLACK)
    capsule(cx, 458, cx + 16, 470, 5, BLACK)

    # whiskers, immaculate except one water droplet
    for side in (-1, 1):
        for i, dy in enumerate((-14, 2, 18)):
            capsule(cx + side * 55, 438 + dy,
                    cx + side * 175, 424 + dy * 2, 5, CREAM)
    ellipse(cx - 150, 452, 8, 12, WATER)  # droplet on the bowl-side whisker

    # blush of pure innocence
    ellipse(cx - 112, 428, 26, 15, PINK, alpha=0.55)
    ellipse(cx + 112, 428, 26, 15, PINK, alpha=0.55)

    # ---- The clue: wet pawprints from puddle to cat ----
    # pale wet prints so they read on the dark rug at thumbnail size
    trail = [(478, 968, 34, 1.35), (545, 942, 34, 1.15),
             (598, 970, 34, 1.3)]
    for px, py, ps, pr in trail:
        pawprint(px, py, ps, pr, (150, 205, 235))


def downsample():
    """Box-downsample the supersampled canvas to W x H RGB bytes."""
    out = bytearray(W * H * 3)
    for y in range(H):
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * CW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += canvas[i]
                    g += canvas[i + 1]
                    b += canvas[i + 2]
            o = (y * W + x) * 3
            n = SS * SS
            out[o], out[o + 1], out[o + 2] = r // n, g // n, b // n
    return bytes(out)


def encode_png(rgb):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)  # filter: none
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    draw_scene()
    png = encode_png(downsample())
    assert len(png) <= 1024 * 1024, "entry.png exceeds 1 MiB gate"
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
        with open(path, "wb") as fh:
            fh.write(png)
    except OSError:
        os.makedirs("output", exist_ok=True)
        path = os.path.join("output", "entry.png")
        with open(path, "wb") as fh:
            fh.write(png)
    # read-back verification: signature + IHDR dimensions
    with open(path, "rb") as fh:
        head = fh.read(24)
    assert head[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    width, height = struct.unpack(">II", head[16:24])
    assert (width, height) == (W, H), "unexpected dimensions"
    print(f"wrote {path}: {len(png)} bytes, {width}x{height}")


if __name__ == "__main__":
    main()
