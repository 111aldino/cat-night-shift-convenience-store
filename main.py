#!/usr/bin/env python3
"""One image: a cat working the night shift at a convenience store.

Stdlib only. Renders at 2x and box-downsamples to a 1024x1024 PNG.
Scene: a huge tired tabby cashier in a tiny uniform props its cheek on
one paw and scans a fish can with the other, deadpan, while a sleepy
mouse customer pays with a coin bigger than its head. Clock says 3:00.
"""
import math
import os
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024
CW, CH = W * S, H * S

# palette (r, g, b)
INK = (24, 34, 52)         # outline navy
WALL_TOP = (16, 44, 62)
WALL_BOT = (27, 78, 92)
NIGHT = (10, 26, 58)
MOON = (250, 238, 196)
CREAM = (252, 240, 214)
PAPER = (255, 252, 244)
ORANGE = (242, 158, 62)
ORANGE_D = (201, 106, 28)
ORANGE_L = (250, 188, 110)
PINK = (244, 150, 160)
NOSE = (226, 96, 110)
TEAL = (18, 145, 128)
TEAL_D = (12, 106, 96)
TEAL_L = (64, 186, 166)
COUNTER = (20, 92, 104)
COUNTER_D = (14, 66, 78)
GREY = (148, 158, 176)
GREY_D = (96, 108, 130)
GREY_L = (196, 206, 220)
MOUSE = (168, 172, 190)
MOUSE_D = (120, 124, 146)
GOLD = (250, 198, 66)
GOLD_D = (214, 154, 32)
RED = (232, 64, 72)
MINT = (168, 240, 208)
BROWN = (122, 78, 48)


