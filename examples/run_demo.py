"""Repeatable local demo for QuantLab.

Creates a deterministic sample OHLCV CSV, runs the main analysis pipeline,
evidence checks, overfit checks, and a bootstrap simulation, then prints the
artifact paths.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from quantlab.demo import build_sample_ohlcv, run_demo  # noqa: F401


def main_demo() -> int:
    return run_demo(ROOT / "quantlab_output" / "demo")


if __name__ == "__main__":
    raise SystemExit(main_demo())
