#!/usr/bin/env python3
"""Zero-G Ramen Corgi: a deterministic stdlib-only picture.

Draws one 1024x1024 PNG of a cheerful corgi astronaut floating beside a
porthole over Earth, slurping instant ramen whose noodles escape in zero
gravity. Rendering is a tiny supersampled rasteriser written for this entry;
the PNG is encoded with zlib/struct only. No randomness, no assets, no fonts.
"""
import math
import os
import struct
import zlib

W = 1024
SS = 2                      # supersample factor for anti-aliasing
S = W * SS
buf = bytearray(S * S * 3)
clip = None                 # optional (cx, cy, r) circular clip, canvas units


def C(hexs, a=255):
    h = hexs.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16), a)


def span(y, x0, x1, col):
    """Fill one supersampled row segment, honouring the circular clip."""
    if y < 0 or y >= S:
        return
    if clip is not None:
        cx, cy, r = clip[0] * SS, clip[1] * SS, clip[2] * SS
        dy = y - cy
        if abs(dy) >= r:
            return
        dx = math.sqrt(r * r - dy * dy)
        x0 = max(x0, int(cx - dx))
        x1 = min(x1, int(cx + dx))
    x0 = max(0, x0)
    x1 = min(S - 1, x1)
    if x1 < x0:
        return
    base = (y * S + x0) * 3
    n = x1 - x0 + 1
    r, g, b, a = col
    if a >= 255:
        buf[base:base + n * 3] = bytes((r, g, b)) * n
    else:
        ia = 255 - a
        for i in range(base, base + n * 3, 3):
            buf[i] = (r * a + buf[i] * ia) // 255
            buf[i + 1] = (g * a + buf[i + 1] * ia) // 255
            buf[i + 2] = (b * a + buf[i + 2] * ia) // 255


def rect(x, y, w, h, col):
    for yy in range(int(y * SS), int((y + h) * SS)):
        span(yy, int(x * SS), int((x + w) * SS) - 1, col)


def ellipse(cx, cy, rx, ry, col):
    y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS)
    for yy in range(y0, y1 + 1):
        t = ((yy / SS) - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        span(yy, int((cx - dx) * SS), int((cx + dx) * SS), col)


def circle(cx, cy, r, col):
    ellipse(cx, cy, r, r, col)


def ring(cx, cy, r, width, col, a0=0.0, a1=360.0):
    steps = max(24, int(abs(a1 - a0) * r / 90))
    for i in range(steps + 1):
        t = math.radians(a0 + (a1 - a0) * i / steps)
        circle(cx + r * math.cos(t), cy + r * math.sin(t), width / 2, col)


def poly(points, col):
    ys = [p[1] for p in points]
    for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        y = yy / SS
        xs = []
        for i in range(len(points)):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % len(points)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(yy, int(xs[i] * SS), int(xs[i + 1] * SS), col)


def rrect(x, y, w, h, rad, col):
    rect(x + rad, y, w - 2 * rad, h, col)
    rect(x, y + rad, w, h - 2 * rad, col)
    for cx, cy in ((x + rad, y + rad), (x + w - rad, y + rad),
                   (x + rad, y + h - rad), (x + w - rad, y + h - rad)):
        circle(cx, cy, rad, col)


def line(x1, y1, x2, y2, width, col):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(2, int(dist / max(1.0, width * 0.32)))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, col)


def curve(points, width, col):
    """Quadratic/cubic Bezier through 3 or 4 control points, round caps."""
    steps = 90
    for i in range(steps + 1):
        t = i / steps
        if len(points) == 3:
            (ax, ay), (bx, by), (cx, cy) = points
            x = (1 - t) ** 2 * ax + 2 * (1 - t) * t * bx + t * t * cx
            y = (1 - t) ** 2 * ay + 2 * (1 - t) * t * by + t * t * cy
        else:
            (ax, ay), (bx, by), (cx, cy), (dx, dy) = points
            u = 1 - t
            x = u ** 3 * ax + 3 * u * u * t * bx + 3 * u * t * t * cx + t ** 3 * dx
            y = u ** 3 * ay + 3 * u * u * t * by + 3 * u * t * t * cy + t ** 3 * dy
        circle(x, y, width / 2, col)