class Canvas:
    def __init__(self):
        self.pix = bytearray(CW * CH * 3)

    def span(self, y, x0, x1, col, alpha=255):
        """Fill one horizontal run on internal row y (1024-space coords)."""
        yi = int(round(y * S))
        if yi < 0 or yi >= CH:
            return
        a = max(0, int(round(x0 * S)))
        b = min(CW - 1, int(round(x1 * S)))
        if b < a:
            return
        base = yi * CW * 3
        if alpha >= 255:
            self.pix[base + a * 3: base + (b + 1) * 3] = bytes(col) * (b - a + 1)
        else:
            t = alpha / 255.0
            u = 1.0 - t
            r, g, bl = col
            for x in range(a, b + 1):
                i = base + x * 3
                self.pix[i] = int(self.pix[i] * u + r * t)
                self.pix[i + 1] = int(self.pix[i + 1] * u + g * t)
                self.pix[i + 2] = int(self.pix[i + 2] * u + bl * t)

    def vgrad(self, top, bot):
        for yi in range(CH):
            t = yi / (CH - 1)
            col = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
            base = yi * CW * 3
            self.pix[base: base + CW * 3] = bytes(col) * CW

    def rect(self, x, y, w, h, col, alpha=255):
        step = 1.0 / S
        yy = y
        while yy < y + h:
            self.span(yy, x, x + w, col, alpha)
            yy += step

    def rrect(self, x, y, w, h, r, col, alpha=255):
        step = 1.0 / S
        yy = y
        while yy <= y + h:
            dy = min(yy - y, y + h - yy)
            inset = 0.0
            if dy < r:
                inset = r - math.sqrt(max(0.0, r * r - (r - dy) ** 2))
            self.span(yy, x + inset, x + w - inset, col, alpha)
            yy += step

    def ellipse(self, cx, cy, rx, ry, col, alpha=255):
        step = 1.0 / S
        yy = cy - ry
        while yy <= cy + ry:
            t = (yy - cy) / ry
            dx = rx * math.sqrt(max(0.0, 1.0 - t * t))
            self.span(yy, cx - dx, cx + dx, col, alpha)
            yy += step

    def circle(self, cx, cy, r, col, alpha=255):
        self.ellipse(cx, cy, r, r, col, alpha)

    def ring(self, cx, cy, r, thick, col, alpha=255):
        step = 1.0 / S
        yy = cy - r
        ri = r - thick
        while yy <= cy + r:
            t = (yy - cy) / r
            dx = r * math.sqrt(max(0.0, 1.0 - t * t))
            if abs(yy - cy) < ri:
                ti = (yy - cy) / ri
                dxi = ri * math.sqrt(max(0.0, 1.0 - ti * ti))
                self.span(yy, cx - dx, cx - dxi, col, alpha)
                self.span(yy, cx + dxi, cx + dx, col, alpha)
            else:
                self.span(yy, cx - dx, cx + dx, col, alpha)
            yy += step

    def poly(self, pts, col, alpha=255):
        ys = [p[1] for p in pts]
        step = 1.0 / S
        yy = min(ys)
        n = len(pts)
        while yy <= max(ys):
            xs = []
            for i in range(n):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % n]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, xs[i], xs[i + 1], col, alpha)
            yy += step

    def line(self, x1, y1, x2, y2, thick, col, alpha=255):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist * 2))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                        thick / 2.0, col, alpha)

    def curve(self, pts, thick, col, alpha=255):
        """Quadratic bezier through pts[0], control pts[1], end pts[2]."""
        (x0, y0), (cx, cy), (x1, y1) = pts
        prev = None
        for i in range(41):
            t = i / 40.0
            x = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * cx + t * t * x1
            y = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * cy + t * t * y1
            if prev:
                self.line(prev[0], prev[1], x, y, thick, col, alpha)
            prev = (x, y)

    def outline_rrect(self, x, y, w, h, r, thick, col=INK):
        self.rrect(x - thick, y - thick, w + 2 * thick, h + 2 * thick,
                   r + thick, col)
        return (x, y, w, h, r)

    def downsample(self):
        out = bytearray(W * H * 3)
        for y in range(H):
            r0 = (2 * y) * CW * 3
            r1 = (2 * y + 1) * CW * 3
            base = y * W * 3
            for x in range(W):
                i0 = r0 + 6 * x
                i1 = r1 + 6 * x
                o = base + 3 * x
                out[o] = (self.pix[i0] + self.pix[i0 + 3] +
                          self.pix[i1] + self.pix[i1 + 3]) >> 2
                out[o + 1] = (self.pix[i0 + 1] + self.pix[i0 + 4] +
                              self.pix[i1 + 1] + self.pix[i1 + 4]) >> 2
                out[o + 2] = (self.pix[i0 + 2] + self.pix[i0 + 5] +
                              self.pix[i1 + 2] + self.pix[i1 + 5]) >> 2
        return bytes(out)


