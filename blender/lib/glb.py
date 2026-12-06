"""Read a .glb file's JSON and binary chunks, and its accessors, without Blender.

Stdlib-only: the CLI tools read shipped files with it, and so does code inside Blender.
"""

from __future__ import annotations

import json
import struct
from pathlib import Path

_COMPONENTS = {5120: "b", 5121: "B", 5122: "h", 5123: "H", 5125: "I", 5126: "f"}
_WIDTHS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


class Glb:
    def __init__(self, path: Path) -> None:
        data = path.read_bytes()
        magic, _, _ = struct.unpack_from("<4sII", data, 0)
        if magic != b"glTF":
            raise ValueError(f"{path} is not a .glb file")
        json_size = struct.unpack_from("<I", data, 12)[0]
        self.doc: dict = json.loads(data[20 : 20 + json_size])
        self.binary = data[28 + json_size :]

    def values(self, accessor_index: int) -> list[tuple[float, ...]]:
        """An accessor's elements as tuples (a scalar is a 1-tuple)."""
        acc = self.doc["accessors"][accessor_index]
        view = self.doc["bufferViews"][acc["bufferView"]]
        fmt = _COMPONENTS[acc["componentType"]]
        n = _WIDTHS[acc["type"]]
        size = struct.calcsize(f"<{fmt}")
        stride = view.get("byteStride", size * n)
        at = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
        return [struct.unpack_from(f"<{n}{fmt}", self.binary, at + stride * k) for k in range(acc["count"])]

    def clips(self) -> list[dict[str, object]]:
        """Each animation as the file holds it: name, length in seconds (its last key time),
        whether anything moves, and whether every channel ends where it starts (a closed loop;
        a rotation and its negative are the same turn)."""
        out = []
        for anim in self.doc.get("animations", []):
            end, moves, closed = 0.0, False, True
            for sampler in anim["samplers"]:
                times = self.values(sampler["input"])
                end = max(end, times[-1][0])
                values = self.values(sampler["output"])
                first, last = values[0], values[-1]
                moves |= any(abs(v[d] - first[d]) > 1e-5 for v in values for d in range(len(v)))
                same = max(abs(a - b) for a, b in zip(first, last, strict=True))
                if len(first) == 4:  # a quaternion
                    same = min(same, max(abs(a + b) for a, b in zip(first, last, strict=True)))
                closed &= same < 1e-4
            out.append({"name": anim.get("name", "?"), "seconds": end, "moves": moves, "closed": closed})
        return out


def add_nodes(path: Path, nodes: list[dict]) -> None:
    """Add empty nodes (marks) at the root of a .glb's scene, rewriting its JSON chunk in place."""
    data = path.read_bytes()
    json_size = struct.unpack_from("<I", data, 12)[0]
    doc = json.loads(data[20 : 20 + json_size])
    rest = data[20 + json_size :]
    scene = doc["scenes"][doc.get("scene", 0)]
    taken = {n.get("name") for n in doc.get("nodes", [])}
    for node in nodes:
        if node["name"] in taken:
            raise ValueError(f"{path.name}: a node named {node['name']!r} is already there")
        doc.setdefault("nodes", []).append(node)
        scene.setdefault("nodes", []).append(len(doc["nodes"]) - 1)
    chunk = json.dumps(doc, separators=(",", ":")).encode()
    chunk += b" " * (-len(chunk) % 4)
    body = struct.pack("<II", len(chunk), 0x4E4F534A) + chunk + rest
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body)


def marks(path: Path) -> dict[str, dict]:
    """The named empty nodes (no mesh, no children) of a .glb: its marks."""
    doc = Glb(path).doc
    return {
        n["name"]: n
        for n in doc.get("nodes", [])
        if "name" in n and "mesh" not in n and "children" not in n and "skin" not in n
    }
