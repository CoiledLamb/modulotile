"""
Automated Diacritic Composer for Modulotile.

Assembles Pan-European Latin (Latin-1 Supplement + Latin Extended-A + Romanian/Welsh)
and Cyrillic accented glyphs directly on the modular coarse grid from base blueprints
and the 15 modular diacritic marks in glyphs.py.
"""

from typing import Dict, List, Tuple

from glyphs import DIACRITICS, GLYPHS, GlyphSpec
from glyphs_cyrillic import CYRILLIC_GLYPHS

# Composite specification: target_char -> (base_char, diacritic_key)
COMPOSITES: Dict[str, Tuple[str, str]] = {
    # --- Latin-1 Supplement (U+00C0..U+00FF) ---
    "À": ("A", "grave"),     "Á": ("A", "acute"),     "Â": ("A", "circumflex"),
    "Ã": ("A", "tilde"),     "Ä": ("A", "dieresis"),  "Å": ("A", "ring"),
    "Ç": ("C", "cedilla"),
    "È": ("E", "grave"),     "É": ("E", "acute"),     "Ê": ("E", "circumflex"),
    "Ë": ("E", "dieresis"),
    "Ì": ("I", "grave"),     "Í": ("I", "acute"),     "Î": ("I", "circumflex"),
    "Ï": ("I", "dieresis"),
    "Ñ": ("N", "tilde"),
    "Ò": ("O", "grave"),     "Ó": ("O", "acute"),     "Ô": ("O", "circumflex"),
    "Õ": ("O", "tilde"),     "Ö": ("O", "dieresis"),
    "Ù": ("U", "grave"),     "Ú": ("U", "acute"),     "Û": ("U", "circumflex"),
    "Ü": ("U", "dieresis"),
    "Ý": ("Y", "acute"),

    "à": ("a", "grave"),     "á": ("a", "acute"),     "â": ("a", "circumflex"),
    "ã": ("a", "tilde"),     "ä": ("a", "dieresis"),  "å": ("a", "ring"),
    "ç": ("c", "cedilla"),
    "è": ("e", "grave"),     "é": ("e", "acute"),     "ê": ("e", "circumflex"),
    "ë": ("e", "dieresis"),
    "ì": ("ı", "grave"),     "í": ("ı", "acute"),     "î": ("ı", "circumflex"),
    "ï": ("ı", "dieresis"),
    "ñ": ("n", "tilde"),
    "ò": ("o", "grave"),     "ó": ("o", "acute"),     "ô": ("o", "circumflex"),
    "õ": ("o", "tilde"),     "ö": ("o", "dieresis"),
    "ù": ("u", "grave"),     "ú": ("u", "acute"),     "û": ("u", "circumflex"),
    "ü": ("u", "dieresis"),
    "ý": ("y", "acute"),     "ÿ": ("y", "dieresis"),

    # --- Latin Extended-A (U+0100..U+017F) ---
    "Ā": ("A", "macron"),    "ā": ("a", "macron"),
    "Ă": ("A", "breve"),     "ă": ("a", "breve"),
    "Ą": ("A", "ogonek"),    "ą": ("a", "ogonek"),
    "Ć": ("C", "acute"),     "ć": ("c", "acute"),
    "Ĉ": ("C", "circumflex"),"ĉ": ("c", "circumflex"),
    "Ċ": ("C", "dotaccent"), "ċ": ("c", "dotaccent"),
    "Č": ("C", "caron"),     "č": ("c", "caron"),
    "Ď": ("D", "caron"),     "ď": ("d", "caron_side"),
    "Ē": ("E", "macron"),    "ē": ("e", "macron"),
    "Ĕ": ("E", "breve"),     "ĕ": ("e", "breve"),
    "Ė": ("E", "dotaccent"), "ė": ("e", "dotaccent"),
    "Ę": ("E", "ogonek"),    "ę": ("e", "ogonek"),
    "Ě": ("E", "caron"),     "ě": ("e", "caron"),
    "Ĝ": ("G", "circumflex"),"ĝ": ("g", "circumflex"),
    "Ğ": ("G", "breve"),     "ğ": ("g", "breve"),
    "Ġ": ("G", "dotaccent"), "ġ": ("g", "dotaccent"),
    "Ģ": ("G", "commabelow"),"ģ": ("g", "acute"),
    "Ĥ": ("H", "circumflex"),"ĥ": ("h", "circumflex"),
    "Ĩ": ("I", "tilde"),     "ĩ": ("ı", "tilde"),
    "Ī": ("I", "macron"),    "ī": ("ı", "macron"),
    "Ĭ": ("I", "breve"),     "ĭ": ("ı", "breve"),
    "Į": ("I", "ogonek"),    "į": ("i", "ogonek"),
    "İ": ("I", "dotaccent"),
    "Ĵ": ("J", "circumflex"),"ĵ": ("ȷ", "circumflex"),
    "Ķ": ("K", "commabelow"),"ķ": ("k", "commabelow"),
    "Ĺ": ("L", "acute"),     "ĺ": ("l", "acute"),
    "Ļ": ("L", "commabelow"),"ļ": ("l", "commabelow"),
    "Ľ": ("L", "caron_side"),"ľ": ("l", "caron_side"),
    "Ń": ("N", "acute"),     "ń": ("n", "acute"),
    "Ņ": ("N", "commabelow"),"ņ": ("n", "commabelow"),
    "Ň": ("N", "caron"),     "ň": ("n", "caron"),
    "Ō": ("O", "macron"),    "ō": ("o", "macron"),
    "Ŏ": ("O", "breve"),     "ŏ": ("o", "breve"),
    "Ő": ("O", "hungarumlaut"), "ő": ("o", "hungarumlaut"),
    "Ŕ": ("R", "acute"),     "ŕ": ("r", "acute"),
    "Ŗ": ("R", "commabelow"),"ŗ": ("r", "commabelow"),
    "Ř": ("R", "caron"),     "ř": ("r", "caron"),
    "Ś": ("S", "acute"),     "ś": ("s", "acute"),
    "Ŝ": ("S", "circumflex"),"ŝ": ("s", "circumflex"),
    "Ş": ("S", "cedilla"),   "ş": ("s", "cedilla"),
    "Š": ("S", "caron"),     "š": ("s", "caron"),
    "Ţ": ("T", "cedilla"),   "ţ": ("t", "cedilla"),
    "Ť": ("T", "caron"),     "ť": ("t", "caron_side"),
    "Ũ": ("U", "tilde"),     "ũ": ("u", "tilde"),
    "Ū": ("U", "macron"),    "ū": ("u", "macron"),
    "Ŭ": ("U", "breve"),     "ŭ": ("u", "breve"),
    "Ů": ("U", "ring"),      "ů": ("u", "ring"),
    "Ű": ("U", "hungarumlaut"), "ű": ("u", "hungarumlaut"),
    "Ų": ("U", "ogonek"),    "ų": ("u", "ogonek"),
    "Ŵ": ("W", "circumflex"),"ŵ": ("w", "circumflex"),
    "Ŷ": ("Y", "circumflex"),"ŷ": ("y", "circumflex"),
    "Ÿ": ("Y", "dieresis"),
    "Ź": ("Z", "acute"),     "ź": ("z", "acute"),
    "Ż": ("Z", "dotaccent"), "ż": ("z", "dotaccent"),
    "Ž": ("Z", "caron"),     "ž": ("z", "caron"),

    # --- Romanian & Welsh extras ---
    "Ș": ("S", "commabelow"),"ș": ("s", "commabelow"),
    "Ț": ("T", "commabelow"),"ț": ("t", "commabelow"),
    "Ẁ": ("W", "grave"),     "ẁ": ("w", "grave"),
    "Ẃ": ("W", "acute"),     "ẃ": ("w", "acute"),
    "Ẅ": ("W", "dieresis"),  "ẅ": ("w", "dieresis"),
    "Ỳ": ("Y", "grave"),     "ỳ": ("y", "grave"),

    # --- Cyrillic Composites ---
    "Ё": ("Е", "dieresis"),  "ё": ("е", "dieresis"),
    "Й": ("И", "breve"),     "й": ("и", "breve"),
    "Ї": ("І", "dieresis"),  "ї": ("ı", "dieresis"),
    "Ў": ("У", "breve"),     "ў": ("у", "breve"),
    "Ѓ": ("Г", "acute"),     "ѓ": ("г", "acute"),
    "Ќ": ("К", "acute"),     "ќ": ("к", "acute"),
    "Ѐ": ("Е", "grave"),     "ѐ": ("е", "grave"),
    "Ѝ": ("И", "grave"),     "ѝ": ("и", "grave"),
}


