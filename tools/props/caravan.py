"""Writes the specs of the orc caravan camp props (Solvane's Nomad Caravan Oasis).

Run `python tools/props/caravan.py`, then `python tools/ag.py generate <id>` for prop_orc_yurt,
prop_hide_rug, prop_pelt, prop_firewood_heap and prop_cook_spit.
"""
import json, math, sys
from pathlib import Path

AG = Path(__file__).resolve().parents[2]
QA = {"require_uvs": True, "require_manifold": True, "require_origin_at_base": True}

def mat(base, rough, layers, metal=0.0):
    m = {"base_color": base + [1], "roughness": rough, "metallic": metal}
    if layers:
        m["pattern"] = {"layers": layers}
    return m

HIDE = mat([0.40, 0.30, 0.19], 0.88, [
    {"mottle": {"color": [0.22, 0.15, 0.09], "scale": 3, "coverage": 0.45, "contrast": 2.5}},
    {"mottle": {"color": [0.55, 0.45, 0.32], "scale": 9, "coverage": 0.25, "seed": 4, "amount": 0.6}},
    {"grain": {"color": [0.36, 0.08, 0.04], "spacing": 0.42, "axis": "z", "sharpness": 7, "warp": 0.15, "amount": 0.85}},
    {"cells": {"color": [0.16, 0.11, 0.07], "size": 0.9, "width": 0.012, "amount": 0.7, "relief": -0.002}},
    {"gradient": {"color": [0.17, 0.11, 0.06], "axis": "z", "from": 0.0, "to": 0.55, "breakup": 0.6}},
    {"spots": {"color": [0.12, 0.08, 0.05], "size": 0.35, "spacing": 0.8, "density": 0.6, "softness": 0.6, "seed": 9}},
])
ROOF = mat([0.30, 0.22, 0.14], 0.92, [
    {"mottle": {"color": [0.16, 0.11, 0.07], "scale": 4, "coverage": 0.5, "contrast": 2.5}},
    {"cells": {"color": [0.12, 0.08, 0.05], "size": 0.7, "width": 0.01, "fill": 0.35, "relief": -0.002}},
    {"facing": {"color": [0.55, 0.38, 0.24], "direction": [0, 0, 1], "angle": 50, "breakup": 0.7, "scale": 6, "amount": 0.45}},
    {"gradient": {"color": [0.05, 0.04, 0.03], "axis": "z", "from": 3.2, "to": 2.5, "breakup": 0.6, "amount": 0.8}},
])
WOOD = mat([0.17, 0.11, 0.06], 0.85, [
    {"grain": {"color": [0.08, 0.05, 0.03], "spacing": 0.02, "axis": "x", "sharpness": 3}},
    {"edges": {"color": [0.3, 0.22, 0.14], "radius": 0.01, "breakup": 0.5, "amount": 0.6}},
])
ROPE = mat([0.33, 0.27, 0.17], 0.95, [{"grain": {"color": [0.18, 0.14, 0.08], "spacing": 0.01, "axis": "z", "sharpness": 4}}])
BONE = mat([0.62, 0.57, 0.46], 0.6, [
    {"gradient": {"color": [0.32, 0.27, 0.18], "axis": "z", "from": 1.2, "to": 1.6, "breakup": 0.5}},
    {"mottle": {"color": [0.4, 0.33, 0.22], "scale": 20, "coverage": 0.35}},
])
DARK = mat([0.07, 0.05, 0.035], 0.95, [{"mottle": {"color": [0.13, 0.09, 0.06], "scale": 8, "coverage": 0.4}}])

def spec(id_, params, materials, qa):
    d = {"spec_version": 1, "id": id_, "generator": "prop.assembly", "params": params,
         "materials": materials, "qa": {**qa, **QA}}
    (AG / "assets/specs" / f"{id_}.json").write_text(json.dumps(d, indent=1) + "\n")

