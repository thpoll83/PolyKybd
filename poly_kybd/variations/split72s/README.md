# split72s: staggered split keyboard (layout study)

split72s is a staggered split 65 % layout for PolyKybd. The two halves touch along the
standard split line (6/T/G/B on the left) and can be separated. Only 1, 1.25, 1.5 and 2U
keys are used, so every key has a display. The layout covers ANSI, ISO, JIS and ABNT2;
keys whose role depends on the language get their legend from the display.

This folder holds the layout study and the plate artwork. There is no KiCad board yet.

![split72s, halves joined, with the plate artwork](images/split72s_joined_60_plate_art.jpg)

![split72s, halves apart](images/split72s_apart_45.jpg)

![split72s layout E3, with the status display, light sensor and expansion port](images/split72s_e3_joined_45_plate_art.jpg)

## Layout (layout E in the study)

- 72 keys, 16.25U wide, 5 rows, no F-row. Left half 31 keys, right half 41.
- Nav column Del, PgUp, PgDn (1.25U) and End, arrow keys in the bottom right.
- 2U Backspace, 2U Enter, the ISO `#` key in the Shift row before a 1U right Shift.
- Bottom row: Ctrl, Win, Alt 1.25U, then 1.5U and 2U thumb keys on each side of the split.
- Matrix: 6 x 7 per half (42 positions, 13 GPIOs as today); 6 display shift registers per
  half (41 displays on the right half) instead of 5.
- Plate: 5 mm border outside the keys, case rim 4 mm around the plate, both flush at the
  split line.

Files and the other layouts that were considered (TKL, 65 % variants, number blocks):
[layout_study/README.md](layout_study/README.md). The KLE and QMK layout data:
`layout_study/layout_e.kle.json`, `layout_study/layout_e.qmk.json`.

## Layout E3: status display, light sensor and expansion port

E3 is the first design with room for the parts each split72 half has above the keys. It
replaces the nav column of layout E with PgUp and PgDn beside the up arrow, and puts
the status display, the light sensor and the expansion port above the arrows.

- 71 keys, 18U wide, 5 rows. Left half 31 keys, right half 40: the split72 matrix,
  5 x 8 per half, has room for all of them.
- Right Shift and Menu 1.25U; the arrow block starts 0.5U right of them.
- Home, End and Del are on the Fn layer.
- Above the arrows, measured from the top of the number row: the status display
  cut-out 27 x 26 mm at 1.0 mm (the split72 plate cut-out), centred over the up arrow;
  a 5 mm light sensor hole to its right, level with its middle, 5 mm from the display
  and 5 mm from the right edge of the keys; the expansion port (lid 19 x 16 mm, plate
  cut-out 17 x 14 mm) at 34.07 mm, centred over the up arrow, 7.07 mm above it.
- Only the right half has the display, sensor and port in this design.

Data: `layout_study/layout_e3.kle.json`, `layout_study/layout_e3.qmk.json` (matrix rows
0-4 left, 5-9 right), `layout_study/layout_e3_keys.json` (with the cut-out positions).
Plate artwork for the wider plate: `plate_art/plate_art_tabletB_e3.svg`.

## Number block

An optional 4 x 5 block of 1U keys (20 keys, 5 x 4 matrix) docks on the right. It also
works as a macro pad. Data: `layout_study/numpad_n1.*.json`.

## Plate artwork

Rongorongo Tablet B, verso, traced from a 1935 photograph: [plate_art/](plate_art/README.md).
The artwork is CC BY-SA 4.0, separate from the hardware licence; see
[plate_art/ATTRIBUTION.md](plate_art/ATTRIBUTION.md).

## Renders

`render/layout_scene.py` renders a layout without a KiCad board, from copies of the real
1U key. Keys wider than 1U are the 1U parts with their walls moved out, so they are an
approximation. The case and plate are plain extrusions without screw holes or ports.

```bash
PK_PLATE_ART=poly_kybd/variations/split72s/plate_art/plate_art_tabletB_mask.png \
blender -b --python render/layout_scene.py -- \
    poly_kybd/variations/split72s/layout_study/layout_e_keys.json \
    poly_kybd/variations/split72s/layout_study/layout_e_legends.png \
    render/out/split72s.png 96 2400 joined 60
```

For E3, use `layout_e3_keys.json`, `layout_e3_legends.png` and
`plate_art/plate_art_tabletB_e3_mask.png`. The script cuts the display, sensor and port
holes into the plate and puts the status display holder and the port lid models in them.

## Open points

- Layout E or E3. E3 fits the split72 matrix and the status parts; E has 72 keys.
- E3 on the left half: where its status display and expansion port go.
- The light sensor: no part is chosen; the 5 mm hole is not checked against one.
- The KiCad boards: matrix 6 x 7 per half for layout E, 6 shift registers per half, the split
  connection between the touching halves.
- Stabilizers: the 2U keys (Backspace, Enter, space bars) have no stabilizer cut-outs yet.
- Caps and display carriers for 1.5U and 2U keys.
- The number block connection: its own MCU and USB, or wired into the right half.
