# Phase 0 Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `pip install .` gives a `vehicaldiag` package of the analysis functions, working on current libraries.

**Architecture:** Move (`git mv`) the existing calculation functions into a flat `vehicaldiag/` package and point their callers at it. Function names and return shapes stay; plotting stays in the `Function/` scripts.

**Tech Stack:** Python 3.12+, numpy, pandas, scipy, pytest, ruff.

**Spec:** `docs/superpowers/specs/2026-12-27-road-evidence-roadmap-design.md` (Phase 0; issues #32, #35, #36)

## Global Constraints

- `requires-python = ">=3.12"`; `numpy>=2.5`, `pandas>=3.1`, `scipy>=1.18`. Pins for CI: numpy 2.5.5, pandas 3.1.2, scipy 1.18.1, matplotlib 3.11.2, pytest 9.2.0, ruff 0.17.8.
- A missing reading is `"-"` or any non-number: convert with `pd.to_numeric(x, errors="coerce")`. It must never count as a real measurement.
- Functions never modify the caller's Series.
- No backward-compatibility shims: update callers, do not leave re-export modules.
- New files start with two `# ABOUTME:` lines, as in `tests/`.
- Remove files with `git mv`; anything deleted outright goes to the Recycle Bin, then `git add -u`.
- Do not commit regenerated `Result/*.png` files.

## Not packaged

`DIAPothole.py` and `SpeedBreaker.py` (unreliable on 1 Hz data; Phase 1 replaces them, #43), plot-only functions (`fuel_monitoring`, `check_performance`), vision scripts (#44, #45).

## Review Focus

1. A column that is entirely `"-"`: `O2_Sensor` raises `ValueError`, it does not return 0 or NaN (Task 3).
2. An empty log: `LoadAnalysis` and `Coolant` raise `ValueError` naming the problem (Task 2).
3. A filtered log whose index does not start at 0: `traffic` still works and reports original index labels (Task 1).
4. Junk text other than `"-"` (for example `"∞"`): treated as missing (Task 3).
5. The caller reuses a Series after analysis: it is unchanged (Task 2).

---

### Task 1: Package, CI versions, speed and traffic

**Files:**
- Create: `pyproject.toml`, `vehicaldiag/__init__.py`, `tests/test_speed.py`
- Move: `Function/DIASpeedVoilation_SpeedVoilation/DIASpeedVoilation.py` to `vehicaldiag/speed.py`; `Function/Traffic_traffic/Traffic.py` to `vehicaldiag/traffic.py`
- Modify: `.github/workflows/ci.yml`, `requirements.txt`, `tests/conftest.py`, `tests/test_traffic.py`, `TestSpeedVoilation.py`, `Test_Traffic.py`

**Interfaces - Produces:** `vehicaldiag.speed.SpeedVoilation(Speed, Latitude, Longitude, ThresholdSpeed) -> DataFrame[Latitude, Longitude, Speed, Index]`; `vehicaldiag.traffic.traffic(SPEED, latitude, longitude) -> (High, Moderate, Low)` DataFrames with the same columns.

- [ ] **Step 1: Write failing tests** (`tests/test_speed.py`; change the import in `test_traffic.py` to `from vehicaldiag.traffic import traffic`)

```python
def test_missing_speed_is_skipped():
    out = SpeedVoilation(pd.Series([10, "-", 30]), pd.Series([1, 2, 3]), pd.Series([4, 5, 6]), 20)
    assert out.to_dict("records") == [{"Latitude": 3, "Longitude": 6, "Speed": 30.0, "Index": 2}]

def test_traffic_keeps_index_labels():
    i = [5, 6, 7]
    high, moderate, low = traffic(pd.Series(["-", 5.0, 25.0], i), pd.Series([1, 2, 3], i), pd.Series([4, 5, 6], i))
    assert list(high["Index"]) == [6] and list(low["Index"]) == [7] and moderate.empty
```

- [ ] **Step 2:** `pytest tests -q` - expect failure, no module `vehicaldiag`.
- [ ] **Step 3:** Write `pyproject.toml` (setuptools, name `vehicaldiag`, version `0.1.0`, `license = "MIT"`, `packages = ["vehicaldiag"]`); move the two modules; coerce speed and iterate by index label. In `ci.yml` use Python 3.12, `pip install --only-binary :all:` the pins, then `pip install --no-deps -e .`. Set `requirements.txt` to the same pins plus the existing `urllib3` line. Point the two driver scripts at the package.
- [ ] **Step 4:** `pip install -e . && pytest tests -q` - all pass.
- [ ] **Step 5:** Commit `Add vehicaldiag package with speed and traffic`.

### Task 2: Engine analysis

**Files:**
- Move: `Function/DIAEngineAnalysis/DIAEngineAnalysis.py` to `vehicaldiag/engine.py`
- Modify: `TestLoadAnalysis.py`, `TestCoolant.py` (replace `SourceFileLoader` with a package import)
- Test: `tests/test_engine.py`

**Interfaces - Produces:** `LoadAnalysis(EngineLoad, EngineRPM, VehicleSpeed, TripTime)` and `Coolant(CoolantTemperatureC, EngineLoad, TripTime)`, returning the same 10-tuples as today. Missing load, RPM, speed and time count as 0 (#36, keeps rows aligned); a missing coolant temperature stays NaN and changes no safe-state.

- [ ] **Step 1: Write failing tests**

```python
def test_load_analysis_handles_dashes_without_mutating():
    load = pd.Series(["-", "100"])
    out = LoadAnalysis(load, pd.Series([0, 4000]), pd.Series(["-", 10]), pd.Series([0, 1]))
    assert out[7] == 50 and out[8] == 2000 and out[9] == [0, 1]
    assert list(load) == ["-", "100"]

def test_missing_coolant_temperature_changes_nothing():
    out = Coolant(pd.Series(["90", "-"]), pd.Series([10, "-"]), pd.Series([0, 10]))
    assert out[7] == [0, 0] and out[5].empty

@pytest.mark.parametrize("fn,n", [(LoadAnalysis, 4), (Coolant, 3)])
def test_empty_log_is_rejected(fn, n):
    with pytest.raises(ValueError, match="empty"):
        fn(*[pd.Series([], dtype=str)] * n)
```

- [ ] **Step 2:** `pytest tests/test_engine.py -q` - expect failure.
- [ ] **Step 3:** Move and fix: coerce into new Series at the top of each function; raise `ValueError("empty log")`.
- [ ] **Step 4:** `pytest tests -q` - all pass.
- [ ] **Step 5:** Commit `Move engine analysis into vehicaldiag and handle missing readings (#36)`.

### Task 3: Fuel mixture, distance to empty, O2

**Files:**
- Move: `DIAFuelMixture.py` and `DistAvg.py` into `vehicaldiag/fuel.py`; `Function/DIAO2Sensor/DIAO2Sensor.py` to `vehicaldiag/o2.py`
- Modify: `TestFuelMixture.py`, `TestDistAvg.py`, `TestO2Sensor.py`, `tests/test_dist_avg.py`
- Test: `tests/test_fuel.py`

**Interfaces - Produces:** `fuel.Fuel_Mixture(O2_Volts) -> (Lean, Rich, Nrml)`; `fuel.AverageDistance(Distance, Fuel, Kmpl) -> DataFrame` (behaviour unchanged); `o2.O2_Sensor(O2_value) -> float`.

- [ ] **Step 1: Write failing tests**

```python
def test_mixture_skips_missing_readings():
    lean, rich, normal = Fuel_Mixture(pd.Series(["-", "0.05", "0.5", "0.95"]))
    assert [list(x["Index"]) for x in (lean, rich, normal)] == [[1], [3], [2]]

def test_o2_mean_ignores_missing_and_junk():
    assert O2_Sensor(pd.Series(["-", "∞x", "0.4", "0.6"])) == pytest.approx(0.5)

def test_o2_with_no_readings_is_rejected():
    with pytest.raises(ValueError):
        O2_Sensor(pd.Series(["-", "-"]))
```

- [ ] **Step 2:** `pytest tests/test_fuel.py -q` - expect failure.
- [ ] **Step 3:** Move and fix. Drop the unreachable code after `return` in `O2_Sensor`. `TestO2Sensor.py` reads column `'02 Volts ...'` (zero); correct it to `'O2 Volts ...'`.
- [ ] **Step 4:** `pytest tests -q` - all pass.
- [ ] **Step 5:** Commit `Move fuel and O2 analysis into vehicaldiag (#36)`.

### Task 4: Turns and vibration

**Files:**
- Move: `Function/Turn Analysis/Turning.py` to `vehicaldiag/turns.py`; `Function/Vibration/FFT.py` to `vehicaldiag/vibration.py`
- Delete: `Function/Sharp Turns/Turning.py` (copy of the above; Recycle Bin)
- Modify: both `sharp_turns.py`, `Vibration_analysis.py`
- Test: `tests/test_turns_vibration.py`

**Interfaces - Produces:** `turns.check_turn(angle, start, end)`; `turns.quality_turn(speed, start, end) -> float` (percentage of the `end - start` steps where speed did not rise); `vibration.convert_to_freq_domain(x, y, z, sampling_frequency=20) -> (fx, ax, fy, ay, fz, az)`.

- [ ] **Step 1: Write failing tests**

```python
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
```

- [ ] **Step 2:** `pytest tests/test_turns_vibration.py -q` - expect failure.
- [ ] **Step 3:** Loop over `end - start` steps and divide by that. Build each frequency axis with `np.fft.rfftfreq(n, 1 / sampling_frequency)[1:n // 2]`.
- [ ] **Step 4:** `pytest tests -q` - all pass.
- [ ] **Step 5:** Commit `Fix turn scoring and FFT frequency axis, move into vehicaldiag`.

### Task 5: Callers, docs, clean install

**Files:**
- Modify: `Algorithm/Integrated_Features.py` (package imports), `README.md` (install and one usage example)

- [ ] **Step 1:** Replace the three `SourceFileLoader` paths in `Integrated_Features.py` with package imports; drop now-unneeded `.replace("-", ...)` calls.
- [ ] **Step 2:** `cd Algorithm && MPLBACKEND=Agg python Integrated_Features.py` - exits 0.
- [ ] **Step 3:** In a new venv: `pip install .`, then from outside the repo `python -c "import vehicaldiag.engine"` - exits 0.
- [ ] **Step 4:** `pytest tests -q && ruff check --select E9,F63,F7,F82 --exclude "*.ipynb" --config "builtins=['get_ipython']" .` - clean; `git status` shows no `Result/*.png`.
- [ ] **Step 5:** Commit `Use the package in Integrated_Features and document install`, push, open a draft PR that closes #32 (if its remaining path items are covered; otherwise list them) and #36, and refs #35.
