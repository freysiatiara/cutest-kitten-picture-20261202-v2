#!/usr/bin/env python3
"""Cutest Kitten Picture Showdown -- entry program.

Draws one 768x768 PNG of an orange kitten playing with a red ball of
yarn while a little yellow butterfly hovers nearby, and writes it to
/output/entry.png.

Pure standard library only: the rasterizer and the PNG encoder below
are written from scratch (zlib for compression, struct for the PNG
chunks). No network, no external files, no randomness -- the output
is byte-identical on every run.
"""

import binascii
import math
import os
import struct
import zlib

W = 768
H = 768
OUT = os.environ.get("ENTRY_PNG", "/output/entry.png")

# ---------------------------------------------------------------- palette
PEACH_TOP = (247, 203, 138)
PEACH_BOTTOM = (238, 176, 106)
FLOOR = (201, 138, 75)
FLOOR_LINE = (168, 108, 52)
FUR = (240, 154, 69)
FUR_DARK = (232, 137, 58)
FUR_STRIPE = (217, 122, 40)
CREAM = (255, 244, 222)
BELLY = (251, 224, 176)
RIM = (110, 63, 28)
IRIS_EDGE = (221, 138, 23)
IRIS_CORE = (249, 206, 78)
PUPIL = (36, 20, 7)
NOSE = (232, 87, 111)
BLUSH = (242, 140, 140)
WHISKER = (138, 90, 43)
YARN = (226, 59, 59)
YARN_DARK = (176, 42, 42)
WING = (246, 185, 29)
WING_EDGE = (224, 138, 30)


def _lerp(a, b, t):
    return int(a + (b - a) * t + 0.5)


def _mix(c1, c2, t):
    return (_lerp(c1[0], c2[0], t), _lerp(c1[1], c2[1], t),
            _lerp(c1[2], c2[2], t))


# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def set(self, x, y, color, alpha=1.0):
        if x < 0 or y < 0 or x >= self.w or y >= self.h:
            return
        i = (y * self.w + x) * 3
        if alpha >= 1.0:
            self.px[i] = color[0]
            self.px[i + 1] = color[1]
            self.px[i + 2] = color[2]
        else:
            inv = 1.0 - alpha
            self.px[i] = int(color[0] * alpha + self.px[i] * inv + 0.5)
            self.px[i + 1] = int(color[1] * alpha + self.px[i + 1] * inv + 0.5)
            self.px[i + 2] = int(color[2] * alpha + self.px[i + 2] * inv + 0.5)

    def hline(self, x0, x1, y, color, alpha=1.0):
        if y < 0 or y >= self.h:
            return
        x0 = max(0, x0)
        x1 = min(self.w - 1, x1)
        if x1 < x0:
            return
        if alpha >= 1.0:
            row = bytes(color) * (x1 - x0 + 1)
            i = (y * self.w + x0) * 3
            self.px[i:i + len(row)] = row
        else:
            for x in range(x0, x1 + 1):
                self.set(x, y, color, alpha)

    def disc(self, cx, cy, r, color, alpha=1.0):
        r = int(r)
        for dy in range(-r, r + 1):
            dx = int(math.sqrt(max(0, r * r - dy * dy)))
            self.hline(cx - dx, cx + dx, cy + dy, color, alpha)

    def ring(self, cx, cy, r0, r1, color, alpha=1.0):
        """Filled annulus between radii r0 and r1."""
        r1 = int(r1)
        r0 = int(r0)
        for dy in range(-r1, r1 + 1):
            outer = int(math.sqrt(max(0, r1 * r1 - dy * dy)))
            inner = int(math.sqrt(max(0, r0 * r0 - dy * dy))) if abs(dy) <= r0 else -1
            if inner >= 0:
                self.hline(cx - outer, cx - inner - 1, cy + dy, color, alpha)
                self.hline(cx + inner + 1, cx + outer, cy + dy, color, alpha)
            else:
                self.hline(cx - outer, cx + outer, cy + dy, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        for dy in range(-int(ry), int(ry) + 1):
            t = 1.0 - (dy * dy) / float(ry * ry)
            if t < 0:
                continue
            dx = int(rx * math.sqrt(t))
            self.hline(cx - dx, cx + dx, cy + dy, color, alpha)

    def polygon(self, points, color, alpha=1.0):
        """Scanline fill of a simple polygon (even-odd)."""
        if len(points) < 3:
            return
        ys = [p[1] for p in points]
        y0, y1 = max(0, min(ys)), min(self.h - 1, max(ys))
        n = len(points)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x1, y1p = points[i]
                x2, y2p = points[(i + 1) % n]
                if (y1p <= y < y2p) or (y2p <= y < y1p):
                    t = (y - y1p) / float(y2p - y1p)
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.hline(int(math.ceil(xs[k])), int(math.floor(xs[k + 1])),
                           y, color, alpha)

    def rotated_ellipse(self, cx, cy, rx, ry, angle_deg, color, alpha=1.0):
        a = math.radians(angle_deg)
        ca, sa = math.cos(a), math.sin(a)
        pts = []
        for i in range(48):
            t = 2.0 * math.pi * i / 48.0
            ex = rx * math.cos(t)
            ey = ry * math.sin(t)
            pts.append((int(cx + ex * ca - ey * sa), int(cy + ex * sa + ey * ca)))
        self.polygon(pts, color, alpha)

    def thick_line(self, x0, y0, x1, y1, width, color, alpha=1.0):
        length = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(length))
        r = max(1, width // 2)
        for i in range(steps + 1):
            t = i / float(steps)
            x = int(x0 + (x1 - x0) * t)
            y = int(y0 + (y1 - y0) * t)
            self.disc(x, y, r, color, alpha)

    def polyline(self, points, width, color, alpha=1.0):
        for i in range(len(points) - 1):
            self.thick_line(points[i][0], points[i][1],
                            points[i + 1][0], points[i + 1][1],
                            width, color, alpha)

    def bezier(self, p0, p1, p2, width, color, alpha=1.0, steps=48):
        pts = []
        for i in range(steps + 1):
            t = i / float(steps)
            u = 1.0 - t
            x = int(u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0])
            y = int(u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1])
            pts.append((x, y))
        self.polyline(pts, width, color, alpha)


# ---------------------------------------------------------------- scene
def draw_background(cv):
    for y in range(H):
        t = y / float(H - 1)
        c = _mix(PEACH_TOP, PEACH_BOTTOM, t)
        row = bytes(c) * W
        i = y * W * 3
        cv.px[i:i + len(row)] = row
    # soft bokeh circles, fixed positions
    bokeh = [
        (90, 130, 52, 0.16), (660, 110, 44, 0.13), (700, 330, 58, 0.12),
        (70, 420, 46, 0.14), (120, 560, 34, 0.12), (640, 500, 40, 0.11),
        (560, 60, 30, 0.14), (300, 80, 36, 0.10), (30, 230, 40, 0.10),
        (730, 210, 30, 0.12), (210, 640, 26, 0.10),
    ]
    for (x, y, r, a) in bokeh:
        cv.disc(x, y, r, (255, 228, 178), a)


def draw_floor(cv):
    for y in range(596, H):
        cv.hline(0, W - 1, y, FLOOR)
    cv.hline(0, W - 1, 596, (226, 166, 96))
    cv.hline(0, W - 1, 597, (226, 166, 96))
    for y in (640, 684, 728):
        cv.hline(0, W - 1, y, FLOOR_LINE)
        cv.hline(0, W - 1, y + 1, FLOOR_LINE)
    for x in (150, 420, 640):
        for y in range(598, H):
            cv.set(x, y, FLOOR_LINE, 0.35)
    # soft shadow under the kitten
    cv.ellipse(384, 736, 215, 22, (90, 50, 20), 0.20)


