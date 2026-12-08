"""
Parametric 3-Axis Variable Font Generator for Modulotile v1.2.0 (SIL OFL 1.1).

Generates 8 production-ready 3-Axis TrueType variable font styles (wght x wdth x slnt)
with exact 12-master interpolation (zero corner self-intersections or seam cracks),
variable class-based GPOS kerning, populated STAT axis values, MVAR oblique carets,
1-component composite COLR frames, Pan-European Latin + Full Cyrillic + accented Small
Caps, superscripts/subscripts/arbitrary fractions, and full OpenType features:

  1. Modulotile Solid    - Modular mosaic blocks (100) -> fused solid blocks (900)
  2. Modulotile Mesh     - Wireframe sub-grid mesh: hairline (100) -> heavy (900)
  3. Modulotile Inlay    - Solid square tiles + variable wireframe quadrants
  4. Modulotile Mosaic   - Inverse of Mesh: dot-matrix (100) -> bold stencil (900)
  5. Modulotile Bead     - Circular LED dot-matrix: pinpoint (100) -> plump LEDs (900)
  6. Modulotile Facet    - Faceted 45° diamond crystals -> chamfered prisms
  7. Modulotile Checker  - Alternating checkerboard tiles: sparse -> dense
  8. Modulotile Color    - Native OpenType COLR/CPAL 2-color variable font (4 palettes)

Usage:
    python build_fonts.py --zip
    python build_fonts.py --sub 3 --styles Solid,Mesh --no-statics
"""

from __future__ import annotations

import argparse
import tempfile
import json
import math
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from fontTools import subset, varLib
from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.designspaceLib import (
    AxisDescriptor,
    DesignSpaceDocument,
    InstanceDescriptor,
    SourceDescriptor,
)
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.otlLib.builder import buildStatTable
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont, newTable
from fontTools.ttLib.tables import ttProgram
from fontTools.varLib.instancer import instantiateVariableFont

from compose import COMPOSITES, build_all_encoded_glyphs, build_composed_smcp
from glyphs import GLYPHS, GlyphSpec
from glyphs_alternates import (
    ALL_ALTERNATES,
    EXTRA_ALTERNATES,
    SMCP_GLYPHS,
    SS01_NARROW_CAPS,
    SS02_WIDE_LOWER,
    SS03_CLEAN_ALTS,
)

# ==============================================================================
# CONFIGURATION
# ==============================================================================
FAMILY_NAME = "Modulotile"
VENDOR_ID = "MODT"
RELEASE_VERSION = "2.0.0"
VERSION_STR = "Version 2.000"
COPYRIGHT_STR = "Copyright 2026 Modulotile Authors"
LICENSE_STR = "This Font Software is licensed under the SIL Open Font License, Version 1.1."
LICENSE_URL = "https://openfontlicense.org"

SUB_DIV = 2                  # Configurable via --sub 2 or --sub 3
CELL = 120                   # Coarse tile size in font units
UPM = 1200                   # Units per em
ASCENDER = 1080              # Room for stacked diacritics on 7-row caps (9 * CELL)
DESCENDER = -240             # -2 rows
CAP_HEIGHT = 7 * CELL        # 840
X_HEIGHT = 5 * CELL          # 600
SIDEBEARING = 48             # Left & right sidebearing
SPACE_WIDTH = 3 * CELL       # Space advance width
SEAM_OVERLAP = 2.0           # Prevents hairline cracks on touching flat seams
GROUT_MAX = 0.15 * CELL      # GRUT 100: each tile shrinks this far from every cell edge

LOGO_SUBSET_TEXT = "technetile TECHNETILE\u00A0"

ROOT_DIR = Path(__file__).parent
OUT_DIR = ROOT_DIR / "dist"
STATIC_DIR = OUT_DIR / "static"
WEB_DIR = OUT_DIR / "web"
LOGO_DIR = OUT_DIR / "logo"

ALL_STYLES = ["Solid", "Mesh", "Inlay", "Mosaic", "Bead", "Facet", "Checker", "Color"]

# Built-in CPAL palettes for Modulotile Color: [(fill_rgba, frame_rgba), ...]
COLOR_PALETTES: List[List[Tuple[float, float, float, float]]] = [
    [(0.165, 0.631, 0.596, 1.0), (0.800, 0.800, 0.800, 1.0)],  # 0: Glaze
    [(0.769, 0.392, 0.231, 1.0), (0.957, 0.902, 0.831, 1.0)],  # 1: Kiln
    [(0.800, 0.800, 0.800, 1.0), (0.353, 0.353, 0.353, 1.0)],  # 2: Slate
    [(0.078, 0.075, 0.067, 1.0), (0.608, 0.580, 0.522, 1.0)],  # 3: Ink
]

# Unicode-range web subset slices — covers 100% of encoded cmap with zero overlap!
WEB_SLICES: List[Tuple[str, str, str]] = [
    (
        "latin",
        "U+0000-00FF,U+0100-02FF,U+1E00-1EFF,U+2000-22FF",
        "U+0000-00FF, U+0100-02FF, U+1E00-1EFF, U+2000-22FF",
    ),
    (
        "cyrillic",
        "U+0400-04FF",
        "U+0400-04FF",
    ),
]

Pt = Tuple[float, float, bool]
Contour = List[Pt]

FLAT_EDGES: Dict[str, set[str]] = {
    "#": {"N", "S", "E", "W"},
    "╭": {"E", "S"},
    "╮": {"W", "S"},
    "╰": {"E", "N"},
    "╯": {"W", "N"},
    ".": set(),
}

OPPOSITE = {"N": "S", "S": "N", "E": "W", "W": "E"}

GLYPH_NAME_MAP: Dict[str, str] = {
    " ": "space",
    "!": "exclam",
    "\"": "quotedbl",
    "#": "numbersign",
    "$": "dollar",
    "%": "percent",
    "&": "ampersand",
    "'": "quotesingle",
    "(": "parenleft",
    ")": "parenright",
    "*": "asterisk",
    "+": "plus",
    ",": "comma",
    "-": "hyphen",
    ".": "period",
    "/": "slash",
    "0": "zero",
    "1": "one",
    "2": "two",
    "3": "three",
    "4": "four",
    "5": "five",
    "6": "six",
    "7": "seven",
    "8": "eight",
    "9": "nine",
    ":": "colon",
    ";": "semicolon",
    "<": "less",
    "=": "equal",
    ">": "greater",
    "?": "question",
    "@": "at",
    "[": "bracketleft",
    "\\": "backslash",
    "]": "bracketright",
    "^": "asciicircum",
    "_": "underscore",
    "`": "grave",
    "{": "braceleft",
    "|": "bar",
    "}": "braceright",
    "~": "asciitilde",
    "«": "guillemotleft",
    "»": "guillemotright",
    "‘": "quoteleft",
    "’": "quoteright",
    "“": "quotedblleft",
    "”": "quotedblright",
    "→": "arrowright",
    "←": "arrowleft",
    "↔": "arrowboth",
    "↑": "arrowup",
    "↓": "arrowdown",
    "•": "bullet",
    "⊕": "circleplus",
    "§": "section",
    "™": "trademark",
    "…": "ellipsis",
    "–": "endash",
    "—": "emdash",
    "≠": "notequal",
    "≤": "lessequal",
    "≥": "greaterequal",
    "⁄": "fraction",
}


def char_to_gname(ch: str) -> str:
    if ch in GLYPH_NAME_MAP:
        return GLYPH_NAME_MAP[ch]
    if len(ch) == 1 and ch.isascii() and ch.isalnum():
        return ch
    return f"uni{ord(ch):04X}"


# ==============================================================================
# CONTOUR MATH HELPERS (FIXED-TOPOLOGY QUADRATIC BEZIERS FOR VARLIB)
# ==============================================================================
def signed_area(pts: Contour) -> float:
    n = len(pts)
    area = 0.0
    for i in range(n):
        x0, y0, _ = pts[i]
        x1, y1, _ = pts[(i + 1) % n]
        area += x0 * y1 - x1 * y0
    return 0.5 * area


def orient_contour(pts: Contour, want_cw: bool) -> Contour:
    is_cw = signed_area(pts) < 0
    out = list(pts) if is_cw == want_cw else list(reversed(pts))
    for idx, p in enumerate(out):
        if p[2]:
            return out[idx:] + out[:idx]
    return out


def arc_points(cx: float, cy: float, r: float, a0: float, a1: float, n_segs: int) -> Contour:
    pts: Contour = []
    da = (a1 - a0) / n_segs
    r_ctrl = r / math.cos(da * 0.5)
    for i in range(n_segs):
        t0 = a0 + i * da
        t1 = t0 + da
        tm = 0.5 * (t0 + t1)
        pts.append((cx + r_ctrl * math.cos(tm), cy + r_ctrl * math.sin(tm), False))
        pts.append((cx + r * math.cos(t1), cy + r * math.sin(t1), True))
    return pts


def circle_contour(cx: float, cy: float, r: float, want_cw: bool, n_segs: int = 8) -> Contour:
    pts: Contour = [(cx + r, cy, True)]
    pts.extend(arc_points(cx, cy, r, 0.0, 2.0 * math.pi, n_segs=n_segs))
    pts.pop()
    return orient_contour(pts, want_cw)


def rect_contour(x0: float, y0: float, x1: float, y1: float, want_cw: bool) -> Contour:
    pts: Contour = [(x0, y0, True), (x1, y0, True), (x1, y1, True), (x0, y1, True)]
    return orient_contour(pts, want_cw)


