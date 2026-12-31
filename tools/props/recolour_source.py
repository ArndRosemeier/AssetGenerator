"""Makes the mesh of a source that is another source in other colours.

    python3 tools/props/recolour_source.py prop_light_copper_ore     (from the repo root)

The source's recipe.json names the model it comes `from`, the rules of `assetkit/recolour.py` and, for
its grey parts (which have no hue a rule could take), the colour `grey` they get with their shading kept.
"""
import io
import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from assetkit.recolour import check_rules, hex_colour, recolour, rgb_to_hsv  # noqa: E402


def dye(image: np.ndarray, recipe: dict) -> np.ndarray:
    out = recolour(image, check_rules(recipe["recolour"]))
    if "grey" in recipe:
        _, s, v = rgb_to_hsv(image)
        share = np.clip((0.4 - s) / 0.15, 0, 1)[..., None]
        middle = float(np.median(v[s < 0.25]))
        out = out * (1 - share) + share * hex_colour(recipe["grey"]) * (v / middle)[..., None]
    return np.clip(out, 0, 1)


def main(name: str) -> None:
    sources = ROOT / "assets/sources"
    recipe = json.loads((sources / name / "recipe.json").read_text())
    data = (sources / recipe["from"] / "mesh.glb").read_bytes()
    size = struct.unpack("<I", data[12:16])[0]
    gltf, body = json.loads(data[20 : 20 + size]), data[28 + size :]
    texture = gltf["materials"][0]["pbrMetallicRoughness"]["baseColorTexture"]["index"]
    picture = gltf["images"][gltf["textures"][texture]["source"]]
    out = bytearray()
    for i, view in enumerate(gltf["bufferViews"]):
        at = view.get("byteOffset", 0)
        raw = body[at : at + view["byteLength"]]
        if i == picture["bufferView"]:
            pixels = np.asarray(Image.open(io.BytesIO(raw)).convert("RGB")) / 255.0
            file = io.BytesIO()
            new = Image.fromarray((dye(pixels, recipe) * 255).round().astype("uint8"))
            new.save(file, picture["mimeType"].split("/")[1].upper())
            raw = file.getvalue()
        view["byteOffset"], view["byteLength"] = len(out), len(raw)
        out += raw + b"\0" * (-len(raw) % 4)
    gltf["buffers"][0]["byteLength"] = len(out)
    head = json.dumps(gltf, separators=(",", ":")).encode()
    head += b" " * (-len(head) % 4)
    chunks = struct.pack("<I4s", len(head), b"JSON") + head + struct.pack("<I4s", len(out), b"BIN\0") + out
    (sources / name / "mesh.glb").write_bytes(struct.pack("<4sII", b"glTF", 2, 12 + len(chunks)) + chunks)


if __name__ == "__main__":
    main(sys.argv[1])
