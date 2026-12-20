#!/usr/bin/env python3
"""Half-Harnessed, Fully Asleep: Santa Found Him Like This.

A wordless 1024x1024 Christmas Eve picture rendered with 100% stdlib
Python: a hand-written rasterizer (2x supersampling, box downsample)
and a hand-written PNG encoder (zlib + struct). No Pillow, no network,
no external assets, fully deterministic.
"""
import math
import os
import struct
import zlib

SS = 2
W = H = 1024
SW = SH = W * SS


def C(hexs, a=255):
    return (int(hexs[1:3], 16), int(hexs[3:5], 16), int(hexs[5:7], 16), a)


# palette
INK = C("#2a1608")
NIGHT = C("#14283c")
NIGHT2 = C("#1d3a52")
WOOD = C("#4a2c17")
WOOD2 = C("#5d3a1f")
FLOOR = C("#6e4a22")
HAY = C("#e0aa4e")
HAY2 = C("#c98f35")
HAY3 = C("#f2c96e")
FUR = C("#a9743f")
FUR_D = C("#8a5a2e")
FUR_L = C("#c98f57")
CREAM = C("#f3dfba")
MUZZLE = C("#e8c491")
ANTLER = C("#d9b078")
RED = C("#c62f2f")
RED_D = C("#9c1f24")
RED_L = C("#e04a3e")
GOLD = C("#f2b63c")
GOLD_L = C("#ffd873")
GREEN = C("#2e7d4f")
GREEN_D = C("#1f5c39")
WHITE = C("#fff6e8")
SNOW = C("#eaf3fb")
MOON = C("#ffe9a8")
PINK = C("#e58aa0")
ZZZ = C("#bfe0ff")