# --- An orc hide yurt: felt-and-hide wall, a low cone roof, a timber door, tusks at the door,
# rope bands, roof ropes to a crown ring, guy lines pegged out.
R, H, TOP = 2.4, 1.55, 3.0
pieces = [
    {"lathe": {"profile": [[R, 0], [R + 0.03, 0.6], [R + 0.02, H], [R + 0.2, H + 0.08], [R + 0.18, H + 0.16],
                           [0.5, TOP - 0.05], [0.5, TOP + 0.05], [0.0, TOP + 0.08]]}, "slot": "hide", "segments": 28},
    # the roof cover, a darker skin laid over the top of the wall
    {"lathe": {"profile": [[R + 0.24, H + 0.06], [R + 0.27, H + 0.12], [0.52, TOP + 0.04], [0.42, TOP + 0.12], [0.0, TOP + 0.14]]},
     "slot": "roof", "segments": 28},
    {"torus": {"centre": [0, 0, TOP + 0.13], "radius": 0.45, "thickness": 0.06, "axis": "z"}, "slot": "wood"},
    {"torus": {"centre": [0, 0, 0.45], "radius": R + 0.035, "thickness": 0.018, "axis": "z"}, "slot": "rope"},
    {"torus": {"centre": [0, 0, 1.15], "radius": R + 0.035, "thickness": 0.018, "axis": "z"}, "slot": "rope"},
    # roof ropes from the crown to the eaves
    {"tube": {"path": [[0.48, 0, TOP + 0.12], [1.5, 0, H + 0.75], [R + 0.28, 0, H + 0.14]], "radius": 0.016},
     "slot": "rope", "repeat": {"around": 10, "start": 18}},
    # guy lines and pegs
    {"tube": {"path": [[R + 0.22, 0, H + 0.12], [R + 1.15, 0, 0.12]], "radius": 0.012, "smooth": False},
     "slot": "rope", "repeat": {"around": 6, "start": 60}},
    {"cylinder": {"a": [R + 1.2, 0, -0.05], "b": [R + 1.2, 0, 0.28], "radius": 0.035, "radius_b": 0.025},
     "slot": "wood", "repeat": {"around": 6, "start": 60}},
    # the door: posts, lintel, threshold, a hide flap rolled up over it
    {"box": {"lower": [-0.62, -R - 0.12, 0.004], "upper": [-0.5, -R + 0.16, 1.48]}, "slot": "wood"},
    {"box": {"lower": [0.5, -R - 0.12, 0.004], "upper": [0.62, -R + 0.16, 1.48]}, "slot": "wood"},
    {"box": {"lower": [-0.7, -R - 0.14, 1.42], "upper": [0.7, -R + 0.08, 1.56]}, "slot": "wood"},
    {"box": {"lower": [-0.55, -R - 0.06, 0.006], "upper": [0.55, -R + 0.2, 1.40]}, "slot": "dark"},
    {"cylinder": {"a": [-0.58, -R - 0.2, 1.36], "b": [0.58, -R - 0.2, 1.36], "radius": 0.09}, "slot": "hide"},
    # tusks over the door, curving out and up
    {"tube": {"path": [[-0.66, -R - 0.14, 1.5], [-0.85, -R - 0.45, 1.62], [-0.9, -R - 0.6, 1.92]], "radius": 0.07},
     "slot": "bone", "mirror": "x"},
    {"cylinder": {"a": [-0.9, -R - 0.6, 1.9], "b": [-0.88, -R - 0.62, 2.12], "radius": 0.065, "radius_b": 0.0},
     "slot": "bone", "mirror": "x"},
    # a skull on the lintel
    {"sphere": {"centre": [0, 0, 0], "radius": 0.12}, "slot": "bone", "scale": [1.0, 1.2, 0.85], "at": [0, -R - 0.2, 1.64]},
]
spec("prop_orc_yurt", {"pieces": pieces, "bevel": 0.01},
     {"hide": HIDE, "roof": ROOF, "wood": WOOD, "rope": ROPE, "bone": BONE, "dark": DARK},
     {"max_triangles": 20000, "max_dimension_m": 8.0})
print("written")

