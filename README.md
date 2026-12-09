# video-studio

Local, zero-API prompt-to-video studio. Three products, one motion law, one QC gate.

| Product | Script | Formats |
|---|---|---|
| 3D cutaway engine | `blender_engine.py` | 16:9, 9:16 |
| 3D DNS flow | `blender_flow.py` | 16:9, 9:16 |
| Dialogue reel | `hf_reel_ig.py` | 9:16 |

## Hard rule

`check_motion.py <mp4>` must exit 0. Any 0.5 s window with no pixel change fails the
build. `motion_report.py <mp4>` shows where the weak sections are.
`check_reel_rules.py hf/<name>` fails a reel with repeated consecutive seams or
overlapping caption chunks. `CRITIQUES.md` maps every reported defect to the file
that enforces it.

## 3D engine

```bash
. .venv/bin/activate
blender -b --python blender_engine.py -- "$PWD/build/engine_frames" 408 24 100 6 16:9
python make_overlay.py build/engine_frames/proj.json build/engine_overlay
ENGINE_FRAMES="$PWD/build/engine_frames" ENGINE_OVERLAY="$PWD/build/engine_overlay" \\
  ENGINE_NAME=demo3d-engine python make_engine_demo.py
python check_motion.py out/demo3d-engine.mp4
```

Vertical: same commands with `9:16`, separate `build/engine_frames_v`,
`build/engine_overlay_v`, `ENGINE_NAME=demo3d-engine-v`.

The camera runs a shot list (`FOCUS` in `blender_engine.py`): establish, push into
the pistons, pull to the flywheel, push into the crankshaft, pull back, explode.
Each close-up is annotated by `make_overlay.py`, which reads the projected part
position per frame.

## 3D turbocharger

```bash
blender -b --python blender_turbo.py -- "$PWD/build/turbo_frames" 408 24 100 6 9:16
python make_overlay.py build/turbo_frames/proj.json build/turbo_overlay
python assemble_generic.py plans/turbo-v.json
python check_motion.py out/demo-turbo-vertical.mp4
```

Parts: turbine housing, turbine wheel, shaft, centre housing, compressor, compressor
wheel, wastegate. Shot list swings to each wheel's own side, then explodes.

## 3D flow

```bash
blender -b --python blender_flow.py -- "$PWD/build/flow_frames" 384 24 100 6 16:9
python assemble_generic.py plans/dns-flow.json

# vertical: vertical node stack, arrows pointing down
blender -b --python blender_flow.py -- "$PWD/build/flow_frames_v" 384 24 100 6 9:16
python assemble_generic.py plans/dns-flow-v.json
```

## Dialogue reel

```bash
python make_reel.py "Explain why local AI saves money" 6      # script + PIL cards
python hf_reel_ig.py out/reel-<slug>.json hf-reel-ig          # animated render
```

`hf_reel_ig.py` builds a HyperFrames composition:

- scenes are beats, not speaker turns (two lines share one setting)
- a fixed seam cycle (blur-whip, x-slide, invert-fade, zoom-through) means no two
  consecutive transitions repeat
- captions are 3-5 word chunks timed to estimated word starts, drifting continuously
- every object beat owns a sound from `assets/sfx/` (whoosh, pop, click, check)

Render takes ~15 s; the motion gate still applies.

## Stickman reel (code engine)

```bash
python hf_stickman.py stickman-procrastination                 # clone voice by default
python hf_stickman.py stickman-procrastination af_heart        # Kokoro fallback
```

One continuous SVG rig (endpoint-driven limbs, no joint rotation), 16-line script,
props anchored to the hand, seam-ledger backgrounds, 4-word caption chunks, one
SFX per prop. Renders in ~30 s, no Blender. Uses `vb:<profile>` from Voicebox when
the server is up, otherwise Kokoro.

## Voice

Kokoro ONNX only (`af_heart`, `am_michael`). No Voicebox, no clone path.

```bash
python -c "import make_video as mv; print(mv.tts('line', 'out.wav', 'af_heart', 1.0))"
```

## Director and style

- `STYLE.md` + `style.json` — one contract: 30 fps, five colours, Inter, 120/56 px type,
  safe area, 0.25 s timing grid, three easings, arc.
- `director.py "<topic>" --tier hybrid` — two-pass storyboard, schema validation,
  role-based arc (hook/setup/mechanism/payoff/cta/end), duration fitting, hash cache.
  Output: `plans/director-*.json`.
- `storyboard.schema.json` — shot schema (duration, tier, asset, pose/camera, text, sfx,
  transition, why, anchor, role).

## Post and audio

```bash
python make_lut.py                       # assets/look.cube
python post_look.py in.mp4 out.mp4        # LUT + bloom + grain + vignette
python audio_master.py video.mp4          # closed-loop -16 LUFS, peak limit
python check_audio.py video-master.mp4
```

## Quality tools

```bash
python check_scene.py build/<topic>_frames/proj.json 9:16   # preflight, no GPU
python make_sheet.py out/<video>.mp4 out/<name>_sheet.jpg   # safe-area contact sheet
python check_physics.py build/engine_frames/proj.json       # slider-crank verifier
python check_deck.py out/<video>.mp4                        # slide-deck detector
python check_rhythm.py out/<video>.mp4                      # cut rhythm (reads built HTML)
python check_hook.py out/<video>.mp4                        # change in first 1.5 s
python make_review.py out/<video>.mp4 "notes"               # frame review page
```

Palette, fonts and the safe area live in `style.json`; `hf_reel_ig.py`,
`make_overlay.py`, `make_sheet.py` and `make_review.py` read it.

## Known gaps

- `--format long` vs `reel` script structure is manual: `make_reel.py` writes dialogue,
  the 3D plans are single-narrator.
- Flow vertical keeps one node per shot; a wide overview shot is not built yet.
- Third 3D topic (differential gear or turbocharger) not built.
