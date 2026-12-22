#!/usr/bin/env python3
"""Run the tests: the fast suite (in tools/check.py, before every merge) or everything (--slow).

    python tools/test.py           fast suite, fails past the budget of 2 minutes
    python tools/test.py --slow    every test, the slow ones too (no budget)
    python tools/test.py -k rig    only tests whose name contains "rig"

The fast suite runs before every merge (tools/check.py). Each fast test finishes in 100 ms
or less (Arnd's first rule; a test over it fails the run, unless a
`# Over budget: <reason>` comment right above it says why it is worth it), and all of it together must finish
within 2 minutes (the test budget of every repo in the project); installing
does not count. Never raise the budget to fit a test: make the test faster or
mark it `@slow` (tests/suites.py). The slowest tests are listed after every run.
"""

from __future__ import annotations

import argparse
import inspect
import os
import subprocess
import sys
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUDGET_S = 120.0
# Arnd (2026-12-11), before the budget: a fast test finishes in 100 ms or less; others are @slow.
LIMIT_S = 0.100


OVER_BUDGET = "# Over budget:"


def _reason(test: unittest.TestCase) -> str | None:
    """Why a really important test may take over 100 ms (Arnd, 2026-12-22): the
    `# Over budget: <reason>` comment right above it."""
    method = getattr(type(test), test._testMethodName, None)
    above = (inspect.getcomments(method) or "").strip().splitlines() if method else []
    if above and above[-1].startswith(OVER_BUDGET):
        return above[-1][len(OVER_BUDGET):].strip() or None
    return None


class _Timed(unittest.TextTestResult):
    times: list[tuple[float, str, str | None]] = []

    def startTest(self, test: unittest.TestCase) -> None:
        self._started = time.perf_counter()
        super().startTest(test)

    def stopTest(self, test: unittest.TestCase) -> None:
        super().stopTest(test)
        _Timed.times.append((time.perf_counter() - self._started, test.id(), _reason(test)))


def _alone(name: str) -> float:
    """The best of up to five runs of a test in a process of its own (its fixtures included): what
    the test costs, not what a busy machine or a cold disk added to it in the full run."""
    best = float("inf")
    for _ in range(5):
        run = subprocess.run([sys.executable, __file__, "--time", name], stdout=subprocess.PIPE, text=True)
        if run.returncode != 0:
            return float("inf")
        best = min(best, float(run.stdout.split()[-1]))
        if best <= LIMIT_S:
            break
    return best


def _time_one(name: str) -> int:
    """Runs the test `name` and prints its seconds (for `_alone`)."""
    sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
    result = unittest.TextTestRunner(resultclass=_Timed).run(unittest.TestLoader().loadTestsFromName(name))
    if not result.wasSuccessful() or not _Timed.times:
        return 1
    print(_Timed.times[0][0])
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--slow", action="store_true", help="run every test, the slow ones too")
    ap.add_argument("-k", dest="pattern", help="only tests whose name contains this")
    ap.add_argument("-v", "--verbose", action="store_true")
    ap.add_argument("--time", help=argparse.SUPPRESS)
    args = ap.parse_args()
    if args.time:
        return _time_one(args.time)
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
    for seconds, name, _ in sorted(_Timed.times, key=lambda t: t[0], reverse=True)[:5]:
        print(f"  {seconds:7.2f} s  {name}")
    kind = "every test" if args.slow else "fast suite"
    print(f"test: {kind}, {result.testsRun} tests in {wall:.1f} s", end="")
    if args.slow:
        print()
    else:
        print(f" of the {BUDGET_S:.0f} s budget; {len(result.skipped)} skipped (slow: --slow)")
    over_limit = [] if args.slow else [t for t in _Timed.times if t[0] > LIMIT_S]
    for seconds, name, reason in over_limit:
        if reason:
            print(f"test: {name} took {seconds * 1000:.0f} ms, over 100 ms, allowed: {reason}")
    alone = [(_alone(n), n) for _, n, reason in over_limit if not reason]
    too_slow = [(s, n) for s, n in alone if s > LIMIT_S]
    for seconds, name in sorted(too_slow, reverse=True):
        print(
            f"test: {name} took {seconds * 1000:.0f} ms, over the 100 ms fast-test limit. "
            "Make it lighter or mark it @slow (tests/suites.py); a really important one may "
            "write `# Over budget: <reason>` above it.",
            file=sys.stderr,
        )
    over = not args.slow and not args.pattern and wall > BUDGET_S
    if over:
        print(
            f"test: the fast suite ran {wall:.0f} s, over the budget of {BUDGET_S:.0f} s. "
            "Make the slowest tests faster or mark them @slow (tests/suites.py).",
            file=sys.stderr,
        )
    return 0 if result.wasSuccessful() and not over and not too_slow else 1


if __name__ == "__main__":
    sys.exit(main())
