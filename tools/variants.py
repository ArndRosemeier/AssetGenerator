"""Variants of rigged `mesh.source` creatures, and the creature catalogue.

    python tools/ag.py variant creature_wharf_rat --seed 3            # one variant spec
    python tools/ag.py variant creature_wharf_rat --count 4           # seeds 1..4
    python tools/ag.py variant creature_cavern_rat --scale 2.5 --id creature_cavern_rat_giant
    python tools/ag.py variant creature_forest_spider --id creature_forest_spider_red --recolour 0-60=#8a1c14
    python tools/ag.py palette creature_redjaw_gnoll                  # its colour groups, to recolour
    python tools/ag.py catalogue                                      # assets/catalogue/creatures.json

`make_variant` draws a variant from a seed: a size, a build, head/neck/limb/tail/wing
proportions and a colour tint, each within a range that `strength` widens (1 the default, 0 none),
and writes `assets/specs/<id>.json` with the numbers it chose (see
blender/generators/mesh_variant.py for what they do). Same base, seed and strength, same spec.
Anything given explicitly (scale, bulk, tint, a bone factor) replaces the drawn value.

Stdlib only, like ag.py (`palette` reads the texture with numpy).
"""

from __future__ import annotations

import json
import math
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPECS = ROOT / "assets" / "specs"
CATALOGUE = ROOT / "assets" / "catalogue" / "creatures.json"

# The groups mesh_variant knows, with the range each is drawn from at strength 1.
GROUPS: dict[str, tuple[str, float, float]] = {
    "head": (r"^(head|jaw|snout|skull)$", -0.12, 0.15),
    "neck": (r"^neck\d*$", -0.1, 0.15),
    "arms": (r"^(upper_arm|forearm|hand)\.[LR]$", -0.1, 0.12),
    "legs": (r"^(thigh|shin|foot|upper_fore|lower_fore|fore_paw|hind_paw|femur\d|tibia\d)\.[LR]$", -0.08, 0.1),
    "tail": (r"^tail\d*$", -0.2, 0.25),
    "wings": (r"^(wing\d|upper_wing|fore_wing|hand_wing)\.[LR]$", -0.1, 0.15),
}


