# Stickman engine — adoption plan (not built yet)

Source: `kaomei/stickman-video-director` (MIT, 10.5k stars). Two creation modes:

| Mode | What it does | Fit for us |
|---|---|---|
| Model engine | prompts storyboards into video models for fluid clips | needs paid/cloud video models; off-limits for zero-cost |
| Code engine | layered assets animated by code, rendered locally | matches our HyperFrames + GSAP path |

We take the **code engine**.

## What we already have that ports directly

- `hf_reel_ig.py` — HyperFrames composition builder, seam ledger, chunk captions,
  object SFX, Kokoro voices. This is 70% of a stickman director.
- `assets/sfx/` — whoosh/pop/click/check.
- `style.json` — palette/fonts/safe area; stickman presets are listed there.
- `make_review.py` / `make_sheet.py` / `check_deck.py` — review and gates.

## What must be built

1. **Rig** (`assets/stickman/rig.svg` or a JS rig): head, torso, two arms, two
   legs as separate SVG groups with pivot points at the joints. A pose is a set
   of joint angles; GSAP tweens between poses.
2. **Pose library** (`assets/stickman/poses.json`): idle, walk, point, shrug,
   fall, celebrate, wave. Each is joint angles plus a loop flag.
3. **Scene spec** (`plans/<name>.json`): reuse the reel schema, add
   `"engine": "stickman"`, `"style": "bw|pop|whiteboard"`, and per-line
   `"pose"`, `"prop"`, `"camera"` (`wide|medium|close`).
4. **`hf_stickman.py`**: builds the composition from that spec. Reuse
   `hf_reel_ig.py`'s seam cycle, caption chunks, SFX placement and audio tracks;
   replace the scene markup with rig + props.
5. **Style presets**: white lines on black, coloured pop, whiteboard paper.
   Fonts and colours come from `style.json`.

## Sequencing (after the 3D templates are locked)

1. Pose library + one 10 s test: two characters, three poses, captions, one SFX.
2. Wire the spec → composition → render, run `check_motion.py` and
   `check_deck.py`.
3. Add a 9:16 plan with a script and voice clone; compare pacing to the reel
   reference (~190 wpm, cuts every 2–4 s).

## Boundaries

- No model-engine path (no cloud video credits).
- No copying of their scripts or assets until a file is actually used; MIT
  attribution goes in the file header if any code is lifted.
- The 3D engine stays the primary product; this is a second style, not a
  replacement.

## Why it is worth doing later

Faceless-channel formats need volume. A stickman reel is cheap to render
(seconds, no Blender), so it can fill the posting schedule between 3D explainers
without a 17-minute render each time.
