# ABOUTME: Checks turn scoring and the vibration spectrum.
# ABOUTME: A turn may end on the last row; spectrum peaks sit at real frequencies.
import numpy as np
import pandas as pd
import pytest

from vehicaldiag.turns import quality_turn
from vehicaldiag.vibration import convert_to_freq_domain


def test_quality_turn_up_to_last_row():
    assert quality_turn(pd.Series([5, 4, 3, 2]), 0, 3) == 100.0
    assert quality_turn(pd.Series([1, 2, 3]), 0, 2) == 0.0


def test_quality_turn_needs_two_samples():
    with pytest.raises(ValueError):
        quality_turn(pd.Series([1, 2]), 1, 1)


def test_peak_is_at_the_real_frequency():
    wave = np.sin(2 * np.pi * 5 * np.arange(40) / 20)
    fx, ax, *_ = convert_to_freq_domain(wave, wave, wave)
    assert fx[np.argmax(ax)] == pytest.approx(5.0)


def test_quality_turn_compares_numbers_and_skips_missing_readings():
    assert quality_turn(pd.Series(["100", "99", "98"]), 0, 2) == 100.0
    assert quality_turn(pd.Series(["5", "-", "4", "3"]), 0, 3) == 100.0
    with pytest.raises(ValueError):
        quality_turn(pd.Series(["5", "-", "4"]), 0, 2)


@pytest.mark.parametrize("start,end", [(0, 10), (-1, 2), (5, 7)])
def test_quality_turn_rejects_positions_outside_the_trip(start, end):
    with pytest.raises(ValueError):
        quality_turn(pd.Series([5, 4, 3]), start, end)
