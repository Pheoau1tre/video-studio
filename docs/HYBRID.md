# Hybrid explainer — 2D script, 3D inserts

Chosen format: **insert only**, 45–60 s, 9:16, chalkboard 2D with one or two 3D
mechanism shots. The 3D is evidence, not the runtime.

## Segment model

Plan JSON:

```json
{
  "name": "why-turbo-lag",
  "style": "chalk",
  "voice": "af_heart",
  "segments": [
    {"type": "2d", "lines": [
      {"text": "You press the pedal and nothing happens for a second.", "pose": "point", "prop": ""},
      {"text": "That delay has a physical cause.", "pose": "think", "prop": "bulb"}]},
    {"type": "3d", "clip": "build/inserts/turbo-spool.mp4", "line": "Exhaust has to spin the turbine up first."},
    {"type": "2d", "lines": [
      {"text": "Small turbo, small delay. Big turbo, big delay.", "pose": "shrug", "prop": ""},
      {"text": "That is turbo lag. Follow for one idea a day.", "pose": "wave", "prop": ""}]}
  ]
}
```

## Build order

1. Voice first for every line (cached by text+voice+speed), so durations are known.
2. `2d` segments become HyperFrames compositions sized to their own audio.
3. `3d` clips are rendered by the existing Blender templates at 9:16:
   `animatic.py turbo` first, then the full pass for the 5–8 s needed.
4. ffmpeg concat in plan order, then burn one caption track and the voice bed,
   then the end card.

## Match-cut rule (the chalkboard signature)

- 2D world: chalk white on slate, one amber dot ("the idea").
- The dot leaves the 2D frame at a screen point; the 3D shot opens with the same
  amber bead entering the same quadrant, same screen side.
- 3D palette keeps slate + chalk white + amber; no blue/orange accents inside
  inserts, so the cut reads as the same film.
- Every insert returns to 2D with the dot arriving on the other side.

## Script shape (fixes the cut-off ending)

hook question → 2D setup → 3D mechanism insert → 2D consequence → one CTA line →
end card. The CTA is a complete sentence with a resolved beat, then 2.8 s card.

## Cost

| Piece | Time |
|---|---|
| 2D segments (HyperFrames) | ~30–40 s total |
| 3D insert, 6 s = 144 frames, turbo | ~3 min at 1.26 s/frame |
| 3D insert, 6 s, engine | ~7 min at 2.81 s/frame |
| animatic preflight of the insert | ~20 s |
| voice, cached | ~0 s after first run |

## Files to add

- `hybrid.py` — plan → voice → 2D comps → concat → captions/audio → mp4
- `inserts/` — rendered 3D clips, each with its `proj.json`
- `plans/hybrid-<topic>.json`

## Not doing

- No 3D for more than ~30 % of runtime (render cost, and 2D explains faster).
- No cloud video models.
