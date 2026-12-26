# ABOUTME: Runs Route_analysis.py against the committed Daily_data.csv and a made-up trip.
# ABOUTME: It must append one day and keep the Daily_data.csv columns stable.
import runpy
import shutil

import pandas as pd

from conftest import FUNCTION


def test_appends_one_day(tmp_path, monkeypatch):
    source = FUNCTION / "Driving analysis"
    shutil.copy(source / "Daily_data.csv", tmp_path)
    (tmp_path / "data").mkdir()
    pd.DataFrame({
        "GPS Time": ["day 1", "day 2"],
        "Trip average KPL(kpl)": [10.0, 12.0],
        "O2 Volts Bank 1 sensor 2(V)": [0.6, 0.7],
        "Trip Time(Since journey start)(s)": [1, 2],
        "Engine RPM(rpm)": [2000, 2100],
        "Speed (OBD)(km/h)": [30, 32],
        "Engine kW (At the wheels)(kW)": [20.0, 21.0],
        "Torque(Nm)": [50.0, 52.0],
    }).to_csv(tmp_path / "data" / "14-Aug-2021-4.csv", index=False)
    monkeypatch.chdir(tmp_path)
    before = pd.read_csv("Daily_data.csv")

    runpy.run_path(str(source / "Route_analysis.py"))
    after = pd.read_csv("Daily_data.csv")

    assert list(after.columns) == ["Day", "Average", "efficiency_cat_con", "over_speeding_instances"]
    assert len(after) == len(before) + 1
