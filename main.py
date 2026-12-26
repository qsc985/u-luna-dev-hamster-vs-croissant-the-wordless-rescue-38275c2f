#!/usr/bin/env python3
"""Hamster vs. Croissant: The Wordless Rescue.

Pure Python 3.13 standard library only. Draws one wordless 1024x1024
picture: a tiny determined hamster hauling an enormous croissant across
a cozy kitchen counter toward a mouse-hole far too small for it.
Rendered at 2x and downsampled for anti-aliasing.
"""
import math
import os
import struct
import sys
import zlib

S = 2                 # supersampling factor
W = 1024 * S
H = 1024 * S
BUF = bytearray(W * H * 3)


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def lerp(a, b, t):
    return tuple(clamp(a[i] + (b[i] - a[i]) * t) for i in range(3))


def span(y, x0, x1, color, alpha=255):
    """Fill a horizontal span on supersampled row y (canvas coords)."""
    if y < 0 or y >= H:
        return
    x0 = max(0, x0)
    x1 = min(W, x1)
    if x1 <= x0:
        return
    base = (y * W + x0) * 3
    n = x1 - x0
    if alpha >= 255:
        BUF[base:base + n * 3] = bytes(color) * n
    else:
        ia = 255 - alpha
        r, g, b = color
        for i in range(base, base + n * 3, 3):
            BUF[i] = (r * alpha + BUF[i] * ia) // 255
            BUF[i + 1] = (g * alpha + BUF[i + 1] * ia) // 255
            BUF[i + 2] = (b * alpha + BUF[i + 2] * ia) // 255


def rect(x, y, w, h, color, alpha=255):
    x0, y0 = int(x * S), int(y * S)
    x1, y1 = int((x + w) * S), int((y + h) * S)
    for yy in range(y0, y1):
        span(yy, x0, x1, color, alpha)


def vgrad(x, y, w, h, top, bottom):
    y0, y1 = int(y * S), int((y + h) * S)
    x0, x1 = int(x * S), int((x + w) * S)
    for yy in range(y0, y1):
        t = (yy - y0) / max(1, y1 - y0 - 1)
        span(yy, x0, x1, lerp(top, bottom, t))


def ellipse(cx, cy, rx, ry, color, alpha=255):
    y0 = int((cy - ry) * S)
    y1 = int((cy + ry) * S)
    for yy in range(y0, y1 + 1):
        dy = (yy / S - cy) / ry
        if dy * dy >= 1.0:
            continue
        dx = rx * math.sqrt(1.0 - dy * dy)
        span(yy, int((cx - dx) * S), int((cx + dx) * S), color, alpha)


def polygon(points, color, alpha=255):
    pts = [(x * S, y * S) for x, y in points]
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys)), int(max(ys))
    n = len(pts)
    for yy in range(y0, y1 + 1):
        yc = yy + 0.5
        xs = []
        for i in range(n):
            x1, y1e = pts[i]
            x2, y2e = pts[(i + 1) % n]
            if (y1e <= yc < y2e) or (y2e <= yc < y1e):
                xs.append(x1 + (yc - y1e) * (x2 - x1) / (y2e - y1e))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(yy, int(xs[i]), int(xs[i + 1]), color, alpha)


def rot_ellipse(cx, cy, rx, ry, deg, color, alpha=255):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    pts = []
    for i in range(56):
        t = 2 * math.pi * i / 56
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
    polygon(pts, color, alpha)


def thick_line(x1, y1, x2, y2, width, color, alpha=255):
    dx, dy = x2 - x1, y2 - y1
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length * width / 2, dx / length * width / 2
    polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
             (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color, alpha)
    ellipse(x1, y1, width / 2, width / 2, color, alpha)
    ellipse(x2, y2, width / 2, width / 2, color, alpha)


def polyline(points, width, color, alpha=255):
    for i in range(len(points) - 1):
        thick_line(points[i][0], points[i][1],
                   points[i + 1][0], points[i + 1][1], width, color, alpha)


def curve(p0, p1, p2, width, color, alpha=255, steps=24):
    prev = p0
    for i in range(1, steps + 1):
        t = i / steps
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        thick_line(prev[0], prev[1], x, y, width, color, alpha)
        prev = (x, y)


def arch_points(cx, top, bottom, half_w):
    """Points of an arch-topped doorway/window shape."""
    pts = [(cx - half_w, bottom), (cx - half_w, top + half_w)]
    for i in range(1, 25):
        t = math.pi - math.pi * i / 24
        pts.append((cx + half_w * math.cos(t), top + half_w - half_w * math.sin(t)))
    pts.append((cx + half_w, bottom))
    return pts


