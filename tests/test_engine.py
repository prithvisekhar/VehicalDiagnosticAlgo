# ABOUTME: Checks engine load and coolant analysis on logs with missing readings.
# ABOUTME: The caller's data must stay unchanged and an empty log must be rejected.
import pandas as pd
import pytest

from vehicaldiag.engine import Coolant, LoadAnalysis


def test_load_analysis_handles_dashes_without_mutating():
    load = pd.Series(["-", "100"])
    out = LoadAnalysis(load, pd.Series([0, 4000]), pd.Series(["-", 10]), pd.Series([0, 1]))
    assert out[7] == 50 and out[8] == 2000 and out[9] == [0, 1]
    assert list(load) == ["-", "100"]


def test_load_analysis_accepts_a_filtered_log():
    i = [5, 6]
    out = LoadAnalysis(*(pd.Series(v, i) for v in ([10, 100], [0, 4000], [0, 10], [0, 1])))
    assert list(out[4]["Index"]) == [6]


def test_missing_coolant_temperature_changes_nothing():
    out = Coolant(pd.Series(["90", "-"]), pd.Series([10, "-"]), pd.Series([0, 10]))
    assert out[7] == [0, 0] and out[5].empty


@pytest.mark.parametrize("fn,n", [(LoadAnalysis, 4), (Coolant, 3)])
def test_empty_log_is_rejected(fn, n):
    with pytest.raises(ValueError, match="empty"):
        fn(*[pd.Series([], dtype=str)] * n)


@pytest.mark.parametrize("column", [0, 1, 2])
def test_load_analysis_rejects_a_column_with_no_readings(column):
    values = [pd.Series([10, 100]), pd.Series([0, 4000]), pd.Series([0, 10]), pd.Series([0, 1])]
    values[column] = pd.Series(["-", "-"])
    with pytest.raises(ValueError, match="no readings"):
        LoadAnalysis(*values)


@pytest.mark.parametrize("column", [0, 1])
def test_coolant_rejects_a_column_with_no_readings(column):
    values = [pd.Series([90, 95]), pd.Series([10, 20]), pd.Series([0, 10])]
    values[column] = pd.Series(["-", "-"])
    with pytest.raises(ValueError, match="no readings"):
        Coolant(*values)
