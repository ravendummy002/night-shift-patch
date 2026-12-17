#!/usr/bin/env python3
"""Night Shift Operator: a retro-futuristic mission patch, drawn from scratch.

Pure standard library. Renders at 2x and box-downsamples to a crisp
1024x1024 PNG written to $MAKEFUN_OUTPUT_DIR/entry.png (or /output/entry.png).
"""
import math
import os
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024 * S           # working canvas; final image is 1024x1024

NAVY = (15, 35, 66)
DEEP = (9, 22, 45)
CREAM = (244, 234, 211)
PAPER = (236, 222, 192)
ORANGE = (238, 108, 42)
AMBER = (255, 178, 66)
TEAL = (38, 166, 154)
RED = (196, 52, 48)
INK = (12, 26, 48)

px = bytearray(W * H * 3)


def put_span(y, x0, x1, col):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    px[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)


def rect(x0, y0, x1, y1, col):
    for y in range(int(y0 * S), int(y1 * S) + 1):
        put_span(y, x0 * S, x1 * S, col)


def circle(cx, cy, r, col):
    for yy in range(int((cy - r) * S), int((cy + r) * S) + 1):
        dy = yy / S - cy
        if abs(dy) > r:
            continue
        dx = math.sqrt(r * r - dy * dy)
        put_span(yy, (cx - dx) * S, (cx + dx) * S, col)


def ring(cx, cy, r_out, r_in, col):
    """Filled annulus, used to re-cut the patch border over the scene."""
    for yy in range(int((cy - r_out) * S), int((cy + r_out) * S) + 1):
        dy = yy / S - cy
        if abs(dy) > r_out:
            continue
        dxo = math.sqrt(r_out * r_out - dy * dy)
        if abs(dy) < r_in:
            dxi = math.sqrt(r_in * r_in - dy * dy)
            put_span(yy, (cx - dxo) * S, (cx - dxi) * S, col)
            put_span(yy, (cx + dxi) * S, (cx + dxo) * S, col)
        else:
            put_span(yy, (cx - dxo) * S, (cx + dxo) * S, col)


def polygon(points, col):
    ys = [p[1] for p in points]
    for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
        y = yy / S
        nodes = []
        n = len(points)
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            put_span(yy, nodes[i] * S, nodes[i + 1] * S, col)


def thick_line(x1, y1, x2, y2, width, col):
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) * 2))
    for i in range(steps + 1):
        t = i / steps
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, col)


def rounded_rect(x0, y0, x1, y1, r, col):
    rect(x0 + r, y0, x1 - r, y1, col)
    rect(x0, y0 + r, x1, y1 - r, col)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        circle(cx, cy, r, col)


def star4(cx, cy, r, col):
    """Four-point sparkle star, the screen-print kind."""
    k = r * 0.22
    polygon([(cx, cy - r), (cx + k, cy - k), (cx + r, cy), (cx + k, cy + k),
             (cx, cy + r), (cx - k, cy + k), (cx - r, cy), (cx - k, cy - k)], col)


# Hand-drawn 5x7 block lettering: bold, geometric, correctly spelled.
FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    ":": ["00000", "00110", "00110", "00000", "00110", "00110", "00000"],
    " ": ["00000"] * 7,
}


def text_width(word, scale, tracking):
    return len(word) * (5 * scale + tracking) - tracking


def draw_text(word, cx, top, scale, col, tracking=None):
    if tracking is None:
        tracking = scale * 1.6
    x = cx - text_width(word, scale, tracking) / 2
    for ch in word:
        glyph = FONT[ch]
        for row in range(7):
            for col_i in range(5):
                if glyph[row][col_i] == "1":
                    rect(x + col_i * scale, top + row * scale,
                         x + (col_i + 1) * scale, top + (row + 1) * scale, col)
        x += 5 * scale + tracking


