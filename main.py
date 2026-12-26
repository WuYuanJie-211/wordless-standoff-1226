#!/usr/bin/env python3
"""Wordless standoff: a robot vacuum faces one stubborn sock at high noon.

Pure standard library. Drawn at 2x on an own raster canvas, box-downsampled
to 1024x1024 and PNG-encoded with zlib/struct. No text anywhere in the art.
"""
import math
import os
import random
import struct
import zlib

S = 2                 # supersample factor
W = 1024 * S
H = 1024 * S
rng = random.Random(1226)


def C(hexstr, a=255):
    h = hexstr.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def span(self, y, x0, x1, col):
        """Fill horizontal span in device pixels."""
        if y < 0 or y >= H:
            return
        x0 = max(0, int(x0)); x1 = min(W - 1, int(x1))
        if x1 < x0:
            return
        r, g, b, a = col
        base = y * W * 3
        if a >= 255:
            self.px[base + x0 * 3: base + (x1 + 1) * 3] = bytes((r, g, b)) * (x1 - x0 + 1)
        else:
            ia = 255 - a
            px = self.px
            for x in range(x0, x1 + 1):
                i = base + x * 3
                px[i] = (r * a + px[i] * ia) // 255
                px[i + 1] = (g * a + px[i + 1] * ia) // 255
                px[i + 2] = (b * a + px[i + 2] * ia) // 255

    # ---- primitives, coordinates in 1024 design space ----
    def rect(self, x, y, w, h, col):
        for yy in range(int(y * S), int((y + h) * S)):
            self.span(yy, x * S, (x + w) * S - 1, col)

    def ellipse(self, cx, cy, rx, ry, col):
        y0 = int((cy - ry) * S); y1 = int((cy + ry) * S)
        for yy in range(y0, y1 + 1):
            dy = (yy / S - cy) / ry
            if abs(dy) >= 1:
                continue
            dx = rx * math.sqrt(1 - dy * dy)
            self.span(yy, (cx - dx) * S, (cx + dx) * S, col)

    def circle(self, cx, cy, r, col):
        self.ellipse(cx, cy, r, r, col)

    def poly(self, pts, col):
        ys = [p[1] for p in pts]
        y0 = int(min(ys) * S); y1 = int(max(ys) * S)
        n = len(pts)
        for yy in range(y0, y1 + 1):
            y = yy / S
            xs = []
            for i in range(n):
                x1, yy1 = pts[i]; x2, yy2 = pts[(i + 1) % n]
                if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                    xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, xs[i] * S, xs[i + 1] * S, col)

    def line(self, x1, y1, x2, y2, w, col):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(2, int(dist / max(1.0, w * 0.35)))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, col)

    def polyline(self, pts, w, col):
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], w, col)

    def rrect(self, x, y, w, h, rad, col):
        self.rect(x + rad, y, w - 2 * rad, h, col)
        self.rect(x, y + rad, w, h - 2 * rad, col)
        for cx, cy in ((x + rad, y + rad), (x + w - rad, y + rad),
                       (x + rad, y + h - rad), (x + w - rad, y + h - rad)):
            self.circle(cx, cy, rad, col)

    def arc(self, cx, cy, rx, ry, a0, a1, w, col):
        steps = max(8, int(abs(a1 - a0) * max(rx, ry) / max(1.0, w * 0.4)))
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            self.circle(cx + rx * math.cos(a), cy + ry * math.sin(a), w / 2, col)

    def ring(self, cx, cy, rx, ry, w, col):
        self.arc(cx, cy, rx, ry, 0, math.tau, w, col)

    def grad_rows(self, y0, y1, top, bot, x0=0, x1=1024):
        for yy in range(int(y0 * S), int(y1 * S)):
            t = (yy / S - y0) / max(1.0, (y1 - y0))
            col = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)) + (255,)
            self.span(yy, x0 * S, x1 * S - 1, col)


# palette
INK = C('#2b1a12')
CREAM = C('#fff3d6')
WHITE = C('#ffffff')


def star(cv, cx, cy, r, col):
    pts = []
    for i in range(8):
        ang = i * math.pi / 4 - math.pi / 2
        rad = r if i % 2 == 0 else r * 0.32
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    cv.poly(pts, col)


