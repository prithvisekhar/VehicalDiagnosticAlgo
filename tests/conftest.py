# ABOUTME: Shared pytest helpers for the Function/ modules.
# ABOUTME: Function folders are not packages, so their paths go on sys.path.
import sys
from pathlib import Path

FUNCTION = Path(__file__).resolve().parents[1] / "Function"
for folder in ("DIAFuelMixture_FuelMixture/DistAvg", "Traffic_traffic", "Driving analysis"):
    sys.path.insert(0, str(FUNCTION / folder))