def draw_butterfly(cv):
    bx, by = 168, 548
    # wings: orange rim, golden centre, mirrored left/right
    for s in (-1, 1):
        cv.rotated_ellipse(bx + s * 22, by - 20, 34, 22, -28 * s,
                           WING_EDGE)
        cv.rotated_ellipse(bx + s * 22, by - 20, 28, 17, -28 * s, WING)
        cv.rotated_ellipse(bx + s * 20, by + 18, 25, 16, -14 * s,
                           WING_EDGE)
        cv.rotated_ellipse(bx + s * 20, by + 18, 20, 12, -14 * s, WING)
        cv.disc(bx + s * 24, by - 22, 5, (217, 122, 30))
    # body + antennae
    cv.ellipse(bx, by, 6, 17, (74, 46, 20))
    cv.thick_line(bx - 3, by - 14, bx - 13, by - 34, 2, (74, 46, 20))
    cv.thick_line(bx + 3, by - 14, bx + 13, by - 34, 2, (74, 46, 20))
    cv.disc(bx - 13, by - 34, 3, (74, 46, 20))
    cv.disc(bx + 13, by - 34, 3, (74, 46, 20))


def draw_yarn(cv):
    # loose string first, so the ball and paw sit on top of its ends
    cv.bezier((602, 684), (545, 722), (508, 694), 3, YARN_DARK)
    cx, cy, r = 642, 668, 46
    cv.disc(cx, cy, r, YARN)
    # wrapped-thread arcs: concentric rings + crossing chords
    cv.ring(cx, cy, 36, 39, YARN_DARK, 0.85)
    cv.ring(cx, cy, 24, 27, YARN_DARK, 0.85)
    cv.ring(cx, cy, 12, 15, YARN_DARK, 0.85)
    cv.thick_line(cx - 38, cy - 26, cx + 38, cy + 26, 3, YARN_DARK, 0.7)
    cv.thick_line(cx - 38, cy + 26, cx + 38, cy - 26, 3, YARN_DARK, 0.7)
    cv.ellipse(cx - 16, cy - 18, 14, 9, (255, 120, 120), 0.35)


def draw_body(cv):
    cv.ellipse(384, 642, 168, 92, FUR)
    cv.ellipse(384, 656, 118, 66, BELLY)
    # front paws with toe lines
    for px in (318, 450):
        cv.ellipse(px, 692, 52, 26, CREAM)
        cv.thick_line(px - 12, 682, px - 12, 700, 2, (201, 138, 75))
        cv.thick_line(px + 12, 682, px + 12, 700, 2, (201, 138, 75))


def draw_ears(cv):
    for s in (-1, 1):
        apex = (384 + s * 106, 92)
        base_l = (384 + s * 176, 205)
        base_r = (384 + s * 46, 190)
        cv.polygon([apex, base_l, base_r], FUR)
        inner_apex = (384 + s * 102, 130)
        inner_l = (384 + s * 144, 198)
        inner_r = (384 + s * 69, 190)
        cv.polygon([inner_apex, inner_l, inner_r], (244, 150, 170))


