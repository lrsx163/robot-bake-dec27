#!/usr/bin/env python3
"""Ta-Da! -- a tiny flour-dusted robot proudly presents its lopsided sourdough.

Pure stdlib: a small supersampling rasterizer (ellipses, rounded rects,
polygons, thick strokes) drawn at 2x and box-downsampled to 1024x1024,
written as PNG with zlib. No PIL (the grader does not have it).
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2
CW, CH = W * SS, H * SS
buf = bytearray(CW * CH * 3)


def C(hexstr):
    return tuple(int(hexstr[i:i + 2], 16) for i in (1, 3, 5))


def span(y, x0, x1, col):
    if y < 0 or y >= CH:
        return
    x0 = max(0, int(x0)); x1 = min(CW - 1, int(x1))
    if x1 < x0:
        return
    i = (y * CW + x0) * 3
    row = bytes(col) * (x1 - x0 + 1)
    buf[i:i + len(row)] = row


def rect(x0, y0, x1, y1, col):
    for y in range(int(y0 * SS), int(y1 * SS) + 1):
        span(y, x0 * SS, x1 * SS, col)


def ellipse(cx, cy, rx, ry, col):
    for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
        t = (yy / SS - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        span(yy, (cx - dx) * SS, (cx + dx) * SS, col)


def circle(cx, cy, r, col):
    ellipse(cx, cy, r, r, col)


def rrect(x0, y0, x1, y1, r, col):
    rect(x0 + r, y0, x1 - r, y1, col)
    rect(x0, y0 + r, x1, y1 - r, col)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                    (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, col)


def poly(pts, col):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        y = yy / SS
        xs = []
        for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(yy, xs[i] * SS, xs[i + 1] * SS, col)


def line(x1, y1, x2, y2, w, col):
    n = max(2, int(math.hypot(x2 - x1, y2 - y1) * SS / 2))
    for i in range(n + 1):
        t = i / n
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, col)


def arc(cx, cy, rx, ry, a0, a1, w, col):
    n = max(8, int(abs(a1 - a0) * max(rx, ry) / 3))
    prev = None
    for i in range(n + 1):
        a = a0 + (a1 - a0) * i / n
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], w, col)
        prev = p


def blob(cx, cy, r, col, seed=1):
    """Irregular flour-splat blob: overlapping circles on a wobbly ring."""
    circle(cx, cy, r * 0.72, col)
    for i in range(7):
        a = i * 2.399 + seed
        rr = r * (0.55 + 0.25 * math.sin(seed * 3 + i * 1.7))
        circle(cx + rr * math.cos(a), cy + rr * 0.8 * math.sin(a),
               r * 0.42, col)


def sparkle(cx, cy, r, col):
    poly([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22), (cx + r, cy),
          (cx + r * 0.22, cy + r * 0.22), (cx, cy + r),
          (cx - r * 0.22, cy + r * 0.22), (cx - r, cy),
          (cx - r * 0.22, cy - r * 0.22)], col)


FONT = {
    'T': ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    'A': ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    'D': ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    'F': ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    'L': ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    'O': ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    'U': ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    'R': ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    '-': ["00000", "00000", "00000", "01110", "00000", "00000", "00000"],
    '!': ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    ' ': ["00000"] * 7,
}


def text(s, cx, cy, px, col):
    w = len(s) * 6 * px - px
    x = cx - w / 2
    for ch in s:
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == '1':
                    rect(x + gx * px, cy - 3.5 * px + gy * px,
                         x + gx * px + px, cy - 3.5 * px + gy * px + px, col)
        x += 6 * px


# ---------------------------------------------------------------- palette
INK = C('#3a2a33')
WALL_T, WALL_B = C('#ffe9c9'), C('#ffd7a3')
TEAL, TEAL_D = C('#2ea8a0'), C('#1d7a78')
CREAM, CREAM_D = C('#fff6e8'), C('#f2ddba')
PINK = C('#ff9d9d')
CRUST, CRUST_D, CRUMB = C('#d98a3d'), C('#a85d22'), C('#f6c177')
FLOUR = C('#ffffff')
WOOD, WOOD_D = C('#b07a45'), C('#8a5a30')
RED = C('#e4572e')


def background():
    for y in range(H):
        t = y / H
        col = tuple(int(WALL_T[i] + (WALL_B[i] - WALL_T[i]) * t)
                    for i in range(3))
        rect(0, y, W, y + 1, col)
    # faint wall tiles
    for x in range(64, W, 128):
        rect(x, 0, x + 3, 828, C('#f7cf9e'))
    for y in range(96, 828, 128):
        rect(0, y, W, y + 3, C('#f7cf9e'))
    # bunting across the top corners
    cols = [RED, TEAL, C('#f2b134'), PINK]
    for side in (0, 1):
        pts = [(side * W + (1 - 2 * side) * i * 34,
                18 + 46 * math.sin(i / 6 * math.pi)) for i in range(7)]
        for i in range(6):
            line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], 4, INK)
            mx = (pts[i][0] + pts[i + 1][0]) / 2
            my = (pts[i][1] + pts[i + 1][1]) / 2
            poly([(pts[i][0], pts[i][1]), (pts[i + 1][0], pts[i + 1][1]),
                  (mx, my + 44)], cols[(i + side) % 4])
    # checkered floor
    for row in range(3):
        y0 = 828 + row * 66
        for col_i in range(8):
            if (row + col_i) % 2 == 0:
                rect(col_i * 128, y0, col_i * 128 + 128, y0 + 66, C('#e8a06a'))
            else:
                rect(col_i * 128, y0, col_i * 128 + 128, y0 + 66, C('#ffe3bd'))
    rect(0, 824, W, 830, WOOD_D)


def oven():
    rrect(748, 470, 972, 828, 26, C('#46606e'))
    rrect(748, 470, 972, 828, 26, C('#46606e'))
    rrect(776, 548, 944, 716, 18, INK)
    rrect(790, 562, 930, 702, 14, C('#ff9a3d'))
    ellipse(860, 700, 62, 30, C('#ffc46b'))          # glow
    ellipse(860, 668, 44, 24, CRUST_D)               # spare loaf inside
    for i, x in enumerate((800, 848, 896)):
        circle(x, 512, 15, CREAM)
        circle(x, 512, 7, RED if i == 1 else TEAL_D)
    rect(776, 736, 944, 752, C('#33474f'))


def flour_sack():
    # tipped sack, flour spilling out toward the robot
    poly([(96, 828), (120, 700), (238, 676), (272, 828)], C('#e8d3ac'))
    poly([(120, 700), (238, 676), (248, 716), (128, 738)], C('#d9bd8a'))
    ellipse(184, 706, 58, 20, FLOUR)
    text('FLOUR', 186, 782, 6, WOOD_D)
    blob(310, 826, 52, FLOUR, seed=3)
    blob(392, 846, 40, FLOUR, seed=5)
    blob(150, 852, 58, FLOUR, seed=7)


def robot():
    # legs: one planted, one tiptoe (so proud it is nearly floating)
    line(462, 776, 448, 848, 34, TEAL_D)
    line(566, 776, 596, 830, 34, TEAL_D)
    ellipse(438, 862, 52, 20, RED)
    ellipse(612, 844, 50, 19, RED)
    # arms raised high, holding the tray like a trophy
    line(404, 640, 272, 440, 42, TEAL)
    line(272, 440, 258, 332, 38, TEAL)
    line(620, 640, 756, 440, 42, TEAL)
    line(756, 440, 768, 332, 38, TEAL)
    circle(272, 440, 29, TEAL_D)
    circle(756, 440, 29, TEAL_D)
    circle(272, 440, 12, C('#f2b134'))
    circle(756, 440, 12, C('#f2b134'))
    # body
    rrect(370, 584, 654, 808, 78, INK)
    rrect(378, 592, 646, 800, 74, TEAL)
    ellipse(512, 706, 104, 92, C('#57c4ba'))
    # apron
    poly([(448, 624), (576, 624), (604, 792), (420, 792)], FLOUR)
    poly([(448, 624), (576, 624), (584, 668), (440, 668)], C('#f3e6cf'))
    rrect(478, 724, 546, 774, 10, C('#f3e6cf'))       # pocket
    blob(470, 700, 30, C('#efe3cc'), seed=11)         # floury handprint-ish
    blob(566, 756, 24, C('#efe3cc'), seed=13)
    circle(512, 700, 24, TEAL_D)                       # chest gauge
    circle(512, 700, 18, CREAM)
    line(512, 700, 524, 688, 6, RED)
    # neck + head
    rect(486, 566, 538, 606, TEAL_D)
    ellipse(512, 486, 190, 148, INK)
    ellipse(512, 486, 182, 140, CREAM)
    # ear dials
    circle(332, 492, 30, TEAL)
    circle(332, 492, 15, C('#f2b134'))
    circle(692, 492, 30, TEAL)
    circle(692, 492, 15, C('#f2b134'))
    # flour dusted all over the head, one splat over the left cheek
    blob(404, 402, 46, FLOUR, seed=17)
    blob(620, 388, 38, FLOUR, seed=19)
    blob(392, 540, 42, FLOUR, seed=23)
    blob(648, 552, 34, FLOUR, seed=29)
    # eyes: huge, looking UP at the loaf, starry with pride
    for cx in (450, 574):
        ellipse(cx, 478, 34, 42, INK)
        circle(cx + 6, 458, 13, FLOUR)
        circle(cx - 12, 486, 6, FLOUR)
    # raised proud brows
    arc(450, 446, 40, 26, math.pi * 1.12, math.pi * 1.88, 9, INK)
    arc(574, 446, 40, 26, math.pi * 1.12, math.pi * 1.88, 9, INK)
    # rosy cheeks
    ellipse(402, 536, 34, 20, PINK)
    ellipse(622, 536, 34, 20, PINK)
    # open beaming smile with a little tongue
    arc(512, 516, 52, 44, math.pi * 0.08, math.pi * 0.92, 11, INK)
    ellipse(512, 556, 30, 17, C('#8a3b4a'))
    ellipse(512, 564, 20, 10, PINK)
    # antenna bent sideways by the effort, bulb dusted in flour
    line(640, 372, 716, 300, 13, TEAL_D)
    circle(726, 292, 26, C('#f2b134'))
    circle(726, 292, 26, C('#f2b134'))
    blob(718, 278, 20, FLOUR, seed=31)
    # rivets + panel seam so the head reads as a little machine
    for cx, cy in ((368, 430), (656, 430), (386, 586), (638, 586)):
        circle(cx, cy, 8, TEAL_D)
    arc(512, 486, 158, 118, math.pi * 0.18, math.pi * 0.82, 5, CREAM_D)
    # hands gripping the tray
    circle(258, 322, 32, CREAM)
    circle(768, 322, 32, CREAM)
    blob(258, 308, 24, FLOUR, seed=37)
    blob(768, 308, 24, FLOUR, seed=41)


def loaf():
    # tray
    ellipse(512, 322, 272, 34, WOOD_D)
    ellipse(512, 314, 272, 34, WOOD)
    ellipse(512, 310, 238, 26, C('#c98f55'))
    # the hilariously lopsided loaf: left side ballooned sky-high,
    # right side collapsed and drooping over the tray edge
    pts = []
    shape = [(252, 306), (238, 238), (268, 160), (340, 100), (438, 72),
             (532, 84), (606, 128), (672, 192), (742, 238), (798, 276),
             (806, 312), (748, 332), (700, 318), (640, 330), (560, 318),
             (470, 330), (380, 318), (300, 330)]
    # smooth the polygon with a closed Catmull-Rom spline
    n = len(shape)
    for i in range(n):
        p0, p1, p2, p3 = (shape[(i - 1) % n], shape[i],
                          shape[(i + 1) % n], shape[(i + 2) % n])
        for j in range(10):
            t = j / 10
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t +
                       (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t * t +
                       (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t ** 3)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t +
                       (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t * t +
                       (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t ** 3)
            pts.append((x, y))
    poly(pts, CRUST_D)
    inner = [(512 + (x - 512) * 0.94, 300 + (y - 300) * 0.92)
             for x, y in pts]
    poly(inner, CRUST)
    inner2 = [(470 + (x - 470) * 0.82, 300 + (y - 300) * 0.78)
              for x, y in pts]
    poly(inner2, CRUMB)
    # a bubble-ear on the tall side, a drip on the collapsed side
    circle(352, 118, 34, CRUST)
    circle(352, 118, 22, CRUMB)
    ellipse(792, 322, 26, 40, CRUST)
    ellipse(792, 322, 15, 27, CRUMB)
    # scoring slashes across the dome
    for x1, y1, x2, y2 in ((330, 210, 420, 150), (452, 196, 548, 132),
                           (566, 224, 646, 172)):
        line(x1, y1, x2, y2, 20, CREAM)
        line(x1, y1 - 10, x2, y2 - 10, 8, CRUST_D)
    # flour dusting on top + crumbs escaping
    blob(430, 104, 34, FLOUR, seed=43)
    blob(548, 122, 26, FLOUR, seed=47)
    blob(664, 232, 24, FLOUR, seed=53)
    for cx, cy, r in ((238, 348, 9), (820, 380, 11), (760, 424, 8),
                      (262, 424, 7), (858, 320, 7)):
        circle(cx, cy, r, CRUST)
    # sesame seeds scattered over the dome
    for cx, cy in ((372, 252), (452, 262), (540, 248), (618, 268),
                   (410, 288), (578, 292), (486, 290)):
        ellipse(cx, cy, 9, 5, CREAM)
    # steam curls of fresh-baked pride
    for cx in (420, 540, 650):
        pts2 = [(cx + 16 * math.sin(t * 2.6), 66 - t * 52)
                for t in (i / 20 for i in range(21))]
        for a, b in zip(pts2, pts2[1:]):
            line(a[0], a[1], b[0], b[1], 9, C('#ffffff'))
    # sparkles: the presentation moment
    for cx, cy, r in ((196, 196, 30), (856, 168, 36), (884, 300, 24),
                      (150, 330, 22), (640, 66, 24)):
        sparkle(cx, cy, r, C('#f2b134'))


def speech():
    ellipse(178, 122, 132, 60, INK)
    ellipse(178, 122, 126, 54, FLOUR)
    poly([(238, 160), (322, 246), (196, 172)], FLOUR)
    text('TA-DA!', 178, 122, 7, RED)


def foreground_flour():
    blob(512, 884, 66, FLOUR, seed=59)
    blob(660, 902, 46, FLOUR, seed=61)
    blob(368, 916, 44, FLOUR, seed=67)
    # little flour footprints marching away from the sack
    for cx, cy in ((330, 884), (392, 906), (452, 888)):
        ellipse(cx, cy, 16, 10, C('#fff3dd'))


def draw():
    background()
    oven()
    flour_sack()
    robot()
    loaf()
    speech()
    foreground_flour()


def write_png(path):
    # box-downsample SS x SS
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            r = g = b = 0
            for dy in range(SS):
                i = ((y * SS + dy) * CW + x * SS) * 3
                for dx in range(SS):
                    j = i + dx * 3
                    r += buf[j]; g += buf[j + 1]; b += buf[j + 2]
            n = SS * SS
            raw += bytes((r // n, g // n, b // n))

    def chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)

    png = (b'\x89PNG\r\n\x1a\n'
           + chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0))
           + chunk(b'IDAT', zlib.compress(bytes(raw), 9))
           + chunk(b'IEND', b''))
    with open(path, 'wb') as f:
        f.write(png)
    try:
        os.chmod(path, 0o644)
    except OSError:
        pass
    return len(png)


def main():
    draw()
    out = '/output/entry.png'
    try:
        os.makedirs('/output', exist_ok=True)
    except OSError:
        out = 'entry.png'
    size = write_png(out)
    print(f'wrote {out}: {W}x{H}, {size} bytes')


if __name__ == '__main__':
    main()
