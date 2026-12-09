# Critique ledger

Every critique mapped to the file that enforces it. If a fix is only a one-off
render, it does not belong here.

| # | Critique | Rule / fix | Enforced in | Proof |
|---|---|---|---|---|
| 1 | "Boring, no animation" | no static frame; any 0.5 s window fails | `MOTION.md`, `check_motion.py` | gate exits 0 |
| 2 | Reel was a still with a zoom | ambient motion + per-chunk caption drift | `hf_reel_ig.py` | `check_motion.py`, `motion_report.py` |
| 3 | No click / check / whoosh sounds | object-owned SFX, one per beat | `assets/sfx/`, `hf_reel_ig.py` | audio track 3 in built HTML |
| 4 | Two scenes cut the same way | seam ledger cycles four techniques | `hf_reel_ig.py` (`SEAMS`, `key = SEAMS[b % 4]`) | grep the built HTML |
| 5 | Captions static / whole line | 3–5 word chunks on word timings | `hf_reel_ig.py` (`word_times`, `chunks`) | one caption clip per chunk |
| 6 | 3D too shallow, no part zoom | camera shot list (establish, part, pull back) | `blender_engine.py` (`FOCUS`) | close-up frames + `motion_report` |
| 7 | Flow blocks far apart, not interactive | node spacing 2.0, box height 0.95, arrows stretched 1.45 to span the gap | `blender_flow.py` (`POS`, node scale, `arrows`) | preview frames |
| 8 | Text sits on the blocks, bottom text overlays | labels and step caption drawn in 2D above the boxes; narration captions smaller and lower | `make_flow_overlay.py`, `plans/dns-flow-v.json` | overlay frames |
| 9 | Ball transition glitchy / jerky | bead travels box-centre to box-centre continuously and fades inside each box; no position reset | `blender_flow.py` (bead block) | motion report min diff |
| 10 | Flywheel close-up shows the wrong side | per-shot camera azimuth, swings to −72° for the flywheel, back across the front for the crank | `blender_engine.py` (`FOCUS` 5th field, `focus_at`) | preview frames |
| 11 | Aspect switch for reels | 6th Blender arg `9:16` / `16:9`, overlay reads resolution from `proj.json` | `blender_engine.py`, `blender_flow.py`, `make_overlay.py` | 1080x1920 renders |
| 12 | Voice clone | **dropped at user request** — Kokoro only | `make_video.tts` | clone generated 3.72 s / 2.24 s lines before removal |
| 13 | "Is the motion real physics or a guess?" | exact slider-crank for pistons and rod tilt | `blender_engine.py`, `check_physics.py` | negative control rejected, err 1e-5 |
| 14 | Framing/labels only visible after a long render | render-free preflight on `proj.json` | `check_scene.py` | exits 0 before frames exist |
| 15 | No shareable proof frame | contact sheet with safe area | `make_sheet.py` | 9-frame sheet with safe-area box |

## Boundary

What is code: everything above. What is still a constant inside a template:
the exact shot list times (engine), node spacing (flow), and script lines per
plan. Those are inputs, not critique responses; changing a video's content
does not require editing the rulebook.