def draw_head(cv):
    cx, cy = 384, 332
    # fluffy rim: a ring of deterministic tufts, then the main disc
    for i in range(72):
        ang = 2.0 * math.pi * i / 72.0
        tr = 12 + 5 * math.sin(i * 2.7) + 3 * math.sin(i * 1.3)
        tx = int(cx + 204 * math.cos(ang))
        ty = int(cy + 204 * math.sin(ang))
        cv.disc(tx, ty, int(tr), FUR_DARK)
    cv.disc(cx, cy, 206, FUR)
    # forehead tabby stripes
    for j, (sx, tilt) in enumerate(
            ((-54, -14), (-22, -5), (22, 5), (54, 14))):
        x = cx + sx
        cv.thick_line(x - tilt, 208, x + tilt, 246, 13, FUR_STRIPE, 0.85)
    # eyes: dark rim, golden iris, dark pupil, twin highlights
    for ex in (302, 466):
        ey = 325
        cv.disc(ex, ey, 60, RIM)
        for rr in range(50, 0, -1):
            t = rr / 50.0
            cv.disc(ex, ey, rr, _mix(IRIS_CORE, IRIS_EDGE, t))
        cv.disc(ex, ey, 25, PUPIL)
        cv.disc(ex - 14, ey - 16, 11, (255, 255, 255))
        cv.disc(ex + 12, ey + 12, 5, (255, 255, 255))
    # muzzle, nose, mouth
    cv.ellipse(cx, 442, 128, 76, CREAM)
    cv.polygon([(370, 402), (398, 402), (384, 424)], NOSE)
    cv.disc(378, 408, 3, (255, 150, 170), 0.8)
    cv.polyline([(384, 424), (372, 436), (360, 432)], 3, RIM)
    cv.polyline([(384, 424), (396, 436), (408, 432)], 3, RIM)
    # blush cheeks
    cv.ellipse(252, 448, 32, 18, BLUSH, 0.5)
    cv.ellipse(516, 448, 32, 18, BLUSH, 0.5)
    # whiskers
    for s in (-1, 1):
        base = 384 + s * 108
        tip = 384 + s * 196
        cv.thick_line(base, 430, tip, 415, 2, WHISKER, 0.85)
        cv.thick_line(base, 448, tip, 448, 2, WHISKER, 0.85)
        cv.thick_line(base, 466, tip, 482, 2, WHISKER, 0.85)


def draw_sparkles(cv):
    for (x, y, s) in ((600, 180, 9), (150, 300, 7), (648, 420, 8),
                      (108, 648, 7), (560, 96, 6)):
        cv.thick_line(x - s, y, x + s, y, 2, (255, 233, 168), 0.9)
        cv.thick_line(x, y - s, x, y + s, 2, (255, 233, 168), 0.9)
        cv.disc(x, y, 3, (255, 244, 200))


# ---------------------------------------------------------------- PNG
def _chunk(kind, data):
    out = struct.pack(">I", len(data)) + kind + data
    out += struct.pack(">I", binascii.crc32(kind + data) & 0xFFFFFFFF)
    return out


def encode_png(cv):
    raw = bytearray()
    stride = cv.w * 3
    for y in range(cv.h):
        raw.append(0)  # filter: none
        raw += cv.px[y * stride:(y + 1) * stride]
    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n"
    png += _chunk(b"IHDR", ihdr)
    png += _chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += _chunk(b"IEND", b"")
    return png


def validate_output(path):
    """Post-write guard: the PNG must exist, be < 1 MiB, be 768x768,
    and carry a valid PNG signature + IHDR. Raises ValueError on failure."""
    if not os.path.isfile(path):
        raise ValueError("output missing: %s" % path)
    size = os.path.getsize(path)
    if size <= 0 or size >= 1024 * 1024:
        raise ValueError("output size out of range: %d bytes" % size)
    with open(path, "rb") as f:
        head = f.read(33)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("output is not a valid PNG (bad signature)")
    if len(head) < 33 or head[12:16] != b"IHDR":
        raise ValueError("output is not a valid PNG (missing IHDR)")
    w, h = struct.unpack(">II", head[16:24])
    if (w, h) != (W, H):
        raise ValueError("output dimensions %dx%d, expected %dx%d"
                         % (w, h, W, H))


def main():
    cv = Canvas(W, H)
    draw_background(cv)
    draw_floor(cv)
    draw_butterfly(cv)
    draw_body(cv)
    draw_ears(cv)
    draw_head(cv)
    draw_yarn(cv)
    draw_sparkles(cv)
    data = encode_png(cv)
    parent = os.path.dirname(OUT)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(OUT, "wb") as f:
        f.write(data)
    os.chmod(OUT, 0o644)
    validate_output(OUT)


if __name__ == "__main__":
    main()
