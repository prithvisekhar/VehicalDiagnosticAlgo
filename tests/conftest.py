# ABOUTME: Shared pytest helpers for the Function/ modules.
# ABOUTME: Function folders are not packages, so their paths go on sys.path.
import sys
from pathlib import Path

FUNCTION = Path(__file__).resolve().parents[1] / "Function"
for folder in ("Driving analysis",):
    sys.path.insert(0, str(FUNCTION / folder))
sys.path.insert(0, str(FUNCTION.parent / "benchmarks"))
sys.path.insert(0, str(FUNCTION.parent / "training"))
