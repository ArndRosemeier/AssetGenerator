"""Colour ranges of a texture replaced by others: a red hide made blue, a brown cloak green.

A rule picks the pixels whose hue lies in a range (degrees on the colour wheel: 0 red, 30 orange,
60 yellow, 120 green, 180 cyan, 240 blue, 300 magenta; `[330, 20]` wraps through red) and that
have some colour at all (greys, black and white stay), and gives them another colour:

    {"hue": [15, 45], "to": "#5a6478"}      the range takes this colour's hue; its saturation
                                             and brightness scale so the range's typical pixel
                                             becomes this colour, and the shading within it stays
    {"hue": [15, 45], "shift": 180}         the hues turn by this many degrees
    optional: "saturation": 1.2, "value": 0.8 (factors after that), "soft": 12 (degrees over
    which the edges of the range fade, so nothing changes with a hard edge),
    "min_saturation": 0.12 (below this a pixel counts as grey and is left),
    "sat_range": [0.3, 1.0], "val_range": [0.0, 0.35] (narrow the pick by saturation and
    brightness, 0..1, edges fading over 0.05: the dark leather but not the brown fur of the
    same hue)

Rules read the original picture; a later rule wins where two overlap. `palette` lists a
picture's colour ranges, to choose what to replace. Images are (H, W, 3) floats 0..1 as stored
(display space). numpy only.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np


class RecolourError(ValueError):
    """A rule that does not parse; the message names the path to the problem."""


def rgb_to_hsv(rgb: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    v = rgb.max(axis=-1)
    c = v - rgb.min(axis=-1)
    s = np.where(v > 0, c / np.maximum(v, 1e-9), 0.0)
    safe = np.maximum(c, 1e-9)
    h = np.where(
        v == r, ((g - b) / safe) % 6.0, np.where(v == g, (b - r) / safe + 2.0, (r - g) / safe + 4.0)
    )
    return np.where(c > 0, h * 60.0, 0.0) % 360.0, s, v


def hsv_to_rgb(h: np.ndarray, s: np.ndarray, v: np.ndarray) -> np.ndarray:
    h = (h % 360.0) / 60.0
    c = v * s
    x = c * (1 - np.abs(h % 2.0 - 1))
    z = np.zeros_like(h)
    sector = np.floor(h).astype(int) % 6
    r = np.choose(sector, [c, x, z, z, x, c])
    g = np.choose(sector, [x, c, c, x, z, z])
    b = np.choose(sector, [z, z, x, c, c, x])
    m = v - c
    return np.stack([r + m, g + m, b + m], axis=-1)


def hex_colour(text: str, path: str = "colour") -> np.ndarray:
    t = text.lstrip("#") if isinstance(text, str) else ""
    if len(t) != 6:
        raise RecolourError(f"{path}: a colour like \"#5a6478\"")
    try:
        return np.array([int(t[i : i + 2], 16) / 255.0 for i in (0, 2, 4)])
    except ValueError:
        raise RecolourError(f"{path}: a colour like \"#5a6478\"") from None


def _number(raw: Mapping, key: str, default: float, lo: float, hi: float, path: str) -> float:
    value = raw.get(key, default)
    if isinstance(value, bool) or not isinstance(value, int | float) or not lo <= value <= hi:
        raise RecolourError(f"{path}.{key}: a number from {lo} to {hi}")
    return float(value)


def check_rules(rules: object, path: str = "recolour") -> list[dict]:
    if not isinstance(rules, list) or not rules:
        raise RecolourError(f"{path}: a list of rules like {{\"hue\": [15, 45], \"to\": \"#5a6478\"}}")
    out = []
    for i, rule in enumerate(rules):
        here = f"{path}[{i}]"
        if not isinstance(rule, dict):
            raise RecolourError(f"{here}: a rule is an object")
        unknown = set(rule) - {"hue", "to", "shift", "saturation", "value", "soft", "min_saturation", "sat_range", "val_range"}
        if unknown:
            raise RecolourError(f"{here}: unknown key(s) {sorted(unknown)}")
        hue = rule.get("hue")
        if not (isinstance(hue, list) and len(hue) == 2 and all(isinstance(x, int | float) and 0 <= x <= 360 for x in hue)):
            raise RecolourError(f"{here}.hue: [from, to] in degrees 0..360")
        if ("to" in rule) == ("shift" in rule):
            raise RecolourError(f"{here}: give `to` (a colour) or `shift` (degrees), one of them")
        parsed = {
            "hue": (float(hue[0]), float(hue[1])),
            "saturation": _number(rule, "saturation", 1.0, 0.0, 5.0, here),
            "value": _number(rule, "value", 1.0, 0.0, 5.0, here),
            "soft": _number(rule, "soft", 12.0, 0.0, 90.0, here),
            "min_saturation": _number(rule, "min_saturation", 0.12, 0.0, 1.0, here),
        }
        for key in ("sat_range", "val_range"):
            r = rule.get(key, [0.0, 1.0])
            if not (isinstance(r, list) and len(r) == 2 and all(isinstance(x, int | float) and 0 <= x <= 1 for x in r) and r[0] < r[1]):
                raise RecolourError(f"{here}.{key}: [low, high] within 0..1")
            parsed[key] = (float(r[0]), float(r[1]))
        if "to" in rule:
            parsed["to"] = hex_colour(rule["to"], f"{here}.to")
        else:
            parsed["shift"] = _number(rule, "shift", 0.0, -360.0, 360.0, here)
        out.append(parsed)
    return out


def _span(a: float, b: float) -> float:
    """Degrees from a to b round the wheel: [340, 20] is 40, [0, 360] the whole wheel."""
    return b - a if 0.0 <= b - a <= 360.0 else (b - a) % 360.0


def _band(x: np.ndarray, lo: float, hi: float, soft: float = 0.05) -> np.ndarray:
    if lo <= 0.0 and hi >= 1.0:
        return np.ones_like(x)
    below = np.clip((x - (lo - soft)) / soft, 0.0, 1.0) if lo > 0 else 1.0
    above = np.clip(((hi + soft) - x) / soft, 0.0, 1.0) if hi < 1 else 1.0
    return below * above


def _weight(h: np.ndarray, s: np.ndarray, v: np.ndarray, rule: dict) -> np.ndarray:
    a, b = rule["hue"]
    span = _span(a, b)
    into = (h - a) % 360.0
    inside = into <= span
    outside = np.minimum((a - h) % 360.0, (h - b) % 360.0)  # degrees beyond the nearer end
    soft = rule["soft"]
    w = np.where(inside, 1.0, np.clip(1.0 - outside / soft, 0.0, 1.0) if soft > 0 else 0.0)
    ms = rule["min_saturation"]
    grey = np.clip((s - 0.5 * ms) / max(0.5 * ms, 1e-6), 0.0, 1.0) if ms > 0 else 1.0
    return w * grey * _band(s, *rule["sat_range"]) * _band(v, *rule["val_range"])


def recolour(image: np.ndarray, rules: Sequence[dict]) -> np.ndarray:
    """`image` with each rule's colour range replaced (rules from `check_rules`)."""
    h, s, v = rgb_to_hsv(image)
    out = image.copy()
    for rule in rules:
        w = _weight(h, s, v, rule)
        chosen = w > 0.5
        if not chosen.any():
            continue
        a, b = rule["hue"]
        centre = (a + _span(a, b) / 2.0) % 360.0
        if "to" in rule:
            th, ts, tv = (float(x[0]) for x in rgb_to_hsv(rule["to"][None, :]))
            nh = th + (((h - centre) + 180.0) % 360.0 - 180.0)  # the range's own spread kept
            ns = s * ts / max(float(np.median(s[chosen])), 1e-3)
            nv = v * tv / max(float(np.median(v[chosen])), 1e-3)
        else:
            nh, ns, nv = h + rule["shift"], s, v
        new = hsv_to_rgb(nh, np.clip(ns * rule["saturation"], 0.0, 1.0), np.clip(nv * rule["value"], 0.0, 1.0))
        out = out * (1.0 - w[..., None]) + new * w[..., None]
    return np.clip(out, 0.0, 1.0)


