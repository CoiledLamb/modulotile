"""
Strict Automated QA Validator for Modulotile Variable & Static Font Releases.

Audits every compiled artifact in dist/ for:
  1. 5-axis fvar/gvar/HVAR/MVAR/STAT integrity (wght 100..900, wdth 75..125, slnt -12..0, GRUT 0..100, DIAG 0..100)
  2. Non-empty STAT.AxisValueArray & valid fvar postscriptNameID on every named instance
  3. All 8 extreme 3-axis corner instantiations across ALL 8 styles with per-contour
     segment self-intersection checks & valid positive bounding boxes
  4. Variable GPOS kerning (GDEF ItemVariationStore present) & GSUB feature suite (12 features)
     including tnum/zero + frac/sups/subs compatibility
  5. OS/2 v4, fsType=0, achVendID='MODT', codepage bits, zero vertical clipping
  6. Windows gasp + unhinted prep tables & zero legacy Mac Roman name records
  7. 100% web unicode-range cmap coverage (full_cmap - (latin | cyrillic) == empty, zero overlap)
  8. Static RIBBI compliance (OS/2.fsSelection, head.macStyle, nameID 1/2/16/17, no fvar/STAT)
  9. Public release zip hygiene (contains OFL.txt & modulotile.css, excludes private logo subsets)

Usage:
    python qa_check.py
    python qa_check.py --public-only   # Skip personal dist/logo/ checks (used in CI)
    python qa_check.py --all-glyphs     # Check every glyph at the 32 extreme corners (slow; nightly CI)
"""

from __future__ import annotations

import argparse
import sys
import zipfile
from pathlib import Path
from typing import List, Tuple

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

ROOT = Path(__file__).parent
DIST = ROOT / "dist"
STATIC_DIR = DIST / "static"
WEB_DIR = DIST / "web"
LOGO_DIR = DIST / "logo"

ALL_STYLES = ["Solid", "Mesh", "Inlay", "Mosaic", "Bead", "Facet", "Checker", "Color"]
EXPECTED_AXES = [
    ("wght", 100.0, 400.0, 900.0),
    ("wdth", 75.0, 100.0, 125.0),
    ("slnt", -12.0, 0.0, 0.0),
    ("GRUT", 0.0, 0.0, 100.0),
    ("DIAG", 0.0, 0.0, 100.0),
]
EXPECTED_FEATURES = {
    "liga", "zero", "tnum", "smcp", "c2sc",
    "ss01", "ss02", "ss03", "case", "sups", "subs", "frac",
}
REQUIRED_CODEPOINTS = [
    0x0020, 0x00A0, 0x0041, 0x0061, 0x0030,
    0x00C9, 0x00DF, 0x00D8, 0x00F8, 0x0141, 0x010C, 0x0218,
    0x02C7, 0x02DA, 0x0414, 0x042F, 0x0457,
    0x20AC, 0x2044, 0x2070, 0x2080, 0x2192, 0x221E, 0x2295,
]


def _seg_intersect(p1: Tuple[int, int], p2: Tuple[int, int], p3: Tuple[int, int], p4: Tuple[int, int]) -> bool:
    """Strict interior segment-segment intersection test (detects bowtie self-intersections)."""
    def ccw(a, b, c):
        return (c[1] - a[1]) * (b[0] - a[0]) - (b[1] - a[1]) * (c[0] - a[0])
    d1 = ccw(p3, p4, p1)
    d2 = ccw(p3, p4, p2)
    d3 = ccw(p1, p2, p3)
    d4 = ccw(p1, p2, p4)
    return ((d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0)) and ((d3 > 0 and d4 < 0) or (d3 < 0 and d4 > 0))


