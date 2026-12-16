# Piano tones for the promo's MIDI scene

`<midi note>.wav`: one tone per note of the Für Elise phrase, made by `make_tones.py`
(six partials with their own decays, synthesized, no samples from elsewhere).

Since 2026-12-14 these tones come from `make_tones_sf.py`: the sampled grand piano of the
FluidR3 GM soundfont (MIT licence, Debian package `fluid-soundfont-gm`) through FluidSynth.
The older synthesized tones from `make_tones.py` are kept in `synth/`.