def dust_puff(cv, cx, cy, r, col):
    for dx, dy, rr in ((0, 0, 1.0), (-0.7, 0.25, 0.65), (0.7, 0.2, 0.7),
                       (-0.35, -0.45, 0.6), (0.4, -0.4, 0.55)):
        cv.circle(cx + dx * r, cy + dy * r, rr * r, col)


def sweat(cv, cx, cy, r):
    cv.poly([(cx, cy - r * 1.5), (cx - r * 0.8, cy + r * 0.5),
             (cx + r * 0.8, cy + r * 0.5)], C('#57c8f0'))
    cv.circle(cx, cy + r * 0.45, r * 0.82, C('#57c8f0'))
    cv.circle(cx - r * 0.3, cy + r * 0.2, r * 0.28, C('#d8f4ff'))


def draw_room(cv):
    # wall + floor
    cv.grad_rows(0, 560, C('#ffe9c4'), C('#ffd9a8'))
    cv.grad_rows(545, 1024, C('#c9854e'), C('#9a5a2e'))
    # floor planks in perspective
    for i in range(9):
        y = 560 + i * i * 6.2 + i * 22
        if y > 1024:
            break
        cv.line(0, y, 1024, y, 4, C('#7c4522', 150))
    for i in range(-6, 14):
        cv.line(512 + i * 70, 560, 512 + i * 175, 1024, 4, C('#7c4522', 110))
    # plank sheen
    cv.poly([(0, 1024), (330, 560), (560, 560), (430, 1024)], C('#ffffff', 26))
    # skirting
    cv.rect(0, 532, 1024, 26, C('#fff7e6'))
    cv.rect(0, 532, 1024, 5, C('#e8c99a'))

    # ---- big window, high-noon sun between the rivals ----
    cv.rrect(322, 34, 380, 420, 18, C('#8a5a33'))
    cv.rrect(340, 52, 344, 384, 12, C('#bfe8ff'))
    cv.grad_rows(52, 436, C('#a5dcff'), C('#fff0b8'), 340, 684)
    # distant mesas (western joke) inside window
    cv.poly([(340, 436), (340, 350), (420, 350), (445, 380), (520, 380),
             (545, 436)], C('#e08a52', 200))
    cv.poly([(520, 436), (575, 360), (650, 360), (684, 395), (684, 436)],
            C('#c96f3e', 200))
    # sun + rays
    for i in range(12):
        a = i * math.pi / 6 + 0.26
        cv.line(512 + 78 * math.cos(a), 205 + 78 * math.sin(a),
                512 + 128 * math.cos(a), 205 + 128 * math.sin(a),
                13, C('#ffb52e'))
    cv.circle(512, 205, 72, C('#ffd23e'))
    cv.circle(512, 205, 72, C('#ffb52e', 0))  # no-op keeps layer order clear
    cv.ring(512, 205, 72, 72, 7, C('#f59a1d'))
    cv.circle(488, 182, 20, C('#ffe98a'))
    # window cross bars
    cv.rect(503, 52, 18, 384, C('#8a5a33'))
    cv.rect(340, 238, 344, 16, C('#8a5a33'))
    cv.rect(322, 440, 380, 20, C('#a06a3a'))
    # curtains
    for side, x in ((0, 292), (1, 690)):
        cv.poly([(x, 20), (x + 62, 20), (x + 44, 300), (x + 58, 470),
                 (x + 6, 470), (x - 4, 240)], C('#c93b3b'))
        for k in range(3):
            cv.line(x + 14 + k * 16, 30, x + 12 + k * 15, 455, 6, C('#9e2626', 170))
        cv.ellipse(x + 30, 468, 34, 14, C('#a82e2e'))
    cv.rect(282, 12, 460, 14, C('#6e4525'))
    cv.circle(282, 19, 13, C('#f2b544')); cv.circle(742, 19, 13, C('#f2b544'))

    # picture frames (abstract, wordless)
    cv.rrect(52, 70, 150, 118, 8, C('#7a4a26'))
    cv.rrect(64, 82, 126, 94, 5, C('#ffe3ae'))
    cv.circle(102, 116, 22, C('#ffb52e'))
    cv.poly([(64, 176), (118, 122), (156, 156), (178, 138), (190, 176)], C('#5da85f'))
    cv.rrect(818, 64, 154, 122, 8, C('#7a4a26'))
    cv.rrect(830, 76, 130, 98, 5, C('#cdeffd'))
    cv.ellipse(895, 122, 42, 26, C('#ff8a5c'))
    cv.circle(895, 122, 14, C('#fff3d6'))
    cv.line(842, 158, 948, 158, 7, C('#3e7ea6'))

    # bookshelf left
    cv.rrect(18, 238, 168, 300, 8, C('#8a5a33'))
    cv.rrect(30, 250, 144, 276, 5, C('#6e4525'))
    book_cols = ['#a85a52', '#5d7d7a', '#c2a05e', '#5d6f96', '#7d9164',
                 '#84708f', '#b57a63', '#5d7d7a', '#a85a52', '#c2a05e']
    for shelf in range(3):
        sy = 262 + shelf * 90
        x = 40
        for j in range(7):
            bw = 15 + (j * 7 + shelf * 3) % 8
            bh = 58 + (j * 11 + shelf * 5) % 16
            cv.rrect(x, sy + 74 - bh, bw, bh, 3, C(book_cols[(j + shelf * 3) % 10]))
            cv.rect(x + 3, sy + 74 - bh + 8, bw - 6, 5, C('#ffffff', 120))
            x += bw + 4
        cv.rect(30, sy + 74, 144, 10, C('#8a5a33'))

    # floor lamp right
    cv.line(928, 330, 928, 548, 10, C('#5a4632'))
    cv.ellipse(928, 552, 46, 12, C('#5a4632'))
    cv.poly([(876, 330), (980, 330), (952, 232), (904, 232)], C('#d9b878'))
    cv.poly([(876, 330), (980, 330), (972, 306), (884, 306)], C('#bd9250'))
    cv.circle(928, 300, 58, C('#ffe9a8', 40))

    # sofa back edges peeking at sides (dimmed so the rivals pop)
    cv.rrect(-30, 452, 210, 110, 30, C('#33566e'))
    cv.rrect(-30, 452, 210, 34, 16, C('#476b82'))
    cv.rrect(850, 452, 210, 110, 30, C('#33566e'))
    cv.rrect(850, 452, 210, 34, 16, C('#476b82'))
    cv.line(86, 492, 86, 556, 6, C('#274455'))
    cv.line(946, 492, 946, 556, 6, C('#274455'))
    cv.rrect(-6, 500, 66, 52, 12, C('#c2a05e'))
    cv.rrect(964, 500, 66, 52, 12, C('#b57a63'))

    # cactus houseplant (western silhouette) on the left windowsill
    cv.poly([(360, 452), (412, 452), (402, 402), (370, 402)], C('#c95f36'))
    cv.rect(364, 394, 44, 14, C('#a84a28'))
    cv.rrect(376, 300, 22, 100, 11, C('#3f9e4d'))
    cv.rrect(348, 326, 16, 44, 8, C('#3f9e4d'))
    cv.rrect(348, 354, 36, 15, 7, C('#3f9e4d'))
    cv.rrect(410, 316, 16, 50, 8, C('#359544'))
    cv.rrect(390, 350, 36, 15, 7, C('#359544'))
    for dx, dy in ((387, 318), (387, 346), (387, 374), (356, 340), (418, 332)):
        cv.circle(dx, dy, 3, C('#d8ffd8'))
    cv.circle(387, 294, 10, C('#ff6b9d'))
    cv.circle(387, 294, 4, C('#ffd23e'))