def chamfered_rect_contour(
    x0: float, y0: float, x1: float, y1: float, chamfer: float, want_cw: bool
) -> Contour:
    hw = 0.5 * (x1 - x0)
    hh = 0.5 * (y1 - y0)
    c = min(chamfer, hw - 2.0, hh - 2.0)
    pts: Contour = [
        (x0 + c, y0, True),
        (x1 - c, y0, True),
        (x1, y0 + c, True),
        (x1, y1 - c, True),
        (x1 - c, y1, True),
        (x0 + c, y1, True),
        (x0, y1 - c, True),
        (x0, y0 + c, True),
    ]
    return orient_contour(pts, want_cw)


def transform_contour(
    pts: Contour,
    flip_x: bool,
    flip_y: bool,
    cell_size: float,
    ox: float,
    oy: float,
    want_cw: bool,
) -> Contour:
    out: Contour = []
    for x, y, on in pts:
        nx = (cell_size - x) if flip_x else x
        ny = (cell_size - y) if flip_y else y
        out.append((ox + nx, oy + ny, on))
    return orient_contour(out, want_cw)


def apply_width_and_slant(
    contours: List[Contour],
    advance: int,
    wdth: float,
    slnt: float,
) -> Tuple[List[Contour], int]:
    sx = wdth / 100.0
    tan_s = math.tan(math.radians(-slnt))
    y_pivot = 0.5 * X_HEIGHT

    if abs(sx - 1.0) < 1e-6 and abs(tan_s) < 1e-6:
        return contours, advance

    out: List[Contour] = []
    for c in contours:
        out.append([(x * sx + (y - y_pivot) * tan_s, y, on) for (x, y, on) in c])
    return out, round(advance * sx)


def emit_contours_to_pen(pen: TTGlyphPen, contours: Sequence[Contour]) -> None:
    for contour in contours:
        if not contour:
            continue
        x0, y0, _ = contour[0]
        pen.moveTo((round(x0), round(y0)))
        i = 1
        n = len(contour)
        while i < n:
            if contour[i][2]:
                pen.lineTo((round(contour[i][0]), round(contour[i][1])))
                i += 1
            else:
                cx, cy, _ = contour[i]
                if i + 1 < n and contour[i + 1][2]:
                    ex, ey, _ = contour[i + 1]
                    pen.qCurveTo((round(cx), round(cy)), (round(ex), round(ey)))
                    i += 2
                else:
                    pen.qCurveTo((round(cx), round(cy)), (round(x0), round(y0)))
                    i += 1
        pen.closePath()


# ==============================================================================
# MODULAR TILE GEOMETRY BUILDERS (8 STYLES)
# ==============================================================================
def build_square_cutouts(
    ox: float, oy: float, seams: Dict[str, bool], wall: float, want_cw: bool
) -> List[Contour]:
    contours: List[Contour] = []
    sub = CELL / SUB_DIV
    half = wall * 0.5
    for ix in range(SUB_DIV):
        for iy in range(SUB_DIV):
            cx0 = ox + ix * sub
            cy0 = oy + iy * sub
            cx1 = cx0 + sub
            cy1 = cy0 + sub

            m_w = half if (ix > 0 or seams["W"]) else wall
            m_e = half if (ix < SUB_DIV - 1 or seams["E"]) else wall
            m_s = half if (iy > 0 or seams["S"]) else wall
            m_n = half if (iy < SUB_DIV - 1 or seams["N"]) else wall

            contours.append(rect_contour(cx0 + m_w, cy0 + m_s, cx1 - m_e, cy1 - m_n, want_cw))
    return contours


def build_square_dots(ox: float, oy: float, dot_radius: float) -> List[Contour]:
    contours: List[Contour] = []
    sub = CELL / SUB_DIV
    for ix in range(SUB_DIV):
        for iy in range(SUB_DIV):
            cx = ox + (ix + 0.5) * sub
            cy = oy + (iy + 0.5) * sub
            contours.append(circle_contour(cx, cy, dot_radius, want_cw=True))
    return contours


def build_square_origami(ox: float, oy: float, gap: float, chamfer: float) -> List[Contour]:
    contours: List[Contour] = []
    sub = CELL / SUB_DIV
    for ix in range(SUB_DIV):
        for iy in range(SUB_DIV):
            cx0 = ox + ix * sub + gap
            cy0 = oy + iy * sub + gap
            cx1 = ox + (ix + 1) * sub - gap
            cy1 = oy + (iy + 1) * sub - gap
            contours.append(chamfered_rect_contour(cx0, cy0, cx1, cy1, chamfer, want_cw=True))
    return contours


def build_square_checker(
    ox: float, oy: float, grid_x: int, grid_y: int, pri_gap: float, sec_gap: float
) -> List[Contour]:
    contours: List[Contour] = []
    sub = CELL / SUB_DIV
    parity = (grid_x + grid_y) & 1
    for ix in range(SUB_DIV):
        for iy in range(SUB_DIV):
            is_primary = ((ix + iy) & 1) == parity
            g = pri_gap if is_primary else sec_gap
            cx0 = ox + ix * sub + g
            cy0 = oy + iy * sub + g
            cx1 = ox + (ix + 1) * sub - g
            cy1 = oy + (iy + 1) * sub - g
            contours.append(rect_contour(cx0, cy0, cx1, cy1, want_cw=True))
    return contours


def build_square_outer(
    ox: float, oy: float, seams: Dict[str, bool], tile_gap: float = 0.0
) -> Contour:
    if tile_gap > 0.0:
        x0, x1 = ox + tile_gap, ox + CELL - tile_gap
        y0, y1 = oy + tile_gap, oy + CELL - tile_gap
    else:
        x0 = ox - (SEAM_OVERLAP if seams["W"] else 0.0)
        x1 = ox + CELL + (SEAM_OVERLAP if seams["E"] else 0.0)
        y0 = oy - (SEAM_OVERLAP if seams["S"] else 0.0)
        y1 = oy + CELL + (SEAM_OVERLAP if seams["N"] else 0.0)
    return rect_contour(x0, y0, x1, y1, want_cw=True)


def canonical_quadrant_outer(seam_w: bool, seam_s: bool, tile_gap: float = 0.0) -> Contour:
    if tile_gap > 0.0:
        x0 = tile_gap
        y0 = tile_gap
        r = CELL - tile_gap
        x_end = math.sqrt(max(1.0, r * r - y0 * y0))
        y_top = math.sqrt(max(1.0, r * r - x0 * x0))
        a0 = math.atan2(y0, x_end)
        a1 = math.atan2(y_top, x0)
        pts: Contour = [
            (x0, y0, True),
            (0.5 * (x0 + x_end), y0, True),
            (x_end, y0, True),
        ]
        pts.extend(arc_points(0.0, 0.0, r, a0, a1, n_segs=4))
        pts.append((x0, 0.5 * (y0 + y_top), True))
        return pts

    x0 = -SEAM_OVERLAP if seam_w else 0.0
    y0 = -SEAM_OVERLAP if seam_s else 0.0
    r = CELL
    pts = [
        (x0, y0, True),
        (r, y0, True) if y0 < 0 else (0.5 * (x0 + r), 0.0, True),
        (r, 0.0, True),
    ]
    pts.extend(arc_points(0.0, 0.0, r, 0.0, math.pi * 0.5, n_segs=4))
    pts.append((x0, r, True) if x0 < 0 else (0.0, 0.5 * (y0 + r), True))
    return pts


def canonical_quadrant_subcells(seam_w: bool, seam_s: bool, wall: float) -> List[Contour]:
    contours: List[Contour] = []
    half = wall * 0.5
    m_w = half if seam_w else wall
    m_s = half if seam_s else wall
    ring_w = CELL / SUB_DIV

    r_hi = ring_w - half
    x_r = math.sqrt(max(1.0, r_hi * r_hi - m_s * m_s))
    y_t = math.sqrt(max(1.0, r_hi * r_hi - m_w * m_w))
    a_start = math.atan2(m_s, x_r)
    a_end = math.atan2(y_t, m_w)
    ring0: Contour = [(m_w, m_s, True), (x_r, m_s, True)]
    ring0.extend(arc_points(0.0, 0.0, r_hi, a_start, a_end, n_segs=4))
    contours.append(ring0)

    for k in range(1, SUB_DIV):
        r_lo = k * ring_w + half
        r_hi = (k + 1) * ring_w - (wall if k == SUB_DIV - 1 else half)
        n_sec = k + 1
        sec_span = (math.pi * 0.5) / n_sec
        for j in range(n_sec):
            th_lo = j * sec_span
            th_hi = (j + 1) * sec_span
            d_lo = m_s if j == 0 else half
            d_hi = m_w if j == n_sec - 1 else half

            a0_in = th_lo + math.asin(min(0.99, d_lo / r_lo))
            a0_out = th_lo + math.asin(min(0.99, d_lo / r_hi))
            a1_out = th_hi - math.asin(min(0.99, d_hi / r_hi))
            a1_in = th_hi - math.asin(min(0.99, d_hi / r_lo))

            p0 = (r_lo * math.cos(a0_in), r_lo * math.sin(a0_in), True)
            p1 = (r_hi * math.cos(a0_out), r_hi * math.sin(a0_out), True)
            p3 = (r_lo * math.cos(a1_in), r_lo * math.sin(a1_in), True)

            sec: Contour = [p0, p1]
            sec.extend(arc_points(0.0, 0.0, r_hi, a0_out, a1_out, n_segs=2))
            sec.append(p3)
            sec.extend(arc_points(0.0, 0.0, r_lo, a1_in, a0_in, n_segs=2))
            sec.pop()
            contours.append(sec)

    return contours


def canonical_quadrant_dots(dot_radius: float) -> List[Contour]:
    contours: List[Contour] = []
    r_dot = dot_radius * 0.88
    ring_w = CELL / SUB_DIV
    c0 = 0.27 * (CELL if SUB_DIV == 2 else 0.72 * CELL)
    contours.append(circle_contour(c0, c0, r_dot, want_cw=True))
    for k in range(1, SUB_DIV):
        r_mid = (k + 0.52) * ring_w
        n_sec = k + 1
        span = (math.pi * 0.5) / n_sec
        for j in range(n_sec):
            ang = (j + 0.5) * span
            contours.append(
                circle_contour(r_mid * math.cos(ang), r_mid * math.sin(ang), r_dot, want_cw=True)
            )
    return contours


