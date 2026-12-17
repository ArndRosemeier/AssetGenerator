#!/usr/bin/env python3
"""The check before every merge to main: what GitHub CI ran on every push until 2026-12-17.

Tests run where the work is done, not on GitHub (Arnd, 2026-12-17: GitHub is congested at
times, and we run the tests anyway). Exit 0 is green; merge only on green.

    python tools/check.py    the kit's fast suite (tools/test.py), the packages' typecheck and
                             fast tests (npm), whatever changed

The limits are unchanged: every fast test 100 ms or less, each suite within 2 minutes. The kit
suite needs `pip install numpy manifold3d==4.0.0`, the packages `npm ci`. The slow suite
(`--slow`, AG_SLOW=1, the Blender matrix) runs only when Arnd starts or approves it.
"""

from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NPM = "npm.cmd" if sys.platform == "win32" else "npm"
STEPS = [
    ("kit fast suite", [sys.executable, "tools/test.py"]),
    ("packages typecheck", [NPM, "run", "typecheck"]),
    ("packages fast tests", [NPM, "test"]),
]


def main() -> int:
    if not (ROOT / "node_modules").exists():
        print("check: run `npm ci` first (the packages' tests need it)", file=sys.stderr)
        return 1
    for name, cmd in STEPS:
        start = time.monotonic()
        print(f"check: {name} ...", flush=True)
        ok = subprocess.run(cmd, cwd=ROOT).returncode == 0
        print(f"check: {name} {'ok' if ok else 'FAILED'} ({time.monotonic() - start:.0f} s)", flush=True)
        if not ok:
            return 1
    print("check: green")
    return 0


if __name__ == "__main__":
    sys.exit(main())