def compose_glyph(base_spec: GlyphSpec, mark_key: str) -> GlyphSpec:
    """Stack a modular diacritic cleanly onto a base glyph grid."""
    base_rows, base_yoff = base_spec
    mark_rows, mode = DIACRITICS[mark_key]

    bw = len(base_rows[0]) if base_rows else 0
    mw = len(mark_rows[0]) if mark_rows else 0

    if mode == "right_top":
        # Append mark to the right of the top-most rows (for Czech/Slovak ď, ť, ľ, Ľ)
        pad_m = "." * mw
        new_rows: List[str] = []
        for idx, row in enumerate(base_rows):
            suffix = mark_rows[idx] if idx < len(mark_rows) else pad_m
            new_rows.append(row + suffix)
        return (new_rows, base_yoff)

    # Align widths symmetrically (or right-aligned for ogonek)
    w = max(bw, mw)
    if bw < w:
        left_b = (w - bw) // 2
        right_b = w - bw - left_b
        padded_base = [("." * left_b) + r + ("." * right_b) for r in base_rows]
    else:
        padded_base = list(base_rows)

    if mw < w:
        if mark_key == "ogonek":
            left_m = w - mw
            right_m = 0
        else:
            left_m = (w - mw) // 2
            right_m = w - mw - left_m
        padded_mark = [("." * left_m) + r + ("." * right_m) for r in mark_rows]
    else:
        padded_mark = list(mark_rows)

    blank = "." * w

    if mode == "above":
        return (padded_mark + [blank] + padded_base, base_yoff)
    if mode == "above_touch":
        return (padded_mark + padded_base, base_yoff)
    if mode == "below_touch":
        return (padded_base + padded_mark, base_yoff - len(padded_mark))
    if mode == "below_gap":
        return (padded_base + [blank] + padded_mark, base_yoff - 1 - len(padded_mark))

    return (padded_base, base_yoff)


