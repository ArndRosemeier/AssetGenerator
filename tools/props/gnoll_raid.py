"""The Redjaws' raid gear: the war-horn on its trestle and the ram.

    python tools/props/gnoll_raid.py    # writes assets/specs/prop_gnoll_war_horn.json, prop_gnoll_ram.json

Both take their materials from prop_gnoll_totem.json, so that the clan's things match. The horn's
bell opens to -y (the front), its mouthpiece stands 1.5 m up at the back. The ram's head points to -y."""
import json
import math
from pathlib import Path

SPECS = Path(__file__).resolve().parents[2] / "assets" / "specs"
TOTEM = json.loads((SPECS / "prop_gnoll_totem.json").read_text())


def cyl(a, b, r, r2=None, slot="log", seg=10):
    c = {"a": [round(v, 4) for v in a], "b": [round(v, 4) for v in b], "radius": round(r, 4)}
    if r2 is not None:
        c["radius_b"] = round(r2, 4)
    return {"cylinder": c, "slot": slot, "segments": seg}


def ball(at, r, slot, seg=12):
    return {"sphere": {"centre": [round(v, 4) for v in at], "radius": round(r, 4)}, "slot": slot, "segments": seg}


def lash(at, r, turns=4, axis="z", slot="hide"):
    """Hide wound round a joint."""
    out = []
    for i in range(turns):
        c = list(at)
        c["xyz".index(axis)] += (i - (turns - 1) / 2) * 0.04
        out.append({"torus": {"centre": [round(v, 4) for v in c], "radius": r, "thickness": 0.023, "axis": axis},
                    "slot": slot, "segments": 8})
    return out


def horn():
    """A bull-horn as long as a gnoll, on two crossed trestles."""
    pieces = []
    n = 11
    pts = []
    for i in range(n + 1):
        t = i / n
        # Down from the mouthpiece, along, and up again to the bell.
        y = 1.35 - 2.75 * t
        z = 1.52 - 0.42 * math.sin(math.pi * min(1.0, t * 1.12)) + 0.75 * max(0.0, t - 0.45) ** 1.6 * 2.0
        r = 0.035 + 0.255 * t ** 1.55
        pts.append(((0.0, y, z), r))
    for (a, ra), (b, rb) in zip(pts, pts[1:]):
        pieces.append(cyl(a, b, ra, rb, "bone", 16))
        if b != pts[-1][0]:
            pieces.append(ball(b, rb * 0.992, "bone", 14))
    end, r = pts[-1]
    prev = pts[-2][0]
    up = math.degrees(math.atan2(end[2] - prev[2], -(end[1] - prev[1])))
    pieces.append({"lathe": {"profile": [[0.004, -0.05], [r, -0.05], [r + 0.05, 0.0], [r + 0.06, 0.09], [r + 0.01, 0.1],
                                         [r - 0.03, 0.02], [0.004, 0.0]]},
                   "slot": "dark", "segments": 18, "rotate": [round(90 - up, 2), 0, 0], "at": [0, round(end[1], 4), round(end[2], 4)]})
    # Iron rings where it was mended.
    for i in (3, 6, 9):
        (at, rr) = pts[i]
        pieces.append({"torus": {"centre": [0, round(at[1], 4), round(at[2], 4)], "radius": round(rr + 0.012, 4), "thickness": 0.026, "axis": "y"},
                       "slot": "dark", "segments": 16})
    # The trestles: crossed logs, the horn in their fork.
    for i, spread in ((3, 0.5), (9, 0.66)):
        (at, rr) = pts[i]
        y, top = at[1], at[2] - rr - 0.03
        for s in (-1, 1):
            foot = (s * spread, y + 0.06 * s, 0.0)
            k = (top + 0.42) / top
            head = (-s * spread * (k - 1) * 1.5 - s * 0.02, y + 0.05 * s, top + 0.4)
            pieces.append(cyl(foot, head, 0.075, 0.055, "log"))
        pieces += lash((0, y, top - 0.09), 0.115, 4)
        pieces.append(cyl((-spread * 0.82, y, 0.3), (spread * 0.86, y + 0.02, 0.33), 0.04, slot="beam"))
    pieces.append(cyl((0.02, pts[3][0][1], 0.315), (-0.03, pts[9][0][1], 0.32), 0.045, slot="beam"))
    # The red rag, and the skull of whoever blew it last.
    pieces.append({"sheet": {"size": [0.4, 0.8], "thickness": 0.008, "divisions": [3, 6]}, "at": [0.0, round(pts[7][0][1], 3), round(pts[7][0][2] - pts[7][1] - 0.36, 3)], "rotate": [0, 0, 90], "slot": "hide"})
    pieces.append({"ref": "skull", "scale": 1.1, "at": [0.0, round(pts[9][0][1] + 0.03, 3), 0.33]})
    # The strap it is carried by, slack under the pipe.
    a, b = pts[3], pts[9]
    path = [[0.05, a[0][1], a[0][2] - a[1]], [0.07, a[0][1] - 0.35, a[0][2] - 0.42], [0.07, b[0][1] + 0.4, a[0][2] - 0.45], [0.05, b[0][1], b[0][2] - b[1]]]
    pieces.append({"tube": {"path": [[round(v, 4) for v in p] for p in path], "radius": 0.02}, "slot": "rope", "segments": 6})
    return pieces


