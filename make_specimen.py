"""
Procedural 4x2 Technique-Matched Poster Specimen Generator for Modulotile.

Renders 8 framed Swiss/editorial print posters—one for each Modulotile variable
style (Solid, Reverse, Hybrid, Stencil, Dot, Origami, Binary, Color)—where each
poster's artwork is generated using the EXACT geometric rendering technique of
its own font style, modulated by smooth wave fields.

Rendered at 2x supersampling (3200x2160) and downsampled cleanly with Lanczos
to assets/specimen.png (1600x1080).

Usage:
    python make_specimen.py
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Callable, List, Tuple

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).parent
DIST = ROOT / "dist"
ASSETS = ROOT / "assets"

RGB = Tuple[int, int, int]

SCALE = 2
OUT_W, OUT_H = 1600, 1080
W, H = OUT_W * SCALE, OUT_H * SCALE

BG_COLOR: RGB = (18, 19, 22)


# ==============================================================================
# MODULAR TILE PRIMITIVE HELPERS (MIRRORING build_fonts.py TECHNIQUES)
# ==============================================================================
def wave_field(nx: float, ny: float, seed: float = 0.0) -> float:
    """Smooth domain-warped organic scalar field in [0.0, 1.0]."""
    wx = nx + 0.22 * math.sin(ny * math.pi * 2.2 + seed)
    wy = ny + 0.22 * math.cos(nx * math.pi * 2.0 - seed * 0.7)
    v = (
        0.55 * math.sin((wx * 1.9 + wy * 1.4) * math.pi + seed)
        + 0.45 * math.cos((wx * 1.3 - wy * 2.3) * math.pi + seed * 1.3)
    )
    return max(0.0, min(1.0, 0.5 + 0.5 * v))


def draw_quadrant_filled(
    draw: ImageDraw.ImageDraw,
    x: float,
    y: float,
    sz: float,
    orient: int,
    fill: RGB,
    gap: float = 0.0,
) -> None:
    """Draw a filled quarter-circle tile (orient 0:TL, 1:TR, 2:BL, 3:BR) with optional mortar gap."""
    x0, y0 = x + gap, y + gap
    s = max(2.0, sz - 2.0 * gap)
    r = s
    # pieslice bbox is full circle centered at one corner
    if orient == 0:  # ╭ TL outer curve, center at BR (x0+s, y0+s)
        cx, cy = x0 + s, y0 + s
        draw.pieslice([cx - r, cy - r, cx + r, cy + r], 180, 270, fill=fill)
    elif orient == 1:  # ╮ TR outer curve, center at BL (x0, y0+s)
        cx, cy = x0, y0 + s
        draw.pieslice([cx - r, cy - r, cx + r, cy + r], 270, 360, fill=fill)
    elif orient == 2:  # ╰ BL outer curve, center at TR (x0+s, y0)
        cx, cy = x0 + s, y0
        draw.pieslice([cx - r, cy - r, cx + r, cy + r], 90, 180, fill=fill)
    else:  # ╯ BR outer curve, center at TL (x0, y0)
        cx, cy = x0, y0
        draw.pieslice([cx - r, cy - r, cx + r, cy + r], 0, 90, fill=fill)


def draw_quadrant_wireframe(
    draw: ImageDraw.ImageDraw,
    x: float,
    y: float,
    sz: float,
    orient: int,
    fg: RGB,
    bg: RGB,
    wall: float,
    fill_inside: RGB | None = None,
) -> None:
    """
    Draw a 2x2 radial wireframe quadrant (outer arc + mid concentric ring + 45° outer spoke),
    optionally filling the 3 inner sub-cells with `fill_inside` (for Color / COLR poster).
    """
    inner_col = fill_inside if fill_inside is not None else bg
    # Draw outer solid quadrant in fg
    draw_quadrant_filled(draw, x, y, sz, orient, fg, gap=0.0)
    # Cut out inner core & outer ring in inner_col, then draw internal mesh lines in fg!
    if orient == 0:
        cx, cy, a0, a1 = x + sz, y + sz, 180, 270
    elif orient == 1:
        cx, cy, a0, a1 = x, y + sz, 270, 360
    elif orient == 2:
        cx, cy, a0, a1 = x + sz, y, 90, 180
    else:
        cx, cy, a0, a1 = x, y, 0, 90

    r_out = max(2.0, sz - wall)
    # Draw inner solid cutout (inset from all 3 walls)
    draw.pieslice([cx - r_out, cy - r_out, cx + r_out, cy + r_out], a0, a1, fill=inner_col)

    # Restore straight outer walls along the 2 flat edges
    w_int = max(2, int(round(wall)))
    if orient in (0, 2):  # right edge is flat
        draw.rectangle([x + sz - w_int, y, x + sz, y + sz], fill=fg)
    else:  # left edge is flat
        draw.rectangle([x, y, x + w_int, y + sz], fill=fg)
    if orient in (0, 1):  # bottom edge is flat
        draw.rectangle([x, y + sz - w_int, x + sz, y + sz], fill=fg)
    else:  # top edge is flat
        draw.rectangle([x, y, x + sz, y + w_int], fill=fg)

    # Internal mid-ring arc at r = sz * 0.5
    r_mid = sz * 0.5
    draw.arc([cx - r_mid, cy - r_mid, cx + r_mid, cy + r_mid], a0, a1, fill=fg, width=w_int)

    # 45° radial spoke across the outer ring (r_mid -> sz)
    ang = math.radians(0.5 * (a0 + a1))
    p0 = (cx + r_mid * math.cos(ang), cy + r_mid * math.sin(ang))
    p1 = (cx + sz * math.cos(ang), cy + sz * math.sin(ang))
    draw.line([p0, p1], fill=fg, width=w_int)


def draw_square_wireframe(
    draw: ImageDraw.ImageDraw,
    x: float,
    y: float,
    sz: float,
    fg: RGB,
    bg: RGB,
    wall: float,
    fill_inside: RGB | None = None,
) -> None:
    """Draw a 2x2 wireframe square tile (exact Reverse / Color technique)."""
    inner_col = fill_inside if fill_inside is not None else bg
    draw.rectangle([x, y, x + sz, y + sz], fill=fg)
    sub = sz * 0.5
    half = wall * 0.5
    for ix in range(2):
        for iy in range(2):
            cx0 = x + ix * sub + (wall if ix == 0 else half)
            cy0 = y + iy * sub + (wall if iy == 0 else half)
            cx1 = x + (ix + 1) * sub - (wall if ix == 1 else half)
            cy1 = y + (iy + 1) * sub - (wall if iy == 1 else half)
            if cx1 > cx0 + 1 and cy1 > cy0 + 1:
                draw.rectangle([cx0, cy0, cx1, cy1], fill=inner_col)


def draw_chamfered_poly(
    draw: ImageDraw.ImageDraw,
    x0: float,
    y0: float,
    x1: float,
    y1: float,
    chamfer: float,
    fill: RGB,
) -> None:
    hw = 0.5 * (x1 - x0)
    hh = 0.5 * (y1 - y0)
    c = max(0.0, min(chamfer, hw - 1.0, hh - 1.0))
    pts = [
        (x0 + c, y0), (x1 - c, y0),
        (x1, y0 + c), (x1, y1 - c),
        (x1 - c, y1), (x0 + c, y1),
        (x0, y1 - c), (x0, y0 + c),
    ]
    draw.polygon(pts, fill=fill)


# ==============================================================================
# 8 TECHNIQUE-MATCHED ARTWORKS (ONE PER MODULOTILE STYLE)
# ==============================================================================
def art_01_solid(w: int, h: int, bg: RGB, fg: RGB, _: RGB | None = None) -> Image.Image:
    """01 SOLID: Bauhaus modular square + quadrant mosaic whose mortar gaps fuse shut top->bottom."""
    im = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(im)
    cols = 6
    cell = w / cols
    rows = int(math.ceil(h / cell))
    # Rhythmic Bauhaus modular pattern of squares & quadrants
    for r in range(rows):
        t = r / max(1, rows - 1)  # 0 (separated mosaic) -> 1 (fused solid!)
        gap = (1.0 - t) * (cell * 0.14)
        for c in range(cols):
            x, y = c * cell, r * cell
            kind = (r * 3 + c * 5) % 7
            if kind in (0, 3):
                draw.rectangle([x + gap, y + gap, x + cell - gap, y + cell - gap], fill=fg)
            elif kind == 6:
                continue  # intentional Swiss negative space
            else:
                orient = (r + c * 2) % 4
                draw_quadrant_filled(draw, x, y, cell, orient, fg, gap=gap)
    return im


def art_02_reverse(w: int, h: int, bg: RGB, fg: RGB, _: RGB | None = None) -> Image.Image:
    """02 REVERSE: 2x2 wireframe squares & quadrants whose line thickness swells across a wave."""
    im = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(im)
    cols = 5
    cell = w / cols
    rows = int(math.ceil(h / cell))
    for r in range(rows):
        for c in range(cols):
            x, y = c * cell, r * cell
            u = wave_field((c + 0.5) / cols, (r + 0.5) / rows, seed=0.6)
            wall = cell * (0.045 + u * 0.15)  # hairline -> chunky heavy wireframe
            if (r + c) % 3 == 0:
                draw_square_wireframe(draw, x, y, cell, fg, bg, wall)
            else:
                orient = (r * 2 + c) % 4
                draw_quadrant_wireframe(draw, x, y, cell, orient, fg, bg, wall)
    return im


def art_03_hybrid(w: int, h: int, bg: RGB, fg: RGB, _: RGB | None = None) -> Image.Image:
    """03 HYBRID: Solid square monoliths interlocked with transparent 2x2 wireframe quadrant arcs."""
    im = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(im)
    cols = 5
    cell = w / cols
    rows = int(math.ceil(h / cell))
    for r in range(rows):
        for c in range(cols):
            x, y = c * cell, r * cell
            u = wave_field((c + 0.5) / cols, (r + 0.5) / rows, seed=2.1)
            if (r + c) % 2 == 0:
                # Solid square monolith (or bold cutout accent)
                if u > 0.28:
                    draw.rectangle([x, y, x + cell + 1, y + cell + 1], fill=fg)
            else:
                # Wireframe quadrant arc — exact Hybrid duality!
                wall = cell * (0.055 + u * 0.085)
                orient = (r + c // 2) % 4
                draw_quadrant_wireframe(draw, x, y, cell, orient, fg, bg, wall)
    return im


def art_04_stencil(w: int, h: int, bg: RGB, fg: RGB, _: RGB | None = None) -> Image.Image:
    """04 STENCIL: Positive floating 2x2 cutout islands modulating from sparse dots to tight stencil."""
    im = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(im)
    sub_cols = 12
    sub = w / sub_cols
    sub_rows = int(math.ceil(h / sub))
    for r in range(sub_rows):
        for c in range(sub_cols):
            x, y = c * sub, r * sub
            u = wave_field((c + 0.5) / sub_cols, (r + 0.5) / sub_rows, seed=3.4)
            # Island gap shrinks smoothly as u rises (exact Stencil wght axis!)
            gap = sub * (0.36 - u * 0.30)
            draw.rectangle([x + gap, y + gap, x + sub - gap, y + sub - gap], fill=fg)
    return im


def art_05_dot(w: int, h: int, bg: RGB, fg: RGB, _: RGB | None = None) -> Image.Image:
    """05 DOT LED: Fluid wave quantized into a circular LED dot matrix (exact Dot radius axis)."""
    im = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(im)
    cols = 14
    step = w / cols
    rows = int(math.ceil(h / step))
    for r in range(rows):
        for c in range(cols):
            cx = (c + 0.5) * step
            cy = (r + 0.5) * step
            u = wave_field((c + 0.5) / cols, (r + 0.5) / rows, seed=1.3)
            rad = step * (0.11 + (u ** 1.15) * 0.35)
            draw.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=fg)
    return im


def art_06_origami(w: int, h: int, bg: RGB, fg: RGB, _: RGB | None = None) -> Image.Image:
    """06 ORIGAMI: 45° diamond crystals morphing smoothly into chamfered octagonal prisms."""
    im = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(im)
    cols = 10
    step = w / cols
    rows = int(math.ceil(h / step))
    for r in range(rows):
        for c in range(cols):
            x, y = c * step, r * step
            u = wave_field((c + 0.5) / cols, (r + 0.5) / rows, seed=4.7)
            gap = step * (0.16 - u * 0.11)
            inner_half = 0.5 * step - gap
            # Exact Origami chamfer interpolation: sharp diamond -> bold chamfered octagon!
            chamfer = inner_half * (0.95 - u * 0.68)
            draw_chamfered_poly(draw, x + gap, y + gap, x + step - gap, y + step - gap, chamfer, fg)
    return im


def art_07_binary(w: int, h: int, bg: RGB, fg: RGB, _: RGB | None = None) -> Image.Image:
    """07 BINARY: Cryptic checkerboard data-bits with primary/secondary bit modulation."""
    im = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(im)
    cols = 14
    sub = w / cols
    rows = int(math.ceil(h / sub))
    for r in range(rows):
        for c in range(cols):
            x, y = c * sub, r * sub
            u = wave_field((c + 0.5) / cols, (r + 0.5) / rows, seed=5.5)
            is_primary = ((r + c) & 1) == ((r // 2 + c // 2) & 1)
            if is_primary:
                gap = sub * (0.15 - u * 0.09)
            else:
                # Secondary cryptic bit drops to tiny micro-dot in troughs, swells in peaks!
                gap = sub * (0.42 - u * 0.28)
            draw.rectangle([x + gap, y + gap, x + sub - gap, y + sub - gap], fill=fg)
    return im


def art_08_color(w: int, h: int, bg: RGB, fg: RGB, accent: RGB | None = None) -> Image.Image:
    """08 COLOR: Native 2-color stained-glass Truchet tiles (orange inner fill + wireframe mesh!)."""
    im = Image.new("RGB", (w, h), bg)
    draw = ImageDraw.Draw(im)
    fill_col = accent if accent is not None else (255, 90, 31)
    cols = 5
    cell = w / cols
    rows = int(math.ceil(h / cell))
    for r in range(rows):
        for c in range(cols):
            x, y = c * cell, r * cell
            u = wave_field((c + 0.5) / cols, (r + 0.5) / rows, seed=0.9)
            wall = cell * (0.055 + u * 0.085)
            # Mix 2-color wireframe squares and interlocking Truchet quadrants!
            if (r + c) % 4 == 0:
                draw_square_wireframe(draw, x, y, cell, fg, bg, wall, fill_inside=fill_col)
            else:
                orient = ((r & 1) * 2 + (c & 1)) % 4
                draw_quadrant_wireframe(draw, x, y, cell, orient, fg, bg, wall, fill_inside=fill_col)
    return im


# ==============================================================================
# FRAMED EDITORIAL POSTER COMPOSITOR
# ==============================================================================
def draw_vf_text(
    draw: ImageDraw.ImageDraw,
    pos: Tuple[float, float],
    style: str,
    wght: float,
    wdth: float,
    slnt: float,
    size: int,
    text: str,
    color: RGB,
    anchor: str = "la",
    fill_color: RGB | None = None,
) -> None:
    if style == "Color" and fill_color is not None:
        f_fill = ImageFont.truetype(str(DIST / "Modulotile-Stencil-VF.ttf"), size)
        f_fill.set_variation_by_axes([1000 - wght, wdth, slnt])
        draw.text(pos, text, font=f_fill, fill=fill_color, anchor=anchor)
        f_frame = ImageFont.truetype(str(DIST / "Modulotile-Reverse-VF.ttf"), size)
        f_frame.set_variation_by_axes([wght, wdth, slnt])
        draw.text(pos, text, font=f_frame, fill=color, anchor=anchor)
        return

    font = ImageFont.truetype(str(DIST / f"Modulotile-{style}-VF.ttf"), size)
    font.set_variation_by_axes([wght, wdth, slnt])
    draw.text(pos, text, font=font, fill=color, anchor=anchor)


def make_framed_poster(
    pw: int,
    ph: int,
    idx: str,
    style: str,
    title: str,
    subtitle: str,
    art_fn: Callable[[int, int, RGB, RGB, RGB | None], Image.Image],
    frame_bg: RGB,
    art_bg: RGB,
    art_fg: RGB,
    ink: RGB,
    wght: float,
    accent: RGB | None = None,
) -> Image.Image:
    """Compose a framed editorial poster: colored outer border mat + dark art window + type footer."""
    poster = Image.new("RGB", (pw, ph), frame_bg)
    border = int(pw * 0.036)
    art_w = pw - 2 * border
    art_h = int(ph * 0.69)

    # Procedural technique-matched artwork inset inside crisp frame border
    art = art_fn(art_w, art_h, art_bg, art_fg, accent)
    poster.paste(art, (border, border))

    draw = ImageDraw.Draw(poster)
    # Subtle 2px inner bezel around the art window
    draw.rectangle([border, border, border + art_w - 1, border + art_h - 1], outline=art_bg, width=2)

    pad_x = int(pw * 0.058)
    foot_top = border + art_h + int((ph - border - art_h) * 0.14)

    # Huge style headline on left — set in THAT EXACT MODULOTILE STYLE!
    title_size = int(pw * 0.195) if len(title) <= 6 else int(pw * 0.168)
    draw_vf_text(
        draw,
        (pad_x, foot_top),
        style,
        wght=wght,
        wdth=96,
        slnt=0,
        size=title_size,
        text=title,
        color=ink,
        anchor="la",
        fill_color=accent if style == "Color" else None,
    )

    # Sub-label underneath
    sub_y = foot_top + int(title_size * 1.06)
    draw_vf_text(
        draw,
        (pad_x, sub_y),
        "Solid",
        wght=880,
        wdth=92,
        slnt=0,
        size=int(pw * 0.043),
        text=f"MODULOTILE · {subtitle}",
        color=ink,
        anchor="la",
    )

    # Right column Swiss index & emblem
    rx = pw - pad_x
    draw_vf_text(
        draw,
        (rx, foot_top + 4),
        "Solid",
        wght=880,
        wdth=95,
        slnt=0,
        size=int(pw * 0.039),
        text=f"NO.{idx}",
        color=ink,
        anchor="ra",
    )
    draw_vf_text(
        draw,
        (rx, foot_top + int(pw * 0.056)),
        "Solid",
        wght=450,
        wdth=95,
        slnt=0,
        size=int(pw * 0.056),
        text="OFL",
        color=ink,
        anchor="ra",
    )
    draw_vf_text(
        draw,
        (rx, sub_y - 2),
        "Reverse",
        wght=520,
        wdth=100,
        slnt=0,
        size=int(pw * 0.045),
        text="••• ⊕",
        color=ink,
        anchor="ra",
    )

    return poster


def main() -> None:
    ASSETS.mkdir(exist_ok=True)
    canvas = Image.new("RGB", (W, H), BG_COLOR)
    cdraw = ImageDraw.Draw(canvas)

    cols, rows = 4, 2
    margin_x = int(W * 0.046)
    margin_top = int(H * 0.052)
    margin_bot = int(H * 0.052)
    gap_x = int(W * 0.030)
    gap_y = int(H * 0.044)

    pw = (W - 2 * margin_x - (cols - 1) * gap_x) // cols
    ph = (H - margin_top - margin_bot - (rows - 1) * gap_y) // rows

    # Editorial muted-rich palette inspired by screenprint vinyl sleeves + each style's native technique!
    # (idx, style, title, subtitle, art_fn, frame_bg, art_bg, art_fg, ink, wght, accent)
    specs = [
        # Row 1: Warm Sand, Petrol Teal, Periwinkle Violet, Ochre Gold
        ("01", "Solid",   "SOLID",   "MOSAIC",   art_01_solid,   (226, 217, 202), (16, 17, 20), (226, 217, 202), (18, 19, 22),  480, None),
        ("02", "Reverse", "REVERSE", "WIREFRAME",art_02_reverse, (56, 134, 154),  (13, 18, 22), (76, 166, 188),  (12, 16, 20),  540, None),
        ("03", "Hybrid",  "HYBRID",  "ARC MESH", art_03_hybrid,  (126, 114, 218), (15, 14, 24), (144, 132, 236), (15, 14, 24),  460, None),
        ("04", "Stencil", "STENCIL", "CUTOUT",   art_04_stencil, (206, 152, 54),  (17, 16, 14), (220, 166, 66),  (16, 15, 14),  840, None),
        # Row 2: Signal Vermilion, Sage Mint, Blush Rose, Cool Silver + Signal Orange COLR
        ("05", "Dot",     "DOT LED", "MATRIX",   art_05_dot,     (218, 84, 52),   (16, 14, 14), (236, 98, 64),   (16, 14, 14),  840, None),
        ("06", "Origami", "ORIGAMI", "PRISM",    art_06_origami, (118, 186, 148), (14, 19, 17), (132, 204, 164), (14, 19, 17),  740, None),
        ("07", "Binary",  "BINARY",  "CRYPTIC",  art_07_binary,  (224, 126, 162), (18, 14, 17), (238, 142, 178), (18, 14, 17),  620, None),
        ("08", "Color",   "COLOR",   "COLR V0",  art_08_color,   (222, 226, 234), (15, 17, 24), (232, 240, 252), (24, 28, 44),  400, (255, 90, 31)),
    ]

    for i, (idx, style, title, sub, art_fn, fbg, abg, afg, ink, wght, accent) in enumerate(specs):
        r, c = divmod(i, cols)
        px = margin_x + c * (pw + gap_x)
        py = margin_top + r * (ph + gap_y)

        # Subtle gallery drop shadow
        cdraw.rectangle([px + 10, py + 12, px + pw + 10, py + ph + 12], fill=(8, 9, 11))

        poster = make_framed_poster(pw, ph, idx, style, title, sub, art_fn, fbg, abg, afg, ink, wght, accent)
        canvas.paste(poster, (px, py))

    final = canvas.resize((OUT_W, OUT_H), Image.Resampling.LANCZOS)
    out = ASSETS / "specimen.png"
    final.save(out, optimize=True)
    print(f"Saved 8 technique-matched framed posters -> {out} ({out.stat().st_size:,} B)")


if __name__ == "__main__":
    main()