def rounded_rect(x, y, w, h, r, color, alpha=255):
    pts = []
    for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                       (x + r, y + h - r, 90), (x + r, y + r, 180)):
        for i in range(9):
            t = math.radians(a0 + 90 * i / 8)
            pts.append((cx + r * math.cos(t), cy + r * math.sin(t)))
    polygon(pts, color, alpha)


# ---------------------------------------------------------------- palette
CREAM = (250, 231, 199)
PEACH = (240, 199, 156)
INK = (74, 44, 32)
WOOD_D = (122, 76, 44)
WOOD = (164, 106, 62)
WOOD_L = (196, 138, 84)
NIGHT = (38, 52, 92)
NIGHT_L = (62, 82, 130)
GOLD = (233, 163, 76)
GOLD_D = (196, 116, 44)
FUR = (238, 168, 84)
FUR_D = (205, 126, 52)
BELLY = (253, 238, 211)
PINK = (244, 150, 150)
TEAL = (64, 128, 124)


def draw_background():
    vgrad(0, 0, 1024, 700, (252, 235, 205), (243, 205, 164))
    # soft warm glow from the pendant side
    for r, a in ((430, 26), (330, 30), (240, 34)):
        ellipse(812, 210, r, r * 0.82, (255, 214, 140), a)
    # backsplash tiles
    rect(0, 556, 1024, 134, (176, 196, 178))
    for x in range(0, 1025, 128):
        rect(x, 556, 4, 134, (150, 174, 154))
    rect(0, 620, 1024, 4, (150, 174, 154))
    rect(0, 552, 1024, 8, (140, 164, 144))
    # skirting board the mouse-hole lives in
    rect(0, 646, 1024, 46, (248, 228, 196))
    rect(0, 646, 1024, 6, (222, 192, 150))
    # counter: top surface then front face
    vgrad(0, 692, 1024, 210, (206, 148, 92), (172, 112, 64))
    rect(0, 692, 1024, 10, (226, 172, 112))
    for y, a in ((748, 90), (812, 90), (880, 90)):
        rect(0, y, 1024, 4, WOOD_D, a)
    for x in (150, 430, 700, 920):
        thick_line(x, 700, x - 46, 900, 4, WOOD_D, 70)
    # wood grain streaks
    for x, y, ln in ((90, 726, 150), (560, 724, 190), (240, 856, 220),
                     (700, 852, 200), (60, 920, 260), (620, 928, 280)):
        thick_line(x, y, x + ln, y + 4, 3, WOOD_D, 55)
    vgrad(0, 902, 1024, 122, (146, 90, 52), (116, 68, 40))
    rect(0, 902, 1024, 8, (104, 62, 36))
    for x in (256, 512, 768):
        rect(x, 910, 5, 114, (104, 62, 36), 160)


def draw_window():
    # frame
    polygon(arch_points(212, 62, 428, 128), (146, 96, 58))
    polygon(arch_points(212, 78, 414, 112), NIGHT)
    ellipse(212, 330, 104, 92, NIGHT_L, 90)  # soft horizon glow in the panes
    # stars
    for x, y, r in ((140, 150, 4), (262, 128, 5), (300, 220, 4), (150, 300, 4),
                    (252, 330, 4), (196, 210, 3), (290, 300, 3)):
        ellipse(x, y, r, r, (255, 240, 190))
        thick_line(x - r * 2.4, y, x + r * 2.4, y, 2.4, (255, 240, 190), 170)
        thick_line(x, y - r * 2.4, x, y + r * 2.4, 2.4, (255, 240, 190), 170)
    # crescent moon
    ellipse(238, 168, 42, 42, (253, 231, 168))
    ellipse(262, 152, 38, 38, NIGHT)
    # mullions
    thick_line(212, 84, 212, 414, 12, (146, 96, 58))
    thick_line(102, 262, 322, 262, 12, (146, 96, 58))
    # sill + tiny plant
    rounded_rect(66, 424, 292, 26, 10, (166, 112, 66))
    polygon([(150, 424), (196, 424), (188, 388), (158, 388)], (196, 96, 70))
    rect(154, 380, 38, 12, (172, 80, 58))
    for dx, dy, ang in ((-16, -22, -40), (0, -30, 0), (16, -22, 40), (-8, -36, -18), (9, -36, 18)):
        rot_ellipse(173 + dx, 372 + dy, 10, 22, ang, (84, 150, 92))
    # checkered curtain corner
    polygon([(88, 92), (150, 92), (132, 210), (92, 226)], (214, 96, 84))
    polygon([(336, 92), (274, 92), (292, 210), (332, 226)], (214, 96, 84))


