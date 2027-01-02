"""prop.goods: fruit, vegetables or roots lying in a crate, a basket or a bowl (assetkit/goods.py).

    "params": {"kind": "plum", "holder": "bowl", "size": [0.15, 0.07], "count": 30, "seed": 3}

`size`: a crate's inside [x, y, z], or [radius of the floor, height] of a basket or a bowl.
A `sack` (holder `none`) stands by itself. `lining`: leaves between the goods and the walls. `detail` (1): for the levels further away; the
heap stays the same. Materials are the slots of the kind and the holder:
`tools/props/market.py` writes the specs of a whole market.
"""

from __future__ import annotations

from dataclasses import replace

from assetkit import Asset
from assetkit.goods import goods
from blender.generators.prop_assembly import assemble
from blender.lib.spec import AssetSpec, SpecError, as_bool, as_float, reject_unknown, require_key

MATERIAL_SLOTS: tuple[str, ...] = ()  # from the spec: every slot the heap uses


def build(spec: AssetSpec) -> Asset:
    raw = spec.params
    reject_unknown(raw, ("kind", "holder", "size", "count", "seed", "detail", "lining", "bevel"), "params")
    kind, holder, size, count = (require_key(raw, k, "params") for k in ("kind", "holder", "size", "count"))
    detail = as_float(raw.get("detail", 1.0), "params.detail")
    try:
        pieces = goods(
            str(kind), str(holder), [float(v) for v in size], int(count), int(raw.get("seed", 1)), detail,
            as_bool(raw.get("lining", False), "params.lining"),
        )  # fmt: skip
    except ValueError as exc:
        raise SpecError(f"params: {exc}") from exc
    # (A level further away leaves small parts out, and their materials with them.)
    used = {s for _, slot, _, _ in pieces for s in ((slot,) if isinstance(slot, str) else slot)}
    spec = replace(spec, materials={k: v for k, v in spec.materials.items() if k in used})
    return assemble(spec, pieces, {"settle": False, "sharp_angle": 50.0, "bevel": raw.get("bevel", 0.0)})
