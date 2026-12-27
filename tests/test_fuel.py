# ABOUTME: Checks fuel mixture and O2 sensor analysis on logs with missing readings.
# ABOUTME: A missing reading must never count as a measured 0 V.
import pandas as pd
import pytest

from vehicaldiag.fuel import Fuel_Mixture
from vehicaldiag.o2 import O2_Sensor


def test_mixture_skips_missing_readings():
    lean, rich, normal = Fuel_Mixture(pd.Series(["-", "0.05", "0.5", "0.95"]))
    assert [list(x["Index"]) for x in (lean, rich, normal)] == [[1], [3], [2]]


def test_o2_mean_ignores_missing_and_junk():
    assert O2_Sensor(pd.Series(["-", "∞x", "0.4", "0.6"])) == pytest.approx(0.5)


def test_o2_with_no_readings_is_rejected():
    with pytest.raises(ValueError):
        O2_Sensor(pd.Series(["-", "-"]))