def draw_pendant():
    thick_line(812, 0, 812, 96, 7, INK)
    ellipse(812, 8, 26, 12, INK)
    # shade: dome
    pts = []
    for i in range(25):
        t = math.pi * i / 24
        pts.append((812 - 104 * math.cos(t), 196 - 96 * math.sin(t)))
    polygon(pts + [(916, 196), (708, 196)], TEAL)
    pts = []
    for i in range(25):
        t = math.pi * i / 24
        pts.append((812 - 104 * math.cos(t), 196 - 96 * math.sin(t)))
    polyline(pts, 7, (44, 94, 92))
    ellipse(812, 196, 104, 20, (52, 108, 104))
    ellipse(812, 198, 88, 15, (255, 206, 120))
    ellipse(812, 214, 30, 30, (255, 224, 150))
    ellipse(812, 214, 17, 17, (255, 244, 205))
    for r, a in ((150, 40), (104, 46)):
        ellipse(812, 226, r, r * 0.7, (255, 216, 140), a)


def draw_mouse_hole():
    # warm light spilling out, then trim, then the far-too-small hole
    ellipse(112, 680, 88, 34, (255, 196, 104), 80)
    polygon(arch_points(112, 572, 692, 52), (150, 100, 62))
    polygon(arch_points(112, 582, 692, 41), (58, 34, 26))
    ellipse(112, 678, 30, 15, (255, 178, 84), 140)
    ellipse(112, 686, 20, 9, (255, 218, 140), 180)
    # tiny welcome mat + paw-print trail toward the hamster
    rot_ellipse(112, 716, 74, 18, 0, (196, 96, 84))
    rot_ellipse(112, 716, 58, 12, 0, (222, 128, 106))
    paws = [(196, 742, -18), (238, 776, 14), (196, 800, -14), (252, 824, 12)]
    for x, y, ang in paws:
        rot_ellipse(x, y, 11, 8, ang, WOOD_D, 130)
        for dx, dy in ((-10, -10), (0, -13), (10, -10)):
            ellipse(x + dx, y + dy, 4, 5, WOOD_D, 130)


def draw_props():
    # plain kitchen clock on the empty wall (dots only, no numerals)
    ellipse(534, 204, 70, 70, (90, 52, 30), 70)
    ellipse(528, 196, 68, 68, TEAL)
    ellipse(528, 196, 56, 56, (253, 244, 222))
    for i in range(12):
        a = math.pi * i / 6
        ellipse(528 + 46 * math.sin(a), 196 - 46 * math.cos(a), 4, 4, INK)
    thick_line(528, 196, 528, 158, 9, INK)          # near midnight: the heist hour
    thick_line(528, 196, 500, 214, 9, INK)
    ellipse(528, 196, 8, 8, (214, 96, 84))
    # storage jars on a small wall shelf, clear of the croissant
    rounded_rect(600, 402, 252, 16, 6, (146, 96, 58))
    for x, fill, lid in ((626, (214, 140, 70), (196, 96, 84)),
                         (706, (196, 96, 84), TEAL),
                         (782, (240, 214, 160), (214, 150, 70))):
        rounded_rect(x, 330, 58, 74, 12, (244, 230, 204))
        rounded_rect(x + 5, 352, 48, 47, 9, fill)
        rect(x - 4, 316, 66, 20, lid)
        ellipse(x + 14, 366, 7, 20, (255, 255, 255), 110)


