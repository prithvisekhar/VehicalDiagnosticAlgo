# ABOUTME: Checks the distance-to-empty estimate in DistAvg.
# ABOUTME: Fuel remaining falls while driving, so predictions must not be negative.
import pandas as pd
import pytest

from vehicaldiag import fuel as DistAvg


def test_distances_are_not_negative():
    distance = pd.Series(["0", "5", "10"])
    fuel = pd.Series(["0", "50", "48"])  # "0" is a missing reading
    result = DistAvg.AverageDistance(distance, fuel, distance)
    assert list(result["DistanceToZero"]) == [0.0, 250.0, 240.0]


@pytest.mark.parametrize("fuel", [["50", "50"], ["40", "50"], ["0", "0"]])
def test_no_fuel_used_is_rejected(fuel):
    distance = pd.Series(["0", "5"])
    with pytest.raises(ValueError):
        DistAvg.AverageDistance(distance, pd.Series(fuel), distance)
