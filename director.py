#!/usr/bin/env python3
"""director.py — two-pass storyboard generator with validation and caching.

Pass 1: outline (hook / 3 beats / payoff / CTA).
Pass 2: shots per beat, constrained by storyboard.schema.json and STYLE.md limits.

Bad JSON is rejected and retried; the shot list is validated for arc, durations,
word counts, transitions and the "why" field. Cached by content hash.

usage: director.py "<topic>" [--tier hybrid] [--out plans/director-x.json]
"""
import hashlib
import json
import os
import re
import sys
import time
import urllib.request

STUDIO = os.path.expanduser("~/video-studio")
CACHE = f"{STUDIO}/build/director_cache"
MODEL = "deepseek-v4-pro-9b"
URL = "http://127.0.0.1:8080/v1/chat/completions"
TIERS = {"3d", "2d", "stick", "hybrid"}


def llm(system, user, max_tokens=1800):
    last = ""
    for model in (MODEL, "qwen4-35b-a3b"):
        for use_fmt in (True, False):
            body = {"model": model,
                    "messages": [{"role": "system", "content": system},
                                 {"role": "user", "content": user}],
                    "temperature": 0.6, "max_tokens": max_tokens,
                    "chat_template_kwargs": {"enable_thinking": False}}
            if use_fmt:
                body["response_format"] = {"type": "json_object"}
            req = urllib.request.Request(URL, data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"})
            try:
                with urllib.request.urlopen(req, timeout=420) as r:
                    txt = (json.load(r)["choices"][0]["message"].get("content") or "").strip()
            except Exception as exc:
                last = str(exc)
                continue
            if txt:
                break
        else:
            continue
        break
    else:
        raise SystemExit("director: model returned no content: " + last[:200])
    from json_repair import repair_json
    for cand in ([m.group(0)] if (m := re.search(r"\{.*\}", txt, re.S)) else []) + [txt]:
        try:
            return json.loads(cand)
        except Exception:
            try:
                fixed = repair_json(cand)
                return fixed if isinstance(fixed, dict) else json.loads(fixed)
            except Exception:
                continue
    raise SystemExit("director: unusable JSON\n" + txt[:400])


ALLOWED_T = {"cut", "slide", "wipe", "push", "blur", "invert", "zoom"}
FALLBACK_T = {"rotate": "push", "fade": "cut", "crossfade": "cut", "zoom-in": "zoom",
              "zoom_out": "zoom", "dissolve": "cut", "pan": "slide"}


MOOD = {"hook": "tension", "setup": "neutral", "mechanism": "insight",
        "payoff": "payoff", "cta": "payoff", "end": "payoff"}
STYLE_VERSION = "1"


def shot_hash(shot):
    payload = json.dumps(shot, sort_keys=True) + STYLE_VERSION
    return hashlib.sha256(payload.encode()).hexdigest()[:16]


def normalize(sb, target=52.0):
    """LLM writes content; code owns timing, seed and hash."""
    shots = sb.get("shots", [])
    if not shots:
        return sb
    for i, s in enumerate(shots):
        tr = s.get("transition", "cut")
        if tr not in ALLOWED_T:
            s["transition"] = FALLBACK_T.get(tr, "cut")
        s.setdefault("shot_id", f"s{i:02d}")
        s.setdefault("mood", MOOD.get(s.get("role", "mechanism"), "neutral"))
        s.setdefault("visual_cue", s.get("visual", "")[:80])
        s.setdefault("seed", int(hashlib.sha256(s["shot_id"].encode()).hexdigest()[:6], 16))
        s.setdefault("tier", sb.get("tier", "hybrid") if sb.get("tier") in
                     {"3d", "2d", "stick"} else "2d")
    n = len(shots)
    base = max(2.2, min(3.6, (target - 2.0) / max(1, n - 1)))
    for s in shots:
        s["duration_s"] = round(base, 2)
    shots[0]["duration_s"] = 2.2
    shots[-1]["duration_s"] = max(2.0, round(target - base * (n - 2) - 2.2, 2))
    total = sum(s["duration_s"] for s in shots)
    shots[-1]["duration_s"] = round(shots[-1]["duration_s"] + (target - total), 2)
    if shots[-1]["duration_s"] > 5.0:
        shots[-1]["duration_s"] = 5.0
    for s in shots:
        s["shot_hash"] = shot_hash({k: s[k] for k in ("shot_id", "tier", "asset",
                                                      "pose_or_camera", "visual", "on_screen_text",
                                                      "transition", "seed") if k in s})
    sb["duration_s"] = round(sum(s["duration_s"] for s in shots), 1)
    return sb


def validate(sb):
    errs = []
    if not sb.get("shots"):
        return ["no shots"]
    total = 0.0
    for i, s in enumerate(sb["shots"]):
        d = s.get("duration_s", 0)
        total += d
        if not (1.5 <= d <= 5.0):
            errs.append(f"shot {i}: duration {d}")
        if not s.get("why") or len(s["why"]) < 8:
            errs.append(f"shot {i}: missing why")
        if len(s.get("on_screen_text", "").split()) > 9:
            errs.append(f"shot {i}: on-screen text > 9 words")
        if s.get("transition") not in {"cut", "slide", "wipe", "push", "blur", "invert", "zoom"}:
            errs.append(f"shot {i}: bad transition {s.get('transition')}")
        if s.get("tier") not in {"3d", "2d", "stick"}:
            errs.append(f"shot {i}: bad tier")
    texts = [s.get("on_screen_text", "").strip().lower() for s in sb["shots"]]
    if len(texts) != len(set(texts)):
        errs.append("duplicate on-screen text")
    roles = [s.get("role") for s in sb["shots"]]
    if roles[0] != "hook":
        errs.append("shot 1 must be role=hook")
    if "mechanism" not in roles:
        errs.append("no mechanism shot")
    if roles[-1] not in ("cta", "end"):
        errs.append("last shot must be cta or end")
    if sb["shots"][0]["duration_s"] > 2.5:
        errs.append("hook longer than 2.5 s")
    if len(sb["shots"]) < 10:
        errs.append(f"only {len(sb['shots'])} shots; need at least 10")
    if total < 40:
        errs.append(f"total {total:.1f}s too short; need 45-60s")
    if abs(total - sb.get("duration_s", total)) > 8:
        errs.append(f"duration mismatch: shots {total:.1f}s vs declared {sb.get('duration_s')}")
    return errs


def main():
    topic = sys.argv[1]
    tier = "hybrid"
    out = None
    for i, a in enumerate(sys.argv):
        if a == "--tier":
            tier = sys.argv[i + 1]
        if a == "--out":
            out = sys.argv[i + 1]
    if tier not in TIERS:
        raise SystemExit(f"tier must be one of {TIERS}")
    os.makedirs(CACHE, exist_ok=True)

    outline_sys = ("You are a director for 45-60 second vertical explainers. "
                   "Return only JSON: {title, tier, duration_s, beats:[{name,idea,seconds}]} "
                   "with beats: hook, setup, mechanism, payoff, cta. Hook shows a result or "
                   "question, never a title card. Each beat has one idea.")
    outline = llm(outline_sys, f"Topic: {topic}\nTier: {tier}\nReturn the outline JSON.")

    shots_sys = ("You turn beat outlines into shots for a vertical explainer. "
                 "Return only JSON: {title,tier,duration_s,shots:[{shot_id,duration_s,tier,"
                 "asset,pose_or_camera,visual,on_screen_text,sfx,transition,why,anchor}]}. "
                 "Rules: 2-4 s per shot (hard max 5), hook 1.5-2.5 s, one idea per shot, "
                 "max 9 words on screen, transitions from cut/slide/wipe/push/blur/invert/zoom, "
                 "sfx names from whoosh,pop,click,tick,thud,riser,paper,check,ding, "
                 "every shot needs a one-sentence why. Tier is one of 3d/2d/stick. "
                 "Return 15-18 shots totalling 48-58 seconds. Do not stop early. "
                 "Order: shot 1 hook (show the result or question), 2-3 setup, 4-12 mechanism, "
                 "13-14 payoff, 15-16 cta, last shot end. Set role on every shot. "
                 "No repeated on-screen text, "
                 "no 'Part 2', no title cards.\n"
                 "Example shots: "
                 '[{"shot_id":"s01","role":"hook","duration_s":2.4,"tier":"3d","asset":"turbo",'
                 '"pose_or_camera":"closeup_push","visual":"turbine wheel spins up",'
                 '"on_screen_text":"No boost yet","sfx":"riser","transition":"cut",'
                 '"why":"hook shows the delay before explaining it","anchor":"center"},'
                 '{"shot_id":"s02","role":"setup","duration_s":3.0,"tier":"2d","asset":"diagram",'
                 '"pose_or_camera":"cut","visual":"exhaust path drawn as an arrow",'
                 '"on_screen_text":"Exhaust spins the turbine","sfx":"whoosh",'
                 '"transition":"slide","why":"setup states the mechanism",'
                 '"anchor":"board"}]')
    key = hashlib.sha1(json.dumps([topic, tier, outline, STYLE_VERSION], sort_keys=True).encode()).hexdigest()[:16]
    cached = f"{CACHE}/{key}.json"
    if os.path.exists(cached):
        sb = json.load(open(cached))
        print("director: cache hit", key)
    else:
        sb = None
        for attempt in range(4):
            extra = ""
            if attempt:
                extra = " Previous attempt failed: " + "; ".join(errs[:3]) + \
                        ". Fix it and return the complete JSON again."
            cand = normalize(llm(shots_sys, "Outline JSON:\n" + json.dumps(outline) +
                       f"\nTier: {tier}\nAttempt {attempt + 1}. Return the shots JSON." + extra, 3200))
            errs = validate(cand)
            if not errs:
                sb = cand
                break
            print(f"director: attempt {attempt + 1} rejected: {errs[:4]}")
            time.sleep(1)
        if sb is None:
            raise SystemExit("director: could not produce a valid storyboard")
        json.dump(sb, open(cached, "w"), indent=1)

    errs = validate(sb)
    if errs:
        raise SystemExit("director: invalid storyboard: " + "; ".join(errs[:6]))
    out = out or f"{STUDIO}/plans/director-{re.sub(r'[^a-z0-9]+', '-', topic.lower())[:30].strip('-')}.json"
    json.dump(sb, open(out, "w"), indent=1)
    total = sum(s["duration_s"] for s in sb["shots"])
    print(f"director: {len(sb['shots'])} shots, {total:.1f}s -> {out}")
    for s in sb["shots"]:
        print(f"  {s['shot_id']:<8} {s['duration_s']:>4}s {s['tier']:<5} {s['transition']:<7} {s['on_screen_text'][:40]}")


if __name__ == "__main__":
    sys.exit(main())
