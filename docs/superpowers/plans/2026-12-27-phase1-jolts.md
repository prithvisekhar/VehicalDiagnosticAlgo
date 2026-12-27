# Phase 1: jolt detection from high-rate phone logs (#43)

**Spec:** `../specs/2026-12-27-road-evidence-roadmap-design.md`

**Builds:** `vehicaldiag/jolts.py` - read a CSV, detect jolts, write GeoJSON; `python -m vehicaldiag.jolts ride.csv -o jolts.geojson`.

**Input:** columns `t` (seconds), `ax, ay, az` (m/s^2, gravity included); optional `lat, lon, speed` (m/s), on the same rows or on their own rows.

**Detector:** port of `ImpactDetector.kt` from aieduservices/dear-gormint-android (MIT, notice kept), same thresholds.
Vertical acceleration is the projection on a 2 s rolling-mean gravity vector, so phone orientation does not matter.

**Must reject, with a message:** logs slower than 40 Hz (all current repo logs), acceleration in g or with gravity removed, missing columns.

**Privacy:** GeoJSON holds jolt points only, never the ride track.

**Not done until a labelled ride exists:** precision and recall on real data. `evaluate()` computes them; tests use synthetic rides.