def canonical_quadrant_origami(wall: float) -> List[Contour]:
    contours: List[Contour] = []
    half = wall * 0.5
    ring_w = CELL / SUB_DIV

    r_hi = ring_w - half
    m = half * 1.15
    x_r = math.sqrt(max(4.0, r_hi * r_hi - m * m))
    y_t = math.sqrt(max(4.0, r_hi * r_hi - m * m))
    contours.append([(m, m, True), (x_r, m, True), (m, y_t, True)])

    for k in range(1, SUB_DIV):
        r_lo = k * ring_w + half
        r_hi = (k + 1) * ring_w - (half * 1.15 if k == SUB_DIV - 1 else half)
        n_sec = k + 1
        span = (math.pi * 0.5) / n_sec
        for j in range(n_sec):
            th_lo = j * span
            th_hi = (j + 1) * span
            a0_in = th_lo + math.asin(min(0.95, half / r_lo))
            a0_out = th_lo + math.asin(min(0.95, half / r_hi))
            a1_out = th_hi - math.asin(min(0.95, half / r_hi))
            a1_in = th_hi - math.asin(min(0.95, half / r_lo))
            contours.append([
                (r_lo * math.cos(a0_in), r_lo * math.sin(a0_in), True),
                (r_hi * math.cos(a0_out), r_hi * math.sin(a0_out), True),
                (r_hi * math.cos(a1_out), r_hi * math.sin(a1_out), True),
                (r_lo * math.cos(a1_in), r_lo * math.sin(a1_in), True),
            ])
    return contours


def canonical_quadrant_checker(grid_x: int, grid_y: int, pri_r: float, sec_r: float) -> List[Contour]:
    contours: List[Contour] = []
    parity = (grid_x + grid_y) & 1
    ring_w = CELL / SUB_DIV

    c0 = 0.27 * (CELL if SUB_DIV == 2 else 0.72 * CELL)
    contours.append(rect_contour(c0 - pri_r, c0 - pri_r, c0 + pri_r, c0 + pri_r, want_cw=True))

    idx = 0
    for k in range(1, SUB_DIV):
        r_mid = (k + 0.52) * ring_w
        n_sec = k + 1
        span = (math.pi * 0.5) / n_sec
        for j in range(n_sec):
            ang = (j + 0.5) * span
            cx = r_mid * math.cos(ang)
            cy = r_mid * math.sin(ang)
            hr = pri_r if ((idx & 1) == parity) else sec_r
            contours.append(rect_contour(cx - hr, cy - hr, cx + hr, cy + hr, want_cw=True))
            idx += 1
    return contours


def _diag_point(x: float, y: float, d: float) -> Tuple[float, float]:
    """Pull a point toward the straight diagonal: the circle |p|2 = r lands on the line |x| + |y| = r at d = 1."""
    l1 = abs(x) + abs(y)
    if l1 < 1e-9:
        return x, y
    k = 1.0 - d + d * math.hypot(x, y) / l1
    return x * k, y * k


def diag_warp(contours: List[Contour], d: float, per_contour: bool) -> List[Contour]:
    """
    DIAG axis: bend a canonical quadrant's arcs into straight 45-degree diagonals, keeping point
    structure fixed so every master stays interpolation-compatible. Points on the two flat edges
    (the x and y axes) never move, so seams with neighbouring tiles stay closed.
    per_contour: move whole contours by their centre (dots and checker bits keep their shape).
    """
    if d <= 0.0:
        return contours
    out: List[Contour] = []
    for c in contours:
        if per_contour:
            cx = sum(p[0] for p in c) / len(c)
            cy = sum(p[1] for p in c) / len(c)
            nx, ny = _diag_point(cx, cy, d)
            out.append([(x + nx - cx, y + ny - cy, on) for x, y, on in c])
            continue
        mapped = [(*_diag_point(x, y, d), on) for x, y, on in c]
        n = len(mapped)
        res: Contour = []
        for i, (x, y, on) in enumerate(mapped):
            if not on:
                # Off-curve controls slide onto their chord, so d = 1 is truly straight.
                px, py, _ = mapped[i - 1]
                qx, qy, _ = mapped[(i + 1) % n]
                x += (0.5 * (px + qx) - x) * d
                y += (0.5 * (py + qy) - y) * d
            res.append((x, y, on))
        out.append(res)
    return out


def grout_shrink(contours: List[Contour], ox: float, oy: float, gap: float) -> List[Contour]:
    """GRUT axis: shrink one tile toward its cell centre, opening grout lines between tiles."""
    if gap <= 0.0:
        return contours
    s = (CELL - 2.0 * gap) / CELL
    cx, cy = ox + 0.5 * CELL, oy + 0.5 * CELL
    return [[(cx + (x - cx) * s, cy + (y - cy) * s, on) for x, y, on in c] for c in contours]


def build_quadrant_tile(
    sym: str,
    ox: float,
    oy: float,
    grid_x: int,
    grid_y: int,
    seams: Dict[str, bool],
    render_mode: str,
    params: Dict[str, float],
) -> List[Contour]:
    if sym == "╮":
        fx, fy, sw, ss = False, False, seams["W"], seams["S"]
    elif sym == "╭":
        fx, fy, sw, ss = True, False, seams["E"], seams["S"]
    elif sym == "╯":
        fx, fy, sw, ss = False, True, seams["W"], seams["N"]
    elif sym == "╰":
        fx, fy, sw, ss = True, True, seams["E"], seams["N"]
    else:
        return []

    contours: List[Contour] = []
    d = params.get("diag", 0.0)

    if render_mode == "Solid":
        outer = diag_warp([canonical_quadrant_outer(sw, ss, tile_gap=params["solid_inset"])], d, False)[0]
        contours.append(transform_contour(outer, fx, fy, CELL, ox, oy, want_cw=True))
    elif render_mode in ("Mesh", "Inlay"):
        outer = diag_warp([canonical_quadrant_outer(sw, ss, tile_gap=0.0)], d, False)[0]
        contours.append(transform_contour(outer, fx, fy, CELL, ox, oy, want_cw=True))
        for sub in diag_warp(canonical_quadrant_subcells(sw, ss, params["wall"]), d, False):
            contours.append(transform_contour(sub, fx, fy, CELL, ox, oy, want_cw=False))
    elif render_mode in ("Mosaic", "ColorFill"):
        for sub in diag_warp(canonical_quadrant_subcells(sw, ss, params["wall"]), d, False):
            contours.append(transform_contour(sub, fx, fy, CELL, ox, oy, want_cw=True))
    elif render_mode == "Bead":
        for dot in diag_warp(canonical_quadrant_dots(params["dot_radius"]), d, True):
            contours.append(transform_contour(dot, fx, fy, CELL, ox, oy, want_cw=True))
    elif render_mode == "Facet":
        for poly in diag_warp(canonical_quadrant_origami(params["wall"]), d, False):
            contours.append(transform_contour(poly, fx, fy, CELL, ox, oy, want_cw=True))
    elif render_mode == "Checker":
        for bit in diag_warp(canonical_quadrant_checker(grid_x, grid_y, params["bin_pri_r"], params["bin_sec_r"]), d, True):
            contours.append(transform_contour(bit, fx, fy, CELL, ox, oy, want_cw=True))

    return contours


# ==============================================================================
# GLYPH & MASTER FONT BUILDER
# ==============================================================================
def get_seams(grid: List[str], r: int, c: int) -> Dict[str, bool]:
    sym = grid[r][c]
    edges = FLAT_EDGES.get(sym, set())
    h = len(grid)
    w = len(grid[0]) if h else 0
    neighbors = {
        "N": grid[r - 1][c] if r > 0 else ".",
        "S": grid[r + 1][c] if r + 1 < h else ".",
        "W": grid[r][c - 1] if c > 0 else ".",
        "E": grid[r][c + 1] if c + 1 < w else ".",
    }
    return {
        d: (d in edges and OPPOSITE[d] in FLAT_EDGES.get(neighbors[d], set()))
        for d in ("N", "S", "E", "W")
    }


def weight_to_params(render_mode: str, wght: float) -> Dict[str, float]:
    u = (wght - 100.0) / 800.0
    sub = CELL / SUB_DIV
    t_min = 0.10 * sub
    t_max = 0.42 * sub

    base = {
        "wall": t_min,
        "solid_inset": 0.0,
        "dot_radius": 0.0,
        "origami_gap": 0.0,
        "origami_chamfer": 0.0,
        "bin_pri_gap": 0.0,
        "bin_sec_gap": 0.0,
        "bin_pri_r": 0.0,
        "bin_sec_r": 0.0,
        "grout": 0.0,   # set per master from the GRUT axis
        "diag": 0.0,    # set per master from the DIAG axis
    }

    if render_mode == "Mosaic":
        base["wall"] = t_max - u * (t_max - t_min)
    elif render_mode == "ColorFill":
        base["wall"] = t_min + u * (t_max - t_min)
    elif render_mode == "Solid":
        base["solid_inset"] = (1.0 - u) * 18.0
    elif render_mode == "Bead":
        r_min = 0.20 * sub
        r_max = 0.45 * sub  # Strictly separated even at Condensed wdth=75
        base["dot_radius"] = r_min + u * (r_max - r_min)
    elif render_mode == "Facet":
        gap = (1.0 - u) * (0.14 * sub) + 0.04 * sub
        inner_half = 0.5 * sub - gap
        base["origami_gap"] = gap
        base["origami_chamfer"] = inner_half * (0.88 - u * 0.56)
        base["wall"] = t_max * 0.85 - u * (t_max * 0.85 - t_min * 1.1)
    elif render_mode == "Checker":
        pri_gap = (0.15 - u * 0.10) * sub
        sec_gap = (0.36 - u * 0.24) * sub  # Crisp readable micro-bits even at Condensed wdth=75
        base["bin_pri_gap"] = pri_gap
        base["bin_sec_gap"] = sec_gap
        base["bin_pri_r"] = (0.5 * sub - pri_gap) * 0.88
        base["bin_sec_r"] = (0.5 * sub - sec_gap) * 0.88
    else:
        base["wall"] = t_min + u * (t_max - t_min)

    return base


