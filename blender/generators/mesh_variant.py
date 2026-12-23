"""Variants of a rigged `mesh.source` creature: the same model and clips, reshaped.

A variant spec names its base and says how it differs; everything else (source, parts, bones,
clips) comes from the base spec, so a fix to the base reaches every variant:

    {"id": "creature_wharf_rat_big", "generator": "mesh.source",
     "materials": {"hide": {"base_color": [0.9, 0.82, 0.8, 1.0], ...}},
     "params": {"base": "creature_wharf_rat",
                "mutate": {"scale": 1.6, "bulk": 1.1, "bones": {"head": 1.15, "tail": 0.8},
                           "tempo": 1.26}},
     "qa": {...}}

`mutate` (every key optional):

- `scale`: the whole creature, about its feet (a giant: 2.5). Distances in the clips (strides,
  lifts, a hover, how far a body drops when it dies) and the joint softness scale with it.
- `tempo`: how much longer each clip lasts; by default the square root of `scale`, the way
  animals of one build but another size move (a creature twice as big takes 1.4 times as long
  per step and covers 1.4 times the ground per second). 1 keeps the base's timing.
- `bulk`: width and depth against height (1.15 a heavier build, 0.9 a gaunt one).
- `recolour`: colour ranges of the texture replaced by others, a list of rules (red spiders,
  purple slimes, a clan's colours): `[{"hue": [15, 45], "to": "#5a6478"}, ...]`, see
  assetkit/recolour.py; `python tools/ag.py palette <base>` lists the model's colour groups.
- `bones`: a factor per bone or per group, each bone scaled about its own head with what hangs
  from it (an arm 1.2 brings a bigger hand and weapon). Groups: `head`, `neck`, `arms`, `legs`,
  `tail`, `wings`; a `.L` bone name changes its `.R` twin alike (the rig is symmetric).

The model is reshaped by the base's own skin weights, so the joints blend smoothly; the rig's
parts and bones move with it, and the skin is bound again. The result stands on z = 0 with its
footprint centred (unless the base is shifted), and every keyed pose keeps the base's height above
the ground (times `scale`, and never below it): a Death that lies on the ground still does, with
longer legs or a bigger head, and a hover stays a hover.
`tools/variants.py` writes variant specs from a seed. The colour is the variant spec's own
material (its base_color multiplies the source's textures, like the base's does).
"""

from __future__ import annotations

import copy
import math
import re
from dataclasses import replace

import numpy as np

from assetkit import Asset, ShadeFlat, ShadeSmooth
from assetkit import png
from assetkit.recolour import RecolourError, check_rules, recolour
from blender.generators import mesh_source as ms
from blender.lib.spec import (
    AssetSpec,
    SpecError,
    as_bool,
    as_mapping,
    as_str,
    load_spec,
    reject_unknown,
    require_key,
    require_materials,
)

_KEYS = ("base", "mutate", "smooth")
_MUTATE = ("scale", "bulk", "bones", "tempo", "recolour")
GROUPS: dict[str, str] = {
    "head": r"^(head|jaw|snout|skull)$",
    "neck": r"^neck\d*$",
    "arms": r"^(upper_arm|forearm|hand)\.[LR]$",
    "legs": r"^(thigh|shin|foot|upper_fore|lower_fore|fore_paw|hind_paw|femur\d|tibia\d)\.[LR]$",
    "tail": r"^tail\d*$",
    "wings": r"^(wing\d|upper_wing|fore_wing|hand_wing)\.[LR]$",
}
GROUND_TOLERANCE = 0.005  # metres a keyed pose may sit off its base's height before it is moved


class Mutation:
    def __init__(self, raw: object) -> None:
        m = as_mapping(raw if raw is not None else {}, "params.mutate")
        reject_unknown(m, _MUTATE, "params.mutate")
        self.scale = _factor(m.get("scale", 1.0), "params.mutate.scale")
        self.bulk = _factor(m.get("bulk", 1.0), "params.mutate.bulk")
        self.tempo = _factor(m.get("tempo", math.sqrt(self.scale)), "params.mutate.tempo")
        self.recolour = None
        if "recolour" in m:
            try:
                self.recolour = check_rules(m["recolour"], "params.mutate.recolour")
            except RecolourError as exc:
                raise SpecError(str(exc)) from exc
        self.bones: dict[str, float] = {}
        for key, value in as_mapping(m.get("bones", {}), "params.mutate.bones").items():
            self.bones[key] = _factor(value, f"params.mutate.bones.{key}")

    def factor(self, bone: str) -> float:
        """The bone's own factor: its name (or its `.L` twin's) first, then its group."""
        left = bone[:-2] + ".L" if bone.endswith(".R") else bone
        if left in self.bones:
            return self.bones[left]
        for group, pattern in GROUPS.items():
            if group in self.bones and re.match(pattern, bone):
                return self.bones[group]
        return 1.0

    def check(self, names: list[str]) -> None:
        for key in self.bones:
            if key in GROUPS:
                if not any(re.match(GROUPS[key], n) for n in names):
                    raise SpecError(f"params.mutate.bones.{key}: the base has no {key} bones")
            elif key not in names:
                raise SpecError(
                    f"params.mutate.bones.{key}: no such bone or group; groups are {sorted(GROUPS)}"
                )