def sparkle(cx, cy, r, col):
    poly([(cx, cy - r), (cx + r * 0.22, cy - r * 0.22), (cx + r, cy),
          (cx + r * 0.22, cy + r * 0.22), (cx, cy + r),
          (cx - r * 0.22, cy + r * 0.22), (cx - r, cy),
          (cx - r * 0.22, cy - r * 0.22)], col)


def gradient(top, bottom):
    for yy in range(S):
        t = yy / S
        col = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3)) + (255,)
        span(yy, 0, S - 1, col)


# ---------------------------------------------------------------- cabin wall
def cabin():
    gradient(C('#1d3a5f'), C('#0d1b33'))
    # warm light wash from the porthole side
    ellipse(820, 300, 520, 430, C('#3f7fbf', 46))
    ellipse(150, 900, 460, 300, C('#123a5e', 70))
    # wall panels
    for x in (92, 958):
        rect(x, 0, 5, 1024, C('#0a1626', 150))
    rect(0, 888, 1024, 5, C('#0a1626', 130))
    rect(0, 96, 1024, 4, C('#0a1626', 90))
    # rivets
    for x in range(60, 1000, 118):
        for y in (52, 940):
            circle(x, y, 7, C('#33506f'))
            circle(x - 2, y - 2, 2.6, C('#7fa6c9'))
    # little control panel, bottom left
    rrect(52, 700, 168, 128, 18, C('#16304f'))
    rrect(52, 700, 168, 128, 18, C('#ffffff', 0))
    ring(136, 764, 0, 1, C('#16304f'))
    for i, col in enumerate(('#ffcf5c', '#ff7a6b', '#63e6b0', '#6bc7ff')):
        circle(88 + i * 34, 736, 11, C(col))
        circle(84 + i * 34, 732, 3.5, C('#ffffff', 200))
    for i in range(3):
        rrect(76, 764 + i * 20, 118 - i * 26, 9, 4, C('#2c5f8a'))
    # floating sticky note with a paw doodle
    poly([(66, 196), (176, 178), (190, 288), (80, 306)], C('#ffe08a'))
    poly([(66, 196), (176, 178), (182, 216), (72, 234)], C('#ffd35c'))
    ellipse(128, 258, 20, 16, C('#c98f2e'))
    for dx, dy in ((-26, -22), (-9, -30), (9, -30), (26, -22)):
        ellipse(128 + dx, 258 + dy, 7.5, 10, C('#c98f2e'))


def porthole():
    global clip
    cx, cy = 742, 322
    circle(cx + 10, cy + 16, 262, C('#050d1a', 140))       # drop shadow
    circle(cx, cy, 262, C('#8fa9bd'))                       # metal rim
    circle(cx, cy, 244, C('#5d7d95'))
    clip = (cx, cy, 228)
    circle(cx, cy, 230, C('#071226'))                       # deep space
    # stars, fixed pattern
    for i in range(90):
        x = cx - 220 + (i * 173) % 440
        y = cy - 215 + (i * 271) % 360
        r = 1.6 + (i % 4) * 0.9
        circle(x, y, r, C('#ffffff', 120 + (i % 5) * 28))
    sparkle(cx - 150, cy - 140, 15, C('#cfe9ff', 230))
    sparkle(cx + 150, cy - 92, 11, C('#ffffff', 210))
    # Earth rising across the lower half of the window
    ex, ey, er = cx + 26, cy + 300, 330
    circle(ex, ey, er, C('#1b6fd1'))
    circle(ex - 40, ey - 26, er - 8, C('#2b8fe8', 120))
    for (x, y, rx, ry, col) in [
            (cx - 150, cy + 128, 96, 44, '#37b06b'), (cx - 88, cy + 96, 62, 34, '#57c47e'),
            (cx + 92, cy + 150, 118, 50, '#2f9e5f'), (cx + 168, cy + 104, 58, 30, '#6fce8d'),
            (cx - 10, cy + 196, 130, 46, '#3fae6a'), (cx + 40, cy + 118, 44, 22, '#8adca2')]:
        ellipse(x, y, rx, ry, C(col))
    for (x, y, rx, ry) in [(cx - 170, cy + 84, 92, 20), (cx - 30, cy + 142, 120, 24),
                           (cx + 150, cy + 196, 104, 22), (cx + 60, cy + 76, 74, 16),
                           (cx - 120, cy + 216, 96, 20)]:
        ellipse(x, y, rx, ry, C('#ffffff', 205))
        ellipse(x + rx * 0.4, y - 8, rx * 0.55, ry * 0.8, C('#ffffff', 170))
    ring(ex, ey, er - 3, 9, C('#9fdcff', 220), 195, 345)    # atmosphere glow
    ellipse(cx - 120, cy - 150, 130, 52, C('#bfe6ff', 40))  # glass sheen
    clip = None
    ring(cx, cy, 236, 15, C('#c7d8e4'))
    ring(cx, cy, 252, 6, C('#eef6fb', 190), 130, 300)
    for i in range(12):                                     # bolts
        t = math.radians(i * 30 + 12)
        bx, by = cx + 250 * math.cos(t), cy + 250 * math.sin(t)
        circle(bx, by, 10, C('#496a82'))
        circle(bx - 3, by - 3, 3.4, C('#cfe2ef'))