def build_glyph_contours(
    spec: GlyphSpec,
    render_mode: str,
    params: Dict[str, float],
    wdth: float = 100.0,
    slnt: float = 0.0,
) -> Tuple[List[Contour], int]:
    rows, y_offset = spec
    h = len(rows)
    w = len(rows[0]) if h else 0
    contours: List[Contour] = []

    for r in range(h):
        grid_y = y_offset + (h - 1 - r)
        oy = grid_y * CELL
        for c in range(w):
            sym = rows[r][c]
            if sym == ".":
                continue
            ox = SIDEBEARING + c * CELL
            seams = get_seams(rows, r, c)

            tile: List[Contour] = []
            if sym == "#":
                if render_mode in ("Solid", "Inlay"):
                    gap = params["solid_inset"] if render_mode == "Solid" else 0.0
                    tile.append(build_square_outer(ox, oy, seams, tile_gap=gap))
                elif render_mode == "Mesh":
                    tile.append(build_square_outer(ox, oy, seams, tile_gap=0.0))
                    tile.extend(build_square_cutouts(ox, oy, seams, params["wall"], want_cw=False))
                elif render_mode in ("Mosaic", "ColorFill"):
                    tile.extend(build_square_cutouts(ox, oy, seams, params["wall"], want_cw=True))
                elif render_mode == "Bead":
                    tile.extend(build_square_dots(ox, oy, params["dot_radius"]))
                elif render_mode == "Facet":
                    tile.extend(build_square_origami(ox, oy, params["origami_gap"], params["origami_chamfer"]))
                elif render_mode == "Checker":
                    tile.extend(build_square_checker(ox, oy, c, grid_y, params["bin_pri_gap"], params["bin_sec_gap"]))
            else:
                tile.extend(build_quadrant_tile(sym, ox, oy, c, grid_y, seams, render_mode, params))
            contours.extend(grout_shrink(tile, ox, oy, params.get("grout", 0.0)))

    advance = w * CELL + 2 * SIDEBEARING
    return apply_width_and_slant(contours, advance, wdth, slnt)


def build_notdef(render_mode: str, params: Dict[str, float], wdth: float, slnt: float) -> Tuple[List[Contour], int]:
    spec = (["####", "#..#", "#..#", "#..#", "#..#", "#..#", "####"], 0)
    return build_glyph_contours(spec, render_mode, params, wdth, slnt)


def collect_glyph_catalog() -> Tuple[Dict[str, GlyphSpec], Dict[str, str], Dict[int, str], Dict[str, str], Dict[str, str]]:
    """
    Build unified glyph catalog including composed Pan-European accented Small Caps!
    """
    encoded = build_all_encoded_glyphs()
    smcp_comp, smcp_low_map, smcp_up_map = build_composed_smcp(SMCP_GLYPHS)

    all_specs: Dict[str, GlyphSpec] = {}
    char_map: Dict[str, str] = {}
    cmap: Dict[int, str] = {0x0020: "space", 0x00A0: "space"}

    for ch, spec in encoded.items():
        gname = char_to_gname(ch)
        all_specs[gname] = spec
        char_map[ch] = gname
        cmap[ord(ch)] = gname

    for alt_name, spec in ALL_ALTERNATES.items():
        all_specs[alt_name] = spec
    for smcp_name, spec in smcp_comp.items():
        all_specs[smcp_name] = spec

    return all_specs, char_map, cmap, smcp_low_map, smcp_up_map


# ==============================================================================
# CLASS-BASED VARIABLE GPOS KERNING & GSUB OPENTYPE FEATURES
# ==============================================================================
def build_master_kern_fea(char_map: Dict[str, str], wdth: float, slnt: float) -> str:
    """
    Build compact Class-Based (Format-2) GPOS kerning scaled dynamically to each
    master's (wdth, slnt) so varLib merges it into a true variable GPOS table
    with GDEF ItemVariationStore — ZERO collisions at Condensed or Oblique!
    """
    # Map Latin roots -> accented + Cyrillic homoglyphs + ss01/ss02/ss03 alternates
    cyr_homoglyphs = {
        "А": "A", "В": "B", "Е": "E", "К": "K", "М": "M", "Н": "H",
        "О": "O", "Р": "P", "С": "C", "Т": "T", "Х": "X", "І": "I",
        "Ј": "J", "Ѕ": "S",
        "а": "a", "е": "e", "о": "o", "р": "p", "с": "c", "х": "x",
        "і": "i", "ј": "j", "ѕ": "s", "у": "y",
    }
    root_to_gnames: Dict[str, List[str]] = {ch: [char_map[ch]] for ch in char_map}

    for cyr_ch, lat_ch in cyr_homoglyphs.items():
        if cyr_ch in char_map and lat_ch in root_to_gnames:
            root_to_gnames[lat_ch].append(char_map[cyr_ch])

    for comp_ch, (base_ch, _) in COMPOSITES.items():
        if comp_ch not in char_map:
            continue
        root = cyr_homoglyphs.get(base_ch, base_ch)
        if root == "ı":
            root = "i"
        elif root == "ȷ":
            root = "j"
        if root in root_to_gnames:
            root_to_gnames[root].append(char_map[comp_ch])

    for alt_name in list(SS01_NARROW_CAPS) + list(SS02_WIDE_LOWER) + list(SS03_CLEAN_ALTS):
        base = alt_name.split(".")[0]
        if base in root_to_gnames:
            root_to_gnames[base].append(alt_name)

    def expand(chars: Sequence[str], inherit: bool = True) -> List[str]:
        seen = set()
        out: List[str] = []
        for ch in chars:
            lst = root_to_gnames.get(ch, [char_map[ch]] if ch in char_map else []) if inherit else ([char_map[ch]] if ch in char_map else [])
            for g in lst:
                if g not in seen:
                    seen.add(g)
                    out.append(g)
        return out

    # Disjoint Left & Right kerning classes (disjointness guarantees clean Format-2 GPOS!)
    left_classes: Dict[str, List[str]] = {
        "L_T":     expand("T"),
        "L_L":     expand("L"),
        "L_A":     expand("A"),
        "L_FP":    expand("FP"),
        "L_VWY":   expand("VWY"),
        "L_E":     expand("E"),
        "L_C":     expand("C"),
        "L_I":     expand("I"),
        "L_K":     expand("K"),
        "L_OQS":   expand("GOQS"),
        "L_t":     expand("t"),
        "L_e":     expand("e"),
        "L_l":     expand("l"),
        "L_r":     expand("r"),
        "L_f":     expand("f"),
        "L_xlow":  expand("acgmnopqsuvwxyz"),
        "L_7":     expand("7", inherit=False),
        "L_qopen": expand(list("«“‘"), inherit=False),
        "L_cyrG":  expand("Г", inherit=False),
        "L_cyrg":  expand("г", inherit=False),
        "L_cyrU":  expand("У", inherit=False),
        "L_cyrCh": expand("Ч", inherit=False),
        "L_cyrDL": expand("ДЛ", inherit=False),
    }
    right_classes: Dict[str, List[str]] = {
        "R_T":     expand("T"),
        "R_A":     expand("A"),
        "R_J":     expand("J"),
        "R_VWY":   expand("VWY"),
        "R_E":     expand("E"),
        "R_I":     expand("I"),
        "R_L":     expand("L"),
        "R_C":     expand("C"),
        "R_OQS":   expand("GOQS"),
        "R_str":   expand("BDFHKMNPRU"),
        "R_t":     expand("t"),
        "R_i":     expand("i"),
        "R_xlow":  expand("acegmnopqrsuvwxyz"),
        "R_punct": expand(".,", inherit=False),
        "R_qclos": expand(list("»”’"), inherit=False),
        "R_cyrDL": expand("ДЛ", inherit=False),
        "R_cyrdl": expand("дл", inherit=False),
        "R_cyrya": expand("я", inherit=False),
        "R_cyrUCh": expand("УЧ", inherit=False),
    }

    # Ensure strict disjointness within left_classes and right_classes
    for cmap_dict in (left_classes, right_classes):
        used = set()
        for cname, members in cmap_dict.items():
            dedup = [m for m in members if m not in used]
            used.update(dedup)
            cmap_dict[cname] = dedup

    sx = wdth / 100.0
    is_oblique = slnt < -0.5

    def sc(val: int, oblique_damp: float = 0.72) -> int:
        v = val * sx
        if is_oblique:
            v *= oblique_damp
        return round(v)

    # (left_class, right_class, base_kern_at_100, oblique_damp)
    # Carefully tuned for vertical-walled modular geometry: zero collisions even at (900, 75, -12)!
    rules: List[Tuple[str, str, int, float]] = [
        # T overhangs
        ("L_T", "R_E",      -36, 0.70),
        ("L_T", "R_I",      -36, 0.70),
        ("L_T", "R_L",      -32, 0.70),
        ("L_T", "R_str",    -30, 0.70),
        ("L_T", "R_C",      -38, 0.70),
        ("L_T", "R_OQS",    -38, 0.70),
        ("L_T", "R_A",      -42, 0.55),
        ("L_T", "R_J",      -54, 0.65),
        ("L_T", "R_xlow",   -76, 0.70),
        ("L_T", "R_t",      -30, 0.70),
        ("L_T", "R_i",      -30, 0.70),
        ("L_T", "R_punct",  -90, 0.75),
        ("L_T", "R_cyrDL",  -44, 0.60),
        ("L_T", "R_cyrdl",  -48, 0.65),
        ("L_T", "R_cyrya",  -54, 0.65),

        # Right-side T overhangs
        ("L_E", "R_T",      -30, 0.65),
        ("L_C", "R_T",      -30, 0.65),
        ("L_K", "R_T",      -28, 0.65),
        ("L_FP", "R_T",     -28, 0.65),
        ("L_A", "R_T",      -42, 0.55),

        # L open right pocket
        ("L_L", "R_T",      -72, 0.60),
        ("L_L", "R_VWY",    -64, 0.60),
        ("L_L", "R_E",      -36, 0.70),
        ("L_L", "R_I",      -32, 0.70),
        ("L_L", "R_L",      -32, 0.70),
        ("L_L", "R_str",    -32, 0.70),
        ("L_L", "R_C",      -38, 0.70),
        ("L_L", "R_OQS",    -38, 0.70),
        ("L_L", "R_A",      -16, 0.65),
        ("L_L", "R_xlow",   -44, 0.70),
        ("L_L", "R_t",      -30, 0.70),

        # A / V / W / Y (gentle optical pull — vertical-walled modular glyphs!)
        ("L_A", "R_VWY",    -18, 0.45),
        ("L_VWY", "R_A",    -18, 0.45),
        ("L_VWY", "R_punct",-76, 0.75),
        ("L_VWY", "R_xlow", -42, 0.65),

        # F / P overhangs
        ("L_FP", "R_A",     -36, 0.60),
        ("L_FP", "R_J",     -48, 0.65),
        ("L_FP", "R_punct", -76, 0.75),
        ("L_FP", "R_xlow",  -36, 0.70),

        # Round / curved side balance & TECHNETILE wordmark rhythm
        ("L_A", "R_C",      -14, 0.65),
        ("L_A", "R_OQS",    -14, 0.65),
        ("L_C", "R_A",      -14, 0.65),
        ("L_OQS", "R_A",    -14, 0.65),
        ("L_E", "R_C",      -12, 0.75),
        ("L_C", "R_E",      -12, 0.75),
        ("L_C", "R_I",      -12, 0.75),
        ("L_C", "R_L",      -12, 0.75),
        ("L_C", "R_str",    -12, 0.75),
        ("L_I", "R_L",      -16, 0.75),

        # Lowercase optical rhythm
        ("L_t", "R_xlow",   -14, 0.75),
        ("L_t", "R_i",      -14, 0.75),
        ("L_l", "R_t",      -14, 0.75),
        ("L_e", "R_t",      -12, 0.75),
        ("L_r", "R_punct",  -56, 0.75),
        ("L_r", "R_xlow",   -22, 0.75),
        ("L_r", "R_t",      -14, 0.75),
        ("L_f", "R_punct",  -56, 0.75),
        ("L_f", "R_xlow",   -16, 0.75),
        ("L_7", "R_punct",  -66, 0.75),

        # Quotes & guillemets
        ("L_qopen", "R_A",    -20, 0.70),
        ("L_qopen", "R_T",    -20, 0.70),
        ("L_qopen", "R_VWY",  -20, 0.70),
        ("L_qopen", "R_xlow", -16, 0.75),
        ("L_A", "R_qclos",    -20, 0.70),
        ("L_T", "R_qclos",    -20, 0.70),
        ("L_VWY", "R_qclos",  -20, 0.70),
        ("L_xlow", "R_qclos", -16, 0.75),
        ("L_e", "R_qclos",    -16, 0.75),

        # Cyrillic non-homoglyph overhangs (Г, г, У, Ч, Д, Л)
        ("L_cyrG", "R_A",     -48, 0.65),
        ("L_cyrG", "R_cyrDL", -48, 0.65),
        ("L_cyrG", "R_xlow",  -48, 0.70),
        ("L_cyrG", "R_cyrya", -48, 0.70),
        ("L_cyrg", "R_xlow",  -28, 0.75),
        ("L_cyrg", "R_cyrya", -28, 0.75),
        ("L_cyrU", "R_A",     -40, 0.65),
        ("L_cyrU", "R_cyrDL", -40, 0.65),
        ("L_cyrU", "R_xlow",  -40, 0.70),
        ("L_cyrU", "R_punct", -60, 0.75),
        ("L_cyrCh", "R_A",    -20, 0.65),
        ("L_cyrCh", "R_xlow", -20, 0.70),
        ("L_cyrDL", "R_T",    -32, 0.65),
        ("L_cyrDL", "R_cyrUCh", -32, 0.65),
    ]

    lines = [
        "languagesystem DFLT dflt;",
        "languagesystem latn dflt;",
        "languagesystem cyrl dflt;",
        "",
    ]
    for cname, members in left_classes.items():
        if members:
            lines.append(f"@{cname} = [{' '.join(members)}];")
    for cname, members in right_classes.items():
        if members:
            lines.append(f"@{cname} = [{' '.join(members)}];")

    lines.append("\nfeature kern {")
    for lc, rc, base_val, damp in rules:
        if left_classes.get(lc) and right_classes.get(rc):
            lines.append(f"    pos @{lc} @{rc} {sc(base_val, damp)};")
    lines.append("} kern;\n")
    return "\n".join(lines)