def draw_rug(cv):
    # huge rug = the duel street
    cv.poly([(96, 600), (928, 600), (1010, 972), (14, 972)], C('#8f2f26'))
    cv.poly([(118, 618), (906, 618), (982, 950), (42, 950)], C('#c94f38'))
    cv.poly([(158, 644), (866, 644), (928, 922), (96, 922)], C('#e0684a'))
    # cream border diamonds
    for i in range(11):
        x = 150 + i * 72
        for y, sc in ((632, 1.0), (936, 1.25)):
            cv.poly([(x, y - 13 * sc), (x + 17 * sc, y), (x, y + 13 * sc),
                     (x - 17 * sc, y)], C('#ffe9c4'))
    for i in range(4):
        y = 690 + i * 68
        for x in (128, 896):
            cv.poly([(x, y - 15), (x + 15, y), (x, y + 15), (x - 15, y)], C('#ffe9c4'))
    # plain worn-pale centre: no medallion pattern behind the standoff zone
    cv.ellipse(512, 800, 190, 76, C('#f2a65a', 65))
    # fringe
    for i in range(26):
        x = 40 + i * 38
        cv.line(x, 968, x - 8 + (i % 3) * 7, 1006, 7, C('#ffe9c4'))
        cv.line(x, 602, x - 5 + (i % 3) * 5, 574, 6, C('#ffe9c4', 200))
    # hard, long high-noon shadows raking toward camera
    cv.poly([(110, 836), (440, 806), (560, 1024), (190, 1024)], C('#4a1c10', 118))
    cv.poly([(580, 866), (870, 836), (985, 1024), (680, 1024)], C('#4a1c10', 118))


