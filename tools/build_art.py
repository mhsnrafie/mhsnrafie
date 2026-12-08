#!/usr/bin/env python3
"""
Pixel-art SVG generator for the mhsnrafie profile README.

Everything is drawn from an 8x8 bitmap font and integer rectangles, so the
artwork stays crisp at any zoom, needs no external assets, and can be
re-generated after an edit with:

    python tools/build_art.py

Palette is tuned for an Atari 8-bit attract screen: black background, highly
saturated primaries, chunky 4px "pixels", CRT scanlines and a slow sweep.
"""

import math
import os
import random

from font8x8 import FONT

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.normpath(os.path.join(HERE, "..", "assets"))

# ---------------------------------------------------------------- palette ---

SKY = "#05030B"
BEZEL = "#120C20"
BEZEL_DARK = "#08050F"
BEZEL_HI = "#241B3C"
INK = "#0A0614"
INK2 = "#120B22"
GHOST = "#F2F6FF"
WHITE_DIM = "#B9B0D4"
DIM = "#8E82AC"
DIM2 = "#5C5378"
CYAN = "#5AE3F7"
TEAL = "#1FA9BE"
MAGENTA = "#FF5FBF"
PURPLE = "#8B5CF6"
GREEN = "#7DE05C"
YELLOW = "#FFD45E"
ORANGE = "#FF9A3C"
RED = "#FF4D63"
BLUE = "#4D7CFF"

PIXEL = 4  # base sprite cell

# ---------------------------------------------------------------- helpers ---


def text_width(s, scale=2, spacing=1):
    return len(s) * 8 * scale + max(0, len(s) - 1) * spacing * scale


def runs(bits):
    out, start = [], None
    for i, on in enumerate(bits):
        if on and start is None:
            start = i
        elif not on and start is not None:
            out.append((start, i))
            start = None
    if start is not None:
        out.append((start, len(bits)))
    return out


def pixel_text(x, y, s, scale=2, color=GHOST, spacing=1, anchor="left",
               opacity=None, css="", shadow=None):
    """Render text with the 8x8 bitmap font as merged rectangles."""
    s = s.upper()
    w = text_width(s, scale, spacing)
    if anchor == "center":
        x -= w / 2
    elif anchor == "right":
        x -= w
    x, y = int(round(x)), int(round(y))

    cells = []
    for i, ch in enumerate(s):
        g = FONT[ord(ch)] if 0 <= ord(ch) < 128 else FONT[ord("?")]
        gx = x + i * (8 + spacing) * scale
        for ry, row in enumerate(g):
            for c0, c1 in runs([(row >> c) & 1 for c in range(8)]):
                cells.append((gx + c0 * scale, y + ry * scale,
                              (c1 - c0) * scale, scale))

    chunks = []
    if shadow:
        for dx, dy, col, op in shadow:
            chunks.append(rect_group(cells, col, op, x=dx, y=dy))
    chunks.append(rect_group(cells, color, opacity, css=css))
    return "".join(chunks)


def rect_group(cells, color, opacity=None, css="", x=0, y=0):
    op = "" if opacity is None else f' opacity="{opacity}"'
    cls = f' class="{css}"' if css else ""
    body = "".join(
        f'<rect x="{a + x}" y="{b + y}" width="{w}" height="{h}"/>'
        for a, b, w, h in cells
    )
    return f'<g fill="{color}"{op}{cls}>{body}</g>'


def rect(x, y, w, h, fill, opacity=None, stroke=None, sw=1, css="", rx=None):
    a = [f'x="{round(x, 2)}"', f'y="{round(y, 2)}"',
         f'width="{round(w, 2)}"', f'height="{round(h, 2)}"']
    if fill != "none":
        a.append(f'fill="{fill}"')
    else:
        a.append('fill="none"')
    if stroke:
        a.append(f'stroke="{stroke}" stroke-width="{sw}"')
    if rx:
        a.append(f'rx="{rx}"')
    if opacity is not None:
        a.append(f'opacity="{opacity}"')
    if css:
        a.append(f'class="{css}"')
    return "<rect " + " ".join(a) + "/>"


def dotted(x1, x2, y, color=DIM2, size=2, gap=6, opacity=None):
    out = []
    x = x1
    while x < x2:
        out.append((x, y, min(size, x2 - x), size))
        x += size + gap
    return rect_group(out, color, opacity)