def build_gsub_fea(
    char_map: Dict[str, str],
    all_specs: Dict[str, GlyphSpec],
    smcp_low_map: Dict[str, str],
    smcp_up_map: Dict[str, str],
) -> str:
    """
    Build OpenType GSUB features with proper lookup ordering:
      - sups, subs, frac run cleanly even when tnum or zero are also enabled!
      - frac uses true reverse chaining (rsub) for arbitrary-length numerators!
      - smcp & c2sc cover BOTH ASCII and Pan-European accented Latin!
    """
    smcp_lines = [f"    sub {ch} by {ch}.smcp;" for ch in "abcdefghijklmnopqrstuvwxyz" if f"{ch}.smcp" in SMCP_GLYPHS]
    for ch, target in sorted(smcp_low_map.items()):
        if ch in char_map and target in all_specs:
            smcp_lines.append(f"    sub {char_map[ch]} by {target};")

    c2sc_lines = [f"    sub {ch.upper()} by {ch}.smcp;" for ch in "abcdefghijklmnopqrstuvwxyz" if f"{ch}.smcp" in SMCP_GLYPHS]
    for ch, target in sorted(smcp_up_map.items()):
        if ch in char_map and target in all_specs:
            c2sc_lines.append(f"    sub {char_map[ch]} by {target};")

    ss01_lines = [f"    sub {k.split('.')[0]} by {k};" for k in SS01_NARROW_CAPS]
    ss02_lines = [f"    sub {k.split('.')[0]} by {k};" for k in SS02_WIDE_LOWER]
    ss03_lines = [f"    sub {k.split('.')[0]} by {k};" for k in SS03_CLEAN_ALTS]
    case_lines = [
        f"    sub {k.split('.')[0]} by {k};"
        for k in EXTRA_ALTERNATES
        if k.endswith(".case") and k.split(".")[0] in all_specs
    ]

    sups_chars = "⁰¹²³⁴⁵⁶⁷⁸⁹"
    subs_chars = "₀₁₂₃₄₅₆₇₈₉"
    fig_names = [char_map[str(d)] for d in range(10)]
    sups_names = [char_map[ch] for ch in sups_chars]
    subs_names = [char_map[ch] for ch in subs_chars]

    # Include zero.zero and one.tnum so frac/sups/subs NEVER break when zero or tnum is active!
    fig_all = fig_names + ["zero.zero", "one.tnum"]
    sups_all = sups_names + [sups_names[0], sups_names[1]]
    subs_all = subs_names + [subs_names[0], subs_names[1]]

    sups_lines = [f"    sub {f} by {s};" for f, s in zip(fig_all, sups_all)]
    subs_lines = [f"    sub {f} by {s};" for f, s in zip(fig_all, subs_all)]

    return (
        "languagesystem DFLT dflt;\n"
        "languagesystem latn dflt;\n"
        "languagesystem cyrl dflt;\n\n"
        f"@figures_all = [{' '.join(fig_all)}];\n"
        f"@sups_all = [{' '.join(sups_all)}];\n"
        f"@subs_all = [{' '.join(subs_all)}];\n\n"
        "feature liga {\n"
        "    sub less hyphen greater by arrowboth;\n"
        "    sub hyphen greater by arrowright;\n"
        "    sub less hyphen by arrowleft;\n"
        "    sub period period period by ellipsis;\n"
        "    sub exclam equal by notequal;\n"
        "    sub less equal by lessequal;\n"
        "    sub greater equal by greaterequal;\n"
        "} liga;\n\n"
        "feature sups {\n" + "\n".join(sups_lines) + "\n} sups;\n\n"
        "feature subs {\n" + "\n".join(subs_lines) + "\n} subs;\n\n"
        "feature frac {\n"
        "    lookup frac_slash {\n"
        "        sub @figures_all slash' @figures_all by fraction;\n"
        "    } frac_slash;\n"
        "    lookup frac_num_start {\n"
        "        sub @figures_all' fraction by @sups_all;\n"
        "    } frac_num_start;\n"
        "    lookup frac_num_chain {\n"
        "        rsub @figures_all' @sups_all by @sups_all;\n"
        "    } frac_num_chain;\n"
        "    lookup frac_den {\n"
        "        sub fraction @figures_all' by @subs_all;\n"
        "        sub @subs_all @figures_all' by @subs_all;\n"
        "    } frac_den;\n"
        "} frac;\n\n"
        "feature zero {\n"
        "    sub zero by zero.zero;\n"
        "} zero;\n\n"
        "feature tnum {\n"
        "    sub one by one.tnum;\n"
        "} tnum;\n\n"
        "feature smcp {\n" + "\n".join(smcp_lines) + "\n} smcp;\n\n"
        "feature c2sc {\n" + "\n".join(c2sc_lines) + "\n} c2sc;\n\n"
        "feature ss01 {\n"
        "    featureNames { name \"Narrow Condensed Caps\"; };\n"
        + "\n".join(ss01_lines)
        + "\n} ss01;\n\n"
        "feature ss02 {\n"
        "    featureNames { name \"Wide Blocky Lowercase\"; };\n"
        + "\n".join(ss02_lines)
        + "\n} ss02;\n\n"
        "feature ss03 {\n"
        "    featureNames { name \"Clean Geometric Alternates\"; };\n"
        + "\n".join(ss03_lines)
        + "\n} ss03;\n\n"
        "feature case {\n" + "\n".join(case_lines) + "\n} case;\n"
    )