def draw_croissant():
    # soft shadow
    ellipse(748, 852, 258, 32, (90, 52, 30), 75)
    # one crescent silhouette: fat middle, tapered tips curling down,
    # shaded with nested copies of itself, grooves for the rolled segments
    ctrl = [(518, 800), (562, 662), (656, 564), (772, 530), (884, 564),
            (954, 662), (978, 800), (896, 760), (796, 728), (684, 736),
            (592, 772)]
    pts = []
    n = len(ctrl)
    for i in range(n):
        p0, p1, p2, p3 = ctrl[i - 1], ctrl[i], ctrl[(i + 1) % n], ctrl[(i + 2) % n]
        for j in range(10):
            t = j / 10
            pts.append(tuple(
                0.5 * ((2 * p1[k]) + (-p0[k] + p2[k]) * t
                       + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t * t
                       + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t ** 3)
                for k in (0, 1)))
    cx0, cy0 = 748, 664
    layers = [(1.018, 4, (122, 62, 26)),      # outline
              (1.0, 0, (196, 116, 42)),       # baked base
              (0.955, -14, (222, 148, 62)),
              (0.88, -30, (240, 178, 88)),
              (0.74, -48, (250, 202, 120))]
    for scale, dy, color in layers:
        polygon([(cx0 + (x - cx0) * scale, cy0 + (y - cy0) * scale + dy)
                 for x, y in pts], color)
    # plump segment sheen inside the silhouette (no outlines: one pastry)
    for x, y, rx, ry, ang in ((612, 674, 44, 58, 24), (702, 632, 54, 70, 10),
                              (796, 626, 58, 74, -2), (882, 656, 48, 62, -14),
                              (940, 724, 32, 44, -30)):
        rot_ellipse(x, y, rx, ry, ang, (255, 220, 150), 110)
    # grooves where the rolled segments meet, each with a lit edge
    ridges = [((590, 626), (632, 700), (606, 766)),
              ((680, 566), (718, 652), (694, 732)),
              ((784, 538), (810, 636), (790, 724)),
              ((880, 574), (852, 666), (878, 750)),
              ((944, 666), (912, 736), (932, 788))]
    for p0, p1, p2 in ridges:
        curve(p0, p1, p2, 15, (150, 82, 34), 100)
        curve(p0, p1, p2, 6, (128, 64, 28), 160)
        curve((p0[0] + 15, p0[1] + 6), (p1[0] + 15, p1[1] + 6),
              (p2[0] + 15, p2[1] + 2), 6, (255, 226, 162), 150)
    # flaky speckles
    flakes = [(640, 634), (712, 586), (762, 640), (826, 590), (884, 640),
              (736, 570), (806, 574), (614, 702), (922, 702), (772, 682),
              (682, 666), (856, 682)]
    for i, (x, y) in enumerate(flakes):
        rot_ellipse(x, y, 13, 5, -24 + (i % 4) * 16,
                    (160, 88, 36) if i % 2 else (255, 220, 150), 170)
    # crumbs trailing behind (to the right) and underneath
    crumbs = [(986, 806, 10), (950, 842, 8), (900, 858, 9), (838, 866, 7),
              (700, 862, 8), (618, 842, 7), (560, 818, 6), (1002, 762, 7)]
    for x, y, r in crumbs:
        ellipse(x, y, r, r * 0.7, (214, 140, 66))
        ellipse(x - r * 0.3, y - r * 0.3, r * 0.45, r * 0.3, (246, 196, 112))


def draw_rope():
    # loop tied around the croissant's near tip: dark edge, tan core
    for width, color in ((19, (96, 62, 34)), (12, (196, 152, 92))):
        curve((502, 766), (538, 740), (574, 768), width, color)
        curve((500, 808), (536, 834), (576, 806), width, color)
    ellipse(532, 788, 18, 18, (96, 62, 34))
    ellipse(532, 788, 12, 12, (196, 152, 92))
    # taut rope from the knot straight to the hamster's gripping paw
    thick_line(532, 788, 432, 684, 19, (96, 62, 34))
    thick_line(532, 788, 432, 684, 12, (206, 162, 100))
    for t in (0.16, 0.34, 0.52, 0.7, 0.86):
        x = 532 + (432 - 532) * t
        y = 788 + (684 - 788) * t
        thick_line(x - 4, y - 8, x + 5, y + 8, 4.5, (122, 84, 48))