def pixel_circle(cx, cy, r, cell, color, opacity=None):
    cells = []
    n = int(r // cell) + 1
    for gy in range(-n, n + 1):
        y = cy + gy * cell
        half = math.sqrt(max(0.0, r * r - (gy * cell) ** 2))
        half = (int(half) // cell) * cell
        if half > 0:
            cells.append((cx - half, y - cell // 2, half * 2, cell))
    return rect_group(cells, color, opacity)


def pixel_ellipse(cx, cy, rx, ry, cell, color, opacity=None):
    cells = []
    n = int(ry // cell) + 1
    for gy in range(-n, n + 1):
        dy = gy * cell
        k = 1 - (dy / ry) ** 2
        if k <= 0:
            continue
        half = (int(rx * math.sqrt(k)) // cell) * cell
        if half > 0:
            cells.append((cx - half, cy + dy - cell // 2, half * 2, cell))
    return rect_group(cells, color, opacity)


def mask_group(mask, x, y, cell, color, opacity=None):
    rows = {}
    for c, r in mask:
        rows.setdefault(r, []).append(c)
    cells = []
    for r, cols in rows.items():
        cols.sort()
        start = prev = cols[0]
        for c in cols[1:] + [None]:
            if c is not None and c == prev + 1:
                prev = c
                continue
            cells.append((x + start * cell, y + r * cell,
                          (prev - start + 1) * cell, cell))
            if c is not None:
                start = prev = c
    return rect_group(cells, color, opacity)


def dilate(mask):
    out = set()
    for c, r in mask:
        out.update({(c + 1, r), (c - 1, r), (c, r + 1), (c, r - 1)})
    return out - mask


def sprite(x, y, rows, cell, colors, outline=None, rim=None, css="", opacity=None):
    width = len(rows[0])
    mask = set()
    for r, row in enumerate(rows):
        assert len(row) == width, f"sprite row {r} is {len(row)} wide, want {width}"
        for c, ch in enumerate(row):
            if ch != ".":
                mask.add((c, r))
    out = ""
    if rim:
        out += mask_group({(c + 1, r) for (c, r) in mask}, x, y, cell, rim, opacity)
    if outline:
        out += mask_group(dilate(mask), x, y, cell, outline, opacity)
    for ch, col in colors.items():
        sub = {(c, r) for (c, r) in mask if rows[r][c] == ch}
        if sub:
            out += mask_group(sub, x, y, cell, col, opacity)
    if css:
        out = f'<g class="{css}">{out}</g>'
    return out


def ghost_mask():
    mask = set()
    for r in range(16):
        if r == 0:
            lo, hi = 5, 11
        elif r == 1:
            lo, hi = 3, 13
        elif r == 2:
            lo, hi = 2, 14
        elif r == 3:
            lo, hi = 1, 15
        else:
            lo, hi = 0, 16
        for c in range(lo, hi):
            mask.add((c, r))
    for r in range(13, 16):
        for c in (4, 5, 10, 11):
            mask.discard((c, r))
    return mask


def ghost(x, y, cell, color, css="", eye_col=SKY, delay=0.0):
    mask = ghost_mask()
    body = mask_group(mask, x, y, cell, color)
    eyes = {(c, r) for r in (4, 5, 6, 7) for c in (3, 4, 5, 10, 11, 12)}
    eye = mask_group(eyes, x, y, cell, GHOST)
    pupils = {(4, 5), (4, 6), (11, 5), (11, 6)}
    # keep the pupils inside the eye rectangles
    pupils = {(c, r) for (c, r) in pupils if (c, r) in eyes}
    pupil = mask_group(pupils, x, y, cell, eye_col)
    inner = body + eye + pupil
    if css:
        inner = f'<g class="{css}" style="animation-delay:{delay}s">{inner}</g>'
    return f'<g transform="translate(0,0)">{inner}</g>'


HUMP = [
    "................",
    ".....HHHHHH.....",
    "....HHHHHHHH....",
    "..hhhhhhhhhhhh..",
    ".HHHHHHHHHHHHHH.",
    ".....SSSSSS.....",
    ".....FFFFFF.....",
    ".....FEFFEF.....",
    "......FFFF......",
    "...##########...",
    "..############..",
    "..############..",
    "..############L.",
    "..############LL",
    "..bbbbbYYbbbbb..",
    "..####....####..",
    "..####....####..",
    "..####....####..",
    "...###....###...",
    "...###....###...",
    "...###....###...",
    "..BBBB....BBBB..",
    "..BBBB....BBBB..",
    "................",
]

HUNTER_COLORS = {
    "H": "#463173",
    "h": "#6A529F",
    "S": "#A87C5C",
    "F": "#E8B98A",
    "E": "#33202E",
    "#": "#2A1F52",
    "b": "#140E2C",
    "Y": "#FFD45E",
    "B": "#0A0714",
    "L": "#FFB03A",
}

SNAKE = [
    "................",
    "...........###..",
    "..........#####.",
    "..........##.##.",
    "..........#####.",
    "..........####..",
    ".........####...",
    "........###.....",
    ".......###......",
    "......###.......",
    ".....###........",
    "....###.........",
    "....##..........",
    "...######.......",
    "..########......",
    "................",
]


def build_frame(W, H, bottom=12, screen_bottom=None, badge=None, accent=CYAN):
    """CRT bezel + screen background. Returns (markup, screen rect)."""
    sx, sy = 12, 10
    sw, sh = W - 24, H - 10 - bottom
    b = [
        rect(0, 0, W, H, BEZEL),
        rect(0, 0, W, 2, "#1E1735"),
        rect(0, H - 2, W, 2, BEZEL_DARK),
        rect(0, 0, 2, H, "#0D0918"),
        rect(W - 2, 0, 2, H, "#0D0918"),
        rect(sx - 1, sy - 1, sw + 2, sh + 2, "#000000"),
        rect(sx, sy, sw, sh, SKY),
        rect(sx, sy, sw, 2, "#0B0716"),
        rect(sx, sy + sh - 2, sw, 2, "#000000"),
    ]
    # bezel screws
    for x, y in ((5, 4), (W - 9, 4), (5, H - 9), (W - 9, H - 9)):
        b.append(rect(x, y, 4, 4, BEZEL_HI))
    if badge:
        b.append(pixel_text(W / 2, H - bottom + 14, badge, 2,
                            color="#7C6FA0", spacing=2, anchor="center"))
        b.append(rect(W / 2 - 190, H - bottom + 6, 380, 1, "#2A2044"))
    elif accent:
        b.append(rect(W / 2 - 60, H - 7, 120, 2, accent, opacity=0.5))
    return "".join(b), (sx, sy, sw, sh)


def stage_box(x, y, label, color, pad=12):
    """A framed STAGE tag. Returns (markup, total width)."""
    w = text_width(label, 2, 1) + pad * 2
    b = [
        rect(x, y, w, 30, "none"),
        rect(x, y, w, 2, color),
        rect(x, y + 28, w, 2, color),
        rect(x, y, 2, 30, color),
        rect(x + w - 2, y, 2, 30, color),
        pixel_text(x + w / 2, y + 7, label, 2, color, spacing=1, anchor="center"),
    ]
    return "".join(b), w


def crt_overlay(W, H, screen, scan_opacity=0.34):
    sx, sy, sw, sh = screen
    return (
        f'<defs>'
        f'<pattern id="scan" width="3" height="3" patternUnits="userSpaceOnUse">'
        f'<rect width="3" height="1.5" fill="#000000"/></pattern>'
        f'<radialGradient id="vig" cx="0.5" cy="0.5" r="0.72">'
        f'<stop offset="0.55" stop-color="#000000" stop-opacity="0"/>'
        f'<stop offset="1" stop-color="#000000" stop-opacity="0.65"/></radialGradient>'
        f'<linearGradient id="sweepg" x1="0" y1="0" x2="0" y2="1">'
        f'<stop offset="0" stop-color="#ffffff" stop-opacity="0"/>'
        f'<stop offset="0.5" stop-color="#ffffff" stop-opacity="0.055"/>'
        f'<stop offset="1" stop-color="#ffffff" stop-opacity="0"/></linearGradient>'
        f'<clipPath id="screenclip"><rect x="{sx}" y="{sy}" width="{sw}" height="{sh}"/></clipPath>'
        f'</defs>'
        f'<g clip-path="url(#screenclip)">'
        f'<rect x="{sx}" y="{sy}" width="{sw}" height="46" fill="url(#sweepg)" class="sweep"/>'
        f'<rect x="{sx}" y="{sy}" width="{sw}" height="{sh}" fill="url(#scan)" opacity="{scan_opacity}"/>'
        f'<rect x="{sx}" y="{sy}" width="{sw}" height="{sh}" fill="url(#vig)"/>'
        f'</g>'
    )


STYLE = """
@keyframes bob { 0%,100% { transform: translateY(0); } 50% { transform: translateY(-7px); } }
@keyframes bob2 { 0%,100% { transform: translateY(-3px); } 50% { transform: translateY(5px); } }
@keyframes blink { 0%,49% { opacity: 1; } 50%,100% { opacity: 0; } }
@keyframes twinkle { 0%,100% { opacity: 0.2; } 50% { opacity: 1; } }
@keyframes sweep { from { transform: translateY(-60px); } to { transform: translateY(440px); } }
@keyframes flicker { 0%,100% { opacity: 1; } 92% { opacity: 1; } 93% { opacity: 0.82; } 95% { opacity: 1; } }
@keyframes flapA { 0%,49% { opacity: 1; } 50%,100% { opacity: 0; } }
@keyframes flapB { 0%,49% { opacity: 0; } 50%,100% { opacity: 1; } }
.bob { animation: bob 3.4s ease-in-out infinite; }
.bob2 { animation: bob2 4.1s ease-in-out infinite; }
.blink { animation: blink 1.05s steps(1,end) infinite; }
.twinkle { animation: twinkle 3s ease-in-out infinite; }
.sweep { animation: sweep 7s linear infinite; }
.flicker { animation: flicker 9s ease-in-out infinite; }
.flapA { animation: flapA 0.44s steps(1,end) infinite; }
.flapB { animation: flapB 0.44s steps(1,end) infinite; }
@media (prefers-reduced-motion: reduce) {
  .bob,.bob2,.blink,.twinkle,.sweep,.flicker,.flapA,.flapB { animation: none; }
  .flapB { opacity: 0; }
}
"""


def svg_doc(W, H, title, desc, body):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
        f'width="{W}" height="{H}" shape-rendering="crispEdges" role="img" '
        f'aria-label="{title}">'
        f"<title>{title}</title><desc>{desc}</desc>"
        f"<style>{STYLE}</style>"
        f"{body}</svg>"
    )


def save(name, W, H, title, desc, body):
    path = os.path.join(OUT, name)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(svg_doc(W, H, title, desc, body))
    return path


# ------------------------------------------------------------------ hero ---


def stars(rnd, x0, x1, y0, y1, count):
    out = []
    for _ in range(count):
        x = rnd.randrange(x0, x1, 2)
        y = rnd.randrange(y0, y1, 2)
        s = rnd.choice([2, 2, 2, 3, 4])
        col = rnd.choice([GHOST, GHOST, CYAN, YELLOW, DIM])
        dur = round(rnd.uniform(2.2, 5.0), 1)
        delay = round(rnd.uniform(-6, 0), 1)
        out.append(
            f'<rect class="twinkle" x="{x}" y="{y}" width="{s}" height="{s}" '
            f'fill="{col}" style="animation-delay:{delay}s;animation-duration:{dur}s"/>'
        )
        if s == 4 and rnd.random() < 0.4:
            out.append(rect(x - 2, y + 1, 1, 2, col, 0.6))
            out.append(rect(x + 5, y + 1, 1, 2, col, 0.6))
    return "".join(out)


def mansion(x, base, color="#120B24", rim="#3A2A5E"):
    """Stepped haunted house silhouette."""
    c = []
    # main body
    c.append(rect(x + 60, base - 88, 200, 88, color))
    # gabled roof (stepped) with a moonlit edge
    for i in range(8):
        w = 200 - i * 22
        c.append(rect(x + 60 + i * 11, base - 88 - (i + 1) * 6, w, 6, color))
        c.append(rect(x + 60 + i * 11, base - 88 - (i + 1) * 6, w, 2, rim))
    # left tower
    c.append(rect(x, base - 116, 34, 116, color))
    c.append(rect(x + 32, base - 116, 2, 116, rim))
    for i in range(3):
        c.append(rect(x + i * 5, base - 116 - (i + 1) * 6, 34 - i * 10, 6, color))
    # right tower
    c.append(rect(x + 286, base - 126, 30, 126, color))
    c.append(rect(x + 284, base - 126, 2, 126, rim))
    for i in range(4):
        c.append(rect(x + 286 + i * 3, base - 126 - (i + 1) * 6, 30 - i * 6, 6, color))
    # chimney
    c.append(rect(x + 208, base - 112, 16, 24, color))
    c.append(rect(x + 204, base - 116, 24, 6, color))
    c.append(rect(x + 204, base - 116, 24, 2, rim))
    # windows with a soft halo
    for wx, wy in ((x + 92, base - 74), (x + 148, base - 74), (x + 224, base - 74),
                   (x + 92, base - 38), (x + 148, base - 38), (x + 224, base - 38),
                   (x + 8, base - 100), (x + 294, base - 118)):
        c.append(rect(wx - 5, wy - 5, 22, 26, YELLOW, 0.07))
        c.append(rect(wx - 2, wy - 2, 16, 20, YELLOW, 0.16))
        c.append(rect(wx, wy, 12, 16, YELLOW, 0.95))
        c.append(rect(wx + 5, wy, 2, 16, "#5E420F"))
        c.append(rect(wx, wy + 7, 12, 2, "#5E420F"))
    # door
    c.append(rect(x + 138, base - 44, 34, 44, "#05030B"))
    for i in range(4):
        c.append(rect(x + 138 + i * 3, base - 44 - (i + 1) * 3, 34 - i * 6, 3, "#05030B"))
    c.append(rect(x + 161, base - 24, 3, 3, YELLOW))
    return "".join(c)


def dead_tree(x, base, color="#100A1E", rim="#2C2050"):
    c = [
        rect(x, base - 78, 5, 78, color),
        rect(x, base - 78, 2, 78, rim),
        rect(x - 16, base - 58, 16, 4, color),
        rect(x - 16, base - 58, 4, 18, color),
        rect(x + 5, base - 66, 18, 4, color),
        rect(x + 19, base - 66, 4, 14, color),
        rect(x - 8, base - 78, 4, 20, color),
        rect(x - 8, base - 78, 12, 4, color),
    ]
    return "".join(c)


def tombstone(x, base, h=26, w=24, color="#6E6888"):
    c = [
        rect(x, base - h + 6, w, h - 6, color),
        rect(x + 4, base - h, w - 8, 8, color),
        rect(x + 8, base - h - 3, w - 16, 4, color),
        rect(x + w // 2 - 1, base - h + 8, 2, 8, "#2A2440"),
        rect(x + w // 2 - 6, base - h + 12, 12, 2, "#2A2440"),
    ]
    return "".join(c)


def bat(x, y, col="#241A3E"):
    f1 = [
        "#.........#",
        "##.......##",
        ".###...###.",
        "...#####...",
        ".....#.....",
    ]
    f2 = [
        "...........",
        "#.#.....#.#",
        ".###...###.",
        "...#####...",
        ".....#.....",
    ]
    a = sprite(x, y, f1, 4, {"#": col})
    b = sprite(x, y, f2, 4, {"#": col})
    return (f'<g class="flapA">{a}</g><g class="flapB">{b}</g>')


def build_hero():
    W, H = 1000, 460
    frame, screen = build_frame(
        W, H, bottom=52,
        badge="GHOST HUNTER II   /   ATARI 8-BIT   /   FREE PLAY")
    sx, sy, sw, sh = screen
    p = [frame]
    rnd = random.Random(1117)

    # --- HUD ------------------------------------------------------------
    p.append(pixel_text(28, 24, "1UP", 2, RED, spacing=1))
    p.append(pixel_text(28 + text_width("1UP", 2) + 10, 24, "000000", 2, GHOST))
    p.append(pixel_text(500, 24, "HIGH SCORE 098700", 2, YELLOW, anchor="center"))
    p.append(pixel_text(970, 24, "STAGE 01", 2, CYAN, anchor="right"))

    # --- title ----------------------------------------------------------
    tx, ty = 72, 54
    p.append(pixel_text(tx, ty, "MOHSEN RAFIE", 8, RED, spacing=1, opacity=0.55,
                        shadow=[(-3, 0, RED, 0.5)]))
    p.append(pixel_text(tx, ty, "MOHSEN RAFIE", 8, CYAN, spacing=1,
                        shadow=[(3, 0, CYAN, 0.5)]))
    p.append(pixel_text(tx, ty, "MOHSEN RAFIE", 8, GHOST, spacing=1,
                        shadow=[(0, 4, "#000000", 0.85)]))

    p.append(pixel_text(500, 136, "ENGINEERING WARLORD", 3, CYAN, spacing=1,
                        anchor="center"))
    p.append(pixel_text(500, 168, "BUILDER OF SYSTEMS / KEEPER OF THE BUILD", 2,
                        DIM, spacing=1, anchor="center"))

    # --- scene ----------------------------------------------------------
    p.append(stars(rnd, 26, 972, 198, 332, 42))
    p.append(bat(136, 208))
    p.append(bat(198, 228))

    # moon + crescent shadow
    p.append(pixel_circle(906, 240, 32, 4, YELLOW))
    p.append(pixel_circle(918, 231, 29, 4, SKY))
    p.append(pixel_circle(898, 246, 4, 4, "#E3B24A"))
    p.append(pixel_circle(890, 230, 3, 4, "#E3B24A"))
    p.append(pixel_circle(902, 256, 2, 4, "#E3B24A"))

    # far and near hills
    p.append(rect(60, 314, 240, 12, "#0C0718"))
    p.append(rect(420, 318, 260, 12, "#0C0718"))
    p.append(rect(760, 310, 180, 12, "#0C0718"))
    p.append(rect(12, 326, 976, 8, "#0C0718"))
    p.append(rect(60, 314, 240, 2, "#1B1233"))
    p.append(rect(12, 334, 976, 10, "#090512"))
    p.append(rect(12, 334, 976, 2, "#1B1233"))

    p.append(dead_tree(316, 344))
    p.append(mansion(356, 344))
    p.append(tombstone(690, 344, 26, 22))
    p.append(tombstone(726, 344, 18, 16))
    p.append(tombstone(752, 344, 30, 26))

    # ground
    p.append(rect(12, 344, 976, 3, "#1A1130"))
    p.append(rect(12, 347, 976, 21, "#0D0819"))
    p.append(dotted(18, 982, 356, "#171028", 2, 6))
    p.append(dotted(24, 976, 362, "#151026", 2, 9))
    for gx in range(30, 980, 26):
        p.append(rect(gx, 338, 2, 6, "#2A1B3D"))
        if gx % 52 == 30:
            p.append(rect(gx + 4, 340, 2, 4, "#241838"))

    # ghosts
    p.append(ghost(70, 246, 4, CYAN, css="bob", delay=0.0))
    p.append(ghost(156, 256, 4, MAGENTA, css="bob2", delay=-1.1))
    p.append(ghost(242, 242, 4, ORANGE, css="bob", delay=-2.0))

    # beam
    p.append(
        '<polygon points="864,278 864,292 316,304 316,240" fill="' + YELLOW +
        '" opacity="0.07"/>')
    p.append(
        '<polygon points="864,282 864,288 316,280 316,262" fill="' + YELLOW +
        '" opacity="0.16"/>')

    # hunter, silhouetted against the moon
    p.append(pixel_circle(864, 282, 12, 4, YELLOW, 0.10))
    p.append(sprite(790, 224, HUMP, 5, HUNTER_COLORS, rim="#3A2A63"))
    p.append(pixel_circle(322, 270, 8, 4, YELLOW, 0.10))
    for dx, dy in ((-4, -2), (2, -6), (6, 2), (-2, 4)):
        p.append(rect(322 + dx, 270 + dy, 2, 2, YELLOW, 0.75))

    # fog
    p.append(rect(12, 300, 976, 10, "#FFFFFF", 0.022))
    p.append(rect(12, 316, 976, 14, "#FFFFFF", 0.015))

    # --- footer row -----------------------------------------------------
    p.append(pixel_text(30, 372, "(C) 2026 HOUSE RAFIE", 2, DIM2, spacing=1))
    p.append(pixel_text(970, 372, "PRESS START", 2, YELLOW, spacing=1,
                        anchor="right", css="blink"))

    body = "".join(p)
    body += crt_overlay(W, H, screen)
    return save("hero.svg", W, H,
                "Ghost Hunter II - Mohsen Rafie",
                "Atari 8-bit style attract screen: pixel title, haunted mansion, "
                "ghosts and a hunter silhouetted against the moon.",
                body)


# --------------------------------------------------------- player select ---


def build_player_select():
    W, H = 1000, 460
    frame, screen = build_frame(W, H, bottom=12, accent=None)
    p = [frame]

    # header
    box, bw = stage_box(24, 21, "STAGE 01", CYAN)
    p.append(box)
    p.append(pixel_text(500, 22, "PLAYER SELECT", 4, GHOST, anchor="center",
                        shadow=[(0, 3, "#000000", 0.75)]))
    for i in range(3):
        p.append(ghost(858 + i * 34, 22, 2, GREEN if i == 2 else CYAN,
                       css="bob2", delay=-0.4 * i))

    # portrait panel
    p.append(rect(60, 88, 300, 344, INK))
    p.append(rect(60, 88, 300, 2, MAGENTA))
    p.append(rect(60, 430, 300, 2, MAGENTA))
    p.append(rect(60, 88, 2, 344, MAGENTA))
    p.append(rect(358, 88, 2, 344, MAGENTA))
    for cx, cy in ((60, 88), (350, 88), (60, 420), (350, 420)):
        p.append(rect(cx, cy, 10, 10, MAGENTA))
    p.append(pixel_text(76, 102, "P1", 2, MAGENTA))
    p.append(pixel_text(344, 102, "READY", 2, GREEN, anchor="right",
                        css="blink"))
    p.append(sprite(138, 130, HUMP, 9, HUNTER_COLORS))
    p.append(pixel_text(210, 356, "HUNTER", 2, WHITE_DIM, anchor="center"))
    p.append(pixel_text(210, 378, "LV 09", 2, CYAN, anchor="center"))
    p.append(pixel_text(210, 402, "PRESS START", 2, GREEN, anchor="center",
                        css="blink"))

    # fields
    fields = [
        ("NAME", "MOHSEN RAFIE", GHOST),
        ("CLASS", "SYSTEMS ENGINEER", GHOST),
        ("FACTION", "HOUSE RAFIE", GHOST),
        ("DOCTRINE", "EVIDENCE-FIRST", GHOST),
        ("STATUS", "ONLINE", GREEN),
    ]
    y = 108
    for label, value, col in fields:
        p.append(pixel_text(392, y, label, 2, DIM))
        lx = 392 + text_width(label, 2) + 16
        vx = 952 - text_width(value, 2)
        p.append(dotted(lx, vx - 8, y + 7, "#2A2044", 2, 6))
        p.append(pixel_text(952, y, value, 2, col, anchor="right"))
        y += 35

    # attributes
    p.append(dotted(392, 952, 300, "#241B3C", 3, 7))
    p.append(pixel_text(392, 312, "ATTRIBUTES", 2, DIM2))
    attrs = [
        ("ARCHITECTURE", 9, CYAN),
        ("BACKEND", 9, GREEN),
        ("INTERFACE", 8, YELLOW),
        ("AI OPS", 8, MAGENTA),
    ]
    y = 334
    for name, score, col in attrs:
        p.append(pixel_text(392, y, name, 2, WHITE_DIM))
        bx = 712
        for i in range(10):
            filled = i < score
            p.append(rect(bx + i * 17, y + 2, 13, 12,
                          col if filled else "#1A1330"))
        p.append(pixel_text(952, y, str(score), 2, col, anchor="right"))
        y += 26

    body = "".join(p)
    body += crt_overlay(W, H, screen)
    return save("player-select.svg", W, H,
                "Player select - Mohsen Rafie",
                "Arcade player-select screen with the hunter portrait and a "
                "self-reported attribute meter.",
                body)


# ------------------------------------------------------------- inventory ---


def gear_icon(x, y, cell, color):
    mask = set()
    cx = cy = 7.5
    for c in range(-8, 9):
        for r in range(-8, 9):
            d = math.hypot(c, r)
            if 4.2 <= d <= 7.6:
                mask.add((c + 8, r + 8))
    for i in range(8):
        a = i * math.pi / 4
        for t in (7.2, 8.0):
            cc = int(round(8 + t * math.cos(a)))
            rr = int(round(8 + t * math.sin(a)))
            for dc in (-1, 0, 1):
                for dr in (-1, 0, 1):
                    p = (cc + dc, rr + dr)
                    if 0 <= p[0] < 16 and 0 <= p[1] < 16:
                        mask.add(p)
    return mask_group(mask - {p for p in mask if math.hypot(p[0] - 8, p[1] - 8) < 4.2},
                      x, y, cell, color)


def db_icon(x, y, cell, color):
    c = []
    for i, yy in enumerate((2, 7, 12)):
        c.append(pixel_ellipse(x + 8 * cell, y + yy * cell + cell // 2,
                               6 * cell, 2 * cell, cell, color))
        c.append(rect(x + 2 * cell, y + yy * cell + cell // 2,
                      12 * cell, 4 * cell, color))
    c.append(pixel_ellipse(x + 8 * cell, y + 2 * cell + cell // 2,
                           6 * cell, 2 * cell, cell, "#0A0614"))
    c.append(pixel_ellipse(x + 8 * cell, y + 2 * cell + cell // 2,
                           4 * cell, 1 * cell, cell, color))
    return "".join(c)


def chip_icon(x, y, cell, color):
    c = [rect(x + 3 * cell, y + 3 * cell, 10 * cell, 10 * cell, color),
         rect(x + 5 * cell, y + 5 * cell, 6 * cell, 6 * cell, "#0A0614")]
    for i in range(4):
        off = (3 + i * 2.5) * cell
        c.append(rect(x + off, y + 1 * cell, cell, 2 * cell, color))
        c.append(rect(x + off, y + 13 * cell, cell, 2 * cell, color))
        c.append(rect(x + 1 * cell, y + off, 2 * cell, cell, color))
        c.append(rect(x + 13 * cell, y + off, 2 * cell, cell, color))
    return "".join(c)


def orb_icon(x, y, cell, color):
    c = [pixel_circle(x + 8 * cell, y + 7 * cell, 5.2 * cell, cell, color),
         pixel_circle(x + 8 * cell, y + 7 * cell, 3.4 * cell, cell, "#0A0614"),
         pixel_circle(x + 8 * cell, y + 7 * cell, 2.6 * cell, cell, color),
         rect(x + 5 * cell, y + 3 * cell, 2 * cell, 2 * cell, GHOST)]
    for i in range(3):
        c.append(rect(x + (4 + i * 2.5) * cell, y + 13 * cell, 2 * cell, cell, color))
    c.append(rect(x + 4 * cell, y + 14 * cell, 8 * cell, cell, color))
    return "".join(c)


def build_inventory():
    W, H = 1000, 340
    frame, screen = build_frame(W, H, bottom=12, accent=None)
    p = [frame]

    box, bw = stage_box(24, 21, "STAGE 02", GREEN)
    p.append(box)
    p.append(pixel_text(bw + 46, 22, "INVENTORY", 4, GHOST))
    p.append(pixel_text(970, 28, "SELF-REPORTED", 2, DIM2, anchor="right"))

    items = [
        ("SERPENT", "LV 09", YELLOW, "snake", "PYTHON"),
        ("ENGINE", "LV 08", CYAN, "gear", "ELECTRON"),
        ("VAULT", "LV 08", GREEN, "db", "SQLITE"),
        ("CHIP", "LV 08", MAGENTA, "chip", ".NET"),
        ("ORACLE", "LV 08", PURPLE, "orb", "DEEPSEEK"),
    ]
    x = 24
    for name, lv, col, icon, tag in items:
        p.append(rect(x, 88, 176, 208, "#0B0618"))
        p.append(rect(x, 88, 176, 2, col))
        p.append(rect(x, 294, 176, 2, col))
        p.append(rect(x, 88, 2, 208, col))
        p.append(rect(x + 174, 88, 2, 208, col))
        p.append(pixel_text(x + 88, 98, tag, 2, col, anchor="center"))
        ix, iy, cell = x + 48, 124, 5
        if icon == "snake":
            p.append(sprite(ix, iy, SNAKE, cell, {"#": col}))
        elif icon == "gear":
            p.append(gear_icon(ix, iy, cell, col))
        elif icon == "db":
            p.append(db_icon(ix, iy, cell, col))
        elif icon == "chip":
            p.append(chip_icon(ix, iy, cell, col))
        else:
            p.append(orb_icon(ix, iy, cell, col))
        p.append(pixel_text(x + 88, 214, name, 2, GHOST, anchor="center"))
        p.append(pixel_text(x + 88, 238, lv, 2, col, anchor="center"))
        level = int(lv.split()[1])
        for i in range(10):
            p.append(rect(x + 28 + i * 12, 264, 8, 8,
                          col if i < level else "#1A1330"))
        x += 192

    body = "".join(p)
    body += crt_overlay(W, H, screen)
    return save("inventory.svg", W, H,
                "Inventory - self-reported loadout",
                "Five arcade item cards: serpent, engine, vault, chip and oracle, "
                "mapping Python, Electron, SQLite, .NET and DeepSeek.",
                body)


# ------------------------------------------------------------ high score ---


def build_scores():
    W, H = 1000, 340
    frame, screen = build_frame(W, H, bottom=12, accent=None)
    p = [frame]

    box, bw = stage_box(24, 21, "STAGE 04", YELLOW)
    p.append(box)
    p.append(pixel_text(bw + 46, 22, "HIGH SCORES", 4, GHOST))
    p.append(pixel_text(970, 28, "TOP 5", 2, DIM2, anchor="right"))

    p.append(pixel_text(48, 82, "RANK", 2, DIM))
    p.append(pixel_text(210, 82, "PLAYER", 2, DIM))
    p.append(pixel_text(952, 82, "SCORE", 2, DIM, anchor="right"))
    p.append(dotted(48, 952, 104, "#241B3C", 3, 7))

    rows = [
        ("1ST", "ARCHITECTURE", "092000", YELLOW),
        ("2ND", "BACKEND SYSTEMS", "090500", GREEN),
        ("3RD", "DOCUMENTATION", "089000", CYAN),
        ("4TH", "DESKTOP INTERFACE", "085000", MAGENTA),
        ("5TH", "AI OPERATIONS", "082000", ORANGE),
    ]
    y = 118
    for i, (rank, name, score, col) in enumerate(rows):
        if i % 2 == 0:
            p.append(rect(40, y - 6, 920, 30, "#FFFFFF", 0.022))
        p.append(pixel_text(48, y, rank, 2, col))
        p.append(pixel_text(210, y, name, 2, GHOST))
        p.append(dotted(210 + text_width(name, 2) + 12, 900, y + 7, "#241B3C", 2, 6))
        p.append(pixel_text(952, y, score, 2, col, anchor="right"))
        y += 38

    p.append(pixel_text(500, 302, "SELF-REPORTED TELEMETRY / NOT A LEADERBOARD", 2,
                        DIM2, anchor="center"))

    body = "".join(p)
    body += crt_overlay(W, H, screen)
    return save("scores.svg", W, H,
                "High scores - self-reported telemetry",
                "Arcade high-score table listing self-reported skill areas.",
                body)


# --------------------------------------------------------------- continue ---


def build_continue():
    W, H = 1000, 240
    p = [rect(0, 0, W, H, SKY)]
    p.append(stars(random.Random(77), 20, 980, 12, 210, 26))
    p.append(rect(0, 0, W, 2, "#1E1735"))
    p.append(rect(0, H - 2, W, 2, BEZEL))

    p.append(pixel_text(500, 30, "CONTINUE?", 6, GHOST, anchor="center",
                        shadow=[(0, 4, "#000000", 0.9), (4, 0, MAGENTA, 0.35),
                                (-4, 0, CYAN, 0.35)]))

    # coin
    cx, cy = 344, 126
    p.append(pixel_circle(cx, cy, 20, 4, YELLOW))
    p.append(pixel_circle(cx, cy, 16, 4, "#C89232"))
    p.append(pixel_circle(cx, cy, 13, 4, YELLOW))
    p.append(pixel_text(cx - 8, cy - 8, "$", 2, "#5C3A08"))

    p.append(pixel_text(390, 114, "INSERT COIN", 3, YELLOW, css="blink"))
    p.append(pixel_text(500, 168, "OPEN A VOX CHANNEL / ISSUE A TRANSMISSION", 2,
                        DIM, anchor="center"))
    p.append(pixel_text(500, 194, "FREE PLAY  /  CREDITS 00", 2, "#4C4468",
                        anchor="center", spacing=2))

    body = "".join(p)
    body += crt_overlay(W, H, (0, 0, W, H))
    return save("continue.svg", W, H,
                "Continue? insert coin",
                "Arcade continue prompt with a blinking insert-coin prompt.",
                body)


# -------------------------------------------------------------- game over ---


def build_gameover():
    W, H = 1000, 260
    p = [rect(0, 0, W, H, SKY)]
    p.append(stars(random.Random(4242), 20, 980, 8, 240, 30))
    p.append(ghost(120, 140, 3, CYAN, css="bob", delay=-0.7))
    p.append(ghost(820, 130, 3, MAGENTA, css="bob2", delay=-1.6))

    p.append(pixel_text(500, 44, "GAME OVER", 7, GHOST, anchor="center",
                        shadow=[(4, 2, RED, 0.55), (-4, -2, CYAN, 0.55),
                                (0, 5, "#000000", 0.9)]))
    p.append(pixel_text(500, 132, "THANKS FOR PLAYING", 2, WHITE_DIM, anchor="center"))
    p.append(dotted(340, 660, 160, "#2A2044", 3, 7))
    p.append(pixel_text(500, 176, "(C) 2026 HOUSE RAFIE", 2, DIM2, anchor="center"))
    p.append(pixel_text(500, 200, "PIXELS / PYTHON / STRONG COFFEE", 2, DIM2,
                        anchor="center"))

    body = "".join(p)
    body += crt_overlay(W, H, (0, 0, W, H))
    return save("gameover.svg", W, H,
                "Game over - thanks for playing",
                "Arcade game-over screen with drifting ghosts.",
                body)


# ---------------------------------------------------------------- divider ---


def build_divider():
    W, H = 1000, 24
    p = [rect(0, 0, W, H, "none")]
    for i in range(0, W, 8):
        col = "#1B1233" if (i // 8) % 2 == 0 else "#241A3E"
        p.append(rect(i, 8, 8, 8, col))
    for i in range(0, W, 200):
        p.append(rect(i, 8, 8, 8, CYAN, 0.55))
        p.append(rect(i + 8, 8, 8, 8, MAGENTA, 0.35))
    p.append(rect(0, 7, W, 1, "#2E2450"))
    p.append(rect(0, 16, W, 1, "#2E2450"))
    return save("divider.svg", W, H, "Divider",
                "Pixel strip divider.", "".join(p))


# ------------------------------------------------------- stage 3 heading ---


def build_stage3():
    W, H = 1000, 88
    p = [rect(0, 0, W, H, SKY)]
    p.append(rect(0, 0, W, 2, "#1E1735"))
    p.append(rect(0, H - 2, W, 2, BEZEL))
    box, bw = stage_box(24, 20, "STAGE 03", MAGENTA)
    p.append(box)
    p.append(pixel_text(bw + 46, 21, "BOSS FIGHTS", 4, GHOST))

    # skull
    skull = [
        "....######....",
        "..##########..",
        ".############.",
        ".############.",
        ".###..##..###.",
        ".###..##..###.",
        ".###..##..###.",
        ".############.",
        "..###.##.###..",
        "..##########..",
        "...##.##.##...",
        "....##.##.....",
        "..............",
    ]
    p.append(sprite(880, 14, skull, 4, {"#": WHITE_DIM}))
    p.append(rect(860, 74, 120, 2, MAGENTA, 0.5))
    return save("stage3.svg", W, H, "Stage 3 - boss fights",
                "Stage 3 heading with a pixel skull.", "".join(p))


# -------------------------------------------------------------------- main ---


def main():
    os.makedirs(OUT, exist_ok=True)
    made = [
        build_hero(),
        build_player_select(),
        build_inventory(),
        build_scores(),
        build_continue(),
        build_gameover(),
        build_divider(),
        build_stage3(),
    ]
    for path in made:
        print("wrote", os.path.relpath(path, os.path.join(HERE, "..")),
              os.path.getsize(path), "bytes")


if __name__ == "__main__":
    main()
