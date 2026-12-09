# STYLE.md — one contract for every tier

Read by 3D, reel, stickman, director and post. If a tier disagrees, the tier is wrong.

## Frame rate

- **30 fps everywhere.** No mixed rates in one film.
- 3D may render 12 fps and be interpolated to 30 (RIFE); thin overlay text is always
  composited at 30.

## Color

Exactly five colours, from `style.json`:

| Role | Value |
|---|---|
| Ground | `#0B1220` navy |
| Ink | `#F5F7FA` |
| Accent 1 | `#F2C14E` amber (meaning / motion) |
| Accent 2 | `#39C7FF` cyan (UI / cold systems) |
| Warning | `#FF5A5F` |

Do not add another hue. Tints come from opacity, not new colours.

## Type

- 1 heading font (Inter), 1 body font (Inter).
- Captions on 1080×1920: **minimum 56 px**.
- Heading 120 px, body 56 px. No third size.
- One line of caption at a time; 3–4 words per cue.

## Safe area

- 120 px from left/right, 120 px top, **250 px free at the bottom** for platform UI.
- Nothing that must be read may sit outside it.

## Timing grid

- Every cut lands on a **0.25 s** grid.
- Every SFX lands on the cut frame or up to 2 frames before it.
- Hook shot: 1.5–2.5 s.
- Normal shot: 2–4 s. Hard limit 5 s.
- Something visible changes at least every **3 s** (gate).

## Easing set (only three)

| Use | Easing |
|---|---|
| Entries | `power3.out` |
| Moves / camera | `power2.inOut` |
| Pops | `back.out(2.2)` |

Mixing other curves makes the film feel random.

## Story arc (all tiers)

hook → setup → mechanism → payoff → CTA → end card.

- Hook shows a result or a question, never a title card.
- Every shot carries one idea and one visual change.
- Max 9 words of on-screen text per shot.
- CTA is a complete sentence; the end card holds 2–3 s.

## 3D meaning colour

- hot / exhaust = amber
- cold / intake = cyan
- moving part = accent 1
- fixed structure = grey/white
- warning state = red, never decorative

## Audio

- Voice mastered to −16 LUFS ±1, true peak ≤ −1 dBTP.
- Music ≈ −28 LUFS under voice, ducked 8–10 dB.
- One SFX per cut, none louder than the voice.
- Low room tone under everything; total silence is a defect.

## Post look (all tiers, same chain)

1. LUT (`assets/look.cube`)
2. Bloom, bright pass blended at 15–25 %
3. Grain, `noise=alls=6:allf=t`
4. Vignette `PI/6`

Applied after captions, once, in ffmpeg.

## Gates (a build fails if any fails)

| Gate | Rule |
|---|---|
| motion | no 0.5 s static window |
| deck | ≤25 % slide-like seconds |
| scene | labels visible, focus labeled |
| physics | slider-crank within 0.2 % |
| rhythm | mean shot 2–4 s, no shot >5 s |
| audio | −16 LUFS ±1, no clipping, ducking present |
| hook | visible change within 1.5 s |
| layout | no text/limb overlap, all text inside safe area |