def build_all_encoded_glyphs() -> Dict[str, GlyphSpec]:
    """Return the complete dictionary of Unicode-encoded glyphs (Latin + Extended + Cyrillic)."""
    pool: Dict[str, GlyphSpec] = {}
    pool.update(GLYPHS)
    pool.update(CYRILLIC_GLYPHS)

    composed: Dict[str, GlyphSpec] = {}
    for ch, (base_ch, mark_key) in COMPOSITES.items():
        if base_ch in pool:
            composed[ch] = compose_glyph(pool[base_ch], mark_key)

    pool.update(composed)
    return pool


def build_composed_smcp(smcp_base: Dict[str, GlyphSpec]) -> Tuple[Dict[str, GlyphSpec], Dict[str, str], Dict[str, str]]:
    """
    Auto-compose Pan-European accented Small Caps (e.g. é -> uni00E9.smcp, É -> uni00E9.smcp)
    so enabling `smcp` or `c2sc` works seamlessly across French, German, Spanish, Polish, Czech, etc.!
    Returns (smcp_glyphs, lower_to_smcp_name, upper_to_smcp_name).
    """
    out: Dict[str, GlyphSpec] = {}
    low_map: Dict[str, str] = {}
    up_map: Dict[str, str] = {}

    for ch, (base_ch, mark_key) in COMPOSITES.items():
        # Map Latin composites whose root letter has an .smcp base
        root = "i" if base_ch == "ı" else ("j" if base_ch == "ȷ" else base_ch.lower())
        smcp_key = f"{root}.smcp"
        if smcp_key not in smcp_base:
            continue
        # Only Latin letters (skip Cyrillic composites)
        if ord(ch) >= 0x0400:
            continue

        # Share one composed .smcp glyph per lowercase letter (handle multi-char lower() like Turkish İ -> i + combining dot)
        lower_ch = ch.lower()
        key_cp = ord(lower_ch) if len(lower_ch) == 1 else ord(ch)
        target_name = f"uni{key_cp:04X}.smcp"
        if target_name not in out:
            # Use standard 'caron' above small caps instead of 'caron_side'
            eff_mark = "caron" if mark_key == "caron_side" else mark_key
            out[target_name] = compose_glyph(smcp_base[smcp_key], eff_mark)

        if ch.islower():
            low_map[ch] = target_name
        elif ch.isupper():
            up_map[ch] = target_name

    return out, low_map, up_map


if __name__ == "__main__":
    all_g = build_all_encoded_glyphs()
    print(f"Total encoded Unicode glyphs: {len(all_g)} (composed: {len(COMPOSITES)})")
