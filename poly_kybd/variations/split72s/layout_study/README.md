# Layout study: TKL, 65 % and number block with 1, 1.25, 1.5 and 2U keys

The study looks for physical layouts that use only 1, 1.25, 1.5 and 2U keys and that
split into two halves at the standard split line (6/T/G/B on the left). In the
connected position the halves touch along that line.

## Files

| File | What |
|---|---|
| `tkl_layouts.py` | Generator: every layout as rows of key widths and gaps. Checks the row widths and that no key crosses the split line, then writes the SVGs |
| `tkl_layouts.svg/.png` | ANSI and ISO TKL references, A (ANSI only, 90 keys), B (universal TKL, 94 keys) |
| `compact_layouts.svg/.png` | No F-row: C (full nav, 78), D (one nav column, 74), E (65 %, 72), F (E without End, 71) |
| `e_vs_65.svg/.png` | Layout E next to a standard ANSI 65 % board |
| `status_layouts.svg/.png` | Room for the status display (27 x 26 mm) and the expansion port (19 x 16 mm) above the arrows: E2 (69 keys, Del beside the up arrow, 16.5U) and E3 (71 keys, PgUp and PgDn beside the up arrow, right Shift and Menu 1.25U, arrows 0.5U from the modifiers, 18U; the expansion port centred over the up arrow, the status display cut-out at the top (27 x 26 mm as on the split72 plates), a 5 mm light sensor hole right of the display, display module 27 x 19.5 mm and screen 21.7 x 10.9 mm drawn inside); E2 with the arrows 0.25U from the modifiers |
| `numpad_layouts.svg/.png` | Number blocks N1 (4x5, 20 keys) and N2 (5x5, 25 keys), all 1U, and E with N1 docked on the right |
| `export_layout_e.py` | Writes the JSON files below from `tkl_layouts.py`; `--layout E3` writes the `layout_e3*` files |
| `layout_e.kle.json` | Layout E for keyboard-layout-editor.com: open the file with the site's JSON upload (the Raw data tab expects the rows without the outer brackets) |
| `layout_e.qmk.json` | Layout E as a QMK `layouts` entry, 6x7 matrix per half (rows 0-5 left, 6-11 right) |
| `layout_e_keys.json`, `layout_e_legends.png` | Input for `render/layout_scene.py` |
| `layout_e3.kle.json`, `layout_e3.qmk.json` | Layout E3 for keyboard-layout-editor.com and as a QMK `layouts` entry, 5x8 matrix per half (rows 0-4 left, 5-9 right) |
| `layout_e3_keys.json`, `layout_e3_legends.png` | Input for `render/layout_scene.py`, with the display, sensor and port positions |
| `numpad_n1.kle.json`, `numpad_n1.qmk.json` | Number block N1, 5x4 matrix |
| `plate_rongorongo.py` | Plate artwork proposal: the layout E plate with the split72 switch cut-outs and Rongorongo-style glyph lines in the visible strips. Writes the two SVGs below |
| `plate_trace_tool.html` | Interactive page: place the plate on a photo (move, rotate, scale, stretch, coverage readout and optimise), trace the strokes (threshold, grow/shrink, speck and hole removal, silk min width check), export the mask PNG for potrace and the settings JSON. Load the photo in the page |
| `plate_trace_tool.template.html`, `make_trace_tool.py` | Source of the page and its generator; `--image PHOTO --out OUT.html` embeds a photo (mind its licence); `--keys layout_e3_keys.json` places the E3 plate instead of E |
| `plate_rongorongo.svg/.png`, `rongorongo_glyphs.svg/.png` | The plate proposal and the 30 glyphs (outlined bodies, 0.35 mm lines, about 11 mm high). The glyphs are own drawings, not copied from a tablet |

Regenerate:

```bash
python3 tkl_layouts.py
python3 export_layout_e.py      # needs DejaVu Sans, or --font PATH
python3 export_layout_e.py --layout E3
python3 make_trace_tool.py      # the trace tool embeds layout_e_keys.json
```

## Layout E

72 keys, 16.25U wide, 5 rows. Left half 31 keys (rows 7, 6, 6, 7, 5), right half 41 keys
(rows 8, 9, 8, 9, 7). A blue key in the drawings changes its role with the language,
for example `\` on ANSI is the top half of the ISO Enter.

- Matrix: 6x7 per half (42 positions, 13 GPIOs, as today). Keys past column 7 of a
  physical row are wired into matrix row 5.
- Display chip selects: 41 on the right half, so 6 shift registers per half instead of 5.

## Test render

`render/layout_scene.py` builds the layout from the real 1U key model. Wider caps and
display carriers are stretched in x, so they are an approximation of a real 1.5U or 2U
part. The case and plate are plain extrusions of each half's outline, without screw
holes, USB ports or switch cut-outs.

```bash
blender -b --python render/layout_scene.py -- poly_kybd/variations/split72s/layout_study/layout_e_keys.json \
    poly_kybd/variations/split72s/layout_study/layout_e_legends.png render/out/layout_e.png 64 1600 joined 34
```

Arguments after the output: Cycles samples, width in pixels, `joined` or `apart`,
camera elevation in degrees. One render at 64 samples and 1600 px takes about 2 minutes
on 4 CPUs. Blender 4.1.1 is required (see `render/README.md`).