def _factor(value: object, path: str) -> float:
    if isinstance(value, bool) or not isinstance(value, int | float) or not 0.1 <= value <= 10:
        raise SpecError(f"{path}: a factor between 0.1 and 10")
    return float(value)


def variant(spec: AssetSpec) -> Asset:
    raw = spec.params
    reject_unknown(raw, _KEYS, "params")
    base_id = as_str(require_key(raw, "base", "params"), "params.base")
    base_path = spec.source_path.resolve().parent / f"{base_id}.json"
    base = load_spec(base_path)
    if base.generator != "mesh.source" or "base" in base.params:
        raise SpecError(f"params.base: '{base_id}' is not a mesh.source model (a variant of a variant?)")
    if "rig" not in base.params:
        raise SpecError(f"params.base: '{base_id}' has no rig; a variant reshapes by the base's skin")
    mut = Mutation(raw.get("mutate"))
    slot = as_str(base.params["slot"], f"{base_id}.params.slot")
    require_materials(spec.materials, (slot,), spec.generator)

    base_asset = ms.build(base)
    part = base_asset.parts[0]
    skeleton = base_asset.skeleton
    names = [b.name for b in skeleton.bones]
    mut.check(names)
    points = np.asarray(part.mesh.vertices, float)
    # The faces as the base has them, cut where its limbs are `apart`.
    triangles, uvs = np.asarray(part.mesh.faces, np.int64), np.asarray(part.mesh.uvs, float)
    *_, textures = ms._prepare(base)
    if mut.recolour:
        colour = png.encode(recolour(png.decode(textures.color), mut.recolour))
        textures = replace(textures, color=colour)

    # Each bone's reshape, x -> a * x + t: scaled about its head by its factor, after its parent's.
    affine: dict[str, tuple[float, np.ndarray]] = {}
    for b in skeleton.bones:
        a_p, t_p = affine[b.parent] if b.parent else (1.0, np.zeros(3))
        f, h = mut.factor(b.name), np.asarray(b.head, float)
        affine[b.name] = (a_p * f, a_p * (1.0 - f) * h + t_p)
    skin = part.skin
    a_of = np.array([affine[n][0] for n in skin.bones])
    t_of = np.array([affine[n][1] for n in skin.bones])
    a_v, t_v = np.zeros(len(points)), np.zeros((len(points), 3))
    for i, (idx, w) in enumerate(zip(skin.indices, skin.weights, strict=True)):
        a_v[i] = float(np.dot(w, a_of[list(idx)]))
        t_v[i] = np.asarray(w) @ t_of[list(idx)]
    reshaped = points * a_v[:, None] + t_v

    bulk = np.array([mut.bulk, mut.bulk, 1.0])
    wide = reshaped * bulk
    lo, hi = wide.min(axis=0), wide.max(axis=0)
    centred = base.qa.require_origin_at_base
    origin = np.array([(lo[0] + hi[0]) / 2 if centred else 0.0, (lo[1] + hi[1]) / 2 if centred else 0.0, lo[2]])

    def place(p: object, bone: str | None) -> list[float]:
        a, t = affine.get(bone, (1.0, np.zeros(3))) if bone else (1.0, np.zeros(3))
        q = (a * np.asarray(p, float) + t) * bulk
        return [round(float(v), 5) for v in (q - origin) * mut.scale]

    new_points = (wide - origin) * mut.scale
    fps = base_asset.clips[0].fps if base_asset.clips else 30
    params = _reshaped_params(base.params, affine, place, mut, names, fps)
    height = float(base.params["height"]) * mut.scale

    m = spec.materials[slot]
    materials = {slot: ms.SourceMaterial(m.base_color, m.roughness, m.metallic, textures)}
    smooth = as_bool(raw.get("smooth", base.params.get("smooth", True)), "params.smooth")
    finish = (ShadeSmooth(),) if smooth else (ShadeFlat(),)
    build = lambda: ms._rigged(spec.asset_id, params, height, new_points, triangles, uvs, slot, materials, finish)  # noqa: E731
    asset = build()
    for _ in range(3):  # keep each keyed pose as high above the ground as the base's
        if not _ground_keys(params, base_asset, asset, mut.scale):
            break
        asset = build()
    return asset