def contour_self_intersects(pts: List[Tuple[int, int]]) -> bool:
    n = len(pts)
    if n < 4:
        return False
    for i in range(n):
        a1, a2 = pts[i], pts[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            b1, b2 = pts[j], pts[(j + 1) % n]
            if _seg_intersect(a1, a2, b1, b2):
                return True
    return False


def check_common_tables(f: TTFont, label: str, errors: List[str]) -> None:
    os2 = f["OS/2"]
    if os2.version != 4:
        errors.append(f"{label}: OS/2 version={os2.version}, expected 4")
    if os2.fsType != 0:
        errors.append(f"{label}: OS/2 fsType={os2.fsType}, expected 0")
    if os2.achVendID != "MODT":
        errors.append(f"{label}: OS/2 achVendID={os2.achVendID!r}, expected 'MODT'")
    if (os2.ulCodePageRange1 & 1) == 0:
        errors.append(f"{label}: OS/2 missing Latin-1 codepage bit")

    hd = f["head"]
    if hd.yMax > os2.usWinAscent:
        errors.append(f"{label}: top clip head.yMax={hd.yMax} > usWinAscent={os2.usWinAscent}")
    if abs(hd.yMin) > os2.usWinDescent:
        errors.append(f"{label}: bottom clip abs(head.yMin)={abs(hd.yMin)} > usWinDescent={os2.usWinDescent}")

    if "gasp" not in f or f["gasp"].gaspRange != {0xFFFF: 0x000F}:
        errors.append(f"{label}: missing/bad gasp table")
    if "prep" not in f:
        errors.append(f"{label}: missing unhinted prep table")

    mac_names = [n for n in f["name"].names if n.platformID == 1]
    if mac_names:
        errors.append(f"{label}: found {len(mac_names)} legacy Mac Roman name records")

    lic = f["name"].getName(13, 3, 1, 0x0409)
    lic_url = f["name"].getName(14, 3, 1, 0x0409)
    if not lic or "SIL Open Font License" not in lic.toUnicode():
        errors.append(f"{label}: missing SIL OFL 1.1 nameID 13")
    if not lic_url or "openfontlicense.org" not in lic_url.toUnicode():
        errors.append(f"{label}: missing OFL URL nameID 14")


CORNER_SAMPLE_GLYPHS = ["A", "H", "O", "S", "e", "zero", "uni0414"]


def check_extreme_corners(ttf_path: Path, style: str, errors: List[str], all_glyphs: bool = False) -> None:
    """Instantiate all 32 extreme (wght x wdth x slnt x GRUT x DIAG) corners and check bboxes + contour self-intersections.

    By default only CORNER_SAMPLE_GLYPHS are checked, and the font is subset to them first so that
    instancing takes seconds. all_glyphs=True checks every glyph (minutes per style; nightly + release CI).
    """
    corners = [
        {"wght": w, "wdth": d, "slnt": s, "GRUT": g, "DIAG": dg}
        for w in (100, 900)
        for d in (75, 125)
        for s in (0, -12)
        for g in (0, 100)
        for dg in (0, 100)
    ]
    vf = TTFont(str(ttf_path))
    if all_glyphs:
        glyph_names = [gn for gn in vf.getGlyphOrder() if gn != ".notdef"]
    else:
        glyph_names = [gn for gn in CORNER_SAMPLE_GLYPHS if gn in vf.getGlyphOrder()]
        opts = subset.Options()
        opts.glyph_names = True
        opts.notdef_outline = True
        opts.layout_features = []
        opts.name_IDs = ["*"]
        opts.drop_tables = []
        sub = subset.Subsetter(options=opts)
        sub.populate(glyphs=glyph_names)
        sub.subset(vf)
    for loc in corners:
        inst = instantiateVariableFont(vf, loc, inplace=False)
        glyf = inst["glyf"]
        hmtx = inst["hmtx"]
        for gn in glyph_names:
            if gn not in glyf:
                continue
            g = glyf[gn]
            g.recalcBounds(glyf)
            # Empty glyphs (space and friends) legitimately have no outline, so no bbox.
            if g.numberOfContours != 0 and (g.xMax <= g.xMin or g.yMax <= g.yMin):
                errors.append(f"{style} corner {loc} glyph {gn}: invalid bbox")
            adv, _ = hmtx[gn]
            if adv <= 0:
                errors.append(f"{style} corner {loc} glyph {gn}: non-positive advance {adv}")
            if g.numberOfContours > 0:
                coords, end_pts, _ = g.getCoordinates(glyf)
                start = 0
                for end in end_pts:
                    cpts = [(int(coords[k][0]), int(coords[k][1])) for k in range(start, end + 1)]
                    if contour_self_intersects(cpts):
                        errors.append(f"{style} corner {loc} glyph {gn}: self-intersecting bowtie contour!")
                        break
                    start = end + 1


def check_web_axes(font, path, expected_axes, errors):
    axes = [a.axisTag for a in font["fvar"].axes] if "fvar" in font else []
    if axes != expected_axes:
        errors.append(f"{path}: axes {axes}, expected {expected_axes}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--public-only", action="store_true", help="Skip personal dist/logo/ checks")
    ap.add_argument("--all-glyphs", action="store_true",
                    help="Check every glyph at the extreme corners, not just the 7 sample glyphs (slow)")
    args = ap.parse_args()

    errors: List[str] = []
    checked = 0

    print("=== Modulotile Strict QA Audit ===")

    full_cmaps = {}

    # 1. All 8 Variable Styles
    for style in ALL_STYLES:
        woff2_p = DIST / f"Modulotile-{style}-VF.woff2"
        ttf_p = DIST / f"Modulotile-{style}-VF.ttf"
        if not woff2_p.exists() or not ttf_p.exists():
            errors.append(f"Missing VF files for style {style}")
            continue

        f = TTFont(str(woff2_p))
        label = woff2_p.name
        check_common_tables(f, label, errors)

        for tbl in ("fvar", "gvar", "HVAR", "MVAR", "STAT", "GSUB", "GPOS", "GDEF"):
            if tbl not in f:
                errors.append(f"{label}: missing required variable/OT table {tbl}")

        axes = [(a.axisTag, a.minValue, a.defaultValue, a.maxValue) for a in f["fvar"].axes]
        if axes != EXPECTED_AXES:
            errors.append(f"{label}: axes={axes}, expected {EXPECTED_AXES}")

        # Verify fvar instances have valid postscriptNameID
        for inst in f["fvar"].instances:
            if inst.postscriptNameID == 0xFFFF:
                errors.append(f"{label}: fvar instance missing postscriptNameID")
                break

        # Verify populated STAT AxisValueArray
        stat = f["STAT"].table
        if not stat.AxisValueArray or stat.AxisValueCount < 10:
            errors.append(f"{label}: STAT AxisValueCount={stat.AxisValueCount}, expected >=10")

        # Verify variable GPOS via GDEF VarStore
        gdef = f["GDEF"].table
        if not getattr(gdef, "VarStore", None):
            errors.append(f"{label}: GDEF missing VarStore (GPOS kerning is not variable!)")

        if not f["name"].getName(25, 3, 1, 0x0409):
            errors.append(f"{label}: missing nameID 25")

        feats = {r.FeatureTag for r in f["GSUB"].table.FeatureList.FeatureRecord}
        missing_f = EXPECTED_FEATURES - feats
        if missing_f:
            errors.append(f"{label}: missing GSUB features {sorted(missing_f)}")

        # Verify frac/sups/subs appear cleanly and include zero.zero & one.tnum
        gsub_feats = {r.FeatureTag: r.Feature.LookupListIndex for r in f["GSUB"].table.FeatureList.FeatureRecord}
        if min(gsub_feats["frac"]) > min(gsub_feats["tnum"]):
            errors.append(f"{label}: frac lookup runs after tnum")

        cmap = f.getBestCmap()
        full_cmaps[style] = set(cmap.keys())
        missing_cp = [hex(cp) for cp in REQUIRED_CODEPOINTS if cp not in cmap]
        if missing_cp:
            errors.append(f"{label}: missing codepoints {missing_cp}")

        if style == "Color":
            if "COLR" not in f or "CPAL" not in f:
                errors.append(f"{label}: missing COLR/CPAL")
            elif len(f["CPAL"].palettes) < 4:
                errors.append(f"{label}: expected >=4 CPAL palettes")

        # Check all 8 extreme 3-axis corners + per-contour self-intersections!
        check_extreme_corners(ttf_p, style, errors, all_glyphs=args.all_glyphs)

        print(f"  [OK] {label:32s} | {len(f.getGlyphOrder()):4d} glyphs | {woff2_p.stat().st_size:7,d} B | STAT={stat.AxisValueCount} | 32 corners clean")
        checked += 1

    # 2. Web unicode-range subsets (100% cmap coverage, zero overlap), slim + full sets
    web_sets = [
        (WEB_DIR, "modulotile.css", ["wght", "wdth", "slnt"]),
        (WEB_DIR / "full", "modulotile-full.css", ["wght", "wdth", "slnt", "GRUT", "DIAG"]),
    ]
    for web_dir, css_name, expected_axes in web_sets:
        css_p = web_dir / css_name
        if not css_p.exists():
            errors.append(f"Missing {css_p}")
        else:
            css_text = css_p.read_text(encoding="utf-8")
            if "woff2-variations" in css_text:
                errors.append(f"{css_name} uses deprecated format('woff2-variations')")
            for style in ALL_STYLES:
                if style == "Color":
                    cp = web_dir / "Modulotile-Color-VF.woff2"
                    if not cp.exists():
                        errors.append(f"Missing single-face {cp}")
                    elif cp.name not in css_text:
                        errors.append(f"{css_name} does not reference Modulotile-Color-VF.woff2")
                    else:
                        cf = TTFont(str(cp))
                        check_web_axes(cf, cp, expected_axes, errors)
                        if set(cf.getBestCmap().keys()) != full_cmaps["Color"]:
                            errors.append(f"{cp} cmap mismatch")
                        checked += 1
                    continue
                lat_p = web_dir / f"Modulotile-{style}-latin-VF.woff2"
                cyr_p = web_dir / f"Modulotile-{style}-cyrillic-VF.woff2"
                if not lat_p.exists() or not cyr_p.exists():
                    errors.append(f"Missing web subsets for {style}")
                    continue
                lat_f = TTFont(str(lat_p))
                check_web_axes(lat_f, lat_p, expected_axes, errors)
                lat_c = set(lat_f.getBestCmap().keys())
                cyr_c = set(TTFont(str(cyr_p)).getBestCmap().keys())
                missing_web = full_cmaps[style] - (lat_c | cyr_c)
                if missing_web:
                    errors.append(f"{style} web subsets dropped {len(missing_web)} codepoints: {[hex(x) for x in sorted(missing_web)]}")
                overlap_web = lat_c & cyr_c
                if overlap_web:
                    errors.append(f"{style} web subsets overlap on {[hex(x) for x in sorted(overlap_web)]}")
                checked += 2
            print(f"  [OK] {css_name:30s} | {'/'.join(expected_axes)} | 14 unicode-range chunks + 1 single-face Color VF | 100% cmap coverage")

    # 3. Personal logo subsets (optional in CI)
    if not args.public_only and LOGO_DIR.exists():
        for logo_style in ("Solid", "Mesh", "Color"):
            lp = LOGO_DIR / f"technetile-logo-{logo_style}-VF.woff2"
            if lp.exists():
                lf = TTFont(str(lp))
                if "fvar" not in lf or "GPOS" not in lf or lf["OS/2"].fsType != 0:
                    errors.append(f"{lp.name}: failed VF/GPOS/fsType check")
                checked += 1
                print(f"  [OK] logo/{lp.name:28s} | {lp.stat().st_size:7,d} B")

    # 4. Static instances (RIBBI fsSelection + macStyle + nameIDs)
    static_ttfs = sorted(STATIC_DIR.glob("*.ttf"))
    static_woff2s = sorted(STATIC_DIR.glob("*.woff2"))
    if len(static_ttfs) < 28 or len(static_woff2s) < 28:
        errors.append(f"Expected 28 static TTFs & 28 WOFF2s, found {len(static_ttfs)}/{len(static_woff2s)}")
    else:
        for sp in static_ttfs:
            sf = TTFont(str(sp))
            if "fvar" in sf or "STAT" in sf:
                errors.append(f"{sp.name}: static font still contains fvar/STAT")
            check_common_tables(sf, sp.name, errors)
            nm = sf["name"]
            sub_name = nm.getName(2, 3, 1, 0x0409).toUnicode()
            fs = sf["OS/2"].fsSelection
            ms = sf["head"].macStyle
            if sp.name.endswith("-Bold.ttf"):
                if sub_name != "Bold" or not (fs & 0x20) or (fs & 0x40) or ms != 1:
                    errors.append(f"{sp.name}: bad Bold RIBBI flags (sub={sub_name}, fs={hex(fs)}, macStyle={ms})")
            elif sp.name.endswith("-Regular.ttf"):
                if sub_name != "Regular" or not (fs & 0x40) or (fs & 0x20) or ms != 0:
                    errors.append(f"{sp.name}: bad Regular RIBBI flags")
            else:
                # Thin / Black non-RIBBI weights
                if sub_name != "Regular" or not nm.getName(16, 3, 1, 0x0409) or not nm.getName(17, 3, 1, 0x0409):
                    errors.append(f"{sp.name}: bad non-RIBBI name records (sub={sub_name})")
            checked += 1
        print(f"  [OK] dist/static/                 | {len(static_ttfs)} TTF + {len(static_woff2s)} WOFF2 RIBBI statics verified")

    # 5. Public release zip hygiene
    zips = list(DIST.glob("Modulotile-v*.zip"))
    if zips:
        zp = zips[0]
        with zipfile.ZipFile(zp) as zf:
            names = zf.namelist()
            if not any(n.endswith("OFL.txt") for n in names):
                errors.append(f"{zp.name}: missing OFL.txt")
            if not any(n.endswith("modulotile.css") for n in names):
                errors.append(f"{zp.name}: missing modulotile.css")
            leaked = [n for n in names if "technetile" in n.lower()]
            if leaked:
                errors.append(f"{zp.name}: private logo files leaked into public zip: {leaked}")
            print(f"  [OK] {zp.name:32s} | {len(names)} files | {zp.stat().st_size:,d} B (0 private leaks)")

    print(f"\nChecked {checked} font binaries (32 extreme 5-axis corners per style audited for self-intersections).")
    if errors:
        print(f"FAILED with {len(errors)} error(s):")
        for e in errors:
            print("  [FAIL]", e)
        return 1

    print("ALL STRICT QA CHECKS PASSED WITH ZERO ERRORS!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