def draw_vacuum(cv):
    cx, cy = 228, 728          # shifted left: clean gap before the sock toe
    # sucked-clean stripe behind it
    cv.poly([(0, 838), (150, 806), (190, 852), (30, 900)], C('#ffffff', 55))
    # contact shadow
    cv.ellipse(cx + 16, cy + 118, 228, 46, C('#4a1e12', 110))
    cv.ellipse(cx + 16, cy + 112, 196, 36, C('#4a1e12', 90))

    # wheels hinted under body
    cv.ellipse(134, cy + 104, 34, 20, C('#263238'))
    cv.ellipse(338, cy + 104, 34, 20, C('#263238'))
    cv.ellipse(134, cy + 100, 16, 9, C('#546e7a'))
    cv.ellipse(338, cy + 100, 16, 9, C('#546e7a'))

    # main disc body, 3/4 view: dark bumper band + glossy teal top
    cv.ellipse(cx, cy + 34, 216, 104, INK)                    # outline base
    cv.ellipse(cx, cy + 30, 210, 100, C('#37474f'))           # bumper
    cv.ellipse(cx, cy + 6, 210, 102, INK)
    cv.ellipse(cx, cy + 2, 204, 97, C('#12a5a5'))            # teal shell
    cv.ellipse(cx - 6, cy - 14, 178, 80, C('#1cc2c2'))
    cv.ellipse(cx - 52, cy - 44, 104, 40, C('#7fe8e0', 160))  # gloss
    cv.ellipse(cx - 84, cy - 58, 48, 17, C('#ffffff', 190))
    # front bumper face (right side, facing sock): dark band + sensor strip
    cv.arc(cx, cy + 16, 196, 88, -0.62, 0.72, 30, C('#263238'))
    cv.arc(cx, cy + 16, 196, 88, -0.30, 0.40, 13, C('#10181c'))
    for a in (-0.18, 0.02, 0.22):
        cv.circle(cx + 196 * math.cos(a), cy + 16 + 88 * math.sin(a), 7, C('#ff5252'))
    # cliff sensors + screws on top
    for dx, dy in ((-150, 30), (-118, 58), (128, 52), (158, 18)):
        cv.circle(cx + dx, cy + dy, 9, C('#0b6e6e'))
        cv.circle(cx + dx, cy + dy, 4, C('#083f3f'))
    # dustbin lid seam (short, left side only) + button
    cv.arc(cx - 118, cy - 2, 52, 32, 1.9, 3.6, 6, C('#0b7d7d', 200))
    cv.ellipse(cx - 140, cy - 22, 26, 15, C('#0e8f8f'))
    cv.ellipse(cx - 140, cy - 25, 26, 15, C('#17b8b8'))
    cv.circle(cx - 140, cy - 25, 7, C('#b2fff5'))

    # lidar turret (the "head") centre-top: big, so the glare reads at 256px
    cv.ellipse(cx + 34, cy - 56, 80, 36, INK)
    cv.ellipse(cx + 34, cy - 60, 76, 34, C('#eceff1'))
    cv.rrect(cx - 42, cy - 156, 154, 96, 30, INK)
    cv.rrect(cx - 38, cy - 152, 146, 88, 27, C('#f7fbfb'))
    cv.rrect(cx - 38, cy - 126, 146, 50, 16, C('#1c262c'))    # sensor band
    # big glowing eyes, heavy brows angled down-inward: a hard glare right
    for ex, inner in ((cx + 22, 1), (cx + 74, -1)):
        cv.ellipse(ex, cy - 100, 25, 19, C('#ffb52e', 120))   # glow
        cv.ellipse(ex, cy - 100, 20, 15, C('#ffd23e'))
        cv.circle(ex + 9, cy - 106, 8.5, INK)   # pupil UP-RIGHT at sock face
        cv.circle(ex + 12, cy - 109, 2.5, WHITE)
        # heavy brow pressing down over the eye top, angled down-inward
        cv.line(ex - inner * 25, cy - 124, ex + inner * 21, cy - 110, 14, INK)
    cv.circle(cx - 16, cy - 100, 7, C('#ff5252'))
    cv.circle(cx - 16, cy - 100, 3, C('#ffcdd2'))

    # cowboy hat perched back on the turret, brim clear of the eyes
    hx, hy = cx + 4, cy - 178
    cv.ellipse(hx + 6, hy + 12, 122, 29, INK)
    cv.ellipse(hx + 4, hy + 8, 118, 27, C('#8a5a33'))
    cv.ellipse(hx + 4, hy + 4, 118, 25, C('#a06a3a'))
    cv.poly([(hx - 60, hy + 4), (hx - 46, hy - 60), (hx - 8, hy - 78),
             (hx + 36, hy - 74), (hx + 62, hy - 38), (hx + 64, hy + 4)], INK)
    cv.poly([(hx - 54, hy + 2), (hx - 40, hy - 54), (hx - 7, hy - 71),
             (hx + 32, hy - 67), (hx + 56, hy - 35), (hx + 58, hy + 2)], C('#b57e46'))
    cv.poly([(hx - 52, hy - 13), (hx + 57, hy - 13), (hx + 58, hy + 2),
             (hx - 54, hy + 2)], C('#6e4525'))                # hat band
    cv.circle(hx + 38, hy - 6, 8, C('#ffd23e'))
    cv.arc(hx - 6, hy - 64, 30, 12, 0.15, math.pi - 0.15, 7, C('#8a5a33'))

    # red neckerchief: small knotted triangle under the turret
    cv.poly([(cx - 2, cy - 56), (cx + 78, cy - 56), (cx + 38, cy + 6)], INK)
    cv.poly([(cx + 4, cy - 52), (cx + 72, cy - 52), (cx + 38, cy - 2)], C('#d64545'))
    cv.poly([(cx + 38, cy - 52), (cx + 72, cy - 52), (cx + 38, cy - 2)], C('#b22e2e'))
    cv.circle(cx + 38, cy - 54, 12, INK)
    cv.circle(cx + 38, cy - 54, 9, C('#e85d5d'))
    cv.circle(cx + 35, cy - 57, 3, C('#ffcdd2'))

    # plain vent slits on the front bumper (no grid "mouth")
    for i in range(3):
        cv.line(cx + 138, cy + 42 + i * 15, cx + 176, cy + 37 + i * 15, 9, INK)

    # side brush = quick-draw hand: crisp splayed bristles, poised
    bx, by = cx + 204, cy + 112
    cv.line(cx + 150, cy + 74, bx, by, 16, INK)
    cv.line(cx + 150, cy + 74, bx, by, 10, C('#546e7a'))
    for i in range(7):
        a = -1.0 + i * 0.36
        ex, ey = bx + 70 * math.cos(a), by + 50 * math.sin(a) + 10
        cv.line(bx, by, ex, ey, 10, INK)
        cv.line(bx, by, ex, ey, 5, C('#ffd23e'))
    cv.circle(bx, by, 18, INK)
    cv.circle(bx, by, 14, C('#ff8a3c'))
    cv.circle(bx, by, 6, C('#263238'))
    # motion arcs around brush
    for r in (56, 84):
        cv.arc(bx, by, r, r * 0.62, -1.2, 0.5, 6, C('#ffffff', 180))
    # sweat (small) + tension marks
    sweat(cv, cx - 112, cy - 140, 9)
    sweat(cv, cx + 152, cy - 104, 7)
    for dx, dy in ((-196, -70), (-212, -30), (-204, 14)):
        cv.line(cx + dx, cy + dy, cx + dx - 30, cy + dy - 6, 7, C('#ffffff', 200))