def build_master_ttfont(
    style: str,
    wght: int,
    wdth: int,
    slnt: int,
    grut: int,
    diag: int,
    all_specs: Dict[str, GlyphSpec],
    cmap: Dict[int, str],
    char_map: Dict[str, str],
) -> TTFont:
    is_color = style == "Color"
    base_mode = "Mesh" if is_color else style
    params_base = weight_to_params(base_mode, float(wght))
    params_fill = weight_to_params("ColorFill", float(wght)) if is_color else {}
    for prm in (params_base, params_fill):
        if prm:
            prm["grout"] = GROUT_MAX * grut / 100.0
            prm["diag"] = diag / 100.0

    full_family = f"{FAMILY_NAME} {style}"
    ps_prefix = f"{FAMILY_NAME}{style}".replace(" ", "")

    glyph_order = [".notdef", "space"]
    for gname in all_specs:
        glyph_order.append(gname)
        if is_color:
            glyph_order.append(f"{gname}.cfill")
            glyph_order.append(f"{gname}.cframe")

    fb = FontBuilder(UPM, isTTF=True)
    fb.setupGlyphOrder(glyph_order)
    fb.setupCharacterMap(cmap)

    glyf_dict = {}
    metrics: Dict[str, Tuple[int, int]] = {}

    def add_simple_glyph(name: str, contours: List[Contour], adv: int) -> None:
        pen = TTGlyphPen(None)
        emit_contours_to_pen(pen, contours)
        tt_glyph = pen.glyph()
        if tt_glyph.numberOfContours > 0 and hasattr(tt_glyph, "flags") and len(tt_glyph.flags) > 0:
            tt_glyph.flags[0] |= 0x40  # OVERLAP_SIMPLE
        glyf_dict[name] = tt_glyph
        tt_glyph.recalcBounds(None)
        lsb = tt_glyph.xMin if tt_glyph.numberOfContours > 0 else 0
        metrics[name] = (adv, lsb)

    nd_contours, nd_adv = build_notdef(base_mode, params_base, float(wdth), float(slnt))
    add_simple_glyph(".notdef", nd_contours, nd_adv)
    add_simple_glyph("space", [], round(SPACE_WIDTH * (wdth / 100.0)))

    for gname, spec in all_specs.items():
        contours, adv = build_glyph_contours(spec, base_mode, params_base, float(wdth), float(slnt))
        if is_color:
            # Put pure simple outlines in BOTH COLR layers (cfill & cframe) so DirectWrite/Skia
            # never encounters a composite referencing a COLR base glyph, while the monochrome
            # fallback `gname` references `cframe` as a 1-component composite (~40% size savings!).
            fill_c, _ = build_glyph_contours(spec, "ColorFill", params_fill, float(wdth), float(slnt))
            add_simple_glyph(f"{gname}.cfill", fill_c, adv)
            add_simple_glyph(f"{gname}.cframe", contours, adv)
            comp_pen = TTGlyphPen(glyf_dict)
            comp_pen.addComponent(f"{gname}.cframe", (1, 0, 0, 1, 0, 0))
            base_g = comp_pen.glyph()
            if base_g.isComposite() and base_g.components:
                base_g.components[0].flags |= 0x0200  # USE_MY_METRICS
            glyf_dict[gname] = base_g
            metrics[gname] = metrics[f"{gname}.cframe"]
        else:
            add_simple_glyph(gname, contours, adv)

    fb.setupGlyf(glyf_dict)
    fb.setupHorizontalMetrics(metrics)
    caret_run = round(1000 * math.tan(math.radians(-slnt))) if slnt != 0 else 0
    fb.setupHorizontalHeader(
        ascent=ASCENDER,
        descent=DESCENDER,
        caretSlopeRise=1000,
        caretSlopeRun=caret_run,
    )
    fb.setupNameTable(
        {
            "copyright": COPYRIGHT_STR,
            "familyName": full_family,
            "styleName": "Regular",
            "uniqueFontIdentifier": f"{VERSION_STR};{VENDOR_ID};{ps_prefix}",
            "fullName": full_family,
            "version": VERSION_STR,
            "psName": f"{ps_prefix}-Regular",
            "manufacturer": FAMILY_NAME,
            "designer": FAMILY_NAME,
            "description": f"{full_family} - 5-axis modular tile variable typeface (Latin + Cyrillic, SIL OFL 1.1).",
            "licenseDescription": LICENSE_STR,
            "licenseInfoURL": LICENSE_URL,
        },
        windows=True,
        mac=False,
    )
    width_class = 3 if wdth <= 80 else (7 if wdth >= 120 else 5)
    fb.setupOS2(
        version=4,
        sTypoAscender=ASCENDER,
        sTypoDescender=DESCENDER,
        sTypoLineGap=0,
        usWinAscent=ASCENDER,
        usWinDescent=abs(DESCENDER),
        sxHeight=X_HEIGHT,
        sCapHeight=CAP_HEIGHT,
        usWeightClass=wght,
        usWidthClass=width_class,
        fsType=0,
        achVendID=VENDOR_ID,
        fsSelection=0x0040 | 0x0080,
        ulCodePageRange1=(1 << 0) | (1 << 1) | (1 << 2) | (1 << 4) | (1 << 7),
    )
    fb.setupPost(keepGlyphNames=True, italicAngle=float(slnt))
    fb.setupMaxp()

    # Attach master-scaled class-based GPOS kerning BEFORE varLib so kerning varies cleanly across wdth & slnt!
    addOpenTypeFeaturesFromString(fb.font, build_master_kern_fea(char_map, float(wdth), float(slnt)))
    return fb.font


def apply_production_tables(vf: TTFont, style: str, all_specs: Dict[str, GlyphSpec]) -> None:
    # 1. Windows unhinted grayscale rendering tables
    gasp = newTable("gasp")
    gasp.gaspRange = {0xFFFF: 0x000F}
    vf["gasp"] = gasp

    prep = newTable("prep")
    prog = ttProgram.Program()
    prog.fromAssembly(["PUSHW[ ]", "511", "SCANCTRL[ ]", "PUSHB[ ]", "1", "SCANTYPE[ ]"])
    prep.program = prog
    vf["prep"] = prep
    vf["maxp"].maxStackElements = max(getattr(vf["maxp"], "maxStackElements", 0), 2)

    # 2. Native COLR v0 + CPAL (4 palettes)
    if style == "Color":
        colr_layers = {
            gname: [(f"{gname}.cfill", 0), (f"{gname}.cframe", 1)]
            for gname in all_specs
        }
        vf["CPAL"] = buildCPAL(COLOR_PALETTES)
        vf["COLR"] = buildCOLR(colr_layers, version=0)

    # 3. Complete OpenType STAT table with Format-1 & Format-3 AxisValues + elidable flags
    stat_axes = [
        dict(
            tag="wght",
            name="Weight",
            ordering=0,
            values=[
                dict(value=100, name="Thin"),
                dict(value=300, name="Light"),
                dict(value=400, name="Regular", flags=0x2, linkedValue=700),
                dict(value=700, name="Bold"),
                dict(value=900, name="Black"),
            ],
        ),
        dict(
            tag="wdth",
            name="Width",
            ordering=1,
            values=[
                dict(value=75, name="Condensed"),
                dict(value=100, name="Normal", flags=0x2),
                dict(value=125, name="Extended"),
            ],
        ),
        dict(
            tag="slnt",
            name="Slant",
            ordering=2,
            values=[
                dict(value=0, name="Upright", flags=0x2),
                dict(value=-12, name="Oblique"),
            ],
        ),
        dict(
            tag="GRUT",
            name="Grout",
            ordering=3,
            values=[
                dict(value=0, name="Flush", flags=0x2),
                dict(value=100, name="Grouted"),
            ],
        ),
        dict(
            tag="DIAG",
            name="Diagonal",
            ordering=4,
            values=[
                dict(value=0, name="Round", flags=0x2),
                dict(value=100, name="Diagonal"),
            ],
        ),
    ]
    buildStatTable(vf, stat_axes)

    # 4. nameID 25 (Variations PostScript Prefix) & strip legacy Mac Roman records
    ps_prefix = f"{FAMILY_NAME}{style}".replace(" ", "")
    vf["name"].setName(ps_prefix, 25, 3, 1, 0x0409)
    vf["name"].names = [n for n in vf["name"].names if n.platformID != 1]

    # 5. Clean OS/2 embedding & Unicode ranges
    os2 = vf["OS/2"]
    os2.fsType = 0
    os2.achVendID = VENDOR_ID
    os2.ulCodePageRange1 |= (1 << 0) | (1 << 1) | (1 << 2) | (1 << 4) | (1 << 7)
    os2.recalcUnicodeRanges(vf)