def _reshaped_params(raw: dict, affine: dict, place, mut: Mutation, names: list[str], fps: int) -> dict:
    params = copy.deepcopy({k: v for k, v in raw.items() if k in ("slot", "parts", "rig", "apart")})
    rig = params["rig"]
    owner: dict[str, str] = {}
    for bone, fields in rig["bones"].items():
        if "from" in fields:
            owner.setdefault(fields["from"], bone)
    for bone, carried in rig.get("carry", {}).items():
        for p in carried:
            owner.setdefault(p, bone)
    for name, node in params["parts"].items():
        params["parts"][name] = _reshaped_part(node, owner.get(name), affine, place, mut, name)
    for bone, fields in rig["bones"].items():
        if "head" in fields:
            fields["head"] = place(fields["head"], fields.get("parent"))
            fields["tail"] = place(fields["tail"], bone)
    soft = rig.get("softness")
    if isinstance(soft, dict):
        rig["softness"] = {k: round(float(v) * mut.scale, 5) for k, v in soft.items()}
    elif isinstance(soft, int | float):
        rig["softness"] = round(float(soft) * mut.scale, 5)
    legs = [mut.factor(n) for n in names if re.match(GROUPS["legs"], n)]
    stride = mut.scale * (sum(legs) / len(legs) if legs else 1.0)
    for clip in rig.get("clips", {}).values():
        # Longer or shorter by `tempo`, in whole frames at the base's rate.
        clip["seconds"] = max(2, round(clip["seconds"] * mut.tempo * fps)) / fps
        for motion in clip["motions"]:
            if "gait" in motion:
                g = motion["gait"]
                for key in ("stride", "lift"):
                    if key in g:
                        g[key] = round(g[key] * stride, 5)
                for per in g.get("per_leg", {}).values():
                    if "lift" in per:
                        per["lift"] = round(per["lift"] * stride, 5)
            if "move" in motion:
                for ax in ("x", "y", "z"):
                    if ax in motion["move"]:
                        motion["move"][ax] = round(motion["move"][ax] * mut.scale, 5)
            for key in motion.get("keys", {}).get("at", []):
                if "move" in key:
                    key["move"] = [round(v * mut.scale, 5) for v in key["move"]]
    rig["fps"] = fps
    return params


def _reshaped_part(node: object, bone: str | None, affine: dict, place, mut: Mutation, name: str) -> dict:
    if not isinstance(node, dict) or len(node) != 1:
        raise SpecError(f"params.base parts.{name}: a variant reshapes only plain shapes")
    ((kind, body),) = node.items()
    a = affine.get(bone, (1.0, None))[0] if bone else 1.0
    s = a * mut.scale
    out = dict(body)
    if kind in ("ellipsoid", "sphere"):
        out["centre"] = place(body["centre"], bone)
        if kind == "ellipsoid":
            out["radii"] = [round(r * s * f, 5) for r, f in zip(body["radii"], (mut.bulk, mut.bulk, 1.0))]
        else:
            out["radius"] = round(body["radius"] * s * mut.bulk ** (2 / 3), 5)
    elif kind in ("capsule", "cylinder"):
        out["a"], out["b"] = place(body["a"], bone), place(body["b"], bone)
        d = np.asarray(body["b"], float) - np.asarray(body["a"], float)
        upright = abs(d[2]) > 0.7 * (np.linalg.norm(d) or 1.0)
        across = mut.bulk if upright else math.sqrt(mut.bulk)
        for key in ("radius", "radius_b", "rounding"):
            if key in body:
                out[key] = round(body[key] * s * across, 5)
    else:
        raise SpecError(f"params.base parts.{name}: a variant reshapes ellipsoids, spheres, capsules and cylinders, not '{kind}'")
    return {kind: out}


def _ground_keys(params: dict, base: Asset, asset: Asset, scale: float) -> bool:
    """Move each keyed pose up or down so its lowest point is as high above the ground as the
    base's (times `scale`). True if any key moved."""
    from assetkit.skinning import deform

    bp, bs = np.asarray(base.parts[0].mesh.vertices, float), base.parts[0].skin
    vp, vs = np.asarray(asset.parts[0].mesh.vertices, float), asset.parts[0].skin
    base_clips = {c.name: c for c in base.clips}
    moved = False
    for clip in asset.clips:
        spec = params["rig"]["clips"][clip.name]
        if clip.name not in base_clips:
            continue
        bc, n = base_clips[clip.name], len(clip.frames)
        for motion in spec["motions"]:
            for key in motion.get("keys", {}).get("at", []):
                t = float(key["t"])
                if t <= 0.0:
                    continue
                f = min(n - 1, round(t * n))
                fb = min(len(bc.frames) - 1, round(t * len(bc.frames)))
                want = max(0.0, float(deform(bp, bs, bc.frames[fb])[:, 2].min())) * scale  # never below it
                have = float(deform(vp, vs, clip.frames[f])[:, 2].min())
                if abs(want - have) > GROUND_TOLERANCE:
                    mv = key.setdefault("move", [0.0, 0.0, 0.0])
                    mv[2] = round(mv[2] + want - have, 4)
                    moved = True
    return moved