def draw_arched(word, cx, cy, radius, scale, col, spread_deg):
    """Letters standing on an arc, each rotated to point at the centre."""
    n = len(word)
    for idx, ch in enumerate(word):
        if ch == " ":
            continue
        ang = math.radians(-90 - spread_deg / 2 + spread_deg * idx / (n - 1))
        # local axes: u = right along the arc, v = down toward the centre
        ux, uy = -math.sin(ang), math.cos(ang)
        vx, vy = -math.cos(ang), -math.sin(ang)
        ox = cx + radius * math.cos(ang)
        oy = cy + radius * math.sin(ang)
        glyph = FONT[ch]
        for row in range(7):
            for col_i in range(5):
                if glyph[row][col_i] != "1":
                    continue
                # cell corners in letter space, centred on the glyph
                lx = (col_i - 2.5) * scale
                ly = (row - 3.5) * scale
                pts = []
                for dx, dy in ((-0.7, -0.7), (scale + 0.7, -0.7),
                               (scale + 0.7, scale + 0.7), (-0.7, scale + 0.7)):
                    a, b = lx + dx, ly + dy
                    pts.append((ox + a * ux + b * vx, oy + a * uy + b * vy))
                polygon(pts, col)


def draw_patch():
    cx = cy = 512
    # --- card ground: warm paper with quiet teal halftone in the corners
    rect(0, 0, 1023, 1023, PAPER)
    for gy in range(30, 1024, 54):
        for gx in range(30, 1024, 54):
            if math.hypot(gx - cx, gy - cy) > 494:
                circle(gx, gy, 4, TEAL)

    # --- patch body: orange rim, cream ring, deep navy night sky
    circle(cx, cy, 472, ORANGE)
    circle(cx, cy, 440, CREAM)
    circle(cx, cy, 422, NAVY)

    # --- night sky: crescent moon, sparkle stars, pin stars
    circle(252, 428, 94, CREAM)
    circle(300, 396, 84, NAVY)
    star4(196, 560, 26, TEAL)
    star4(824, 560, 24, CREAM)
    for sx, sy, sr, scol in ((180, 300, 7, CREAM), (850, 390, 7, AMBER),
                             (770, 660, 7, TEAL), (232, 700, 7, CREAM),
                             (452, 168, 6, TEAL), (590, 150, 6, CREAM),
                             (150, 452, 6, AMBER), (884, 478, 6, TEAL)):
        circle(sx, sy, sr, scol)

    # --- orbit swoosh behind the operator, with a little satellite
    tilt = math.radians(-19)
    for i in range(241):
        t = i / 240 * 2 * math.pi
        ex, ey = 408 * math.cos(t), 148 * math.sin(t)
        ox = cx + ex * math.cos(tilt) - ey * math.sin(tilt)
        oy = 566 + ex * math.sin(tilt) + ey * math.cos(tilt)
        circle(ox, oy, 9, TEAL)
    # satellite riding the orbit, right side, clear of the lettering
    sx, sy = 812, 428
    polygon([(sx - 64, sy - 20), (sx - 18, sy - 20), (sx - 18, sy + 20),
             (sx - 64, sy + 20)], TEAL)
    polygon([(sx + 64, sy - 20), (sx + 18, sy - 20), (sx + 18, sy + 20),
             (sx + 64, sy + 20)], TEAL)
    thick_line(sx - 64, sy, sx - 18, sy, 5, NAVY)
    thick_line(sx + 18, sy, sx + 64, sy, 5, NAVY)
    rounded_rect(sx - 20, sy - 26, sx + 20, sy + 26, 8, CREAM)
    circle(sx, sy, 10, ORANGE)

    # --- shoulders: burnt-orange flight suit, teal chest panel
    polygon([(292, 872), (732, 872), (664, 648), (360, 648)], ORANGE)
    polygon([(408, 872), (616, 872), (588, 680), (436, 680)], TEAL)
    polygon([(436, 648), (588, 648), (512, 742)], CREAM)   # collar V
    polygon([(466, 648), (558, 648), (512, 712)], NAVY)
    # suit buttons
    circle(382, 736, 11, CREAM)
    circle(642, 736, 11, CREAM)
    circle(512, 758, 10, AMBER)

    # --- helmet: cream dome, deep visor, one amber night-watch gaze
    circle(cx, 492, 196, CREAM)
    rect(316, 492, 708, 636, CREAM)
    rounded_rect(316, 492, 708, 660, 60, CREAM)
    # helmet stripe over the dome
    for i in range(121):
        t = math.pi + i / 120 * math.pi
        circle(cx + 178 * math.cos(t), 492 + 178 * math.sin(t), 17, ORANGE)
    # visor
    rounded_rect(378, 428, 646, 606, 72, DEEP)
    # amber visor band with two bright eyes
    rounded_rect(414, 486, 610, 540, 27, AMBER)
    circle(468, 513, 17, DEEP)
    circle(556, 513, 17, DEEP)
    circle(474, 507, 6, CREAM)
    circle(562, 507, 6, CREAM)
    # small mouth grille: three teal ticks, calm machine breathing
    for mx in (478, 512, 546):
        rounded_rect(mx - 7, 566, mx + 7, 588, 7, TEAL)
    # forehead plate
    rounded_rect(466, 372, 558, 410, 10, NAVY)
    star4(512, 391, 15, AMBER)
    # headset ear cups + microphone boom
    circle(316, 548, 52, ORANGE)
    circle(708, 548, 52, ORANGE)
    circle(316, 548, 30, NAVY)
    circle(708, 548, 30, NAVY)
    circle(316, 548, 12, AMBER)
    circle(708, 548, 12, AMBER)
    thick_line(708, 576, 628, 618, 13, NAVY)
    circle(620, 620, 17, RED)

    # --- re-cut the patch border so orbit and suit end at the rim
    ring(cx, cy, 472, 440, ORANGE)
    ring(cx, cy, 440, 422, CREAM)
    # stitched dashed ring on the orange rim
    for i in range(72):
        t = i / 72 * 2 * math.pi
        circle(cx + 456 * math.cos(t), cy + 456 * math.sin(t), 6, NAVY)

    # --- lettering: arched name over the dome
    draw_arched("NIGHT SHIFT", cx, cy, 356, 10.5, CREAM, 104)

    # --- ribbon banner across the base
    polygon([(118, 806), (206, 782), (206, 884), (118, 858), (152, 832)], RED)
    polygon([(906, 806), (818, 782), (818, 884), (906, 858), (872, 832)], RED)
    rect(196, 778, 828, 888, ORANGE)
    rect(196, 778, 828, 792, AMBER)
    rect(196, 874, 828, 888, RED)
    draw_text("OPERATOR", cx, 800, 9.5, INK, tracking=14)
    star4(248, 833, 17, CREAM)
    star4(776, 833, 17, CREAM)

    # --- tiny shift-clock plate under the banner, on the rim
    rounded_rect(440, 896, 584, 940, 12, NAVY)
    draw_text("03:00", cx, 905, 4.4, AMBER, tracking=7)


def downsample():
    """2x2 box average from the working canvas to 1024x1024 RGB rows."""
    rows = []
    stride = W * 3
    for y in range(1024):
        top = (2 * y) * stride
        bot = top + stride
        row = bytearray(1024 * 3)
        for x in range(1024):
            i = top + 6 * x
            j = bot + 6 * x
            o = 3 * x
            row[o] = (px[i] + px[i + 3] + px[j] + px[j + 3]) >> 2
            row[o + 1] = (px[i + 1] + px[i + 4] + px[j + 1] + px[j + 4]) >> 2
            row[o + 2] = (px[i + 2] + px[i + 5] + px[j + 2] + px[j + 5]) >> 2
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(
            ">I", zlib.crc32(body) & 0xFFFFFFFF)

    raw = b"".join(b"\x00" + row for row in rows)
    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    draw_patch()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError:
        out_dir = os.path.join(os.getcwd(), "output")
        os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), downsample())


if __name__ == "__main__":
    main()