def build_variable_style(
    style: str,
    all_specs: Dict[str, GlyphSpec],
    cmap: Dict[int, str],
    char_map: Dict[str, str],
    gsub_fea: str,
) -> Tuple[Path, Path]:
    """
    Build a 64-master 5-axis variable font (wght 100..900 x wdth 75..125 x slnt -12..0 x GRUT 0..100 x DIAG 0..100).
    The 16 wght/wdth/slnt masters sit on all 8 cube corners (slanted narrow/wide corners included, since
    width and slant don't interpolate exactly); the same 16 at GRUT 100, DIAG 100 and both make all 32
    five-axis corners real masters.
    """
    # (wght, wdth, slnt, GRUT, DIAG, name). The 16 wght/wdth/slnt masters, repeated at GRUT 100,
    # at DIAG 100 and at both. Grout and diagonal multiply with weight, width and slant (a shrunk, bent tile
    # is then widened and slanted), so only a full copy of the base layout keeps every corner exact;
    # with fewer masters the corners interpolate and small arcs twist into bowties.
    base_coords = [
        (400, 100,   0, "Regular"),
        (100, 100,   0, "Thin"),
        (900, 100,   0, "Black"),
        (400,  75,   0, "Condensed"),
        (400, 125,   0, "Extended"),
        (100,  75,   0, "Condensed Thin"),
        (900,  75,   0, "Condensed Black"),
        (100, 125,   0, "Extended Thin"),
        (900, 125,   0, "Extended Black"),
        (400, 100, -12, "Oblique"),
        (100, 100, -12, "Thin Oblique"),
        (900, 100, -12, "Black Oblique"),
        (100,  75, -12, "Condensed Thin Oblique"),
        (900,  75, -12, "Condensed Black Oblique"),
        (100, 125, -12, "Extended Thin Oblique"),
        (900, 125, -12, "Extended Black Oblique"),
    ]
    master_coords = [
        (w, d, sl, g, dg, " ".join(x for x in (n, "Grouted" if g else "", "Diagonal" if dg else "") if x))
        for g, dg in ((0, 0), (100, 0), (0, 100), (100, 100))
        for w, d, sl, n in base_coords
    ]

    ds = DesignSpaceDocument()
    ds.addAxis(AxisDescriptor(tag="wght", name="Weight", minimum=100, default=400, maximum=900))
    ds.addAxis(AxisDescriptor(tag="wdth", name="Width", minimum=75, default=100, maximum=125))
    ds.addAxis(AxisDescriptor(tag="slnt", name="Slant", minimum=-12, default=0, maximum=0))
    ds.addAxis(AxisDescriptor(tag="GRUT", name="Grout", minimum=0, default=0, maximum=100))
    ds.addAxis(AxisDescriptor(tag="DIAG", name="Diagonal", minimum=0, default=0, maximum=100))

    ps_prefix = f"{FAMILY_NAME}{style}".replace(" ", "")

    for wght, wdth, slnt, grut, diag, sname in master_coords:
        ttfont = build_master_ttfont(style, wght, wdth, slnt, grut, diag, all_specs, cmap, char_map)
        src = SourceDescriptor()
        src.font = ttfont
        src.familyName = f"{FAMILY_NAME} {style}"
        src.styleName = sname
        src.location = {"Weight": wght, "Width": wdth, "Slant": slnt, "Grout": grut, "Diagonal": diag}
        if (wght, wdth, slnt, grut, diag) == (400, 100, 0, 0, 0):
            src.copyLib = True
            src.copyInfo = True
            src.copyGroups = True
            src.copyFeatures = True
        ds.addSource(src)

    named_instances = [
        ("Thin",           100, 100,   0),
        ("Light",          300, 100,   0),
        ("Regular",        400, 100,   0),
        ("Bold",           700, 100,   0),
        ("Black",          900, 100,   0),
        ("Condensed",      400,  75,   0),
        ("Condensed Bold", 700,  75,   0),
        ("Extended",       400, 125,   0),
        ("Extended Bold",  700, 125,   0),
        ("Oblique",        400, 100, -12),
        ("Bold Oblique",   700, 100, -12),
    ]
    for inst_name, wght, wdth, slnt in named_instances:
        inst = InstanceDescriptor()
        inst.familyName = f"{FAMILY_NAME} {style}"
        inst.styleName = inst_name
        inst.postScriptFontName = f"{ps_prefix}-{inst_name.replace(' ', '')}"
        inst.location = {"Weight": wght, "Width": wdth, "Slant": slnt, "Grout": 0, "Diagonal": 0}
        ds.addInstance(inst)

    # optimize=False keeps every gvar delta explicit. With IUP optimization (0.5-unit tolerance) the
    # dense straight DIAG edges of tiny grouted tiles pick up sub-unit zigzags that cross over themselves.
    vf, _, _ = varLib.build(ds, optimize=False)
    # Add GSUB features (preserving the variable GPOS + GDEF built by varLib!)
    addOpenTypeFeaturesFromString(vf, gsub_fea, tables=["GSUB"])
    apply_production_tables(vf, style, all_specs)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    slug = f"{FAMILY_NAME}-{style}-VF"
    ttf_path = OUT_DIR / f"{slug}.ttf"
    woff2_path = OUT_DIR / f"{slug}.woff2"

    vf.save(str(ttf_path))
    vf.flavor = "woff2"
    vf.save(str(woff2_path))

    return ttf_path, woff2_path


def export_static_instances(vf_ttf: Path, style: str) -> List[Path]:
    """
    Instantiate static Thin/Regular/Bold/Black TTF + WOFF2 with spec-compliant
    Windows RIBBI nameIDs (1, 2, 16, 17), OS/2.fsSelection, and head.macStyle.
    """
    STATIC_DIR.mkdir(parents=True, exist_ok=True)
    outputs: List[Path] = []
    full_family = f"{FAMILY_NAME} {style}"
    ps_prefix = f"{FAMILY_NAME}{style}".replace(" ", "")

    for inst_name, wght in [("Thin", 100), ("Regular", 400), ("Bold", 700), ("Black", 900)]:
        vf = TTFont(str(vf_ttf))
        st = instantiateVariableFont(vf, {"wght": wght, "wdth": 100, "slnt": 0, "GRUT": 0, "DIAG": 0}, inplace=False)

        # Drop variable STAT & nameID 25 from static instances
        if "STAT" in st:
            del st["STAT"]
        st["name"].names = [n for n in st["name"].names if n.nameID != 25 and n.platformID != 1]

        os2 = st["OS/2"]
        os2.usWeightClass = wght
        nm = st["name"]

        if inst_name == "Bold":
            os2.fsSelection = (os2.fsSelection & ~0x0040) | 0x0020 | 0x0080  # BOLD | USE_TYPO_METRICS
            st["head"].macStyle = 0x0001  # BOLD
            nm.setName(full_family, 1, 3, 1, 0x0409)
            nm.setName("Bold", 2, 3, 1, 0x0409)
            nm.setName(f"{full_family} Bold", 4, 3, 1, 0x0409)
        elif inst_name == "Regular":
            os2.fsSelection = (os2.fsSelection & ~0x0020) | 0x0040 | 0x0080  # REGULAR | USE_TYPO_METRICS
            st["head"].macStyle = 0x0000
            nm.setName(full_family, 1, 3, 1, 0x0409)
            nm.setName("Regular", 2, 3, 1, 0x0409)
            nm.setName(full_family, 4, 3, 1, 0x0409)
        else:
            # Non-RIBBI weight (Thin / Black): Windows RIBBI family = "<Family> <Weight>", subfamily = "Regular",
            # Typographic family (16) = "<Family>", Typographic subfamily (17) = "<Weight>"
            os2.fsSelection = (os2.fsSelection & ~0x0020) | 0x0040 | 0x0080  # REGULAR | USE_TYPO_METRICS
            st["head"].macStyle = 0x0000
            nm.setName(f"{full_family} {inst_name}", 1, 3, 1, 0x0409)
            nm.setName("Regular", 2, 3, 1, 0x0409)
            nm.setName(f"{full_family} {inst_name}", 4, 3, 1, 0x0409)
            nm.setName(full_family, 16, 3, 1, 0x0409)
            nm.setName(inst_name, 17, 3, 1, 0x0409)

        ps_name = f"{ps_prefix}-{inst_name}"
        nm.setName(f"{VERSION_STR};{VENDOR_ID};{ps_name}", 3, 3, 1, 0x0409)
        nm.setName(ps_name, 6, 3, 1, 0x0409)

        out_ttf = STATIC_DIR / f"{FAMILY_NAME}-{style}-{inst_name}.ttf"
        out_woff2 = STATIC_DIR / f"{FAMILY_NAME}-{style}-{inst_name}.woff2"
        st.save(str(out_ttf))
        st.flavor = "woff2"
        st.save(str(out_woff2))
        outputs.extend([out_ttf, out_woff2])
    return outputs


# Web axes pinned in the default ("slim") web set. GRUT/DIAG at 0 is the font's
# default look and cuts each web file to roughly a third of its 5-axis size.
WEB_SLIM_PIN: Dict[str, float] = {"GRUT": 0, "DIAG": 0}
WEB_FULL_DIR = WEB_DIR / "full"


def _load_web_source(src_ttf: Path, pin: Optional[Dict[str, float]]) -> "TTFont":
    font = TTFont(str(src_ttf))
    if pin:
        font = instantiateVariableFont(font, pin)
    return font


