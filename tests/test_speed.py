# ABOUTME: Checks speed-violation and congestion analysis in the vehicaldiag package.
# ABOUTME: Missing readings must be skipped and original index labels kept.
import pandas as pd

from vehicaldiag.speed import SpeedVoilation
from vehicaldiag.traffic import traffic


def test_missing_speed_is_skipped():
    out = SpeedVoilation(pd.Series([10, "-", 30]), pd.Series([1, 2, 3]), pd.Series([4, 5, 6]), 20)
    assert out.to_dict("records") == [{"Latitude": 3, "Longitude": 6, "Speed": 30.0, "Index": 2}]


def test_traffic_keeps_index_labels():
    i = [5, 6, 7]
    high, moderate, low = traffic(
        pd.Series(["-", 5.0, 25.0], i), pd.Series([1, 2, 3], i), pd.Series([4, 5, 6], i))
    assert list(high["Index"]) == [6] and list(low["Index"]) == [7] and moderate.empty