def _spec(asset_id: str) -> dict:
    path = SPECS / f"{asset_id}.json"
    if not path.is_file():
        raise SystemExit(f"no spec {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def _bones(spec: dict) -> list[str]:
    names = list(spec["params"]["rig"]["bones"])
    return names + [n[:-2] + ".R" for n in names if n.endswith(".L")]


def make_variant(
    base: str,
    seed: int,
    *,
    strength: float = 1.0,
    asset_id: str | None = None,
    scale: float | None = None,
    bulk: float | None = None,
    tint: tuple[float, float, float] | None = None,
    bones: dict[str, float] | None = None,
    tempo: float | None = None,
    recolour: list[dict] | None = None,
    write: bool = True,
) -> dict:
    """The spec of a variant of `base` (a rigged mesh.source creature), written to assets/specs."""
    b = _spec(base)
    if b.get("generator") != "mesh.source" or "base" in b["params"] or "rig" not in b["params"]:
        raise SystemExit(f"{base}: not a rigged mesh.source creature")
    rng = random.Random(f"{base}:{seed}")
    s = max(0.0, float(strength))
    drawn_scale = math.exp(rng.uniform(-0.15, 0.2) * s)
    drawn_bulk = 1.0 + rng.uniform(-0.1, 0.12) * s
    names = _bones(b)
    factors: dict[str, float] = {}
    for group, (pattern, lo, hi) in GROUPS.items():
        f = 1.0 + rng.uniform(lo, hi) * s  # drawn for every group, so a seed means the same everywhere
        if any(re.match(pattern, n) for n in names):
            factors[group] = round(f, 3)
    # Colour: lighter or darker, warmer or cooler (the way coats and hides vary), never a new hue.
    warm = rng.uniform(-1.0, 1.0) * s
    light = 1.0 - 0.2 * s * rng.random()
    channels = [1.0 - 0.14 * max(0.0, -warm), 1.0 - 0.05 * abs(warm), 1.0 - 0.2 * max(0.0, warm)]
    drawn_tint = [max(0.0, c) * light / max(channels) for c in channels]

    mutate: dict[str, object] = {"scale": round(scale if scale is not None else drawn_scale, 3),
                                 "bulk": round(bulk if bulk is not None else drawn_bulk, 3)}
    factors.update(bones or {})
    factors = {k: v for k, v in factors.items() if abs(v - 1.0) > 1e-3}
    if factors:
        mutate["bones"] = factors
    if tempo is not None:
        mutate["tempo"] = round(tempo, 3)
    if recolour:
        mutate["recolour"] = recolour
    t = list(tint) if tint is not None else drawn_tint
    slot = b["params"]["slot"]
    material = dict(b["materials"][slot])
    colour = material.get("base_color", [1.0, 1.0, 1.0, 1.0])
    material["base_color"] = [round(min(1.0, c * k), 3) for c, k in zip(colour[:3], t)] + list(colour[3:4] or [1.0])
    qa = dict(b["qa"])
    grow = mutate["scale"] * max([1.0, mutate["bulk"], *factors.values()])  # type: ignore[list-item]
    qa["max_dimension_m"] = round(qa.get("max_dimension_m", b["params"]["height"] * 1.1) * grow * 1.05, 2)
    spec = {
        "spec_version": b.get("spec_version", 1),
        "id": asset_id or f"{base}_v{seed}",
        "generator": "mesh.source",
        "materials": {slot: material},
        "params": {"base": base, "mutate": mutate},
        "qa": qa,
    }
    if write:
        (SPECS / f"{spec['id']}.json").write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    return spec


def parse_recolour(text: str) -> dict:
    """`FROM-TO=#rrggbb` or `FROM-TO=+DEG` (hue range in degrees; a colour or a hue turn), with
    optional `,sat=LO-HI,val=LO-HI` to narrow the pick: `20-40=#4a5a78,val=0-0.35`."""
    head, *opts = text.split(",")
    rng, _, target = head.partition("=")
    a, _, b = rng.partition("-")
    rule: dict[str, object] = {"hue": [float(a), float(b)]}
    if target.startswith(("+", "-")) and not target.startswith("#"):
        rule["shift"] = float(target)
    else:
        rule["to"] = target if target.startswith("#") else "#" + target
    for opt in opts:
        key, _, value = opt.partition("=")
        lo, _, hi = value.partition("-")
        name = {"sat": "sat_range", "val": "val_range"}.get(key.strip())
        if name is None:
            raise SystemExit(f"--recolour {text}: options are sat=LO-HI and val=LO-HI")
        rule[name] = [float(lo), float(hi)]
    return rule


def palette(asset_id: str) -> list[dict]:
    """The colour groups of a creature's texture (assetkit.recolour.palette)."""
    sys.path.insert(0, str(ROOT))
    from assetkit import png
    from assetkit.recolour import palette as groups
    from blender.generators.mesh_source import read_source

    spec = _spec(asset_id)
    params = spec["params"]
    if "base" in params:
        params = _spec(params["base"])["params"]
    return groups(png.decode(read_source(ROOT / params["source"]).textures.color))


def _speed(clip: dict) -> float | None:
    """Ground speed (m/s) of a clip whose legs step: each foot slides back `stride` while planted
    for `duty` of a step cycle, so the body covers stride / (duty * cycle time)."""
    for m in clip["motions"]:
        g = m.get("gait")
        if g and g.get("stride", 0) > 0:
            cycle = clip["seconds"] / g.get("cycles", 1)
            return g["stride"] / (g.get("duty", 0.6) * cycle)
    return None


RATES = (24, 30, 25, 60, 48, 50, 120)  # assetkit.motion's frame rates, in its order


def _fps(rig: dict) -> int:
    if "fps" in rig:
        return int(rig["fps"])
    lengths = [c["seconds"] for c in rig["clips"].values()]
    for rate in RATES:
        if all(abs(round(x * rate) - x * rate) < 1e-6 for x in lengths):
            return rate
    return 24


def catalogue() -> dict:
    """Every rigged mesh.source creature: name, height, clips (seconds, loop, ground speed of a
    stepping clip: what the game moves it by while the clip plays). Variants list their base;
    their numbers follow from the base and `mutate` (the height is the base's times `scale`; bone
    factors change it by a few per cent)."""
    out: dict[str, dict] = {}
    texts = {p.stem: p.read_text(encoding="utf-8") for p in sorted(SPECS.glob("*.json"))}
    # Only mesh.source specs are parsed: the rest are most of the folder and never listed here.
    specs = {aid: json.loads(t) for aid, t in texts.items() if '"mesh.source"' in t}
    for aid, spec in specs.items():
        if spec.get("generator") != "mesh.source":
            continue
        params = spec["params"]
        base = specs.get(params["base"]) if "base" in params else spec
        if base is None or "rig" not in base["params"]:
            continue
        mut = params.get("mutate", {}) if "base" in params else {}
        scale = mut.get("scale", 1.0)
        tempo = mut.get("tempo", math.sqrt(scale))
        legs = [v for k, v in mut.get("bones", {}).items() if k == "legs"] or [1.0]
        entry: dict[str, object] = {"name": _name(aid), "height_m": round(base["params"]["height"] * scale, 3)}
        if "base" in params:
            entry["base"] = params["base"]
        clips = {}
        fps = _fps(base["params"]["rig"])
        for name, clip in base["params"]["rig"]["clips"].items():
            seconds = max(2, round(clip["seconds"] * tempo * fps)) / fps  # as mesh_variant rounds it
            c = {"seconds": round(seconds, 3), "loop": bool(clip.get("loop", False))}
            v = _speed(clip)
            if v is not None:
                c["speed_mps"] = round(v * scale * legs[0] * clip["seconds"] / seconds, 3)
            clips[name] = c
        entry["clips"] = clips
        out[aid] = entry
    return out


def _name(asset_id: str) -> str:
    words = asset_id.removeprefix("creature_").replace("_", " ")
    return words[:1].upper() + words[1:]


def write_catalogue() -> Path:
    CATALOGUE.parent.mkdir(parents=True, exist_ok=True)
    CATALOGUE.write_text(json.dumps(catalogue(), indent=2) + "\n", encoding="utf-8")
    return CATALOGUE
