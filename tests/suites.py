"""The two test suites: fast (every push, CI budget 2 minutes) and slow (by hand).

Mark a test that takes long, or grows with the number of assets, with `@slow`:
it is skipped unless the slow suite runs (`python tools/test.py --slow`, or the
`slow` workflow on GitHub). See "Tests and the CI budget" in AGENTS.md.
"""

from __future__ import annotations

import os
import unittest

SLOW = os.environ.get("AG_SLOW") == "1"

slow = unittest.skipUnless(SLOW, "slow suite: python tools/test.py --slow")