def write_png(path, raw):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    scan = b"".join(b"\x00" + raw[y * W * 3:(y + 1) * W * 3]
                    for y in range(H))
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(scan, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


# ---------------------------------------------------------------- scene bits

def paw(c, cx, cy, scale, col):
    """Little paw print: one pad plus four toes."""
    c.ellipse(cx, cy + 6 * scale, 13 * scale, 10 * scale, col)
    for dx, dy in ((-16, -6), (-6, -12), (5, -12), (15, -6)):
        c.ellipse(cx + dx * scale, cy + dy * scale,
                  5.5 * scale, 7 * scale, col)


def draw_window(c):
    # shop window on the left: night outside, neon OPEN sign
    c.outline_rrect(38, 64, 262, 372, 26, 7)
    c.rrect(38, 64, 262, 372, 26, NIGHT)
    c.circle(232, 142, 40, MOON)
    c.circle(214, 130, 34, NIGHT)                    # crescent bite
    stars = [(76, 104), (128, 84), (168, 150), (92, 196), (262, 210),
             (66, 268), (196, 96), (140, 238)]
    for i, (sx, sy) in enumerate(stars):
        r = 4 if i % 2 else 6
        c.line(sx - r, sy, sx + r, sy, 3, MOON)
        c.line(sx, sy - r, sx, sy + r, 3, MOON)
    # rooftops silhouette along the bottom of the window
    c.poly([(38, 436), (38, 372), (96, 372), (96, 344), (150, 344),
            (150, 388), (214, 388), (214, 356), (300, 356), (300, 436)], INK)
    for wx, wy in ((64, 392), (118, 366), (176, 404), (238, 382), (268, 404)):
        c.rect(wx, wy, 13, 17, GOLD)
    # window cross bars
    c.rect(162, 64, 10, 372, INK)
    c.rect(38, 240, 262, 10, INK)
    # neon OPEN, stroke letters, pink glow
    neon = (255, 110, 168)
    for thick, alpha in ((13, 70), (7, 255)):
        x = 72
        c.ring(x + 18, 292, 21, thick, neon, alpha)              # O
        x += 48
        c.line(x, 310, x, 274, thick, neon, alpha)                # P stem
        c.curve([(x, 274), (x + 34, 272), (x + 30, 292)], thick, neon, alpha)
        c.line(x + 30, 292, x, 292, thick, neon, alpha)
        x += 48
        c.line(x + 26, 274, x, 274, thick, neon, alpha)           # E
        c.line(x, 274, x, 310, thick, neon, alpha)
        c.line(x, 292, x + 20, 292, thick, neon, alpha)
        c.line(x, 310, x + 26, 310, thick, neon, alpha)
        x += 44
        c.line(x, 310, x, 274, thick, neon, alpha)                # N
        c.line(x, 274, x + 28, 310, thick, neon, alpha)
        c.line(x + 28, 310, x + 28, 274, thick, neon, alpha)


def snack_pack(c, x, y, w, h, col, band):
    c.rrect(x, y, w, h, 7, col)
    c.rect(x, y + h * 0.34, w, h * 0.30, band)
    c.circle(x + w / 2, y + h * 0.49, min(w, h) * 0.17, PAPER)


def draw_shelves(c):
    # snack shelves on the right wall
    c.outline_rrect(716, 76, 272, 404, 18, 7)
    c.rrect(716, 76, 272, 404, 18, (24, 62, 78))
    pack_cols = [(232, 84, 96), (250, 198, 66), (84, 190, 220),
                 (140, 210, 110), (244, 140, 60), (176, 132, 230)]
    rows = [(96, 0), (224, 3), (352, 1)]
    for ry, off in rows:
        for i in range(4):
            col = pack_cols[(i + off) % len(pack_cols)]
            band = pack_cols[(i + off + 2) % len(pack_cols)]
            snack_pack(c, 736 + i * 62, ry, 50, 92, col, band)
        c.rect(724, ry + 98, 256, 12, INK)           # shelf board
        for i in range(4):                            # price tags
            c.rrect(748 + i * 62, ry + 112, 26, 13, 3, GOLD)
    # top sign strip with a paw, no words needed
    c.rrect(770, 40, 164, 34, 16, TEAL)
    paw(c, 852, 56, 0.62, CREAM)


def draw_clock(c):
    # wall clock, dead centre above the cat: 3:00 sharp
    c.circle(512, 112, 64, INK)
    c.circle(512, 112, 56, PAPER)
    for k in range(12):
        a = k * math.pi / 6
        r1, r2 = (44, 52) if k % 3 == 0 else (48, 52)
        c.line(512 + r1 * math.sin(a), 112 - r1 * math.cos(a),
               512 + r2 * math.sin(a), 112 - r2 * math.cos(a),
               6 if k % 3 == 0 else 4, INK)
    c.line(512, 112, 512 + 30, 112, 10, INK)          # hour hand on 3
    c.line(512, 112, 512, 112 - 44, 8, INK)           # minute hand on 12
    c.line(512, 112, 512 - 20, 112 + 34, 4, RED)      # second hand droops
    c.circle(512, 112, 8, RED)


def draw_background(c):
    c.vgrad(WALL_TOP, WALL_BOT)
    # warm pool of light behind the cashier
    for r, alpha in ((330, 20), (255, 28), (190, 36)):
        c.ellipse(512, 470, r, r * 0.92, (255, 214, 140), alpha)
    draw_window(c)
    draw_shelves(c)
    draw_clock(c)
    # soft cone of shop light falling on the till
    c.poly([(430, 0), (594, 0), (712, 480), (312, 480)],
           (255, 222, 150), 26)


def draw_tail(c):
    # tail draped over the counter's left corner, tip hanging in front
    c.curve([(296, 740), (278, 824), (312, 902)], 52, INK)
    c.curve([(296, 740), (278, 824), (312, 902)], 40, ORANGE)
    c.curve([(284, 848), (290, 870), (302, 886)], 42, ORANGE_D)
    c.curve([(312, 902), (330, 926), (362, 924)], 38, INK)
    c.curve([(312, 902), (330, 926), (362, 924)], 28, ORANGE_L)


def draw_cat_body(c):
    # torso behind the counter, squeezed into a tiny teal uniform vest
    c.ellipse(512, 790, 238, 215, INK)
    c.ellipse(512, 790, 228, 205, ORANGE)
    # vest: two teal panels over the chest, cream shirt triangle between
    c.poly([(348, 612), (512, 700), (512, 800), (330, 800), (322, 680)], TEAL)
    c.poly([(676, 612), (512, 700), (512, 800), (694, 800), (702, 680)], TEAL)
    c.poly([(438, 622), (586, 622), (512, 716)], CREAM)
    c.line(438, 622, 512, 716, 7, TEAL_D)
    c.line(586, 622, 512, 716, 7, TEAL_D)
    for by in (736, 772):                              # vest buttons
        c.circle(492, by, 9, GOLD)
        c.circle(532, by, 9, GOLD)
    # name tag on the chest panel the scanner arm does not cover
    c.rrect(398, 640, 88, 48, 9, INK)
    c.rrect(402, 644, 80, 40, 7, CREAM)
    paw(c, 428, 665, 0.72, TEAL_D)
    c.rect(450, 654, 24, 6, GREY_D)
    c.rect(450, 666, 17, 6, GREY_D)
    # pen clipped beside the tag, ready for the next customer
    c.rect(492, 646, 10, 36, GOLD)
    c.poly([(492, 646), (502, 646), (497, 634)], INK)
    # collar
    c.poly([(420, 600), (512, 660), (604, 600), (586, 640),
            (512, 700), (438, 640)], TEAL_D)


def draw_cat_head(c):
    cx, cy = 512, 438
    # ears first, behind the head
    for sgn in (-1, 1):
        ex = cx + sgn * 150
        c.poly([(ex - 78, cy - 96), (ex + sgn * 26, cy - 238),
                (ex + 84, cy - 70)], INK)
        c.poly([(ex - 64, cy - 100), (ex + sgn * 22, cy - 218),
                (ex + 70, cy - 76)], ORANGE)
        c.poly([(ex - 34, cy - 108), (ex + sgn * 16, cy - 186),
                (ex + 42, cy - 92)], PINK)
    # head
    c.ellipse(cx, cy, 216, 192, INK)
    c.ellipse(cx, cy, 206, 182, ORANGE)
    # forehead stripes
    for dx, lean in ((-72, -14), (-26, -5), (22, 5), (70, 14)):
        c.line(cx + dx, cy - 176, cx + dx + lean, cy - 118, 17, ORANGE_D)
    # cheek stripes
    for sgn in (-1, 1):
        c.line(cx + sgn * 196, cy - 6, cx + sgn * 150, cy + 4, 14, ORANGE_D)
        c.line(cx + sgn * 192, cy + 44, cx + sgn * 148, cy + 48, 14, ORANGE_D)
    # cream muzzle
    c.ellipse(cx, cy + 96, 118, 80, CREAM)
    c.ellipse(cx - 62, cy + 78, 58, 46, CREAM)
    c.ellipse(cx + 62, cy + 78, 58, 46, CREAM)
    # half-lidded tired eyes: big amber iris, lid slammed halfway down
    for sgn in (-1, 1):
        ex = cx + sgn * 86
        ey = cy - 18
        c.ellipse(ex, ey, 47, 52, INK)
        c.ellipse(ex, ey, 41, 46, PAPER)
        c.ellipse(ex, ey + 12, 30, 34, (240, 176, 48))
        c.ellipse(ex, ey + 14, 13, 30, INK)            # vertical pupil
        c.circle(ex - 12, ey - 2, 8, PAPER)            # glint
        # drooping lid with a heavy lash line
        c.poly([(ex - 46, ey - 52), (ex + 46, ly := ey - 52),
                (ex + 46, ey - 6), (ex, ey + 8), (ex - 46, ey - 6)], ORANGE)
        c.curve([(ex - 46, ey - 6), (ex, ey + 10), (ex + 46, ey - 6)],
                9, INK)
        # eye bag: the night shift written under each eye
        c.curve([(ex - 34, ey + 62), (ex, ey + 76), (ex + 34, ey + 62)],
                6, ORANGE_D)
        # one brow raised, one flat: unimpressed
        if sgn < 0:
            c.curve([(ex - 40, ey - 78), (ex, ey - 92), (ex + 40, ey - 80)],
                    9, ORANGE_D)
        else:
            c.line(ex - 40, ey - 72, ex + 40, ey - 78, 9, ORANGE_D)
    # nose and flat deadpan mouth
    c.poly([(cx - 20, cy + 62), (cx + 20, cy + 62), (cx, cy + 84)], NOSE)
    c.line(cx, cy + 84, cx, cy + 98, 6, INK)
    c.curve([(cx, cy + 98), (cx - 26, cy + 112), (cx - 48, cy + 100)],
            7, INK)
    c.curve([(cx, cy + 98), (cx + 26, cy + 112), (cx + 48, cy + 100)],
            7, INK)
    # whiskers, drooping
    for sgn in (-1, 1):
        for i, dy in enumerate((-6, 16, 38)):
            c.curve([(cx + sgn * 96, cy + 70 + dy),
                     (cx + sgn * 180, cy + 62 + dy + i * 6),
                     (cx + sgn * 252, cy + 84 + dy + i * 10)],
                    5, PAPER)
    # tiny uniform cap, worn at a weary tilt
    c.poly([(cx - 128, cy - 158), (cx + 96, cy - 186), (cx + 132, cy - 128),
            (cx - 96, cy - 104)], TEAL)
    c.curve([(cx - 128, cy - 158), (cx - 10, cy - 206), (cx + 96, cy - 186)],
            10, TEAL_D)
    c.ellipse(cx + 118, cy - 122, 74, 20, TEAL_D)      # brim
    c.ellipse(cx + 118, cy - 128, 74, 18, TEAL)
    paw(c, cx - 8, cy - 146, 0.85, CREAM)              # cap badge


def draw_arms(c):
    # left arm (viewer left): elbow down, paw propping the heavy cheek
    c.curve([(372, 700), (316, 640), (356, 552)], 78, INK)
    c.curve([(372, 700), (316, 640), (356, 552)], 64, ORANGE)
    c.line(322, 624, 366, 610, 15, ORANGE_D)           # arm stripe
    c.ellipse(362, 538, 52, 44, INK)                   # paw on cheek
    c.ellipse(362, 538, 44, 37, ORANGE_L)
    for dx in (-24, 0, 24):                            # toe beans lines
        c.line(362 + dx, 512, 362 + dx, 532, 6, ORANGE_D)
    # right arm stretches out over the counter, scanner in paw
    c.curve([(648, 690), (716, 632), (762, 596)], 76, INK)
    c.curve([(648, 690), (716, 632), (762, 596)], 62, ORANGE)
    c.ellipse(766, 590, 46, 39, INK)
    c.ellipse(766, 590, 38, 32, ORANGE_L)


def draw_register(c):
    # till on the left of the counter
    # screen on a stalk, showing a fish and the total bars
    c.rect(128, 566, 26, 74, GREY_D)
    c.rrect(58, 452, 190, 132, 16, INK)
    c.rrect(68, 462, 170, 112, 12, (16, 60, 66))
    c.ellipse(128, 518, 42, 26, MINT)                  # fish on screen
    c.poly([(164, 518), (196, 494), (196, 542)], MINT)
    c.circle(112, 510, 6, (16, 60, 66))
    c.rrect(84, 552, 62, 10, 5, MINT)                  # total lines
    c.rrect(176, 552, 52, 10, 5, GOLD)
    # till body with key grid and a drawer slot
    c.rrect(64, 632, 252, 112, 14, INK)
    c.rrect(72, 640, 236, 96, 11, GREY)
    for r in range(3):
        for col in range(5):
            shade = (TEAL_L if (r + col) % 4 == 0 else GREY_L)
            c.rrect(88 + col * 42, 654 + r * 26, 34, 19, 5, shade)
    c.rect(88, 728, 200, 7, GREY_D)


def draw_scanner_and_can(c):
    # the can being scanned: tuna, with a fish label and barcode
    c.rrect(664, 668, 104, 78, 10, INK)
    c.rrect(670, 674, 92, 66, 8, (84, 170, 220))
    c.ellipse(716, 676, 46, 10, GREY_L)                # can lid
    c.ellipse(704, 710, 30, 17, PAPER)                 # label fish
    c.poly([(730, 710), (752, 694), (752, 726)], PAPER)
    c.circle(692, 704, 4, INK)
    for i in range(6):                                 # barcode stripes
        c.rect(676 + i * 7, 726, 3 if i % 2 else 5, 12, INK)
    # red beam fanning from the scanner window down onto the can lid
    c.poly([(728, 594), (656, 690), (782, 696)], (255, 72, 84), 150)
    c.line(728, 594, 718, 686, 6, RED, 230)
    c.circle(719, 684, 11, RED)                        # beep dot
    for ang in (200, 245, 290, 335):                   # beep starburst
        a = math.radians(ang)
        c.line(719 + 16 * math.cos(a), 684 + 16 * math.sin(a),
               719 + 30 * math.cos(a), 684 + 30 * math.sin(a), 6, GOLD)
    # barcode scanner gun in the cat's paw: long head, grip dropping down
    c.poly([(706, 534), (812, 546), (806, 600), (764, 600), (756, 646),
            (720, 638), (718, 592), (704, 578)], INK)
    c.poly([(714, 544), (804, 554), (799, 592), (766, 592), (759, 634),
            (728, 628), (726, 588), (713, 574)], GREY_D)
    c.rrect(710, 560, 34, 34, 7, RED)                  # scanner window
    c.rrect(716, 566, 22, 22, 5, (255, 140, 140))
    c.rrect(762, 556, 32, 12, 5, GREY_L)               # top button
    # paw fingers wrapped over the grip
    for dx in (-16, 4, 24):
        c.ellipse(766 + dx, 596, 13, 17, ORANGE_L)
        c.line(766 + dx, 584, 766 + dx, 598, 5, ORANGE_D)


def draw_mouse_customer(c):
    # sleepy mouse customer on the counter, paying with a giant coin
    mx, my = 918, 668
    c.curve([(mx + 34, my + 66), (mx + 78, my + 60), (mx + 84, my + 18)],
            9, PINK)                                   # tail
    # the coin first, bigger than the mouse's head, arms behind the body
    c.circle(mx - 66, my - 58, 46, INK)
    c.circle(mx - 66, my - 58, 40, GOLD)
    c.ring(mx - 66, my - 58, 32, 5, GOLD_D)
    paw(c, mx - 66, my - 56, 1.05, GOLD_D)
    c.line(mx - 26, my + 22, mx - 44, my - 22, 15, MOUSE_D)
    c.line(mx + 26, my + 20, mx - 30, my - 26, 15, MOUSE_D)
    c.ellipse(mx, my + 34, 42, 48, INK)                # body
    c.ellipse(mx, my + 34, 36, 42, MOUSE)
    c.ellipse(mx - 4, my + 48, 24, 30, PAPER)          # belly
    c.circle(mx - 26, my - 34, 24, INK)                # ears
    c.circle(mx + 24, my - 36, 24, INK)
    c.circle(mx - 26, my - 34, 17, MOUSE)
    c.circle(mx + 24, my - 36, 17, MOUSE)
    c.circle(mx - 26, my - 34, 10, PINK)
    c.circle(mx + 24, my - 36, 10, PINK)
    c.ellipse(mx, my - 8, 40, 36, INK)                 # head
    c.ellipse(mx, my - 8, 34, 30, MOUSE)
    c.ellipse(mx - 30, my + 6, 20, 14, PAPER)          # snout toward cat
    c.circle(mx - 48, my + 2, 7, NOSE)
    # one eye shut, one barely open: also on night-shift time
    c.curve([(mx - 26, my - 18), (mx - 14, my - 12), (mx - 2, my - 18)],
            6, INK)
    c.circle(mx + 18, my - 16, 6, INK)
    c.curve([(mx + 8, my - 26), (mx + 18, my - 22), (mx + 28, my - 26)],
            7, MOUSE_D)                                # droopy lid
    for dy in (-4, 6):                                 # whiskers
        c.line(mx - 44, my + 6 + dy, mx - 76, my + dy, 3, PAPER)
    # tiny scarf
    c.rrect(mx - 34, my + 20, 68, 18, 9, RED)
    c.rrect(mx + 16, my + 32, 18, 34, 7, RED)
    # feet
    c.ellipse(mx - 22, my + 80, 18, 9, PINK)
    c.ellipse(mx + 20, my + 80, 18, 9, PINK)
    # both paws gripping the coin's lower rim
    c.circle(mx - 76, my - 20, 11, PINK)
    c.circle(mx - 54, my - 18, 11, PINK)
    # sleepy Z drifting up
    zx, zy = mx + 44, my - 84
    c.line(zx, zy, zx + 26, zy, 7, MINT)
    c.line(zx + 26, zy, zx, zy + 26, 7, MINT)
    c.line(zx, zy + 26, zx + 26, zy + 26, 7, MINT)


def draw_counter(c):
    # counter slab and front, filling the bottom of the frame
    c.rect(0, 756, W, 34, INK)
    c.rect(0, 748, W, 34, CREAM)
    c.rect(0, 748, W, 8, PAPER)
    c.rect(0, 790, W, H - 790, COUNTER)
    c.rect(0, 790, W, 16, TEAL_L)
    # under-counter fridge doors: rows of cold drinks behind glass
    drink_cols = [(232, 84, 96), (250, 198, 66), (84, 190, 220),
                  (140, 210, 110), (244, 140, 60), (176, 132, 230)]
    for pi, px in enumerate((70, 330, 590, 850)):
        c.rrect(px, 838, 190, 140, 14, COUNTER_D)
        c.rrect(px + 10, 848, 170, 120, 10, (18, 74, 88))
        for row in range(2):
            for i in range(4):
                col = drink_cols[(i + row * 2 + pi) % len(drink_cols)]
                dx = px + 26 + i * 40
                dy = 862 + row * 52
                c.rrect(dx, dy, 28, 42, 6, col)
                c.rect(dx, dy + 15, 28, 12, PAPER)
            c.rect(px + 16, 906 + row * 52, 158, 6, GREY_D)
        c.poly([(px + 30, 968), (px + 84, 848), (px + 116, 848),
                (px + 62, 968)], PAPER, 36)            # glass shine
    paw(c, 555, 908, 1.25, TEAL_L)                     # shop paw logo
    # coffee cup keeping the cashier alive, steam curling
    c.rrect(478, 656, 70, 92, 9, INK)
    c.rrect(485, 663, 56, 78, 7, PAPER)
    c.rrect(485, 663, 56, 18, 7, TEAL)
    paw(c, 513, 712, 0.72, TEAL_D)


def main():
    c = Canvas()
    draw_background(c)
    draw_cat_body(c)
    draw_cat_head(c)
    draw_counter(c)          # counter front covers the cat's lower body
    draw_tail(c)             # tail draped over the counter corner
    draw_register(c)
    draw_arms(c)             # paws rest on cheek and over the counter
    draw_scanner_and_can(c)
    draw_mouse_customer(c)
    out = os.environ.get("ENTRY_OUT", "/output/entry.png")
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    size = write_png(out, c.downsample())
    print(f"wrote {out} {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