def draw_hamster():
    # shadow + skid marks + motion lines
    ellipse(392, 872, 128, 24, (90, 52, 30), 120)
    for x, y, ln in ((300, 864, 96), (330, 886, 120), (470, 838, 70)):
        thick_line(x, y, x + ln, y - 3, 6, WOOD_D, 110)
    for x, y, ln in ((486, 716, 56), (500, 756, 72), (484, 796, 52)):
        thick_line(x, y, x + ln, y, 7, (146, 96, 58), 170)
    # tail
    ellipse(478, 786, 24, 20, BELLY)
    ellipse(478, 786, 24, 20, FUR_D, 0)
    # braced feet (behind body)
    rot_ellipse(448, 848, 38, 17, -14, FUR_D)
    rot_ellipse(448, 842, 34, 14, -14, PINK)
    # body leaning hard toward the hole (left)
    rot_ellipse(404, 752, 96, 88, -28, INK)
    rot_ellipse(404, 752, 90, 82, -28, FUR)
    rot_ellipse(432, 716, 62, 52, -28, (246, 188, 104))       # back light
    rot_ellipse(372, 792, 62, 56, -28, BELLY)                  # cream belly
    # front foot dug in ahead
    rot_ellipse(330, 856, 40, 17, 10, FUR_D)
    rot_ellipse(330, 850, 36, 14, 10, PINK)
    for dx in (-18, 0, 18):
        thick_line(330 + dx, 842, 330 + dx, 856, 4, (196, 110, 110))
    # ears
    for cx, cy, r in ((382, 618, 32), (312, 606, 27)):
        ellipse(cx, cy, r + 4, r + 4, INK)
        ellipse(cx, cy, r, r, FUR)
        ellipse(cx, cy + 3, r * 0.55, r * 0.55, PINK)
    # head
    ellipse(336, 686, 72, 68, INK)
    ellipse(336, 686, 67, 63, FUR)
    ellipse(312, 716, 52, 42, BELLY)                            # muzzle/cheek
    ellipse(386, 730, 34, 40, BELLY)                            # cheek pouch bulge
    ellipse(288, 736, 20, 13, PINK, 150)                        # blush
    # squeezed-shut determined eye + slanted brow
    polyline([(322, 662), (298, 680), (322, 698)], 9, INK)
    thick_line(292, 640, 330, 654, 10, INK)
    # nose + whiskers
    ellipse(268, 700, 13, 10, (232, 104, 120))
    ellipse(264, 696, 5, 4, (255, 190, 198))
    for dy, ln in ((-8, 52), (2, 58), (12, 50)):
        thick_line(262, 706 + dy, 262 - ln, 700 + dy * 2, 3.4, (120, 84, 60), 200)
    # gritted teeth
    rounded_rect(282, 726, 44, 28, 8, INK)
    rounded_rect(286, 729, 36, 22, 6, (255, 252, 244))
    for x in (295, 304, 313):
        thick_line(x, 730, x, 750, 3.4, INK)
    thick_line(287, 740, 321, 740, 3.4, INK)
    # arm up gripping the rope over the shoulder
    curve((404, 742), (436, 716), (430, 684), 30, FUR_D)
    curve((404, 742), (436, 716), (430, 684), 22, FUR)
    ellipse(430, 682, 19, 17, PINK)
    for dx in (-9, 0, 9):
        thick_line(430 + dx, 670, 430 + dx, 682, 4, (196, 110, 110))
    # other paw braced forward
    curve((356, 776), (316, 800), (300, 832), 26, FUR_D)
    curve((356, 776), (316, 800), (300, 832), 18, FUR)
    ellipse(298, 836, 17, 14, PINK)
    # sweat drops flying off
    drops = [(258, 612, 15, -30), (300, 566, 18, -12), (366, 552, 15, 14),
             (428, 584, 13, 34), (232, 664, 12, -48)]
    for x, y, r, ang in drops:
        rot_ellipse(x, y, r * 0.62, r, ang, (110, 190, 232))
        rot_ellipse(x - r * 0.2, y - r * 0.3, r * 0.2, r * 0.34, ang, (220, 244, 255))
        a = math.radians(ang)
        tip = (x + r * 1.5 * math.sin(a), y - r * 1.5 * math.cos(a))
        polygon([(x - r * 0.5, y - r * 0.4), (x + r * 0.5, y - r * 0.4), tip],
                (110, 190, 232))


def draw_vignette():
    for i in range(26):
        a = int(70 * (1 - i / 26))
        rect(0, i * 2, 1024, 2, (90, 52, 30), a // 2)
        rect(0, 1024 - i * 2 - 2, 1024, 2, (90, 52, 30), a // 2)
        rect(i * 2, 0, 2, 1024, (90, 52, 30), a // 2)
        rect(1024 - i * 2 - 2, 0, 2, 1024, (90, 52, 30), a // 2)


def render():
    draw_background()
    draw_window()
    draw_pendant()
    draw_mouse_hole()
    draw_props()
    draw_croissant()
    draw_rope()
    draw_hamster()
    draw_vignette()


def downsample_png():
    """Average each 2x2 block and encode a 1024x1024 RGB PNG."""
    raw = bytearray()
    src = BUF
    stride = W * 3
    for y in range(1024):
        raw.append(0)
        r0 = (2 * y) * stride
        r1 = r0 + stride
        row = bytearray(1024 * 3)
        for x in range(1024):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            o = x * 3
            row[o] = (src[i0] + src[i0 + 3] + src[i1] + src[i1 + 3]) >> 2
            row[o + 1] = (src[i0 + 1] + src[i0 + 4] + src[i1 + 1] + src[i1 + 4]) >> 2
            row[o + 2] = (src[i0 + 2] + src[i0 + 5] + src[i1 + 2] + src[i1 + 5]) >> 2
        raw += row

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    render()
    parent = os.path.dirname(os.path.abspath(out))
    os.makedirs(parent, exist_ok=True)
    with open(out, "wb") as fh:
        fh.write(downsample_png())


if __name__ == "__main__":
    main()
