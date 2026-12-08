# modulotile

![modulotile specimen banner](./assets/specimen.png)

While trying to make a logo for my other repo, `technetile`, I stumbled on some genuinely inspiring modular display fonts that were about 20–30× my budget for a free indie tool. So I cobbled together **modulotile**, for anyone who's in a similar boat.

Every letter is built out of just two shapes—a square and a quarter-circle—arranged on a coarse grid. The glyphs live as plain-text maps in Python (`glyphs.py`), and a script compiles them into 8 different 3-axis variable styles (`wght`, `wdth`, `slnt`) with Latin, Cyrillic, and OpenType features baked in. Grab the finished fonts from Releases, or tweak a few letters in a text file and rebuild the whole family without touching a paid font editor.

> **Interactive playground & glyph editor:** try it live at **[coiledlamb.github.io/modulotile](https://coiledlamb.github.io/modulotile/)** (or open [`index.html`](./index.html) locally) to play with all 3 variable axes, flip OpenType features, and paint custom tiles.

## The 8 styles

All 8 styles share the exact same grid and advance widths, so you can mix, swap, or stack them cleanly:

| Style | Look | What `wght` (`100` → `900`) does |
| :--- | :--- | :--- |
| **Solid** | Bold blocky display | Separated mosaic tiles → fused solid blocks |
| **Reverse** | Wireframe 2×2 mesh | Hairline grid lines → heavy industrial frame |
| **Hybrid** | Solid + wireframe | Solid square blocks with wireframe curved corners |
| **Stencil** | Cutout islands | Sparse dot-matrix → tight stencil blocks |
| **Dot** | Circular LEDs | Pinpoint dots → plump LED matrix |
| **Origami** | Faceted / angular | 45° diamond crystals → chamfered prisms |
| **Binary** | Data-bit glitch | Sparse checkerboard bits → dense binary grid |
| **Color** | Native 2-color (`COLR`) | Live two-tone wireframe + fill (4 built-in palettes) |

## What's inside

- **3 variable axes:** Weight (`wght` 100–900), Width (`wdth` 75–125), and Slant (`slnt` -12°–0°).
- **639 glyphs per style:** Pan-European Latin (Western, Central, Northern & Eastern Europe), full Cyrillic (Russian, Ukrainian, Belarusian, Balkan), math/currency symbols, and composed accented small caps.
- **OpenType features:** Variable optical kerning (`kern`), arrow & math ligatures (`->`, `<-`, `<->`, `!=`, `<=`, `>=`, `...`), small caps (`smcp`/`c2sc`), narrow caps (`ss01`), wide lowercase (`ss02`), clean geometric alternates (`ss03`), cap-aligned punctuation (`case`), slashed zero (`zero`), tabular figures (`tnum`), and arbitrary fractions (`frac`, `sups`, `subs`).
- **Web & desktop ready:** Variable `.woff2`/`.ttf`, `unicode-range` web chunks (`dist/web/modulotile.css`, so browsers only fetch Cyrillic when needed), and static desktop/web weights (`dist/static/`) for apps that don't support variable fonts yet.

## Quick usage (web)

Drop `dist/web/` into your static assets and load `modulotile.css`:

```html
<link rel="stylesheet" href="/fonts/modulotile.css" />
```

```css
.title {
  font-family: 'Modulotile Solid', sans-serif;
  font-variation-settings: 'wght' 450, 'wdth' 100, 'slnt' 0;
  transition: font-variation-settings 220ms ease;
}

.title:hover {
  font-variation-settings: 'wght' 900, 'wdth' 105, 'slnt' -6;
}
```

## Hacking on the glyphs

Letters are just little grid strings in `glyphs.py`. Here's lowercase `e`:

```python
"e": g([
    "╭#╮",
    "#.#",
    "###",
    "#..",
    "╰#╯",
]),
```

Edit any glyph (or paint one visually in `index.html` and copy the snippet), then rebuild:

```bash
pip install -r requirements.txt
python build_fonts.py --zip                                      # full 8-style release + zip
python build_fonts.py --sub 3 --styles Solid,Reverse --no-statics  # 3x3 fine-mesh edition
python qa_check.py                                               # checks all 64 extreme 3-axis corners
```

## License

[SIL Open Font License 1.1](./OFL.txt) — free to use, modify, embed, and ship in personal or commercial projects.
