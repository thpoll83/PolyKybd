---
name: promo-video-change
description: Change the PolyKybd promo video ("Every key is a screen", render/promo_prep.py + render/promo_comp.py) and check the change cheaply before the 45-minute full build — a scene's timing, a caption, a key animation (the cake, the MIDI phrase), a fade, the metronome or the music's entry, a still or a clip. Use when asked to "move/shorten/slow down X in the video", "change the caption", "the metronome should end earlier", "make the music come in at…", "give me a preview", "rebuild the video", or when feedback names timestamps in the promo. Covers check frames (PK_ONLY), short excerpts (PK_RANGE), sound-only remixes (remix_sound.py), the full build (build_promo.sh) and the frame sheet that verifies it. NOT for a new 3D render's look (render-variant-grid) and NOT for recording a desktop clip (render/README.md "The promo video").
---

# Change the promo video

The video is computed, not edited: `promo_prep.py` writes every frame's keycap screens and
the sound cues into a prep folder (`plan.json`, `states.npz`, `sounds.json`), the music
scripts write `audio/music/bed.wav`, and `promo_comp.py` lights the screens through the
3D renders and mixes the sound. A full build takes about 45 minutes on 4 CPUs, so check
each change on the smallest thing that shows it. On 2026-12-16 this loop ran about ten
times (v78 to v83, nine sound previews); every round that skipped a check cost a rebuild.

## 0. Find the frames

Feedback comes as seconds in the video. Frame n = seconds x 30. Look up what a frame is
before you change it:

```bash
python3 -c "
import json; F = json.load(open('<prep>/plan.json'))['frames']
for n in range(int(97.0*30), int(99.0*30), 5): f = F[n]; print(n, round(n/30, 2), f['kind'], f.get('still'), f.get('state'), f.get('caption'))"
```

`kind` says where the picture comes from: `board` with a `still` is a 3D close-up
(`PK_STILLS`), `board` without is the day view (or a sharp tile), `eden` is the intro or
end view, `card` a desktop clip, `text` the end card.

## 1. Change it where it lives

| What | Where |
|---|---|
| a shot's length, order, caption source, a key's state | `promo_prep.py` (`shot()`, `flip()`, the section code) |
| a caption's wording | `promo_prep.py` `SAY` and the rules after it; the layout count is `MORE_LAYOUTS` |
| a fade, a glow, a pan, a zoom's filter | `promo_comp.py` (the frame loop; the still branch) |
| metronome | `promo_comp.py PK_TICK_UNTIL`, `PK_TICK_END_GAIN` |
| music entry, level, rise | `audio/music/make_bed_winter.py PK_MUSIC_IN`, `PK_MUSIC_IN_LEVEL`, `PK_MUSIC_IN_RAMP`; the finale `PK_FINALE` |
| a close-up still | `promo_work/scripts/keys_*.sh` (one render each, about 3 min at 1920 here) |

⚠️ `shot(beats, desc)` hands `desc` the time in **seconds** (`i / FPS`), not beats. Values
carried from one shot to the next must be in seconds: the MIDI push-in jumped at each cut
while its offsets were `0.3 / BEAT`.

Keep the video's length when you lengthen one shot: take the time from a neighbour (the
ESC close-up gained 0.5 s from the end card). A longer video moves every music cue after
it.

## 2. Check it, smallest first

Prep is needed for anything but a pure `promo_comp.py` change (about 3 min):

```bash
cd <tree>/PolyKybd     # PolyKybdHost and qmk_firmware beside it
PK_INTRO=2 PK_SKIP_LLD_CHECK=1 QT_QPA_PLATFORM=offscreen PYTHONPATH=../PolyKybdHost \
  ../PolyKybdHost/.venv/bin/python render/promo_prep.py $S/prep $S/board_L1.json
```

Then, by what changed:

- **A picture:** `PK_ONLY=n1,n2,...` writes those frames as `<out>_<n>.png` (3-5 min, most
  of it loading the views). Pass the same flags as the full build (`build_promo.sh`
  lists them), with `PK_HUD=0`.
- **Motion** (a blink, a pan, a fade): `PK_RANGE=first,last` writes a short mp4 with its
  sound. Send it to the user as the preview.
- **Sound only** (metronome, music entry, levels): no pictures at all. Rebuild the bed if
  the music changed, then remix and put it on the last finished video:

  ```bash
  cd render
  # the sampled bed under the recording: rebuild it whenever shot timing changed (its cues
  # come from sounds.json); an old one only fits an unchanged prep
  PK_FINALE=organ <music py> audio/music/make_bed_sf.py $S/prep/sounds.json $SC/bedsf.wav <total> mix
  PK_FINALE=organ <music py> audio/music/make_bed_winter.py $S/prep/sounds.json \
    audio/music/recordings/vivaldi_winter_mvt1_usaf_band.ogg $SC/bedsf.wav audio/music/bed.wav <total>
  <Blender py> promo_work/scripts/remix_sound.py $S/prep promo_comp.py $SC/a.wav
  ffmpeg -i last.mp4 -i $SC/a.wav -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -shortest -t 20 preview.mp4
  ```

  Two or three variants side by side (`PK_MUSIC_IN=3.47`, `3.98`, ...) settle a timing
  faster than one at a time. Measure what you send: the level per 0.5 s with numpy
  over the wav, the ticks' times from the peaks.

## 3. The full build

```bash
SC=<scratch> bash render/promo_work/scripts/build_promo.sh <out.mp4>
```

Run it as a tracked background command with a `send_later` check-in (it outlives an idle
container only that way), and don't start a second comp beside it: one takes about 7 GB.
When it is a picture-only change and the sound is already right (or the reverse), reuse
the other half: mux the new sound onto the last video, or keep the last sound.

## 4. Verify before sending

Pull a frame at every time the user named, plus one either side of each change, into one
sheet:

```bash
for t in 5.8 30.5 92.8 97.5; do ffmpeg -loglevel error -y -ss $t -i out.mp4 -frames:v 1 t_$t.png; done
ffmpeg -y $(for t in 5.8 30.5 92.8 97.5; do echo -i t_$t.png; done) -filter_complex \
  "[0]scale=960:-1[a];[1]scale=960:-1[b];[2]scale=960:-1[c];[3]scale=960:-1[d];[a][b][c][d]xstack=inputs=4:layout=0_0|w0_0|0_h0|w0_h0" sheet.png
```

Look at it, crop to full resolution where sharpness was the complaint, and check the
length (`ffprobe -show_entries format=duration`). Report each change with what you saw at
which second.

## Pitfalls

- **Don't edit a script that a running build is executing** (bash reads it as it goes;
  see `polykybd-claude/docs/web-session.md`). Stop the build, edit, restart; a build that
  a new request makes stale is cheaper to stop early than to finish.
- **A remix mux needs `-shortest`:** the mix is a second longer than the pictures.
- **Bed and code must match:** `remix_sound.py` mixes whatever `audio/music/bed.wav` is
  now; rebuild it after changing `make_bed_winter.py`, and restore it after trying a
  variant.
- **Moiré in a zoomed shot** is the OLED grid near the output's resolution limit, not
  the downscale: see render/README.md "Sharp zoomed shots".
- **The sharp tiles, 2880 close-ups and night layers are not in git**: on a fresh
  container either run `sharp78_server.sh` on the 32-core machine or accept softer zoomed
  shots (`build_promo.sh` says which it found).