class Canvas:
    def __init__(self):
        self.px = bytearray(SW * SH * 3)

    def blend(self, x, y, col):
        if 0 <= x < SW and 0 <= y < SH:
            i = (y * SW + x) * 3
            a = col[3]
            if a == 255:
                self.px[i], self.px[i + 1], self.px[i + 2] = col[0], col[1], col[2]
            elif a:
                ia = 255 - a
                self.px[i] = (col[0] * a + self.px[i] * ia) // 255
                self.px[i + 1] = (col[1] * a + self.px[i + 1] * ia) // 255
                self.px[i + 2] = (col[2] * a + self.px[i + 2] * ia) // 255

    def span(self, x0, x1, y, col):
        x0, x1 = max(0, x0), min(SW - 1, x1)
        if x1 < x0 or not (0 <= y < SH):
            return
        if col[3] == 255:
            row = bytes(col[:3]) * (x1 - x0 + 1)
            i = (y * SW + x0) * 3
            self.px[i:i + len(row)] = row
        else:
            for x in range(x0, x1 + 1):
                self.blend(x, y, col)

    def vgrad(self, y0, y1, top, bot, x0=0, x1=1024):
        for y in range(int(y0 * SS), int(y1 * SS)):
            t = (y / SS - y0) / max(1.0, y1 - y0)
            col = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3)) + (255,)
            self.span(int(x0 * SS), int(x1 * SS) - 1, y, col)

    def rect(self, x, y, w, h, col):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self.span(int(x * SS), int((x + w) * SS) - 1, yy, col)

    def ellipse(self, cx, cy, rx, ry, col, rot=0.0):
        cr, sr = math.cos(rot), math.sin(rot)
        R = max(rx, ry)
        for yy in range(int((cy - R) * SS), int((cy + R) * SS) + 1):
            py = yy / SS - cy
            # scanline in rotated frame: sample span via quadratic bound
            lo, hi = None, None
            # walk x coarsely then refine edges analytically per row
            # solve ( (x cr + py sr)/rx )^2 + ( (-x sr + py cr)/ry )^2 = 1
            A = (cr / rx) ** 2 + (sr / ry) ** 2
            B = 2 * py * (cr * sr / rx ** 2 - sr * cr / ry ** 2)
            Cc = (py * sr / rx) ** 2 + (py * cr / ry) ** 2 - 1
            disc = B * B - 4 * A * Cc
            if disc < 0:
                continue
            sq = math.sqrt(disc)
            x0 = cx + (-B - sq) / (2 * A)
            x1 = cx + (-B + sq) / (2 * A)
            self.span(int(x0 * SS), int(x1 * SS), yy, col)

    def circle(self, cx, cy, r, col):
        self.ellipse(cx, cy, r, r, col)

    def poly(self, pts, col):
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            py = yy / SS
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= py < y1) or (y1 <= py < y0):
                    xs.append(x0 + (py - y0) * (x1 - x0) / (y1 - y0))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(int(xs[i] * SS), int(xs[i + 1] * SS), yy, col)

    def line(self, x0, y0, x1, y1, w, col):
        # thick segment as quad + round caps
        dx, dy = x1 - x0, y1 - y0
        L = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / L * w / 2, dx / L * w / 2
        self.poly([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                   (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)], col)
        self.circle(x0, y0, w / 2, col)
        self.circle(x1, y1, w / 2, col)

    def path(self, pts, w, col):
        for i in range(len(pts) - 1):
            self.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], w, col)

    def curve(self, p0, p1, p2, w, col, steps=40):
        pts = []
        for i in range(steps + 1):
            t = i / steps
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            pts.append((x, y))
        self.path(pts, w, col)

    def arc(self, cx, cy, rx, ry, a0, a1, w, col, rot=0.0):
        pts = []
        steps = 48
        cr, sr = math.cos(rot), math.sin(rot)
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            x, y = rx * math.cos(a), ry * math.sin(a)
            pts.append((cx + x * cr - y * sr, cy + x * sr + y * cr))
        self.path(pts, w, col)

    def glow(self, cx, cy, r, col, alpha=60):
        for i in range(6, 0, -1):
            self.circle(cx, cy, r * i / 6, (col[0], col[1], col[2], alpha // 3))


def rng(seed):
    s = seed
    while True:
        s = (s * 1103515245 + 12345) & 0x7FFFFFFF
        yield s / 0x7FFFFFFF


def draw():
    cv = Canvas()
    R = rng(20261220)

    # ---- stable interior: dark warm wall, floor
    cv.vgrad(0, 760, C("#241a2e"), C("#3d2417"))
    for x in range(0, 1024, 86):  # wall planks
        cv.rect(x, 0, 4, 760, C("#1c1220", 120))
    cv.rect(0, 0, 1024, 46, WOOD)  # top beam
    cv.rect(0, 46, 1024, 8, WOOD2)
    for x in (60, 500, 940):
        cv.rect(x, 0, 34, 760, C("#33200f", 90))
    cv.vgrad(740, 1024, FLOOR, C("#4c3013"))
    for i in range(9):
        cv.line(0, 762 + i * 32, 1024, 748 + i * 32, 3, C("#3a2410", 110))

    # ---- window with moon + snow (top-left)
    cv.rect(56, 84, 252, 300, WOOD)
    cv.rect(70, 98, 224, 272, NIGHT)
    cv.vgrad(98, 370, NIGHT2, NIGHT, 70, 294)
    cv.glow(228, 168, 74, MOON, 70)
    cv.circle(228, 168, 42, MOON)
    cv.circle(212, 154, 9, C("#f2d488"))
    cv.circle(242, 182, 7, C("#f2d488"))
    for _ in range(46):
        x, y = 76 + next(R) * 212, 104 + next(R) * 210
        cv.circle(x, y, 2.2, WHITE)
    # snowy hills + pines in window
    cv.poly([(70, 370), (70, 336), (130, 314), (200, 332), (294, 318), (294, 370)], SNOW)
    cv.poly([(70, 370), (150, 344), (294, 350), (294, 370)], C("#d7e8f6"))
    for px, ph in ((104, 92), (150, 66), (268, 78)):
        cv.poly([(px, 372 - ph), (px - 24, 372), (px + 24, 372)], GREEN_D)
        cv.poly([(px, 356 - ph), (px - 17, 356), (px + 17, 356)], GREEN)
    cv.rect(176, 98, 8, 272, WOOD)
    cv.rect(70, 224, 224, 8, WOOD)
    cv.rect(48, 380, 268, 18, WOOD2)  # sill with snow
    cv.ellipse(182, 382, 118, 14, SNOW)

    # ---- doorway of warm light + Santa caught him (left, third block)
    cv.poly([(322, 138), (466, 138), (466, 742), (322, 742)], C("#f7b955"))
    cv.poly([(334, 150), (454, 150), (454, 742), (334, 742)], C("#ffcf7d"))
    cv.glow(394, 420, 230, C("#ffb84d"), 55)
    # Santa in full colour, hands on hips, one eyebrow up, foot tapping
    sx = 394
    cv.path([(sx - 58, 448), (sx - 112, 522), (sx - 66, 584)], 36, RED_D)  # arm L
    cv.path([(sx + 58, 448), (sx + 112, 522), (sx + 66, 584)], 36, RED_D)  # arm R
    cv.circle(sx - 64, 586, 19, WHITE)                # cuffs on hips
    cv.circle(sx + 64, 586, 19, WHITE)
    cv.ellipse(sx, 540, 70, 152, RED_D)               # suit body
    cv.ellipse(sx, 532, 64, 146, RED)
    cv.rect(sx - 9, 430, 18, 210, WHITE)              # fur trim
    cv.rect(sx - 66, 576, 132, 30, INK)               # belt
    cv.rect(sx - 24, 572, 48, 38, GOLD)               # buckle
    cv.rect(sx - 13, 581, 26, 20, INK)
    cv.rect(sx - 54, 672, 36, 70, RED_D)              # legs
    cv.path([(sx + 36, 672), (sx + 62, 720), (sx + 100, 702)], 32, RED_D)
    cv.ellipse(sx - 42, 750, 36, 14, INK)             # boots
    cv.ellipse(sx + 106, 698, 34, 13, INK)
    cv.poly([(sx - 56, 322), (sx + 56, 322), (sx + 48, 420), (sx + 18, 472),
             (sx - 18, 472), (sx - 48, 420)], WHITE)  # beard
    cv.circle(sx, 306, 48, C("#f2b98a"))              # face
    cv.ellipse(sx - 30, 330, 15, 10, PINK)            # cheeks
    cv.ellipse(sx + 30, 330, 15, 10, PINK)
    cv.circle(sx, 322, 11, C("#e08a6a"))              # nose
    cv.circle(sx - 19, 300, 6, INK)                   # eyes, looking down at him
    cv.circle(sx + 19, 300, 6, INK)
    cv.line(sx - 34, 282, sx - 8, 290, 8, WHITE)      # brows: one up, one down
    cv.line(sx + 34, 274, sx + 8, 288, 8, WHITE)
    cv.arc(sx, 356, 20, 12, math.pi * 1.12, math.pi * 1.88, 7, C("#b98a5a"))
    cv.poly([(sx - 54, 282), (sx + 54, 282), (sx + 36, 208), (sx + 78, 182),
             (sx + 92, 222), (sx + 46, 248), (sx + 10, 262)], RED)  # hat flop
    cv.ellipse(sx, 284, 58, 17, WHITE)                # hat trim
    cv.circle(sx + 94, 222, 19, WHITE)                # pompom
    # long shadow spilling from door
    cv.poly([(330, 742), (452, 742), (640, 1024), (300, 1024)], C("#ffb84d", 42))

    # ---- garland lights across the top (one string only)
    pts = []
    for i in range(41):
        t = i / 40
        pts.append((470 + t * 534, 74 + math.sin(t * math.pi) * 58))
    cv.path(pts, 4, GREEN_D)
    bulb_cols = [RED_L, GOLD_L, C("#7fd0ff"), C("#8fe388"), PINK]
    for i in range(13):
        t = i / 12
        x = 486 + t * 502
        y = 74 + math.sin(t * math.pi) * 58 + 14
        cv.glow(x, y, 26, bulb_cols[i % 5], 60)
        cv.circle(x, y, 9, bulb_cols[i % 5])

    # ---- sleigh (right, second block): loaded, waiting
    # sack + presents first (behind body rim)
    cv.ellipse(838, 430, 108, 118, GREEN)
    cv.ellipse(838, 430, 108, 118, GREEN_D)
    cv.ellipse(826, 416, 96, 108, GREEN)
    cv.poly([(790, 330), (838, 292), (886, 330), (862, 356), (814, 356)], GREEN_D)
    cv.rect(806, 344, 64, 16, GOLD)
    for (gx, gy, gw, gh, gc) in ((716, 414, 80, 80, C("#7a4fd0")),
                                 (772, 356, 66, 66, C("#2f8fd0")),
                                 (856, 398, 72, 72, PINK)):
        cv.rect(gx, gy, gw, gh, gc)
        cv.rect(gx + gw / 2 - 7, gy, 14, gh, GOLD_L)
        cv.rect(gx, gy + gh / 2 - 7, gw, 14, GOLD_L)
        cv.ellipse(gx + gw / 2 - 16, gy - 8, 18, 10, GOLD, rot=-0.5)
        cv.ellipse(gx + gw / 2 + 16, gy - 8, 18, 10, GOLD, rot=0.5)
    # sleigh body
    body = [(648, 520), (700, 600), (760, 648), (920, 648), (972, 586),
            (986, 500), (940, 470), (880, 512), (760, 512), (690, 486)]
    cv.poly(body, RED_D)
    cv.poly([(p[0], p[1] - 10) for p in body], RED)
    cv.arc(816, 512, 168, 44, math.pi * 0.05, math.pi * 0.95, 14, GOLD)
    cv.curve((664, 540), (800, 640), (958, 540), 10, GOLD_L)
    cv.circle(816, 596, 20, GOLD)
    cv.circle(816, 596, 11, RED_D)
    # runners with curl
    cv.path([(618, 716), (760, 736), (928, 736), (982, 702)], 13, GOLD)
    cv.arc(982, 678, 28, 28, -math.pi / 2, math.pi * 0.9, 13, GOLD)
    cv.line(716, 648, 700, 724, 12, GOLD)
    cv.line(906, 648, 918, 724, 12, GOLD)
    # lantern on sleigh front
    cv.glow(656, 452, 62, C("#ffca66"), 80)
    cv.rect(640, 424, 32, 48, INK)
    cv.rect(646, 430, 20, 36, C("#ffd873"))
    cv.poly([(636, 424), (676, 424), (656, 404)], INK)
    cv.arc(656, 404, 14, 14, math.pi, math.pi * 2, 5, INK)

    # ---- annoyed awake reindeer head peeking over sleigh (callback)
    hx, hy = 690, 300
    cv.path([(hx - 26, hy - 44), (hx - 58, hy - 104), (hx - 88, hy - 118)], 11, ANTLER)
    cv.path([(hx - 50, hy - 88), (hx - 88, hy - 84)], 8, ANTLER)
    cv.path([(hx + 26, hy - 44), (hx + 58, hy - 104), (hx + 88, hy - 118)], 11, ANTLER)
    cv.path([(hx + 50, hy - 88), (hx + 88, hy - 84)], 8, ANTLER)
    cv.ellipse(hx - 62, hy - 6, 26, 15, FUR_D, rot=0.7)
    cv.ellipse(hx + 62, hy - 6, 26, 15, FUR_D, rot=-0.7)
    cv.ellipse(hx, hy, 56, 64, FUR)
    cv.ellipse(hx, hy + 38, 38, 32, MUZZLE)
    cv.circle(hx, hy + 26, 13, C("#7a3b2e"))
    cv.line(hx - 34, hy - 34, hx - 8, hy - 22, 8, INK)   # angry brows
    cv.line(hx + 34, hy - 34, hx + 8, hy - 22, 8, INK)
    cv.circle(hx - 20, hy - 10, 7, INK)
    cv.circle(hx + 20, hy - 10, 7, INK)
    cv.arc(hx, hy + 62, 18, 10, math.pi * 1.15, math.pi * 1.85, 6, INK)  # flat mouth
    cv.ellipse(hx, hy + 96, 44, 30, FUR_D)               # neck into sleigh

    # ---- hay pile (hero bed)
    cv.ellipse(470, 900, 430, 150, HAY2)
    cv.ellipse(470, 872, 410, 140, HAY)
    cv.ellipse(430, 838, 330, 108, HAY3)
    for _ in range(240):
        x = 90 + next(R) * 760
        y = 790 + next(R) * 200
        ln = 26 + next(R) * 46
        ang = -0.5 + next(R)
        col = [HAY2, HAY3, C("#b97f2c")][int(next(R) * 3) % 3]
        cv.line(x, y, x + ln * math.cos(ang), y + ln * math.sin(ang) * 0.4, 4, col)

    # ---- three big presents on floor (left foreground)
    for (gx, gy, gw, gh, gc, rc) in ((84, 856, 118, 104, GREEN, RED_L),
                                     (196, 896, 92, 76, C("#2f8fd0"), GOLD_L),
                                     (884, 852, 112, 100, RED, GOLD_L)):
        cv.rect(gx, gy, gw, gh, gc)
        cv.rect(gx + gw / 2 - 9, gy, 18, gh, rc)
        cv.rect(gx, gy + gh / 2 - 9, gw, 18, rc)
        cv.ellipse(gx + gw / 2 - 20, gy - 10, 22, 12, rc, rot=-0.5)
        cv.ellipse(gx + gw / 2 + 20, gy - 10, 22, 12, rc, rot=0.5)

    # ---- HERO reindeer: sprawled 3/4 on hay, head on gift sack pillow
    # pillow sack under head
    cv.ellipse(300, 742, 118, 62, GREEN_D)
    cv.ellipse(292, 730, 108, 54, GREEN)
    cv.arc(292, 726, 84, 40, math.pi * 0.1, math.pi * 0.9, 8, GOLD)
    # tail
    cv.ellipse(806, 700, 40, 26, CREAM, rot=-0.6)
    # far legs (darker, bent up)
    cv.path([(660, 700), (716, 600), (772, 612)], 44, FUR_D)
    cv.ellipse(786, 614, 30, 20, INK, rot=0.4)
    cv.path([(420, 760), (372, 852), (300, 868)], 42, FUR_D)
    cv.ellipse(286, 870, 30, 19, INK, rot=-0.2)
    # body: big light-brown mass, belly cream up
    cv.ellipse(548, 706, 292, 158, FUR_D, rot=-0.06)
    cv.ellipse(542, 692, 288, 156, FUR, rot=-0.06)
    cv.ellipse(560, 664, 216, 118, CREAM, rot=-0.06)
    cv.ellipse(560, 652, 190, 100, C("#f8e8c8"), rot=-0.06)
    cv.ellipse(640, 716, 150, 84, C("#ecd3a8"), rot=-0.06)
    cv.arc(560, 664, 216, 118, math.pi * 0.15, math.pi * 0.85, 10, C("#d9b078"), rot=-0.06)
    for (px2, py2) in ((660, 620), (716, 664), (624, 724)):
        cv.ellipse(px2, py2, 26, 15, C("#e6c491"), rot=-0.4)
    cv.ellipse(430, 606, 96, 62, C("#f8e8c8"), rot=-0.2)
    # near legs: one kicked up relaxed, one stretched out
    cv.path([(676, 742), (742, 640), (820, 646)], 50, FUR)
    cv.ellipse(838, 650, 34, 22, INK, rot=0.35)
    cv.path([(452, 796), (392, 884), (306, 902)], 48, FUR)
    cv.ellipse(290, 904, 34, 21, INK, rot=-0.15)
    # front leg draped over belly
    cv.path([(392, 700), (470, 756), (548, 748)], 46, FUR_L)
    cv.ellipse(564, 746, 30, 20, INK, rot=0.2)

    # harness strap ON: red band across belly with big gold bells
    cv.arc(486, 688, 150, 128, math.pi * 1.02, math.pi * 1.98, 34, RED_D, rot=-0.1)
    cv.arc(486, 688, 150, 128, math.pi * 1.02, math.pi * 1.98, 26, RED, rot=-0.1)
    for bx, by in ((372, 612), (452, 566), (548, 560), (626, 596)):
        cv.glow(bx, by, 30, GOLD_L, 50)
        cv.circle(bx, by, 21, GOLD)
        cv.circle(bx - 6, by - 7, 6, GOLD_L)
        cv.line(bx - 12, by + 8, bx + 12, by + 8, 5, C("#8a5a14"))
        cv.circle(bx, by + 13, 5, C("#8a5a14"))
    # buckle where it ends, half-fastened at the side
    cv.rect(330, 640, 44, 36, GOLD)
    cv.rect(340, 649, 24, 18, RED_D)

    # harness strap OFF: S-curve trailing on floor, open buckle, bells
    cv.curve((352, 676), (250, 800), (380, 884), 26, RED_D)
    cv.curve((352, 676), (250, 800), (380, 884), 18, RED)
    cv.curve((380, 884), (500, 952), (636, 906), 26, RED_D)
    cv.curve((380, 884), (500, 952), (636, 906), 18, RED)
    for bx, by in ((300, 800), (452, 922), (580, 924)):
        cv.circle(bx, by, 19, GOLD)
        cv.circle(bx - 5, by - 6, 5, GOLD_L)
        cv.line(bx - 11, by + 7, bx + 11, by + 7, 5, C("#8a5a14"))
    cv.rect(630, 880, 52, 42, GOLD)          # open buckle at loose end
    cv.rect(642, 891, 28, 20, HAY)
    cv.line(656, 901, 700, 872, 8, GOLD)     # prong sticking out

    # head: big, resting sideways on pillow, face to viewer-left
    # antlers sprawling back
    cv.path([(300, 520), (216, 424), (128, 396)], 20, ANTLER)
    cv.path([(232, 440), (196, 356), (150, 322)], 14, ANTLER)
    cv.path([(268, 478), (196, 470), (140, 496)], 13, ANTLER)
    cv.path([(356, 500), (322, 392), (316, 296)], 20, ANTLER)
    cv.path([(338, 398), (282, 332), (228, 322)], 14, ANTLER)
    cv.path([(318, 344), (272, 286), (222, 268)], 13, ANTLER)
    # flopped ear
    cv.ellipse(402, 586, 58, 30, FUR_D, rot=0.85)
    cv.ellipse(398, 590, 40, 19, PINK, rot=0.85)
    cv.ellipse(238, 612, 52, 27, FUR_D, rot=-0.9)
    cv.ellipse(242, 608, 35, 16, PINK, rot=-0.9)
    # skull + muzzle
    cv.ellipse(322, 612, 128, 112, FUR_D, rot=0.18)
    cv.ellipse(316, 602, 126, 110, FUR, rot=0.18)
    cv.ellipse(252, 668, 86, 62, MUZZLE, rot=0.18)
    cv.ellipse(316, 540, 92, 58, FUR_L, rot=0.18)
    cv.arc(316, 602, 126, 110, math.pi * 0.9, math.pi * 1.9, 9, FUR_D, rot=0.18)
    # glowing red nose
    cv.glow(196, 644, 66, RED_L, 90)
    cv.circle(196, 644, 34, RED)
    cv.circle(184, 630, 12, C("#ff9a8a"))
    # closed happy eye (thick curve) + brow
    cv.arc(316, 596, 40, 30, math.pi * 0.08, math.pi * 0.92, 11, INK)
    cv.arc(322, 560, 44, 26, math.pi * 1.15, math.pi * 1.8, 9, FUR_D)
    # cheek blush
    cv.ellipse(368, 656, 30, 18, PINK)
    # open snoring mouth, tongue out, drool
    cv.ellipse(262, 716, 40, 28, C("#6e2a24"), rot=0.2)
    cv.ellipse(276, 738, 26, 16, PINK, rot=0.35)
    cv.path([(240, 736), (236, 786), (244, 820)], 9, C("#a8d8f0"))
    cv.circle(246, 834, 11, C("#a8d8f0"))
    cv.ellipse(246, 858, 30, 9, C("#a8d8f0", 150))
    # fallen Santa hat beside head
    cv.poly([(120, 760), (210, 716), (236, 780), (150, 806)], RED)
    cv.ellipse(178, 792, 62, 20, WHITE, rot=-0.25)
    cv.circle(122, 756, 20, WHITE)

    # ---- Zzz ascending, big and pale
    def zed(x, y, s, w, col):
        cv.path([(x, y), (x + s, y), (x, y + s), (x + s, y + s)], w, col)
    zed(448, 470, 40, 12, ZZZ)
    zed(500, 402, 56, 16, ZZZ)
    zed(566, 318, 76, 20, C("#dcefff"))

    # ---- cocoa mug tipped by the hay, steam curls (warmth, no text)
    cv.rect(726, 884, 56, 48, C("#2f8fd0"))
    cv.arc(790, 908, 20, 20, -math.pi / 2, math.pi / 2, 9, C("#2f8fd0"))
    cv.ellipse(754, 886, 28, 9, C("#5a3418"))
    cv.curve((742, 862), (726, 830), (744, 800), 6, C("#ffffff", 150))
    cv.curve((766, 862), (752, 828), (770, 798), 6, C("#ffffff", 120))

    # ---- snow sparkles drifting in + vignette
    for _ in range(70):
        x, y = next(R) * 1024, next(R) * 1024
        cv.circle(x, y, 2 + next(R) * 2.5, C("#ffffff", 90))
    for i in range(10):
        a = 10 - i
        cv.rect(0, i * 6, 1024, 6, C("#000000", a))
        cv.rect(0, 1024 - (i + 1) * 6, 1024, 6, C("#000000", a))
        cv.rect(i * 6, 0, 6, 1024, C("#000000", a))
        cv.rect(1024 - (i + 1) * 6, 0, 6, 1024, C("#000000", a))
    return cv


def encode_png(cv):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            i00 = ((2 * y) * SW + 2 * x) * 3
            i01 = i00 + 3
            i10 = i00 + SW * 3
            i11 = i10 + 3
            for ch in range(3):
                raw.append((cv.px[i00 + ch] + cv.px[i01 + ch] +
                            cv.px[i10 + ch] + cv.px[i11 + ch] + 2) // 4)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    data = encode_png(draw())
    with open(out, "wb") as f:
        f.write(data)
    print(f"wrote {out} {len(data)} bytes {W}x{H}")


if __name__ == "__main__":
    main()
