"""prop.homeware: a cup, a lamp, an instrument in the style of whoever made it (assetkit/homeware.py).

    "params": {"thing": "cup", "shape": "hexagon", "line": "stepped"}

`shape` is what a thing is when seen from above (box, ball, hexagon, tube, wedge) and `line` how its
outline runs (straight, curved, stepped, pointed). Materials are the slots that the thing uses:
`tools/props/homeware.py` writes the specs of every thing in every style, and packs them for a game
that puts its own colours and surfaces on the slots.
"""

from __future__ import annotations

from assetkit import Asset
from assetkit.homeware import homeware
from blender.generators.prop_assembly import assemble
from blender.lib.spec import AssetSpec, SpecError, reject_unknown, require_key

MATERIAL_SLOTS: tuple[str, ...] = ()  # from the spec: every slot the thing uses


def build(spec: AssetSpec) -> Asset:
    raw = spec.params
    reject_unknown(raw, ("thing", "shape", "line"), "params")
    names = [require_key(raw, k, "params") for k in ("thing", "shape", "line")]
    try:
        pieces = homeware(*(str(n) for n in names))
    except ValueError as exc:
        raise SpecError(f"params: {exc}") from exc
    # What hangs on a wall keeps the wall at its origin.
    settle = names[0] != "sconce"
    return assemble(spec, pieces, {"settle": settle, "sharp_angle": 32.0})
