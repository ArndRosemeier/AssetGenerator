"""prop.furnishing: a table, a bed, a locker in the style of whoever made it (assetkit/furnishing.py).

    "params": {"thing": "table", "bearing": "frame", "shape": "hexagon", "line": "stepped"}

`bearing` is how it is borne (frame, block, hung); `shape` and `line` are those of `prop.homeware`.
`tools/props/furnishing.py` writes the specs of all of them, and packs them for a game that puts its
own colours and surfaces on the slots.
"""

from __future__ import annotations

from assetkit import Asset
from assetkit.furnishing import furnishing
from blender.generators.prop_assembly import assemble
from blender.lib.spec import AssetSpec, SpecError, reject_unknown, require_key

MATERIAL_SLOTS: tuple[str, ...] = ()  # from the spec: every slot the thing uses


def build(spec: AssetSpec) -> Asset:
    raw = spec.params
    keys = ("thing", "bearing", "shape", "line")
    reject_unknown(raw, keys, "params")
    try:
        pieces = furnishing(*(str(require_key(raw, k, "params")) for k in keys))
    except ValueError as exc:
        raise SpecError(f"params: {exc}") from exc
    # The middle of the floor under it stays its origin: what hangs is not let down.
    return assemble(spec, pieces, {"settle": False, "sharp_angle": 32.0})
