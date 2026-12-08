# modulotile

![modulotile specimen banner](./assets/specimen.png)

I needed a modular typeface for my free tile texture maker, [technetile](https://github.com/CoiledLamb/technetile). When nothing fit the project's needs, I created modulotile with AI-assisted Python tooling and released it open source under the [SIL Open Font License](./OFL.txt).

modulotile is set like floor tile. Every letter is laid out from two pieces, a square and a quarter-circle, on a coarse grid. Two axes of its own push it further: **grout** opens gaps between the tiles, and **diagonal** cuts the curves down to straight 45° bevels.

The glyphs live as plain-text maps in Python (`glyphs.py`), and one script compiles them into 8 variable styles with Latin, Cyrillic and OpenType features baked in. Grab the fonts from Releases, or redraw a few letters in a text file and rebuild the family without a paid font editor.

> **Playground and glyph editor:** [coiledlamb.github.io/modulotile](https://coiledlamb.github.io/modulotile/) (or open [`index.html`](./index.html) locally). Try every axis, toggle features, paint your own tiles.

## The 8 styles

All 8 styles share the same grid and advance widths, so you can mix, swap or stack them cleanly.

| Style | Look | What `wght` (100 → 900) does |
| :--- | :--- | :--- |
| **Solid** | Blocky tiles | Separated tiles → fused blocks |
| **Mesh** | Wireframe 2×2 grid | Hairline frame → heavy frame |
| **Inlay** | Solid + wireframe | Solid squares, outlined curved corners |
| **Mosaic** | Cut-out islands | Sparse islands → tight stencil |
| **Bead** | Round beads | Pinpoint → plump |
| **Facet** | Faceted | 45° diamonds → chamfered prisms |
| **Checker** | Alternating bits | Sparse checkerboard → dense |
| **Color** | Two-tone (`COLR`) | Wireframe over fill, 4 built-in palettes (Glaze, Kiln, Slate, Ink) |

## Axes

| Axis | Range | What it does |
| :--- | :--- | :--- |
| `wght` | 100–900 | Weight, per style (table above) |
| `wdth` | 75–125 | Width |
| `slnt` | −12–0 | Slant |
| `GRUT` | 0–100 | **Grout.** Shrinks every tile toward its own centre, opening grout lines between tiles. |
| `DIAG` | 0–100 | **Diagonal.** Bends every quarter-circle into a straight 45° cut. At 100 the round corners become bevels. |

`GRUT` and `DIAG` are custom axes, so set them with `font-variation-settings` (there's no CSS shorthand for them). Both default to 0, which looks the same as v1.

## What's inside

- **639 glyphs per style:** Pan-European Latin, full Cyrillic (Russian, Ukrainian, Belarusian, Balkan), math and currency symbols, composed accented small caps.
- **OpenType features:** variable kerning (`kern`), arrow and math ligatures (`->`, `<-`, `<->`, `!=`, `<=`, `>=`, `...`), small caps (`smcp`/`c2sc`), narrow caps (`ss01`), wide lowercase (`ss02`), clean alternates (`ss03`), cap-aligned punctuation (`case`), slashed zero (`zero`), tabular figures (`tnum`), fractions (`frac`, `sups`, `subs`).
- **Web and desktop:** variable `.woff2`/`.ttf`, `unicode-range` web chunks (so browsers only fetch Cyrillic when a page needs it) in two sets: `dist/web/modulotile.css` (slim: weight, width and slant, with GRUT and DIAG fixed at 0) and `dist/web/full/modulotile-full.css` (all five axes, about three times the size), and static Thin/Regular/Bold/Black files (`dist/static/`, GRUT and DIAG at 0) for apps without variable-font support.

## Quick usage (web)

Drop `dist/web/` into your static assets and load `modulotile.css`:

```html
<link rel="stylesheet" href="/fonts/modulotile.css" />
```

That's the slim set: weight, width and slant only, with grout and diagonal fixed at 0. If you want to animate `GRUT` or `DIAG`, load the full 5-axis set instead (Solid's Latin file is about 230 KB instead of about 85 KB). The hover in the example below needs the full set:

```html
<link rel="stylesheet" href="/fonts/full/modulotile-full.css" />
```

```css
.title {
  font-family: 'Modulotile Solid', sans-serif;
  font-variation-settings: 'wght' 450, 'wdth' 100, 'slnt' 0, 'GRUT' 0, 'DIAG' 0;
  transition: font-variation-settings 220ms ease;
}

.title:hover {
  font-variation-settings: 'wght' 900, 'wdth' 100, 'slnt' 0, 'GRUT' 40, 'DIAG' 100;
}
```

## Upgrading from v1

Six styles were renamed in v2.0.0. Update your `font-family` names and file paths:

| v1 | v2 |
| :--- | :--- |
| `Modulotile Reverse` | `Modulotile Mesh` |
| `Modulotile Hybrid` | `Modulotile Inlay` |
| `Modulotile Binary` | `Modulotile Checker` |
| `Modulotile Stencil` | `Modulotile Mosaic` |
| `Modulotile Dot` | `Modulotile Bead` |
| `Modulotile Origami` | `Modulotile Facet` |

Modulotile Color's four built-in palettes changed: they're now Glaze, Kiln, Slate and Ink (`base-palette` 0–3). If you relied on the old colors, set them back with `override-colors`. Everything else is unchanged apart from the two new axes, which default to off.

## Hacking on the glyphs

Letters are little grid strings in `glyphs.py`. Here's lowercase `e`:

```python
"e": g([
    "╭#╮",
    "#.#",
    "###",
    "#..",
    "╰#╯",
]),
```

Edit any glyph (or paint one in the playground and copy the snippet), then rebuild:

```bash
pip install -r requirements.txt
python build_fonts.py --zip                                     # full 8-style release + zip
python build_fonts.py --sub 3 --styles Solid,Mesh --no-statics  # 3x3 fine-mesh edition
python qa_check.py                                              # checks all 32 extreme 5-axis corners
```

A full build takes around 30 minutes: each style compiles 64 masters so every corner of the five axes is a real drawing, not an estimate.

## License

[SIL Open Font License 1.1](./OFL.txt). Free to use, modify, embed and ship in personal or commercial projects.