def draw_sock(cv):
    # ONE lone crew sock, unmistakable L: leg leaning back (top shifted
    # right, away from the vacuum), clear ankle bend, long horizontal foot
    # with the toe planted pointing LEFT at the vacuum.
    cv.ellipse(742, 904, 178, 36, C('#4a1e12', 115))
    cv.ellipse(742, 898, 148, 27, C('#4a1e12', 95))

    # SLIM leg (~98 wide) + LONG white foot: many-point lumpy fabric outline,
    # rounded heel/arch/toe, no sharp flat polygon corners
    body = [(770, 366), (862, 350), (876, 392), (868, 520), (862, 650),
            (858, 730), (872, 792), (874, 838), (856, 874), (812, 888),
            (730, 890), (660, 888), (618, 882), (594, 862), (586, 834),
            (592, 806), (612, 784), (644, 768), (688, 750), (726, 748),
            (748, 736), (756, 680), (760, 560), (764, 452)]
    cv.poly([(x + 7, y + 7) for x, y in body], INK)
    cv.poly(body, C('#fff6e8'))
    # soft shading down the back of the leg and under the foot
    cv.poly([(862, 650), (858, 730), (872, 800), (856, 874), (830, 886),
             (842, 760), (846, 630)], C('#ecd9b8', 140))
    cv.poly([(620, 882), (730, 890), (830, 886), (812, 868), (700, 870),
             (632, 862)], C('#ecd9b8', 120))
    # ankle crease: the bend that makes it a sock
    cv.arc(754, 742, 28, 17, 2.9, 5.6, 7, C('#d9c8a8'))
    cv.arc(760, 728, 21, 12, 3.1, 5.4, 5, C('#e3d2ae'))

    # SMALL heel patch only, at the heel corner (back-bottom of the L)
    cv.poly([(838, 798), (866, 810), (874, 840), (856, 874), (828, 886),
             (834, 838)], C('#2e3a67'))
    for i in range(3):   # heel stitch dashes
        t = i / 2
        cv.line(840 - 6 * t, 812 + 30 * t, 834 - 6 * t, 822 + 30 * t, 4,
                C('#ffe9c4'))
    # SMALL navy toe cap only; the foot body stays white
    cv.poly([(592, 806), (612, 784), (636, 774), (632, 886), (618, 882),
             (594, 862), (586, 834)], C('#2e3a67'))
    cv.ellipse(608, 824, 15, 22, C('#3d4c84'))
    for i in range(5):   # toe stitch dashes along the cap seam
        y = 788 + i * 20
        cv.line(636 - i, y, 635 - i, y + 11, 4, C('#ffe9c4'))

    # knitted stripes across the slim leg only (foot left plain white)
    cv.poly([(758, 632), (862, 620), (860, 650), (757, 662)], C('#2e3a67'))
    cv.poly([(757, 672), (860, 660), (859, 682), (756, 694)], C('#2e8b8b'))
    cv.poly([(756, 702), (858, 692), (856, 718), (754, 728)], C('#2e3a67'))
    cv.line(652, 792, 800, 786, 5, C('#d9c8a8', 150))
    cv.line(652, 856, 796, 852, 5, C('#d9c8a8', 150))
    # sparse knit ticks low on the leg sides only (keep the face clean)
    for i in range(8):
        x = 768 + (i % 2) * 74 + (i * 7) % 10
        y = 486 + (i * 37) % 120
        cv.line(x, y, x + 7, y + 5, 3, C('#d9c8a8', 130))

    # ribbed cuff, cream/navy, with a visible dark opening at the top
    cv.poly([(758, 372), (868, 352), (880, 398), (874, 452), (754, 466),
             (750, 412)], INK)
    cv.poly([(764, 374), (862, 356), (873, 398), (868, 445), (760, 458),
             (757, 412)], C('#2e3a67'))
    cv.poly([(759, 416), (872, 402), (870, 426), (758, 440)], C('#fff3d6'))
    for i in range(7):   # cuff ribs
        x = 776 + i * 14
        cv.line(x, 370 - i * 2, x - 2, 450 - i * 2, 5, C('#1f2949', 190))
    # the opening: dark ellipse rimmed in cream, tilted with the lean
    cv.ellipse(816, 356, 58, 23, INK)
    cv.ellipse(816, 354, 53, 19, C('#fff3d6'))
    cv.ellipse(816, 355, 42, 13, C('#141c33'))
    cv.ellipse(802, 351, 24, 7, C('#2e3a67'))

    # face on the upper leg: gaze angled DOWN-LEFT at the vacuum,
    # heavy brows down-inward, stubborn frown
    for ex, inner in ((790, 1), (838, -1)):
        cv.ellipse(ex, 532, 17, 14, WHITE)
        cv.circle(ex - 7, 538, 7, INK)            # pupil low-left
        cv.circle(ex - 9, 535, 2.5, WHITE)
        cv.line(ex - inner * 20, 503, ex + inner * 17, 517, 12, INK)
    cv.line(813, 512, 811, 528, 6, INK)           # brow crease
    cv.arc(814, 596, 24, 16, math.pi + 0.5, math.tau - 0.5, 9, INK)  # frown
    cv.line(790, 582, 781, 594, 6, INK)
    cv.line(838, 582, 847, 594, 6, INK)
    cv.ellipse(770, 566, 12, 9, C('#ffb3a0', 200))    # flushed cheeks
    cv.ellipse(856, 560, 12, 9, C('#ffb3a0', 200))
    sweat(cv, 894, 486, 8)
    sweat(cv, 736, 470, 7)

    # SHORT tucked knitted arms, fists at the sides only: neither arm
    # crosses or breaks the foot silhouette
    cv.line(858, 640, 902, 684, 40, INK)
    cv.line(858, 640, 902, 684, 32, C('#2e3a67'))
    cv.line(902, 684, 894, 730, 36, INK)
    cv.line(902, 684, 894, 730, 28, C('#fff6e8'))
    cv.circle(893, 738, 23, INK)
    cv.circle(893, 738, 18, C('#fff6e8'))
    for i in range(3):
        cv.line(883 + i * 10, 728, 883 + i * 10, 746, 4, C('#d9c8a8'))
    cv.line(762, 644, 722, 686, 40, INK)
    cv.line(762, 644, 722, 686, 32, C('#2e3a67'))
    cv.line(722, 686, 728, 726, 36, INK)
    cv.line(722, 686, 728, 726, 28, C('#fff6e8'))
    cv.circle(730, 734, 21, INK)
    cv.circle(730, 734, 16, C('#fff6e8'))
    for i in range(3):
        cv.line(721 + i * 9, 725, 721 + i * 9, 741, 4, C('#d9c8a8'))