# ---------------------------------------------------------------- the corgi
INK = C('#40260f')
ORANGE = C('#e88a35')
ORANGE_D = C('#c96a1e')
CREAM = C('#fff4e0')
SUIT = C('#f4f7fa')
SUIT_SH = C('#c9d6e2')


def suit_body():
    # tether curling away to the lower left
    curve([(300, 760), (170, 850), (120, 760), (196, 700)], 13, C('#d8b13c'))
    curve([(300, 760), (170, 850), (120, 760), (196, 700)], 5, C('#f6d878'))
    circle(196, 700, 15, C('#8fa9bd'))
    circle(196, 700, 7, C('#496a82'))
    # backpack peeking behind the left shoulder
    rrect(168, 470, 120, 250, 34, C('#dfe9f2'))
    rrect(168, 470, 120, 250, 34, C('#ffffff', 0))
    rrect(188, 500, 80, 62, 14, C('#ff8a5c'))
    circle(228, 610, 26, C('#6bc7ff'))
    circle(220, 602, 8, C('#ffffff', 220))
    rrect(196, 662, 64, 14, 7, C('#9db8cc'))
    line(228, 470, 228, 420, 10, C('#9db8cc'))
    circle(228, 412, 13, C('#ff5c5c'))
    circle(223, 407, 4, C('#ffffff', 230))
    # stubby floating legs, kicked out happily
    line(330, 790, 262, 886, 86, SUIT)
    line(470, 796, 548, 880, 86, SUIT)
    line(330, 790, 262, 886, 86, C('#ffffff', 0))
    ellipse(252, 898, 52, 34, C('#e4572e'))                 # boots
    ellipse(560, 892, 52, 34, C('#e4572e'))
    ellipse(236, 884, 34, 16, C('#ff8a5c'))
    ellipse(544, 878, 34, 16, C('#ff8a5c'))
    ring(292, 842, 40, 12, C('#ffcf5c'), 20, 200)
    ring(512, 840, 40, 12, C('#ffcf5c'), -20, 160)
    # round suit torso
    ellipse(402, 648, 196, 208, SUIT)
    ellipse(452, 700, 158, 168, SUIT_SH)
    ellipse(390, 632, 178, 192, SUIT)
    ellipse(402, 692, 128, 138, C('#ffffff'))               # belly panel
    ring(402, 692, 128, 5, C('#d5e2ec'), 0, 360)
    # chest control box with chunky buttons
    rrect(330, 560, 146, 96, 20, C('#2c5f8a'))
    rrect(342, 572, 122, 34, 10, C('#9fe8ff'))
    for i, col in enumerate(('#ff5c5c', '#ffcf5c', '#63e6b0')):
        circle(362 + i * 42, 632, 14, C(col))
        circle(357 + i * 42, 627, 4.5, C('#ffffff', 220))
    # mission patch: a tiny planet with a ring
    circle(520, 576, 34, C('#274b73'))
    ring(520, 576, 34, 5, C('#ffcf5c'))
    circle(520, 576, 15, C('#ff9f43'))
    ellipse(520, 576, 27, 8, C('#ffe08a', 0))
    line(494, 586, 546, 566, 6, C('#ffe08a'))
    # belt + hose
    curve([(252, 742), (402, 792), (552, 742)], 26, C('#e4572e'))
    rrect(374, 752, 56, 40, 10, C('#ffcf5c'))
    rrect(390, 762, 24, 20, 6, C('#c98f2e'))
    curve([(486, 610), (586, 660), (560, 770), (470, 800)], 20, C('#9db8cc'))
    curve([(486, 610), (586, 660), (560, 770), (470, 800)], 8, C('#dfe9f2'))


