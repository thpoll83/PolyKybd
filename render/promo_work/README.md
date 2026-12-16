# promo_work: the promo video's working files

Everything the promo video ("Every key is a screen") needs beyond the code: the recorded
desktop clips, the 3D key close-ups, the board passes and the scripts that made them. They
are kept here so a fresh container can render the video again without hours of recording
and rendering. The code that uses them is `render/promo_prep.py` and `render/promo_comp.py`
(see "The promo video" in `render/README.md`).

## Restore and render

The scripts were written for a scratch folder; set `SC` to any folder and copy the files
back into this layout:

| Here | Scratch layout | What |
|---|---|---|
| `clips/*.mp4` | `$SC/desk/slots/` | the desktop clips (`PK_CLIPS`), already trimmed |
| `stills/*.jpg` | `$SC/story/keys/` | the key close-ups (`PK_STILLS`); `promo_comp.py` reads `.png` or `.jpg` |
| `passes/sun/` | `$SC/story/sun/` | the sunset board passes (`PK_DAY`): `off.png`, `uv.exr`, `id.exr` |
| `passes/layers/` | `$SC/story/layers/` | the night layers (second argument of `promo_comp.py`), half float |
| `passes/layers_hi/` | `$SC/story/layers_hi/` | the sharper screen maps (`PK_MAPS`) |
| `board_L1.json` | `$SC/story/board_L1.json` | the board state `promo_prep.py` starts from |
| `gimp2x/s0..s3.jpg` | `$SC/desk/g2/` | GIMP at twice the screen size, Crop/Paintbrush/Airbrush/Ink active |

`promo_prep.py` runs from a tree where `PolyKybdHost` and `qmk_firmware` sit next to
`PolyKybd`. The renders so far used PolyKybdHost `f2800288` and qmk_firmware `f8f97291`.

```bash
S=$SC/story D=$SC/desk
cd <tree>/PolyKybd
PK_INTRO=2 PK_SKIP_LLD_CHECK=1 QT_QPA_PLATFORM=offscreen PYTHONPATH=../PolyKybdHost \
  <venv python with PyQt5> render/promo_prep.py $S/prep $S/board_L1.json
PK_DAY=$S/sun PK_DAY_RGB=0.350,0.688,0.945 PK_STILLS=$S/keys PK_MAPS=$S/layers_hi PK_CLIPS=$D/slots \
  PK_RANGE=0,<end frame> <Blender 4.1 python> render/promo_comp.py $S/prep $S/layers out.mp4
```

## Rebuild the video in one go

`scripts/build_promo.sh` does the restore above, the prep, the music and the video
(v83: the start, captions and ending as chosen on 2026-12-16):

```bash
cd <tree>/PolyKybd
SC=<scratch folder> bash render/promo_work/scripts/build_promo.sh <out.mp4>
```

The sharpest version needs the renders that are too big for git: the overlay shots' tiles,
the 2880 px close-ups and the 2560 px night view. `scripts/sharp78_server.sh` renders them
in the polykybd-render container (about 30 min on 32 cores, most of a day on 4) into
`render/out/sharp78/`, where `build_promo.sh` picks them up. Without them it still builds,
with softer zoomed shots. `scripts/remix_sound.py` re-mixes only the sound (about 2 min),
to try music or metronome timings on a finished video.

## Scripts

| File | What |
|---|---|
| `scripts/sun.sh` | the sunset look for `closeup_view.py`: window light, panes, RGB backlight; all key close-ups and board passes go through it |
| `passes/sun/passes.sh` | the whole-board sunset passes (camera `0.5 0.5 0.7 58 0 50`) |
| `scripts/keys_*.sh` | the key close-ups: single keys (`run`, `down`), the inverted pressed displays (`inv`), Blender (`blend`), Alt+Tab (`alttab`, framed on Tab 1,0 and Alt 4,2), scenes 4 and 5 |
| `scripts/atlas_from_state.py` | a screens atlas from a `promo_prep.py` state, for the close-ups (`render/textures/promo/`) |
| `scripts/start.sh`, `scripts/up.sh` | the recording desktop on Xvfb `:5`: openbox (ArcLight theme), tint2 at a fixed 14:00, the wallpaper (`scripts/wallpaper.jpg`, StockSnap CC0), the file manager on KStars `data`, GIMP 1100x630 |
| `scripts/lib.sh` | `rec`, `thumbs` and `altswitch`, which records an Alt+Tab with `scripts/switcher.py` (window thumbnails with the app icon in their corner) |
| `scripts/gimpzoom.py` | the GIMP close zooms (`gimp_z_P`, `gimp_on_*`) from `gimp2x/`; `GZ_SLIDE=1` also writes the slide between tools that the cut does not use now |
| `fakemail/` | the stand-in Gmail inbox: `serve.py` serves `www/` over HTTPS on 127.0.0.1:443 as mail.google.com (an `/etc/hosts` entry, a local CA added to the Firefox profile with `certutil`, `ext.cnf` for the server certificate); `firefox_user.js` holds the profile settings |
| `excalidraw/` | the storyboard on excalidraw.com: `storyboard_clip.json` is pasted with `xclip -selection clipboard` and Ctrl+V; its characters come from the Excalidraw "Storytelling" library (`storytelling.excalidrawlib`, MIT); `grid.py` lays out any library for a look |
| `scripts/browser2.js` | the earlier Chrome set-up (kept for reference; the clips now use Firefox) |