def draw_centre(cv):
    # harsh high-noon shaft: bright trapezoid from window onto the rug
    # between the rivals (drawn under them)
    cv.poly([(396, 440), (628, 440), (736, 924), (292, 924)], C('#fff2b0', 66))
    cv.poly([(436, 440), (588, 440), (664, 924), (364, 924)], C('#fff8cf', 66))
    # tumbleweed rolling in the EMPTY centre gap, up clear of the brush,
    # dark outline strands + contact shadow so it holds at 256px
    tx, ty = 578, 682
    cv.ellipse(tx + 8, ty + 62, 66, 15, C('#3d1808', 150))
    cv.circle(tx, ty, 60, C('#e8d09a', 250))
    cv.ring(tx, ty, 59, 57, 9, C('#5a3a1c'))
    for i in range(20):
        a = i * math.tau / 20
        r1 = 34 + (i % 3) * 11
        cv.arc(tx + 10 * math.cos(a * 2), ty + 9 * math.sin(a * 2),
               r1, r1 * 0.84, a, a + 2.6, 6,
               C('#5a3a1c') if i % 2 == 0 else C('#8a6238'))
    cv.circle(tx - 12, ty - 8, 15, C('#f2e2b4'))
    cv.arc(tx + 8, ty + 6, 26, 20, 0.4, 5.2, 6, C('#5a3a1c'))
    cv.arc(tx - 5, ty + 3, 40, 32, 2.2, 5.6, 6, C('#6e4a26'))
    for i in range(12):   # stray outer strands break the perfect circle
        a = i * math.tau / 12 + 0.3
        cv.arc(tx + 6 * math.cos(a), ty + 5 * math.sin(a), 62, 58,
               a, a + 0.9, 5, C('#5a3a1c'))
    # motion ticks behind tumbleweed
    for dx, dy in ((-96, -24), (-112, 4), (-98, 36)):
        cv.line(tx + dx, ty + dy, tx + dx - 38, ty + dy, 7, C('#ffffff', 200))
    # spark glint midway at eye height + gaze tension
    star(cv, 512, 618, 28, C('#fff59d'))
    star(cv, 512, 618, 16, C('#ffb52e'))
    star(cv, 448, 578, 14, C('#ffffff', 220))
    star(cv, 580, 582, 12, C('#ffffff', 220))
    # dust motes in sun shaft
    for i in range(30):
        x = 380 + rng.random() * 270
        y = 470 + rng.random() * 380
        cv.circle(x, y, 2.5 + rng.random() * 3, C('#ffffff', 150))
    # heat shimmer arcs
    for i, y in enumerate((800, 836)):
        cv.arc(538, y, 40 + i * 14, 11, math.pi + 0.4, math.tau - 0.4, 5,
               C('#ffffff', 100))


