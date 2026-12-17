#!/usr/bin/env python3
"""Run the tests: the fast suite (in tools/check.py, before every merge) or everything (--slow).

    python tools/test.py           fast suite, fails past the budget of 2 minutes
    python tools/test.py --slow    every test, the slow ones too (no budget)
    python tools/test.py -k rig    only tests whose name contains "rig"

The fast suite runs before every merge (tools/check.py). Each fast test finishes in 100 ms
or less (Arnd's first rule; a test over it fails the run), and all of it together must finish
within 2 minutes (the test budget of every repo in the project); installing
does not count. Never raise the budget to fit a test: make the test faster or
mark it `@slow` (tests/suites.py). The slowest tests are listed after every run.
"""

from __future__ import annotations

import argparse
import os
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUDGET_S = 120.0
# Arnd (2026-12-11), before the budget: a fast test finishes in 100 ms or less; others are @slow.
LIMIT_S = 0.100


class _Timed(unittest.TextTestResult):
    times: list[tuple[float, str]] = []

    def startTest(self, test: unittest.TestCase) -> None:
        self._started = time.perf_counter()
        super().startTest(test)

    def stopTest(self, test: unittest.TestCase) -> None:
        super().stopTest(test)
        _Timed.times.append((time.perf_counter() - self._started, test.id()))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--slow", action="store_true", help="run every test, the slow ones too")
    ap.add_argument("-k", dest="pattern", help="only tests whose name contains this")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()
    if args.slow:
        os.environ["AG_SLOW"] = "1"
    sys.path.insert(0, str(ROOT))
    loader = unittest.TestLoader()
    if args.pattern:
        loader.testNamePatterns = [f"*{args.pattern}*"]
    suite = loader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT / "tests"))
    started = time.perf_counter()
    result = unittest.TextTestRunner(resultclass=_Timed, verbosity=2 if args.verbose else 1).run(suite)
    wall = time.perf_counter() - started
    for seconds, name in sorted(_Timed.times, reverse=True)[:5]:
        print(f"  {seconds:7.2f} s  {name}")
    kind = "every test" if args.slow else "fast suite"
    print(f"test: {kind}, {result.testsRun} tests in {wall:.1f} s", end="")
    if args.slow:
        print()
    else:
        print(f" of the {BUDGET_S:.0f} s CI budget; {len(result.skipped)} skipped (slow: --slow)")
    too_slow = [] if args.slow else [(s, n) for s, n in _Timed.times if s > LIMIT_S]
    for seconds, name in sorted(too_slow, reverse=True):
        print(
            f"test: {name} took {seconds * 1000:.0f} ms, over the 100 ms fast-test limit. "
            "Make it lighter or mark it @slow (tests/suites.py).",
            file=sys.stderr,
        )
    over = not args.slow and not args.pattern and wall > BUDGET_S
    if over:
        print(
            f"test: the fast suite ran {wall:.0f} s, over the CI budget of {BUDGET_S:.0f} s. "
            "Make the slowest tests faster or mark them @slow (tests/suites.py).",
            file=sys.stderr,
        )
    return 0 if result.wasSuccessful() and not over and not too_slow else 1


if __name__ == "__main__":
    sys.exit(main())
