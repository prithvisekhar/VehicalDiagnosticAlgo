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
    with pytest.raises(ValueError, match="50 Hz"):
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


def split_rows(log):
    """Sensor rows and GPS rows interleaved, as when two logger files are joined."""
    gps = log.dropna(subset=["lat"])[["t", "lat", "lon", "speed"]]
    return pd.concat([log[["t", "ax", "ay", "az"]], gps]).sort_values("t", kind="stable")


def test_gps_on_its_own_rows_is_used():
    assert list(jolts.detect_jolts(split_rows(ride()))["lat"].round(4)) == [12.9005, 12.9008]
    assert jolts.detect_jolts(split_rows(ride(speed=0.0))).empty


def test_unknown_speed_does_not_count_as_standing_still():
    assert len(jolts.detect_jolts(ride(speed=-1.0))) == 2


@pytest.mark.parametrize("rate", [50, 500, 1000])
def test_common_sample_rates_find_both_jolts(rate):
    assert len(jolts.detect_jolts(ride(rate=rate))) == 2


def test_too_slow_to_be_reliable_is_rejected():
    with pytest.raises(ValueError, match="50 Hz"):
        jolts.detect_jolts(ride(rate=20))


def test_repeated_timestamps_do_not_lose_jolts():
    log = ride()
    log["t"] = np.floor(log["t"] * 50 + 1e-6) / 50
    assert len(jolts.detect_jolts(log)) == 2


def test_millisecond_times_are_explained():
    log = ride()
    log["t"] *= 1000
    with pytest.raises(ValueError, match="milliseconds"):
        jolts.detect_jolts(log)


def test_unreadable_times_are_explained():
    log = ride()
    log["t"] = "2026-12-27T10:00:00"
    with pytest.raises(ValueError, match="seconds"):
        jolts.detect_jolts(log)


def test_untidy_headers_and_bad_values_are_tolerated():
    log = ride()
    log.loc[10, "az"] = np.inf
    log.columns = [f" {c.upper()}" for c in log.columns]
    assert len(jolts.detect_jolts(log)) == 2


@pytest.mark.parametrize("lat,lon", [(0.0, 0.0), (200.0, 77.6)])
def test_impossible_coordinates_are_not_written(lat, lon):
    log = ride()
    log.loc[log["lat"].notna(), ["lat", "lon"]] = [lat, lon]
    assert jolts.to_geojson(jolts.detect_jolts(log))["features"] == []


def test_command_line_will_not_overwrite_the_recording(tmp_path):
    source = tmp_path / "ride.csv"
    ride().to_csv(source, index=False)
    before = source.read_bytes()
    with pytest.raises(SystemExit):
        jolts.main([str(source), "-o", str(source)])
    assert source.read_bytes() == before
