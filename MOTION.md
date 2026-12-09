# Motion law (framework rule, not a per-video tweak)

No frame may be static. A video is rejected if any 0.5s window has no visible change.

Required in every template:

1. Camera never rests: at least one of push-in, orbit, drift or height change is active for the whole runtime.
2. Secondary motion always on: platform ring rotates, nodes bob, arrows pulse, glow breathes. Every scene has at least one looping secondary animation.
3. Attention marker: a small emissive element (bead, ring pulse, highlight) travels through the scene on a 1-2s cycle, so the eye always has a target.
4. Beat change <= 2.5s: step captions, node highlight or part focus changes on that cadence.
5. No hold on an information beat: after an explode/step, keep the camera moving and the accents breathing.
6. Verify mechanically: `check_motion.py <video>` must exit 0. Static windows > 0.5s fail the gate.

Applies to engine, flow, and every future template. Aspect changes (9:16 vs 16:9) do not relax it.

## Reel rules (added after the Instagram reference and Keyframes guide)

1. **A scene is a beat, not a speaker turn.** Do not cut because the speaker changed.
   Two exchanges in the same setting share one scene; the caption and voice change inside it.
2. **No two consecutive seams may use the same technique.** Keep a transition ledger and
   alternate: blur-whip, x-slide, invert-fade, zoom-through. Repeating a seam reads as a bug.
3. **Captions move in chunks of 3–5 words**, timed to WhisperX word starts, entering and
   leaving on their own beat. A full-line caption parked on screen is a slide, not a reel.
4. **Sound belongs to objects.** A checkmark that appears gets a check sound; tiles pop get a
   pop; a seam gets a whoosh. Never score every cut. Max ~one effect per 2 seconds.
5. **Voice first, then pictures.** Generate the voice, align word timings, then place every
   element on the word that names it (Keyframes guide, steps 3–5).
6. **One picture per sentence.** Show exactly what the sentence says; zoom into the part
   being explained, then pull back. Never two ideas on screen at once.
7. **Check on the target device** before shipping: 9:16 on a phone for reels.

## Aspect rules

- One switch, `9:16 | 16:9`, parsed as the last Blender arg. Resolution only; the
  motion law never relaxes.
- 16:9: camera fits width, labels sit in left/right rails, captions top or bottom.
- 9:16: camera fits width (tall frame), flow lays out as a vertical stack with arrows
  pointing down, captions sit low with a 300 px bottom margin, chips use the free side.
- Never letterbox. Re-render at the target aspect; scaling a 16:9 render crops labels.
- Reels are checked on a phone-size frame before shipping.