# --- A woven rug laid on the ground: red, ochre and dark bands, a border, wear.
RUG = mat([0.34, 0.08, 0.05], 0.95, [
    {"grain": {"color": [0.55, 0.36, 0.12], "spacing": 0.18, "axis": "y", "sharpness": 5, "warp": 0.05}},
    {"grain": {"color": [0.08, 0.05, 0.04], "spacing": 0.09, "axis": "x", "sharpness": 8, "warp": 0.1, "seed": 3, "amount": 0.7}},
    {"cells": {"color": [0.6, 0.5, 0.32], "size": 0.22, "width": 0.05, "amount": 0.35}},
    {"mottle": {"color": [0.3, 0.22, 0.14], "scale": 5, "coverage": 0.35, "amount": 0.8, "roughness": 1.0}},
    {"edges": {"color": [0.45, 0.38, 0.26], "radius": 0.006, "breakup": 0.7, "amount": 0.7}},
])
spec("prop_hide_rug", {"pieces": [
    {"box": {"lower": [-1.1, -0.7, 0], "upper": [1.1, 0.7, 0.012]}, "slot": "rug"},
    # fringe of knotted ends at both short sides
    {"cylinder": {"a": [1.1, 0, 0.006], "b": [1.2, 0, 0.004], "radius": 0.006}, "slot": "rope",
     "repeat": {"count": 14, "step": [0, 0.1, 0]}, "at": [0, -0.65, 0], "mirror": "x"},
], "bevel": 0.002}, {"rug": RUG, "rope": ROPE}, {"max_triangles": 6000, "max_dimension_m": 3.0})

# --- A pelt pegged out to dry: an animal's outline, fur mottle, a pale belly.
FUR = mat([0.30, 0.22, 0.14], 0.98, [
    {"mottle": {"color": [0.12, 0.09, 0.06], "scale": 6, "coverage": 0.55, "contrast": 3, "stretch": [1, 4, 1], "relief": 0.002}},
    {"mottle": {"color": [0.62, 0.55, 0.43], "scale": 3, "coverage": 0.3, "seed": 6}},
    {"edges": {"color": [0.5, 0.42, 0.3], "radius": 0.01, "amount": 0.6}},
])
outline = [[0, 0.95], [0.18, 0.78], [0.22, 0.55], [0.55, 0.62], [0.62, 0.48], [0.32, 0.3], [0.34, -0.25],
           [0.6, -0.45], [0.55, -0.6], [0.28, -0.5], [0.12, -0.72], [0.05, -1.15], [-0.05, -1.15], [-0.12, -0.72],
           [-0.28, -0.5], [-0.55, -0.6], [-0.6, -0.45], [-0.34, -0.25], [-0.32, 0.3], [-0.62, 0.48], [-0.55, 0.62],
           [-0.22, 0.55], [-0.18, 0.78]]
spec("prop_pelt", {"pieces": [
    {"extrude": {"outline": outline, "height": 0.02}, "slot": "fur"},
], "bevel": 0.004}, {"fur": FUR}, {"max_triangles": 4000, "max_dimension_m": 2.5})

# --- Firewood heaped against two stakes: split logs in rows.
LOGEND = mat([0.36, 0.25, 0.14], 0.9, [
    {"grain": {"color": [0.2, 0.13, 0.07], "spacing": 0.012, "axis": "radial", "sharpness": 3}},
    {"mottle": {"color": [0.13, 0.08, 0.05], "scale": 10, "coverage": 0.4}},
])
logs = []
for row, (n, z, x0) in enumerate([(10, 0.085, -0.78), (9, 0.225, -0.7), (7, 0.365, -0.55), (4, 0.5, -0.3)]):
    for i in range(n):
        x = x0 + i * 0.165 + (0.012 if (i + row) % 2 else -0.01)
        r = 0.085 + 0.008 * ((i * 7 + row * 3) % 3)
        logs.append({"cylinder": {"a": [x, round(-0.42 + 0.09 * math.sin(i * 2.3 + row * 1.7), 4), z], "b": [x, round(0.42 + 0.09 * math.sin(i * 1.9 + row * 2.9 + 1), 4), z], "radius": r},
                     "slot": "log", "segments": 9})