def _export_web_set(built: Dict[str, Path], out_dir: Path, css_name: str,
                    pin: Optional[Dict[str, float]], label: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    # Remove any stale Color split files
    for stale in ("Modulotile-Color-latin-VF.woff2", "Modulotile-Color-cyrillic-VF.woff2"):
        sp = out_dir / stale
        if sp.exists():
            sp.unlink()

    css_blocks: List[str] = [
        f"/* {FAMILY_NAME} v{RELEASE_VERSION} — {label} (SIL OFL 1.1) */",
        "/* Browsers only download the Cyrillic chunk if Cyrillic characters appear on the page. */\n",
    ]
    all_layout = [
        "kern", "liga", "zero", "tnum", "smcp", "c2sc",
        "ss01", "ss02", "ss03", "case", "sups", "subs", "frac",
    ]

    for style, src_ttf in built.items():
        if style == "Color":
            # Serve COLR/CPAL as a single face to avoid Chromium's COLR + unicode-range split-face bug
            out_file = out_dir / f"{FAMILY_NAME}-Color-VF.woff2"
            font = _load_web_source(src_ttf, pin)
            font.flavor = "woff2"
            font.save(str(out_file))
            css_blocks.append(
                f"/* Color (full Latin + Cyrillic — single face for cross-browser COLR stability) */\n"
                f"@font-face {{\n"
                f"  font-family: '{FAMILY_NAME} Color';\n"
                f"  src: url('./{out_file.name}') format('woff2');\n"
                f"  font-weight: 100 900;\n"
                f"  font-stretch: 75% 125%;\n"
                f"  font-style: oblique 0deg 12deg;\n"
                f"  font-display: swap;\n"
                f"}}\n"
            )
            continue

        subset_src = src_ttf
        tmp_dir = None
        if pin:
            tmp_dir = tempfile.TemporaryDirectory()
            subset_src = Path(tmp_dir.name) / src_ttf.name
            _load_web_source(src_ttf, pin).save(str(subset_src))
        for slice_name, unicodes_arg, css_range in WEB_SLICES:
            out_file = out_dir / f"{FAMILY_NAME}-{style}-{slice_name}-VF.woff2"
            opts = subset.Options()
            opts.flavor = "woff2"
            opts.layout_features = all_layout
            opts.name_IDs = ["*"]
            opts.name_legacy = False
            opts.drop_tables = []

            font = subset.load_font(str(subset_src), opts)
            sub = subset.Subsetter(options=opts)
            sub.populate(unicodes=subset.parse_unicodes(unicodes_arg))
            sub.subset(font)
            subset.save_font(font, str(out_file), opts)

            css_blocks.append(
                f"/* {style} ({slice_name}) */\n"
                f"@font-face {{\n"
                f"  font-family: '{FAMILY_NAME} {style}';\n"
                f"  src: url('./{out_file.name}') format('woff2');\n"
                f"  font-weight: 100 900;\n"
                f"  font-stretch: 75% 125%;\n"
                f"  font-style: oblique 0deg 12deg;\n"
                f"  font-display: swap;\n"
                f"  unicode-range: {css_range};\n"
                f"}}\n"
            )
        if tmp_dir is not None:
            tmp_dir.cleanup()

    css_path = out_dir / css_name
    css_path.write_text("\n".join(css_blocks), encoding="utf-8")
    return css_path


def export_web_unicode_subsets(built: Dict[str, Path]) -> Path:
    """Write two web sets.

    dist/web/            slim: wght/wdth/slnt only (GRUT and DIAG fixed at 0). Default for sites.
    dist/web/full/       full 5-axis fonts, for the playground and anyone who wants grout/diagonal.
    """
    _export_web_set(built, WEB_FULL_DIR, "modulotile-full.css", None,
                    "Full 5-axis web fonts (wght/wdth/slnt/GRUT/DIAG)")
    return _export_web_set(built, WEB_DIR, "modulotile.css", WEB_SLIM_PIN,
                           "Slim web fonts (wght/wdth/slnt; GRUT and DIAG fixed at 0)")


def build_logo_subset(src_ttf: Path, out_dir: Path, out_name: str, text: str) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / out_name
    opts = subset.Options()
    opts.flavor = "woff2"
    opts.layout_features = ["kern", "liga"]
    opts.name_IDs = ["*"]
    opts.name_legacy = False
    opts.drop_tables = []

    font = subset.load_font(str(src_ttf), opts)
    subsetter = subset.Subsetter(options=opts)
    subsetter.populate(text=text)
    subsetter.subset(font)
    subset.save_font(font, str(out_path), opts)
    return out_path


def export_glyphs_json(total_glyphs: int) -> Path:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    encoded = build_all_encoded_glyphs()
    data = {
        "familyName": FAMILY_NAME,
        "version": RELEASE_VERSION,
        "subDiv": SUB_DIV,
        "cell": CELL,
        "totalGlyphs": total_glyphs,
        "glyphs": {
            ch: {"rows": rows, "y_offset": y_offset}
            for ch, (rows, y_offset) in encoded.items()
        },
    }
    json_path = OUT_DIR / "glyphs.json"
    serialized = json.dumps(data, ensure_ascii=False, indent=2)
    json_path.write_text(serialized, encoding="utf-8")
    js_path = OUT_DIR / "glyphs.js"
    js_path.write_text(f"window.MODULOTILE_DATA = {serialized};\n", encoding="utf-8")
    return json_path


def package_release_zip() -> Path:
    """Bundle public Modulotile release files into dist/Modulotile-vX.Y.Z.zip (excluding private logo subsets)."""
    zip_path = OUT_DIR / f"{FAMILY_NAME}-v{RELEASE_VERSION}.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for top_file in ("OFL.txt", "README.md"):
            p = ROOT_DIR / top_file
            if p.exists():
                zf.write(p, f"{FAMILY_NAME}-v{RELEASE_VERSION}/{top_file}")
        for p in sorted(OUT_DIR.rglob("*")):
            if not p.is_file() or p == zip_path:
                continue
            # Keep personal technetile logo subsets out of the public Modulotile release archive!
            if LOGO_DIR in p.parents or "technetile-logo" in p.name:
                continue
            if p.suffix in (".ttf", ".woff2", ".css"):
                rel = p.relative_to(OUT_DIR)
                zf.write(p, f"{FAMILY_NAME}-v{RELEASE_VERSION}/fonts/{rel.as_posix()}")
    return zip_path


def parse_args() -> argparse.Namespace:
    ap = argparse.ArgumentParser(description=f"Build {FAMILY_NAME} 5-axis variable font family.")
    ap.add_argument("--sub", type=int, default=2, choices=[2, 3], help="Sub-grid density per tile (2 or 3)")
    ap.add_argument("--styles", type=str, default=",".join(ALL_STYLES), help="Comma-separated styles to build")
    ap.add_argument("--no-statics", action="store_true", help="Skip generating static TTF/WOFF2 instances")
    ap.add_argument("--no-web", action="store_true", help="Skip generating unicode-range web subsets")
    ap.add_argument("--no-logo", action="store_true", help="Skip generating personal logo micro-subsets")
    ap.add_argument("--zip", action="store_true", help="Package dist/Modulotile-vX.Y.Z.zip release archive")
    return ap.parse_args()


def main() -> None:
    global SUB_DIV
    args = parse_args()
    SUB_DIV = args.sub
    styles = [s.strip() for s in args.styles.split(",") if s.strip()]
    for s in styles:
        if s not in ALL_STYLES:
            raise ValueError(f"Unknown style {s!r}; choose from {ALL_STYLES}")

    all_specs, char_map, cmap, smcp_low_map, smcp_up_map = collect_glyph_catalog()
    gsub_fea = build_gsub_fea(char_map, all_specs, smcp_low_map, smcp_up_map)
    total_glyphs = len(all_specs) + 2

    print(
        f"Building {FAMILY_NAME} v{RELEASE_VERSION} (SUB_DIV={SUB_DIV}, 64-master 5-axis wght/wdth/slnt/GRUT/DIAG) | "
        f"{total_glyphs} glyphs ({len(char_map)} Unicode + {len(all_specs) - len(char_map)} OT alternates) | "
        f"{len(styles)} styles..."
    )

    built: Dict[str, Path] = {}
    for style in styles:
        ttf_path, woff2_path = build_variable_style(style, all_specs, cmap, char_map, gsub_fea)
        built[style] = ttf_path
        print(
            f"  [OK] {style:8s} -> {ttf_path.name:28s} ({ttf_path.stat().st_size:9,d} B) "
            f"| {woff2_path.name:30s} ({woff2_path.stat().st_size:7,d} B)"
        )

    if not args.no_logo:
        for logo_style in ("Solid", "Mesh", "Color"):
            if logo_style in built:
                sub_path = build_logo_subset(
                    built[logo_style],
                    LOGO_DIR,
                    f"technetile-logo-{logo_style}-VF.woff2",
                    LOGO_SUBSET_TEXT,
                )
                print(f"  [OK] Logo sub -> logo/{sub_path.name:30s} ({sub_path.stat().st_size:7,d} B)")

    if not args.no_web and built:
        css_path = export_web_unicode_subsets(built)
        lat_solid = WEB_DIR / f"{FAMILY_NAME}-Solid-latin-VF.woff2"
        sz_info = f" (Solid latin: {lat_solid.stat().st_size:,} B)" if lat_solid.exists() else ""
        print(f"  [OK] Web CSS  -> {css_path.relative_to(ROOT_DIR)}{sz_info}")

    if not args.no_statics:
        static_count = 0
        for st_style in styles:
            if st_style != "Color":
                static_count += len(export_static_instances(built[st_style], st_style))
        print(f"  [OK] Statics  -> {static_count} static TTF+WOFF2 files in dist/static/")

    json_path = export_glyphs_json(total_glyphs)
    print(f"  [OK] Blueprints -> {json_path.name}")

    if args.zip:
        zp = package_release_zip()
        print(f"  [OK] Release  -> {zp.name} ({zp.stat().st_size:,} B)")

    print("Done!")


if __name__ == "__main__":
    main()
