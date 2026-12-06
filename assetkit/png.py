"""PNG files as numpy arrays and back: 8-bit, not interlaced. Standard library and numpy only,
so kit generators and the viewer share one codec."""

from __future__ import annotations

import struct
import zlib

import numpy as np


def decode(data: bytes) -> np.ndarray:
    """An 8-bit RGB, RGBA, grey or grey-alpha PNG (not interlaced) as (H, W, 3) floats 0..1,
    rows top first. Standard library and numpy only."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    at, idat = 8, []
    width = height = depth = kind = interlace = 0
    while at < len(data):
        (length,) = struct.unpack_from(">I", data, at)
        tag = data[at + 4 : at + 8]
        body = data[at + 8 : at + 8 + length]
        if tag == b"IHDR":
            width, height, depth, kind, _, _, interlace = struct.unpack(">IIBBBBB", body)
        elif tag == b"IDAT":
            idat.append(body)
        elif tag == b"IEND":
            break
        at += 12 + length
    channels = {0: 1, 2: 3, 4: 2, 6: 4}.get(kind)
    if depth != 8 or channels is None or interlace:
        raise ValueError(f"unsupported PNG (depth {depth}, colour type {kind}, interlace {interlace})")
    raw = np.frombuffer(zlib.decompress(b"".join(idat)), dtype=np.uint8).reshape(height, width * channels + 1)
    filters = raw[:, 0].astype(np.int64)
    if (filters > 4).any():
        raise ValueError("bad PNG filter")
    line = raw[:, 1:].reshape(height, width, channels).astype(np.int16)
    # A pixel depends on the decoded pixels left, above and above-left of it, so all pixels of one
    # anti-diagonal (x + y = d) decode together: H + W steps, not H x W. Stored skewed,
    # skew[x + y + 1, y + 1] = pixel (y, x), each diagonal is one contiguous slice; the zero
    # first row and column stand for the pixels beyond the image's top and left edges.
    ys, xs = np.mgrid[0:height, 0:width]
    skew = np.zeros((height + width + 1, height + 1, channels), dtype=np.int16)
    raw_skew = np.zeros((height + width, height, channels), dtype=np.int16)
    raw_skew[xs + ys, ys] = line
    for d in range(height + width - 1):
        lo, hi = max(0, d - width + 1), min(height, d + 1)
        left = skew[d, lo + 1 : hi + 1]
        up = skew[d, lo:hi]
        ul = skew[d - 1, lo:hi] if d else np.zeros_like(up)
        f = filters[lo:hi, None]
        p = left + up - ul
        pa, pb, pc = np.abs(p - left), np.abs(p - up), np.abs(p - ul)
        paeth = np.where((pa <= pb) & (pa <= pc), left, np.where(pb <= pc, up, ul))
        pred = np.select([f == 1, f == 2, f == 3, f == 4], [left, up, (left + up) >> 1, paeth], 0)
        skew[d + 1, lo + 1 : hi + 1] = (raw_skew[d, lo:hi] + pred) & 255
    out = skew[xs + ys + 1, ys + 1]
    image = out.reshape(height, width, channels).astype(np.float64) / 255.0
    if channels < 3:
        image = np.repeat(image[..., :1], 3, axis=2)
    return image[..., :3]


def encode(image: np.ndarray) -> bytes:
    """RGB (H, W, 3) floats 0..1 (stored as they are: display space) to an 8-bit PNG's bytes."""
    pixels = (np.clip(image, 0.0, 1.0) * 255 + 0.5).astype(np.uint8)
    height, width = pixels.shape[:2]
    raw = b"".join(b"\x00" + pixels[y].tobytes() for y in range(height))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b"")