def ram():
    """A pine trunk with an iron-shod head, slung in a frame on four wheels."""
    pieces = [cyl((0, -3.1, 1.25), (0, 2.6, 1.2), 0.33, 0.27, "log", 16)]
    pieces.append({"lathe": {"profile": [[0.004, 0.62], [0.12, 0.56], [0.27, 0.36], [0.37, 0.08], [0.38, -0.3], [0.335, -0.32], [0.004, -0.32]]},
                   "slot": "dark", "segments": 16, "rotate": [90, 0, 0], "at": [0, -3.1, 1.25]})
    for s in (-1, 1):  # tusks on the head
        pieces.append({"tube": {"path": [[s * 0.3, -3.2, 1.1], [s * 0.46, -3.5, 1.05], [s * 0.42, -3.85, 1.2], [s * 0.3, -4.05, 1.42]], "radius": 0.055}, "slot": "bone", "segments": 8})
    for y in (-2.4, -1.4, 0.1, 1.5):
        pieces += lash((0, y, 1.235), 0.335, 3, "y")
    # The frame: two long beams, two pairs of legs that cross over a ridge.
    for s in (-1, 1):
        pieces.append(cyl((s * 0.85, -2.1, 0.62), (s * 0.85, 2.2, 0.62), 0.1, 0.09, "log"))
    for y in (-1.55, 1.55):
        pieces.append(cyl((-1.25, y, 0.5), (1.25, y, 0.5), 0.07, slot="beam"))
        for s in (-1, 1):
            pieces.append(cyl((s * 0.86, y, 0.6), (-s * 0.14, y + 0.07 * s, 2.72), 0.08, 0.06, "log"))
            # solid wheels of two planks' thickness, and their pins
            pieces.append(cyl((s * 1.02, y, 0.5), (s * 1.16, y, 0.5), 0.5, slot="beam", seg=18))
            pieces.append({"torus": {"centre": [s * 1.09, y, 0.5], "radius": 0.485, "thickness": 0.03, "axis": "x"}, "slot": "dark", "segments": 20})
            pieces.append(cyl((s * 1.15, y, 0.5), (s * 1.27, y, 0.5), 0.11, 0.08, "dark"))
            # the ropes it swings by
            pieces.append(cyl((s * 0.05, y, 2.5), (s * 0.2, y, 1.2), 0.022, slot="rope", seg=6))
        pieces += lash((0, y, 2.46), 0.12, 4)
    pieces.append(cyl((0, -2.0, 2.56), (0, 2.0, 2.56), 0.07, 0.06, "log"))
    # Hides over the ridge against arrows, and a red rag at the front.
    for i, y in enumerate((-1.1, 0.0, 1.1)):
        for s in (-1, 1):
            hide = {"sheet": {"size": [1.15, 1.2], "thickness": 0.02, "divisions": [4, 4]}, "rotate": [0, 0, 90], "slot": "hide"}
            pieces.append({"group": [hide], "rotate": [0, -24 * s, 0], "at": [round(s * (0.5 + 0.022 * i), 3), y, 2.02]})
    pieces.append({"ref": "skull", "scale": 1.7, "at": [0.0, -2.05, 2.62]})
    return pieces


def write(name, pieces, size_m):
    spec = json.loads(json.dumps(TOTEM))
    spec["id"] = name
    spec["params"]["pieces"] = pieces
    keep = {"skull"}
    spec["params"]["parts"] = {k: v for k, v in spec["params"]["parts"].items() if k in keep}
    layers = spec["materials"]["bone"]["pattern"]["layers"]
    if name.endswith("ram"):  # no cavities to see on tusks
        spec["materials"]["bone"]["pattern"]["layers"] = [x for x in layers if "cavities" not in x]
    hide = spec["materials"]["hide"]["pattern"]
    hide["layers"] = [x for x in hide["layers"] if "gradient" not in x]
    spec["qa"]["max_dimension_m"] = size_m
    (SPECS / f"{name}.json").write_text(json.dumps(spec, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    write("prop_gnoll_war_horn", horn(), 3.2)
    write("prop_gnoll_ram", ram(), 7.0)