logs += [{"cylinder": {"a": [s * 0.93, 0, 0.0], "b": [s * 0.98, 0, 0.75], "radius": 0.05}, "slot": "wood"} for s in (-1, 1)]
spec("prop_firewood_heap", {"pieces": logs, "bevel": 0.006}, {"log": LOGEND, "wood": WOOD},
     {"max_triangles": 9000, "max_dimension_m": 2.5})

# --- A cook spit over the fire: two forked posts, a turning rod, a haunch on it.
MEAT = mat([0.28, 0.1, 0.05], 0.6, [
    {"mottle": {"color": [0.1, 0.04, 0.02], "scale": 14, "coverage": 0.5, "contrast": 3, "relief": 0.002}},
    {"facing": {"color": [0.05, 0.025, 0.015], "direction": [0, 0, -1], "angle": 70, "amount": 0.8}},
])
spit = []
for s in (-1, 1):
    spit += [
        {"cylinder": {"a": [s * 0.75, 0, -0.1], "b": [s * 0.75, 0, 0.82], "radius": 0.035}, "slot": "wood"},
        {"cylinder": {"a": [s * 0.75, 0, 0.78], "b": [s * 0.75, 0.1, 0.97], "radius": 0.025, "radius_b": 0.015}, "slot": "wood"},
        {"cylinder": {"a": [s * 0.75, 0, 0.78], "b": [s * 0.75, -0.1, 0.97], "radius": 0.025, "radius_b": 0.015}, "slot": "wood"},
    ]
spit += [
    {"cylinder": {"a": [-0.95, 0, 0.88], "b": [0.95, 0, 0.88], "radius": 0.018}, "slot": "iron"},
    {"tube": {"path": [[0.95, 0, 0.88], [1.05, 0, 0.88], [1.05, 0, 0.72]], "radius": 0.014, "smooth": False}, "slot": "iron"},
    {"sphere": {"centre": [0, 0, 0], "radius": 0.2}, "slot": "meat", "scale": [1.6, 0.9, 0.8], "at": [0, 0, 0.86]},
]
spec("prop_cook_spit", {"pieces": spit, "bevel": 0.004},
     {"wood": WOOD, "iron": mat([0.06, 0.055, 0.05], 0.55, [], 0.5), "meat": MEAT},
     {"max_triangles": 6000, "max_dimension_m": 2.5})
print("written more")

# --- A two-wheeled caravan cart: a plank bed on big spoked wheels, shafts out front, a hooped
# hide cover over the load, bundles and a rope lashing.
CANVAS = mat([0.48, 0.40, 0.28], 0.95, [
    {"mottle": {"color": [0.26, 0.2, 0.13], "scale": 4, "coverage": 0.45, "contrast": 2.5}},
    {"grain": {"color": [0.3, 0.24, 0.16], "spacing": 0.35, "axis": "x", "sharpness": 6, "amount": 0.6}},
    {"facing": {"color": [0.62, 0.55, 0.42], "direction": [0, 0, 1], "angle": 40, "breakup": 0.6, "scale": 5, "amount": 0.4}},
    {"gradient": {"color": [0.2, 0.15, 0.1], "axis": "z", "from": 1.0, "to": 1.5, "breakup": 0.6}},
])
WL, BW, BED_Z, WR = 2.4, 1.3, 0.75, 0.72   # bed length (along y), width, height, wheel radius
cart = [
    {"box": {"lower": [-BW / 2, -WL / 2, BED_Z], "upper": [BW / 2, WL / 2, BED_Z + 0.08]}, "slot": "wood"},
    {"box": {"lower": [-BW / 2, -WL / 2, BED_Z + 0.08], "upper": [-BW / 2 + 0.05, WL / 2, BED_Z + 0.4]}, "slot": "wood", "mirror": "x"},
    {"box": {"lower": [-BW / 2, WL / 2 - 0.05, BED_Z + 0.08], "upper": [BW / 2, WL / 2, BED_Z + 0.4]}, "slot": "wood"},
    # axle and wheels: rim, hub, spokes
    {"cylinder": {"a": [-BW / 2 - 0.2, 0.1, WR], "b": [BW / 2 + 0.2, 0.1, WR], "radius": 0.05}, "slot": "wood"},
    {"torus": {"centre": [BW / 2 + 0.14, 0.1, WR], "radius": WR - 0.04, "section": [[-0.04, -0.05], [0.04, -0.05], [0.04, 0.05], [-0.04, 0.05]], "axis": "x"},
     "slot": "wood", "mirror": "x"},
    {"cylinder": {"a": [BW / 2 + 0.05, 0.1, WR], "b": [BW / 2 + 0.25, 0.1, WR], "radius": 0.11}, "slot": "wood", "mirror": "x"},
    {"cylinder": {"a": [0, 0, 0.08], "b": [0, 0, WR - 0.06], "radius": 0.025}, "slot": "wood",
     "rotate": [0, 0, 0], "repeat": {"around": 10}, "at": [BW / 2 + 0.14, 0.1, WR], "segments": 6, "group_axis": None},
]
cart = [c for c in cart if "group_axis" not in c]
# spokes in the wheel plane (y-z), each a rod from the hub outwards
for side in (-1, 1):
    for k in range(10):
        a = math.tau * k / 10
        cart.append({"cylinder": {"a": [side * (BW / 2 + 0.14), 0.1 + 0.1 * math.cos(a), WR + 0.1 * math.sin(a)],
                                  "b": [side * (BW / 2 + 0.14), 0.1 + (WR - 0.08) * math.cos(a), WR + (WR - 0.08) * math.sin(a)],
                                  "radius": 0.022}, "slot": "wood", "segments": 6})
