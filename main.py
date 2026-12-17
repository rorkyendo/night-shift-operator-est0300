#!/usr/bin/env python3
"""Night Shift Operator - retro-futuristic mission patch, stdlib only.

An original embroidered-patch style illustration: a headset-wearing
robot operator with a headlamp, crescent moon, orbit ring and a mug
of coffee, over a bold NIGHT SHIFT OPERATOR banner. Painted with a
small supersampled rasterizer; writes a deterministic 1024x1024 PNG.
"""
import math
import os
import struct
import sys
import zlib

SS = 2
SIZE = 1024
PS = SIZE * SS

NAVY = (18, 26, 54)
NAVY_L = (32, 44, 84)
PATCH = (24, 36, 76)
CREAM = (250, 240, 214)
ORANGE = (240, 128, 44)
ORANGE_D = (198, 96, 30)
AMBER = (255, 190, 74)
TEAL = (84, 178, 178)
TEAL_D = (52, 128, 134)
STEEL = (176, 192, 204)
STEEL_D = (116, 134, 150)
SCREEN = (16, 30, 44)
RED = (222, 76, 60)
INK = (12, 16, 34)
WHITE = (255, 252, 244)
GREEN = (110, 220, 150)

# 5x7 block glyphs, rows top to bottom, '#' = filled cell
GLYPHS = {
    "A": (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"),
    "N": ("#...#", "##..#", "##..#", "#.#.#", "#..##", "#..##", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "0": (".###.", "#..##", "#.#.#", "##..#", "#...#", "#...#", ".###."),
    "3": ("####.", "....#", "....#", ".###.", "....#", "....#", "####."),
    ":": (".....", "..#..", "..#..", ".....", "..#..", "..#..", "....."),
    ".": (".....", ".....", ".....", ".....", ".....", ".##..", ".##.."),
    ">": ("#....", ".#...", "..#..", "...#.", "..#..", ".#...", "#...."),
    "_": (".....", ".....", ".....", ".....", ".....", ".....", "#####"),
    " ": (".....",) * 7,
}


class Painter:
    def __init__(self):
        self.buf = bytearray(PS * PS * 3)

    def backdrop(self, top, bottom):
        for y in range(PS):
            t = y / PS
            row = bytes(int(top[k] + (bottom[k] - top[k]) * t)
                        for k in range(3)) * PS
            self.buf[y * PS * 3:(y + 1) * PS * 3] = row

    def _paint(self, x, y, c, alpha):
        i = (y * PS + x) * 3
        if alpha >= 1.0:
            self.buf[i:i + 3] = bytes(c)
        else:
            for k in range(3):
                self.buf[i + k] = int(self.buf[i + k] * (1 - alpha)
                                       + c[k] * alpha)

    def region(self, box, test, c, alpha=1.0):
        x0, y0, x1, y1 = (int(v * SS) for v in box)
        for y in range(max(0, y0), min(PS, y1 + 1)):
            fy = (y + 0.5) / SS
            for x in range(max(0, x0), min(PS, x1 + 1)):
                if test((x + 0.5) / SS, fy):
                    self._paint(x, y, c, alpha)

    def disc(self, cx, cy, rx, ry, c, alpha=1.0, rot=0.0):
        if rot == 0.0 and alpha >= 1.0:
            cb = bytes(c)
            for y in range(max(0, int((cy - ry) * SS)),
                           min(PS, int((cy + ry) * SS) + 1)):
                v = ((y + 0.5) / SS - cy) / ry
                if abs(v) >= 1.0:
                    continue
                half = rx * math.sqrt(1 - v * v) * SS
                x0 = max(0, int(cx * SS - half))
                x1 = min(PS, int(cx * SS + half) + 1)
                i = (y * PS + x0) * 3
                self.buf[i:i + (x1 - x0) * 3] = cb * (x1 - x0)
            return
        ca, sa = math.cos(rot), math.sin(rot)
        r = max(rx, ry)
        self.region((cx - r, cy - r, cx + r, cy + r),
                    lambda x, y: (((x - cx) * ca + (y - cy) * sa) / rx) ** 2
                    + ((-(x - cx) * sa + (y - cy) * ca) / ry) ** 2 <= 1.0,
                    c, alpha)

    def ring(self, cx, cy, rx, ry, width, c, alpha=1.0, rot=0.0,
             start=None, end=None):
        ca, sa = math.cos(rot), math.sin(rot)
        r = max(rx, ry) + width
        def test(x, y):
            u = ((x - cx) * ca + (y - cy) * sa) / rx
            v = (-(x - cx) * sa + (y - cy) * ca) / ry
            if abs(math.sqrt(u * u + v * v) - 1.0) * min(rx, ry) > width / 2:
                return False
            if start is not None and not (start <= math.atan2(v, u) <= end):
                return False
            return True
        self.region((cx - r, cy - r, cx + r, cy + r), test, c, alpha)

    def polygon(self, pts, c, alpha=1.0):
        n = len(pts)
        def test(x, y):
            inside = False
            j = n - 1
            for i in range(n):
                xi, yi = pts[i]
                xj, yj = pts[j]
                if (yi > y) != (yj > y) and \
                        x < (xj - xi) * (y - yi) / (yj - yi) + xi:
                    inside = not inside
                j = i
            return inside
        self.region((min(p[0] for p in pts), min(p[1] for p in pts),
                     max(p[0] for p in pts), max(p[1] for p in pts)),
                    test, c, alpha)

    def bar(self, p, q, width, c, alpha=1.0):
        dx, dy = q[0] - p[0], q[1] - p[1]
        ln2 = dx * dx + dy * dy or 1.0
        r = width / 2
        def test(x, y):
            t = max(0.0, min(1.0, ((x - p[0]) * dx + (y - p[1]) * dy) / ln2))
            return (p[0] + t * dx - x) ** 2 + (p[1] + t * dy - y) ** 2 <= r * r
        self.region((min(p[0], q[0]) - r, min(p[1], q[1]) - r,
                     max(p[0], q[0]) + r, max(p[1], q[1]) + r), test, c, alpha)

    def box(self, x0, y0, x1, y1, rad, c, alpha=1.0):
        def test(x, y):
            cx = min(max(x, x0 + rad), x1 - rad)
            cy = min(max(y, y0 + rad), y1 - rad)
            return (x - cx) ** 2 + (y - cy) ** 2 <= rad * rad
        self.region((x0, y0, x1, y1), test, c, alpha)

    def text(self, s, cx, cy, cell, c):
        width = len(s) * 6 * cell - cell
        x_start = cx - width / 2
        y_start = cy - 3.5 * cell
        for n, ch in enumerate(s):
            glyph = GLYPHS[ch]
            for row in range(7):
                for col in range(5):
                    if glyph[row][col] == "#":
                        x = x_start + (n * 6 + col) * cell
                        y = y_start + row * cell
                        self.box(x, y, x + cell + 1, y + cell + 1,
                                 cell * 0.12, c)

    def finish(self):
        out = bytearray(SIZE * SIZE * 3)
        for y in range(SIZE):
            for x in range(SIZE):
                o = (y * SIZE + x) * 3
                for k in range(3):
                    total = 0
                    for dy in range(SS):
                        base = ((y * SS + dy) * PS + x * SS) * 3 + k
                        total += self.buf[base] + self.buf[base + 3]
                    out[o + k] = total // 4
        return out


def star(p, cx, cy, r, c=CREAM):
    p.polygon([(cx, cy - r), (cx + r * 0.28, cy - r * 0.28),
               (cx + r, cy), (cx + r * 0.28, cy + r * 0.28),
               (cx, cy + r), (cx - r * 0.28, cy + r * 0.28),
               (cx - r, cy), (cx - r * 0.28, cy - r * 0.28)], c)


def steam(p, cx, cy, scale):
    pts = [(cx + math.sin(i / 40 * 5.0) * 13 * scale, cy - i / 40 * 92 * scale)
           for i in range(41)]
    for a, b in zip(pts, pts[1:]):
        p.bar(a, b, 10 * scale, WHITE, alpha=0.8)


def scene(p):
    p.backdrop(NAVY_L, NAVY)
    # background stars outside the patch
    seed = 7
    for _ in range(90):
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        x = seed % 1024
        seed = (seed * 1103515245 + 12345) % (2 ** 31)
        y = seed % 1024
        if math.hypot(x - 512, y - 452) > 428:
            p.disc(x, y, 3, 3, CREAM, alpha=0.75)
    star(p, 96, 120, 20)
    star(p, 930, 150, 16)
    star(p, 880, 900, 18)
    star(p, 120, 880, 14)

    # ================= PATCH =================
    p.disc(512, 466, 416, 416, INK, alpha=0.35)          # drop shadow
    p.disc(512, 452, 416, 416, CREAM)                    # embroidered edge
    p.disc(512, 452, 392, 392, ORANGE)
    p.disc(512, 452, 372, 372, PATCH)
    # stitch dashes around the rim
    for i in range(56):
        ang = i / 56 * 2 * math.pi
        x, y = 512 + math.cos(ang) * 404, 452 + math.sin(ang) * 404
        p.bar((x - math.sin(ang) * 11, y + math.cos(ang) * 11),
              (x + math.sin(ang) * 11, y - math.cos(ang) * 11), 6, NAVY)
    # inner stars
    for x, y, r in ((250, 250, 13), (330, 168, 10), (700, 150, 12),
                    (806, 330, 11), (214, 430, 10), (820, 520, 9)):
        star(p, x, y, r)
    for x, y in ((292, 330), (640, 210), (760, 440), (268, 560), (596, 140)):
        p.disc(x, y, 5, 5, CREAM, alpha=0.85)

    # crescent moon, upper right inside the patch
    p.disc(706, 274, 58, 58, AMBER)
    p.disc(738, 254, 50, 50, PATCH)
    p.disc(678, 300, 10, 10, ORANGE, alpha=0.5)
    # small ringed planet, upper left
    p.disc(286, 214, 40, 40, TEAL)
    p.disc(272, 200, 13, 10, TEAL_D, alpha=0.7)
    p.ring(286, 214, 68, 20, 11, ORANGE, rot=-0.32)

    # orbit swoosh behind the robot
    p.ring(512, 452, 348, 348, 10, ORANGE, alpha=0.9,
           start=math.pi * 0.08, end=math.pi * 0.72)
    p.ring(512, 452, 348, 348, 10, TEAL, alpha=0.9,
           start=-math.pi * 0.92, end=-math.pi * 0.28)
    p.disc(512 + 348 * math.cos(0.08 * math.pi),
           452 + 348 * math.sin(0.08 * math.pi), 15, 15, AMBER)

    p.text("EST. 03:00", 548, 140, 6, CREAM)

    # ================= ROBOT OPERATOR =================
    # shoulders / flight jacket
    p.polygon([(330, 788), (694, 788), (646, 614), (378, 614)], TEAL_D)
    p.polygon([(330, 788), (470, 788), (452, 614), (378, 614)], TEAL)
    p.bar((512, 640), (512, 788), 12, NAVY)              # zipper
    p.polygon([(452, 614), (512, 690), (572, 614), (540, 600),
               (512, 636), (484, 600)], ORANGE)         # collar
    # chest patch + status lights
    p.box(386, 690, 462, 744, 10, NAVY)
    star(p, 424, 717, 19, AMBER)
    for i, c in enumerate((GREEN, AMBER, RED)):
        p.disc(566 + i * 40, 712, 13, 13, c)
        p.disc(562 + i * 40, 708, 4, 4, WHITE, alpha=0.8)
    # neck
    p.box(472, 566, 552, 632, 14, STEEL_D)
    for i in range(3):
        p.bar((478, 584 + i * 16), (546, 584 + i * 16), 7, STEEL)

    # headlamp beam (behind head, toward the moon)
    p.polygon([(556, 282), (676, 238), (688, 318)], AMBER, alpha=0.13)

    # head shell
    p.box(356, 262, 668, 584, 96, STEEL)
    p.box(356, 262, 500, 584, 96, WHITE, alpha=0.35)
    p.box(356, 500, 668, 584, 60, STEEL_D, alpha=0.55)   # jaw shading
    # face screen
    p.box(398, 330, 626, 532, 64, SCREEN)
    p.box(398, 330, 626, 396, 64, TEAL, alpha=0.18)
    # glowing eyes, heavy night-shift lids
    for cx in (466, 558):
        p.disc(cx, 428, 34, 38, AMBER)
        p.disc(cx, 428, 34, 38, AMBER, alpha=0.35)
        p.disc(cx - 10, 414, 10, 12, WHITE)
        p.box(cx - 40, 382, cx + 40, 416, 16, SCREEN)    # drooping lid
        p.bar((cx - 38, 418), (cx + 38, 412), 9, TEAL)
    # under-eye glow bags
    p.ring(466, 466, 30, 18, 6, TEAL, alpha=0.8,
           start=0.1 * math.pi, end=0.9 * math.pi)
    p.ring(558, 466, 30, 18, 6, TEAL, alpha=0.8,
           start=0.1 * math.pi, end=0.9 * math.pi)
    # speaker-grille mouth, small flat yawn line
    for i in range(4):
        p.bar((478 + i * 24, 492), (478 + i * 24, 516), 10, TEAL)
    # cheek bolts
    for cx in (382, 642):
        p.disc(cx, 540, 13, 13, STEEL_D)
        p.bar((cx - 8, 540), (cx + 8, 540), 5, NAVY)

    # headset: band over the top, big orange ear cups, mic boom
    p.ring(512, 420, 176, 196, 30, NAVY,
           start=-math.pi * 0.98, end=-math.pi * 0.02)
    p.ring(512, 420, 176, 196, 12, ORANGE,
           start=-math.pi * 0.90, end=-math.pi * 0.10)
    for cx in (340, 684):
        p.box(cx - 42, 402, cx + 42, 522, 34, ORANGE)
        p.box(cx - 42, 402, cx + 42, 452, 34, ORANGE_D, alpha=0.6)
        p.disc(cx, 462, 22, 26, NAVY)
        p.disc(cx, 462, 10, 12, AMBER)
    # mic boom from right cup to the mouth, with foam tip
    p.bar((684, 516), (614, 560), 15, NAVY)
    p.bar((614, 560), (566, 540), 15, NAVY)
    p.disc(556, 536, 20, 17, INK)
    p.disc(550, 530, 6, 5, STEEL)

    # headlamp strapped on the forehead
    p.bar((430, 300), (594, 300), 26, ORANGE_D)
    p.disc(512, 300, 46, 46, NAVY)
    p.disc(512, 300, 36, 36, AMBER)
    p.disc(512, 300, 20, 20, WHITE)
    p.disc(512, 300, 64, 64, AMBER, alpha=0.18)
    # antenna with beacon, poking past the headset band
    p.bar((404, 286), (356, 196), 11, STEEL_D)
    p.disc(352, 188, 17, 17, RED)
    p.disc(352, 188, 30, 30, RED, alpha=0.22)
    p.disc(346, 182, 6, 6, WHITE, alpha=0.85)

    # left arm raised in a tired wave / salute
    p.bar((382, 648), (268, 556), 66, TEAL_D)
    p.disc(256, 540, 40, 40, STEEL)
    for dx, dy in ((-34, -44), (-10, -56), (16, -52), (38, -34)):
        p.bar((256, 528), (256 + dx, 528 + dy), 19, STEEL)
    # right arm holding a steaming mug
    p.bar((646, 656), (756, 700), 66, TEAL_D)
    p.box(716, 664, 826, 776, 18, RED)                   # mug
    p.box(716, 664, 756, 776, 18, (178, 56, 44))
    p.ring(842, 720, 34, 40, 20, RED)
    p.disc(771, 664, 55, 15, CREAM)
    p.disc(771, 664, 44, 11, (96, 56, 34))
    star(p, 771, 722, 24, CREAM)
    p.disc(724, 700, 30, 34, STEEL)                      # gripping hand
    for i in range(3):
        p.bar((706, 682 + i * 20), (740, 682 + i * 20), 13, STEEL_D)
    steam(p, 756, 646, 0.9)

    # terminal chip, lower left inside the patch
    p.box(196, 640, 330, 736, 16, SCREEN)
    p.box(196, 640, 330, 668, 14, TEAL_D)
    for i, c in enumerate((RED, AMBER, GREEN)):
        p.disc(222 + i * 28, 654, 8, 8, c)
    p.text(">_", 252, 706, 7, GREEN)
    p.bar((292, 700), (316, 700), 8, GREEN)

    # ================= BANNER =================
    p.polygon([(96, 838), (196, 806), (196, 928), (96, 958),
               (140, 898)], ORANGE_D)                    # left fold
    p.polygon([(928, 838), (828, 806), (828, 928), (928, 958),
               (884, 898)], ORANGE_D)                    # right fold
    p.box(168, 792, 856, 940, 26, ORANGE)
    p.box(168, 792, 856, 838, 26, AMBER, alpha=0.55)
    p.box(186, 808, 838, 924, 18, ORANGE)
    for i in range(22):                                  # banner stitching
        x = 204 + i * 30
        p.bar((x, 814), (x + 15, 814), 5, CREAM, alpha=0.9)
        p.bar((x, 926), (x + 15, 926), 5, CREAM, alpha=0.9)
    p.text("NIGHT SHIFT", 512, 846, 10, WHITE)
    p.text("OPERATOR", 512, 908, 6, NAVY)


def write_png(path, rgb):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + \
            struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else (
        "/output/entry.png" if os.path.isdir("/output") else "entry.png")
    p = Painter()
    scene(p)
    n = write_png(out, p.finish())
    print(f"wrote {out} {SIZE}x{SIZE} {n} bytes")


if __name__ == "__main__":
    main()
