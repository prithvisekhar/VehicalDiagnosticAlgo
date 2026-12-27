# ABOUTME: Finds road jolts in a high-rate phone accelerometer log and exports them as GeoJSON.
# ABOUTME: The detector is a port of ImpactDetector.kt; see the notice below.
#
# Detection logic and thresholds ported from aieduservices/dear-gormint-android. The gravity
# estimate differs: the app uses a causal low-pass, this uses a centred 2 s mean.
# Copyright (c) 2026 AiEdu Services and Dear Gormint contributors
#
# Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
# associated documentation files (the "Software"), to deal in the Software without restriction,
# including without limitation the rights to use, copy, modify, merge, publish, distribute,
# sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in all copies or
# substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT
# NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
# NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,
# DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
import argparse
import json
import math

import numpy as np
import pandas as pd

CALIBRATION_SECONDS = 3.0
SMOOTHING_ALPHA = 0.35
MIN_ACCEL = 6.5          # m/s^2
MIN_JERK = 55.0          # m/s^3
NOISE_MULTIPLIER = 5.0
REFRACTORY_SECONDS = 0.65
MIN_MOVING_SPEED = 1.5   # m/s
MAX_FIX_AGE = 5.0        # s, for giving a jolt coordinates
MAX_STATIONARY_AGE = 15.0
NOISE_ALPHA = 0.015
COLUMNS = ["t", "severity", "score", "accel", "jerk", "lat", "lon", "speed"]


class _Noise:
    """Running mean and deviation of the quiet parts of the signal."""

    def __init__(self):
        self.mean, self.variance, self.started = 0.0, 1.0, False

    def add(self, value):
        if not self.started:
            self.mean, self.started = value, True
            return
        diff = value - self.mean
        self.mean += NOISE_ALPHA * diff
        self.variance = (1 - NOISE_ALPHA) * (self.variance + NOISE_ALPHA * diff * diff)

    def threshold(self, floor):
        return max(floor, self.mean + NOISE_MULTIPLIER * math.sqrt(max(self.variance, 0.01)))


def _fixes(log):
    """GPS fixes with plausible coordinates, whether or not they share rows with the accelerometer."""
    fixes = log.dropna(subset=["t", "lat", "lon"])
    fixes = fixes[(fixes["lat"].abs() <= 90) & (fixes["lon"].abs() <= 180)
                  & ((fixes["lat"] != 0) | (fixes["lon"] != 0))]
    fixes = fixes[["t", "lat", "lon", "speed"]].sort_values("t")
    # loggers write a negative speed when they do not know it
    return fixes.assign(speed=fixes["speed"].where(fixes["speed"] >= 0), fix_t=fixes["t"])


def _prepare(log):
    log = log.rename(columns=lambda c: str(c).strip().lower())
    missing = [c for c in ("t", "ax", "ay", "az") if c not in log.columns]
    if missing:
        raise ValueError(f"missing column(s): {', '.join(missing)}")
    log = log.reindex(columns=["t", "ax", "ay", "az", "lat", "lon", "speed"])
    log = log.apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan).astype(float)
    if log["t"].count() < 2:
        raise ValueError("t must be the time in seconds, written as a number")

    accel = log[["t", "ax", "ay", "az"]].dropna().groupby("t", as_index=False).mean()
    step = accel["t"].diff().median()
    if step >= 5:
        raise ValueError("t looks like milliseconds; it must be in seconds")
    if not step <= 0.025:
        raise ValueError("jolt detection needs accelerometer samples at 50 Hz or more")
    if step < 0.008:
        # the detector was tuned near 100 Hz, so average faster logs down to that
        accel = accel.groupby(np.floor(accel["t"] / 0.01)).mean().reset_index(drop=True)
        step = accel["t"].diff().median()
    magnitude = np.sqrt((accel[["ax", "ay", "az"]] ** 2).sum(axis=1)).median()
    if not 7.0 < magnitude < 13.0:
        raise ValueError("ax, ay, az must be in m/s^2 with gravity included")
    return pd.merge_asof(accel, _fixes(log), on="t", direction="backward"), step


def _vertical(log, step):
    """Acceleration along gravity with gravity removed, whatever way the phone is mounted."""
    accel = log[["ax", "ay", "az"]]
    gravity = accel.rolling(max(int(2.0 / step), 1), center=True, min_periods=1).mean().to_numpy()
    size = np.linalg.norm(gravity, axis=1)
    return (accel.to_numpy() * gravity).sum(axis=1) / size - size


