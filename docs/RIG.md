# Stickman rig and posture mapping

Source of truth for proportions: `kaomei/stickman-video-director`,
`skills/directing-stickman-videos/scripts/b5-art-kit.cjs`.

## Reference values (B5 `NORMAL`)

| Item | Value |
|---|---|
| head radius | 60 |
| head centre | y −195 (hip = 0) |
| shoulder line | y −115 |
| body top | y −130 |
| arm bones | 86 + 84 |
| leg bones | 80 + 80 |
| torso stroke | 18 |
| head stroke | 11 |
| eye radius | 7 |

FK angles are measured from +X, y down:

- stand: legs 112°/88° and 68°/92° → feet land about **±28 from the hip**
- seat: legs 0°/90° and 13°/90° → thigh forward, shin straight down
- read: seated legs + book at lap

## Our mapping (1080×1920)

| Item | Value |
|---|---|
| head | r 74 at y 930 |
| shoulders | L (470,1032), R (610,1032) |
| hips | L (526,1190), R (554,1190) |
| arms | 170 + 160 (two-bone IK, lengths fixed) |
| legs | 190 + 190 |
| stance | feet ±26 from each hip (52 px apart), not ±40 from centre |
| sitting | hips at y 1205, scale group +15, chair visible |

## Postures

| Pose | Seated | Feet (dx from hip, dy) | Arms |
|---|---|---|---|
| stand | no | ±26, 160 | hang |
| lean | no | −30/−24, 158/162 | one hand out |
| think | no | ±26, 160 | hand to chin |
| point_l/r | no | ±26, 160 | arm extended |
| walk_r | no | −45/+48, 158/150 | swing |
| cheer | no | ±30, 160 | both up |
| sit | yes | ±55, 185 | hands on lap |
| sit_lean | yes | −58/+50, 180/188 | lean |
| sit_cheer | yes | ±55, 185 | both up |

Seated poses draw a chair behind the figure and drop the whole figure 15 px so the
hips meet the seat.

## Enforced by

- `check_rig.py` — connected two-bone skeleton, anchors, marker hands/feet, single stroke width
- `check_bounds.py` — every static coordinate and tween endpoint inside the frame
- `check_layout_mirage.py` — figure height, text safe area, prop/head overlap
- `check_captions.py` — caption band, chunk length, stopword endings