def head_and_helmet():
    hx, hy = 402, 372
    # ears first, tall corgi triangles inside the bubble
    poly([(282, 330), (276, 196), (372, 252)], ORANGE)
    poly([(522, 330), (528, 196), (432, 252)], ORANGE)
    poly([(298, 306), (296, 228), (348, 258)], C('#ffb3a0'))
    poly([(506, 306), (508, 228), (456, 258)], C('#ffb3a0'))
    # head
    ellipse(hx, hy + 18, 156, 134, ORANGE)
    ellipse(hx - 96, hy + 66, 62, 54, ORANGE)               # cheeks
    ellipse(hx + 96, hy + 66, 62, 54, ORANGE)
    ellipse(hx, hy + 78, 96, 76, CREAM)                    # muzzle blaze
    poly([(hx - 34, hy - 104), (hx + 34, hy - 104), (hx + 20, hy + 30),
          (hx - 20, hy + 30)], CREAM)
    ellipse(hx - 118, hy + 84, 30, 18, C('#ff9d8a', 190))   # blush
    ellipse(hx + 118, hy + 84, 30, 18, C('#ff9d8a', 190))
    # eyes: big, shiny, locked on the noodles to the right
    for ex in (hx - 66, hx + 66):
        ellipse(ex, hy + 6, 27, 33, C('#ffffff'))
        ellipse(ex + 9, hy + 8, 17, 23, C('#2b1a0c'))
        circle(ex + 15, hy - 4, 6.5, C('#ffffff'))
        circle(ex + 2, hy + 18, 3.2, C('#ffffff', 220))
        curve([(ex - 26, hy - 34), (ex, hy - 46), (ex + 26, hy - 34)], 9, ORANGE_D)
    # nose and the great slurp
    ellipse(hx + 6, hy + 62, 30, 21, C('#33231a'))
    ellipse(hx - 4, hy + 55, 11, 6, C('#8a6a55'))
    ellipse(hx + 26, hy + 112, 40, 34, C('#7c2d20'))        # open mouth
    ellipse(hx + 26, hy + 128, 30, 18, C('#ff8fa3'))        # tongue
    curve([(hx - 58, hy + 96), (hx - 30, hy + 118), (hx - 6, hy + 104)], 8, INK)
    # helmet bubble over everything
    circle(hx, hy, 216, C('#bfe6ff', 34))
    ring(hx, hy, 216, 17, C('#dfe9f2'))
    ring(hx, hy, 216, 6, C('#ffffff', 200), 150, 285)
    curve([(hx - 168, hy - 96), (hx - 120, hy - 168), (hx - 30, hy - 196)],
          17, C('#ffffff', 150))
    curve([(hx + 150, hy + 128), (hx + 186, hy + 60), (hx + 190, hy - 6)],
          11, C('#ffffff', 90))
    # collar ring where bubble meets suit
    ellipse(hx, hy + 214, 132, 26, C('#e4572e'))
    ellipse(hx, hy + 204, 132, 24, C('#ff8a5c'))
    for i in range(7):
        circle(hx - 96 + i * 32, hy + 205, 6.5, C('#ffd9c4'))