def detect_jolts(log):
    """One row per jolt, with the columns in COLUMNS. t is seconds since the start of the log."""
    log, step = _prepare(log)
    start = log["t"].iloc[0]
    times = (log["t"] - start).to_numpy()
    accel_noise, jerk_noise = _Noise(), _Noise()
    previous_time, filtered, last_event = None, 0.0, -math.inf
    fix_time, lat, lon, speed = math.nan, math.nan, math.nan, math.nan
    found = []
    for t, vertical, row in zip(times, _vertical(log, step), log.itertuples(index=False)):
        if not math.isnan(row.fix_t):
            fix_time, lat, lon, speed = row.fix_t - start, row.lat, row.lon, row.speed
        dt = math.inf if previous_time is None else t - previous_time
        previous_time = t
        if not 0.002 < dt < 0.1:
            filtered = vertical
            continue
        previous, filtered = filtered, SMOOTHING_ALPHA * vertical + (1 - SMOOTHING_ALPHA) * filtered
        jerk = (filtered - previous) / dt
        size, jerk_size = abs(filtered), abs(jerk)
        accel_limit = accel_noise.threshold(MIN_ACCEL)
        jerk_limit = jerk_noise.threshold(MIN_JERK)
        age = math.inf if math.isnan(fix_time) else t - fix_time
        calibrating = t < CALIBRATION_SECONDS
        stationary = speed < MIN_MOVING_SPEED and age <= MAX_STATIONARY_AGE
        if (calibrating or stationary or t - last_event < REFRACTORY_SECONDS
                or size < accel_limit or jerk_size < jerk_limit):
            if calibrating or (size < accel_limit and jerk_size < jerk_limit):
                accel_noise.add(size)
                jerk_noise.add(jerk_size)
            continue
        last_event = t
        score = math.floor(25 * size / accel_limit + 20 * jerk_size / jerk_limit + 0.5)
        score = min(max(score, 1), 100)
        severity = "MINOR" if score < 55 else "MAJOR" if score < 78 else "SEVERE"
        located = age <= MAX_FIX_AGE
        found.append([float(t), severity, score, float(filtered), float(jerk),
                      lat if located else math.nan, lon if located else math.nan,
                      speed if located else math.nan])
    return pd.DataFrame(found, columns=COLUMNS)


def to_geojson(found):
    """Jolt points only, never the ride track. Jolts without coordinates are left out."""
    features = [
        {"type": "Feature",
         "geometry": {"type": "Point", "coordinates": [float(j.lon), float(j.lat)]},
         "properties": {"severity": j.severity, "score": int(j.score),
                        "seconds_into_ride": round(float(j.t), 2)}}
        for j in found.dropna(subset=["lat", "lon"]).itertuples(index=False)
    ]
    return {"type": "FeatureCollection", "features": features}


def evaluate(detected, labelled, tolerance=1.0):
    """(precision, recall) of detected jolt times against labelled times, in seconds."""
    remaining = sorted(labelled)
    hits = 0
    for t in sorted(detected):
        match = next((x for x in remaining if abs(x - t) <= tolerance), None)
        if match is not None:
            remaining.remove(match)
            hits += 1
    return (hits / len(detected) if len(detected) else 0.0,
            hits / len(labelled) if len(labelled) else 0.0)


def main(argv=None):
    parser = argparse.ArgumentParser(description="Find road jolts in a phone accelerometer log.")
    parser.add_argument("log", help="CSV with t, ax, ay, az and optionally lat, lon, speed")
    parser.add_argument("-o", "--output", required=True, help="GeoJSON file to write")
    args = parser.parse_args(argv)
    if not args.output.lower().endswith((".geojson", ".json")):
        parser.error("the output file must end in .geojson or .json")
    try:
        found = detect_jolts(pd.read_csv(args.log))
    except (ValueError, OSError) as error:
        parser.error(str(error))
    result = to_geojson(found)
    with open(args.output, "w", encoding="utf-8") as file:
        json.dump(result, file)
    print(f"{len(found)} jolts, {len(result['features'])} with a location, written to {args.output}")


if __name__ == "__main__":
    main()