def draw_foreground(cv):
    # a few crumbs only (all grey dust puffs deleted per review)
    for i in range(5):
        x = 360 + i * 68 + (i % 3) * 9
        y = 966 + (i % 2) * 22
        cv.circle(x, y, 6 - (i % 3), C('#e8b25c'))
        cv.circle(x - 2, y - 2, 2, C('#fff0c0'))
    # vignette warmth at corners
    for x, y in ((0, 0), (1024, 0), (0, 1024), (1024, 1024)):
        cv.circle(x, y, 300, C('#7a3a14', 36))


def render():
    cv = Canvas()
    draw_room(cv)
    draw_rug(cv)
    draw_centre(cv)      # sun shaft under rivals, glints redrawn later
    draw_vacuum(cv)
    draw_sock(cv)
    star(cv, 512, 618, 24, C('#fff59d'))
    star(cv, 512, 618, 13, C('#ffb52e'))
    draw_foreground(cv)
    return cv


def downsample(cv):
    out = bytearray(1024 * 1024 * 3)
    px = cv.px
    for y in range(1024):
        r0 = (2 * y) * W * 3
        r1 = (2 * y + 1) * W * 3
        o = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            j = o + 3 * x
            out[j] = (px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3]) >> 2
            out[j + 1] = (px[i0 + 1] + px[i0 + 4] + px[i1 + 1] + px[i1 + 4]) >> 2
            out[j + 2] = (px[i0 + 2] + px[i0 + 5] + px[i1 + 2] + px[i1 + 5]) >> 2
    return out


def write_png(path, rgb, w=1024, h=1024):
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    def chunk(tag, data):
        return (struct.pack('>I', len(data)) + tag + data +
                struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff))
    png = (b'\x89PNG\r\n\x1a\n' +
           chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) +
           chunk(b'IDAT', zlib.compress(bytes(raw), 9)) +
           chunk(b'IEND', b''))
    with open(path, 'wb') as f:
        f.write(png)
    os.chmod(path, 0o644)
    return len(png)


def main():
    rgb = downsample(render())
    if os.path.isdir('/output') and os.access('/output', os.W_OK):
        try:
            write_png('/output/entry.png', rgb)
            return
        except OSError:
            pass    # stale unwritable file there: fall back to cwd
    write_png('./entry.png', rgb)


if __name__ == '__main__':
    main()
