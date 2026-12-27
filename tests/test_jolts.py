# ABOUTME: Checks jolt detection on synthetic high-rate rides.
# ABOUTME: Real precision and recall need a labelled ride, which the repo does not have yet.
import json

import numpy as np
import pandas as pd
import pytest

from vehicaldiag import jolts


def ride(spikes=(5.0, 8.0), rate=100, seconds=10, axis="az", speed=8.0):
    t = np.arange(seconds * rate) / rate
    log = pd.DataFrame({"t": t, "ax": 0.0, "ay": 0.0, "az": 0.0,
                        "lat": np.nan, "lon": np.nan, "speed": np.nan})
    log[axis] = 9.81
    for at in spikes:
        log.loc[(t >= at) & (t < at + 0.04), axis] += 20.0
    fixes = log.index[::rate]
    log.loc[fixes, "lat"] = 12.9 + log.loc[fixes, "t"] * 1e-4
    log.loc[fixes, "lon"] = 77.6
    log.loc[fixes, "speed"] = speed
    return log


def test_finds_each_jolt_with_time_and_place():
    out = jolts.detect_jolts(ride())
    assert list(out["t"].round(1)) == [5.0, 8.0]
    assert list(out["lat"].round(4)) == [12.9005, 12.9008]
    assert set(out["severity"]) <= {"MINOR", "MAJOR", "SEVERE"}
    assert out["score"].between(1, 100).all()


def test_phone_orientation_does_not_matter():
    assert len(jolts.detect_jolts(ride(axis="ax"))) == 2


def test_smooth_ride_has_no_jolts():
    out = jolts.detect_jolts(ride(spikes=()))
    assert out.empty and "severity" in out.columns


def test_ignores_calibration_period_and_standing_still():
    assert jolts.detect_jolts(ride(spikes=(1.0,))).empty
    assert jolts.detect_jolts(ride(speed=0.0)).empty


def test_log_without_gps_still_detects():
    out = jolts.detect_jolts(ride()[["t", "ax", "ay", "az"]])
    assert len(out) == 2 and out["lat"].isna().all()


def test_one_hertz_log_is_rejected():
    with pytest.raises(ValueError, match="10 Hz"):
        jolts.detect_jolts(ride(rate=1, seconds=60, spikes=()))


@pytest.mark.parametrize("scale", [1 / 9.81, 0.0])
def test_wrong_acceleration_units_are_rejected(scale):
    log = ride()
    log[["ax", "ay", "az"]] *= scale
    with pytest.raises(ValueError, match="m/s"):
        jolts.detect_jolts(log)


def test_missing_column_is_named():
    with pytest.raises(ValueError, match="az"):
        jolts.detect_jolts(ride().drop(columns="az"))


def test_geojson_has_only_located_jolts_in_lon_lat_order():
    found = jolts.detect_jolts(ride())
    found.loc[1, ["lat", "lon"]] = np.nan
    out = jolts.to_geojson(found)
    assert len(out["features"]) == 1
    assert out["features"][0]["geometry"]["coordinates"] == pytest.approx([77.6, 12.9005])
    json.dumps(out, allow_nan=False)


def test_evaluate_counts_each_label_once():
    assert jolts.evaluate([5.0, 5.2, 20.0], [5.1, 8.0], tolerance=1.0) == (pytest.approx(1 / 3), 0.5)


def test_command_line_writes_geojson(tmp_path):
    ride().to_csv(tmp_path / "ride.csv", index=False)
    jolts.main([str(tmp_path / "ride.csv"), "-o", str(tmp_path / "out.geojson")])
    assert len(json.loads((tmp_path / "out.geojson").read_text())["features"]) == 2