def palette(image: np.ndarray, *, clusters: int = 6, min_share: float = 0.02, seed: int = 0) -> list[dict]:
    """A picture's main colour groups, largest first: share of the picture, typical colour (hex),
    and the hue, saturation and brightness ranges (10th to 90th percentile) that pick it in a
    rule. Greys (saturation under 0.12) are one group with hue None."""
    pixels = image.reshape(-1, 3)
    rng = np.random.default_rng(seed)
    sample = pixels[rng.choice(len(pixels), size=min(len(pixels), 40000), replace=False)]
    h, s, v = rgb_to_hsv(sample)
    coloured = s >= 0.12
    out = []
    if (~coloured).mean() >= min_share:
        out.append(_group(sample[~coloured], h[~coloured], s[~coloured], v[~coloured], (~coloured).mean(), grey=True))
    pts = np.stack([np.cos(np.radians(h)) * s, np.sin(np.radians(h)) * s, v], axis=1)[coloured]
    k = min(clusters, len(pts))
    if k:
        centres = pts[rng.choice(len(pts), size=k, replace=False)]
        for _ in range(20):
            label = np.argmin(((pts[:, None, :] - centres[None]) ** 2).sum(axis=2), axis=1)
            centres = np.array([pts[label == j].mean(axis=0) if (label == j).any() else centres[j] for j in range(k)])
        idx = np.flatnonzero(coloured)
        for j in range(k):
            m = idx[label == j]
            share = len(m) / len(sample)
            if share >= min_share:
                out.append(_group(sample[m], h[m], s[m], v[m], share, grey=False))
    return sorted(out, key=lambda e: -e["share"])


def _group(rgb, h, s, v, share, *, grey: bool) -> dict:
    q = lambda x: [round(float(np.percentile(x, 10)), 2), round(float(np.percentile(x, 90)), 2)]  # noqa: E731
    entry: dict = {"share": round(float(share), 3), "typical": _hex(np.median(rgb, axis=0))}
    if grey:
        entry["hue"] = None
    else:
        mid = float(np.degrees(np.arctan2(np.sin(np.radians(h)).mean(), np.cos(np.radians(h)).mean())) % 360)
        off = ((h - mid + 180) % 360) - 180
        entry["hue"] = [round((mid + float(np.percentile(off, 10))) % 360), round((mid + float(np.percentile(off, 90))) % 360)]
    entry["sat_range"], entry["val_range"] = q(s), q(v)
    return entry


def _hex(rgb: np.ndarray) -> str:
    return "#" + "".join(f"{int(round(float(c) * 255)):02x}" for c in rgb)