cart += [
    # shafts out front (-y), resting on a prop stick
    {"cylinder": {"a": [-0.42, -WL / 2 + 0.3, BED_Z - 0.02], "b": [-0.36, -WL / 2 - 1.7, 0.35], "radius": 0.045}, "slot": "wood", "mirror": "x"},
    {"cylinder": {"a": [0, -WL / 2 - 1.5, 0.0], "b": [0, -WL / 2 - 1.5, 0.42], "radius": 0.035}, "slot": "wood"},
    {"cylinder": {"a": [-0.4, -WL / 2 - 1.5, 0.4], "b": [0.4, -WL / 2 - 1.5, 0.4], "radius": 0.03}, "slot": "wood"},
    # the hooped cover: a half-round hide roof over the back two thirds of the bed
    {"boolean": {"op": "intersect",
                 "base": {"cylinder": {"a": [0, -0.55, BED_Z + 0.35], "b": [0, WL / 2 + 0.02, BED_Z + 0.35], "radius": BW / 2 + 0.06}},
                 "tools": {"box": {"lower": [-1, -1, BED_Z + 0.35], "upper": [1, 2, BED_Z + 1.2]}}}, "slot": "canvas"},
    {"torus": {"centre": [0, -0.5, BED_Z + 0.35], "radius": BW / 2 + 0.07, "thickness": 0.025, "axis": "y"}, "slot": "wood"},
    # bundles and sacks heaped in the open front of the bed
    {"sphere": {"centre": [0, 0, 0], "radius": 0.26}, "slot": "canvas", "scale": [1.2, 0.9, 0.75], "at": [-0.25, -0.8, BED_Z + 0.25]},
    {"sphere": {"centre": [0, 0, 0], "radius": 0.22}, "slot": "hide", "scale": [0.9, 1.1, 0.8], "at": [0.28, -0.75, BED_Z + 0.22]},
    {"cylinder": {"a": [-0.62, -0.92, BED_Z + 0.36], "b": [0.62, -0.92, BED_Z + 0.36], "radius": 0.014}, "slot": "rope"},
]
spec("prop_caravan_cart", {"pieces": cart, "bevel": 0.006},
     {"wood": WOOD, "canvas": CANVAS, "hide": dict(HIDE, pattern={"layers": [l for l in HIDE["pattern"]["layers"] if "gradient" not in l]}), "rope": ROPE},
     {"max_triangles": 16000, "max_dimension_m": 5.0})
print("written cart")