def ramen_and_paws():
    # right arm reaching up with chopsticks
    line(548, 600, 656, 512, 74, SUIT)
    ring(596, 556, 38, 11, C('#ffcf5c'), -30, 150)
    # left arm cradling the cup from below
    line(272, 706, 520, 782, 60, SUIT)
    line(272, 706, 520, 782, 60, C('#ffffff', 0))
    # the instant-ramen cup, tilted as it floats
    poly([(548, 636), (742, 606), (716, 790), (574, 812)], C('#e4572e'))
    poly([(548, 636), (742, 606), (734, 668), (556, 698)], C('#fff4e0'))
    poly([(562, 724), (726, 698), (720, 742), (568, 766)], C('#ffcf5c'))
    ellipse(645, 622, 99, 30, C('#fff4e0'))                 # rim
    ellipse(645, 622, 86, 24, C('#f7b733'))                 # broth
    # noodle mound in the cup
    for (x, y, rx, ry) in [(606, 612, 44, 17), (664, 606, 50, 19),
                           (636, 596, 42, 16), (700, 616, 34, 13)]:
        ellipse(x, y, rx, ry, C('#ffd968'))
        curve([(x - rx + 8, y), (x, y - 12), (x + rx - 8, y)], 6, C('#e8a93c'))
    # cup label: a happy swirl bowl
    circle(645, 726, 30, C('#ffffff'))
    curve([(626, 726), (645, 744), (664, 726)], 7, C('#e4572e'))
    curve([(634, 714), (645, 704), (656, 714)], 6, C('#e8a93c'))
    # paws: one under the cup, one gripping the sticks
    ellipse(566, 796, 46, 34, ORANGE)
    for i in range(3):
        line(540 + i * 24, 812, 536 + i * 24, 828, 7, ORANGE_D)
    ellipse(664, 504, 42, 36, ORANGE)
    # chopsticks from paw to mouth
    line(700, 462, 452, 472, 13, C('#8a5a2b'))
    line(706, 492, 458, 502, 13, C('#a06a33'))
    line(700, 462, 452, 472, 5, C('#c98f4e'))
    ellipse(672, 492, 40, 34, ORANGE)                       # paw gripping sticks
    for i in range(3):
        line(650 + i * 20, 514, 646 + i * 20, 530, 7, ORANGE_D)
    # the heroic noodle bundle: cup -> sticks -> mouth, sagging in zero-g
    for k in range(7):
        off = (k - 3) * 9
        curve([(636 + off, 606), (612 + off, 500), (540 + off, 452),
               (452, 486 + off // 2)], 8, C('#ffd968'))
        curve([(636 + off, 606), (612 + off, 500), (540 + off, 452),
               (452, 486 + off // 2)], 3, C('#ffe9a3'))
    # one runaway strand looping over the helmet
    curve([(660, 600), (800, 470), (760, 300), (612, 268)], 8, C('#ffd968'))
    curve([(612, 268), (540, 248), (520, 300), (566, 322)], 8, C('#ffd968'))
    circle(566, 322, 9, C('#ffd968'))
    # floating toppings and broth pearls
    ellipse(812, 560, 34, 26, C('#fff4e0'))                 # halved egg
    circle(812, 560, 15, C('#ffb020'))
    circle(806, 553, 5, C('#ffd968'))
    circle(196, 486, 27, C('#ffffff'))                      # narutomaki
    ring(196, 486, 15, 7, C('#ff8fa3'), 0, 300)
    ring(196, 486, 6, 6, C('#ff8fa3'), 90, 430)
    for (x, y, r) in [(796, 664, 13), (846, 612, 9), (760, 730, 10),
                      (300, 560, 9), (872, 470, 8), (196, 600, 11)]:
        circle(x, y, r, C('#f7b733', 225))
        circle(x - r * 0.35, y - r * 0.35, r * 0.32, C('#ffffff', 230))
    for (x, y) in [(724, 402), (776, 440), (680, 356), (884, 330)]:
        ring(x, y, 12, 7, C('#57c47e'))                     # spring-onion rings
    sparkle(884, 760, 20, C('#ffe08a'))
    sparkle(140, 420, 16, C('#ffe08a', 220))
    sparkle(900, 150, 15, C('#ffffff', 220))
    # gentle float arcs under the boots
    ring(402, 700, 330, 7, C('#6bc7ff', 90), 35, 105)
    ring(402, 700, 372, 6, C('#6bc7ff', 60), 45, 95)



def write_png(path):
    raw = bytearray()
    for y in range(W):
        raw.append(0)
        r0 = (2 * y) * S * 3
        r1 = (2 * y + 1) * S * 3
        for x in range(W):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            raw.append((buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3] + 2) // 4)
            raw.append((buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4] + 2) // 4)
            raw.append((buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5] + 2) // 4)

    def chunk(kind, data):
        c = struct.pack('>I', len(data)) + kind + data
        return c + struct.pack('>I', zlib.crc32(kind + data) & 0xffffffff)

    png = (b'\x89PNG\r\n\x1a\n'
           + chunk(b'IHDR', struct.pack('>IIBBBBB', W, W, 8, 2, 0, 0, 0))
           + chunk(b'IDAT', zlib.compress(bytes(raw), 9))
           + chunk(b'IEND', b''))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'wb') as f:
        f.write(png)


def main():
    cabin()
    porthole()
    suit_body()
    head_and_helmet()
    ramen_and_paws()
    out = os.environ.get('ENTRY_OUT', '/output/entry.png')
    write_png(out)
    print('wrote', out)


if __name__ == '__main__':
    main()
