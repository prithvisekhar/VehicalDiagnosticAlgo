# Road evidence roadmap

Status: **Approved** by PSP (approach B, MIT licence). Date: 2026-12-27. Phase 0 plan: `docs/superpowers/plans/2026-12-27-phase0-foundation.md`.

## Intent

Turn this repository's road and vehicle analysis into something a member of the public can use:
take what a phone or camera recorded, and get back checkable evidence of bad road
(location, severity, photo) that they can send to the responsible office.

## What exists elsewhere (checked 2026-12-27)

| Project | What it does | Meaning for us |
|---|---|---|
| [Pankajtanwarbanna/dear-gormint](https://github.com/Pankajtanwarbanna/dear-gormint) (MIT, Swift) | The original: counts jolts on a ride and prices them. Its README says data leaves the phone only through a share sheet the rider uses. | Origin of the idea. |
| [Dear Government / Dear Gormint](https://deargormint.com) - [Android](https://github.com/aieduservices/dear-gormint-android), [web](https://github.com/aieduservices/dear-gormint-web) (both MIT) | Independent app inspired by the above: jolt detection, public India pothole map, road-authority directory, drafted complaint emails. Publishes an [API contract](https://github.com/aieduservices/dear-gormint-web/blob/main/API.md); the backend is private. | Capture, map and authority routing already exist. Do not rebuild them. |
| Raste Gundi Gamana (Bengaluru civic app, launched 2024) | Official pothole complaints. | A place to send evidence. No public API checked. |
| Namma Pothole Parihara, FixMyStreet | Crowdsourced or civic reporting. | Not verified beyond a news mention or PSP's description. |

No public third-party submission API for CPGRAMS (the PMO/central grievance portal) turned up in a
quick search. Plan on the person submitting it themselves.

## Where this repository stands

- **Sampling is too slow for jolts.** The sampled OBD logs (`Datasets/`, `Function/Turn Analysis/`,
  `Function/Road Anomaly detection/`) have a median step of 1.0 s. A pothole hit lasts well under
  that. The Android detector above discards samples 0.1 s or more apart. `DIAPothole.py` results
  from these logs cannot be trusted, and `TestPothole.py` asserts nothing.
- **Vision code does not run on current libraries.** `yolo_opencv.py` uses Darknet weights
  (importer removed in OpenCV 5) and `i[0]` indexing on `NMSBoxes`, which now returns a flat array.
  The road-anomaly CNN uses removed Keras APIs and loads `sample1.h5`; only `sample.h5` is committed.
- **Not installable.** Scripts with hardcoded paths and `plt.show()` (#35), incomplete
  `requirements.txt` (#32), no licence, so the public cannot legally reuse it.

## Goals

1. A person with a recording (sensor CSV, video, photos) gets located, scored road defects without installing Python.
2. Camera confirms or rejects what the accelerometer felt. This is our addition to the ecosystem.
3. Speed claims are backed by a benchmark in the repo.

Non-goals: our own crowd map or backend, our own native app, automatic sending to any government office.

Anti-goals: publishing anyone's trips, faces or number plates; presenting a satirical rupee figure as a damage claim.

## Approaches

| | Approach | Trade-off |
|---|---|---|
| A | Build our own app, map and complaint sender | Full control. Duplicates an active MIT project, adds hosting, moderation and personal-data duties. |
| **B (recommended)** | Analysis library plus a no-backend browser demo; export that existing apps and civic channels can take; small fixes sent upstream | Cheap to run, keeps data on the device. No live ride capture of our own. |
| C | Contribute upstream only, stop evolving this repo | Least work and fastest public effect. Loses the OBD-II and camera analysis as a project. |

## Latest releases (PyPI, 2026-12-27)

| Package | Version | Note |
|---|---|---|
| opencv-python-headless | 5.1.0.95 | New DNN engine only; Darknet and TensorFlow importers gone. Use ONNX. |
| onnxruntime | 1.32.0 | Fallback if a model will not load in `cv2.dnn`. |
| numpy / scipy | 2.5.5 / 1.18.1 | Need Python 3.12+. CI is on 3.11. |
| pandas | 3.1.2 | Already pinned in CI; #36 lists breakages. |
| rfdetr | 1.14.1 | Apache-2.0 detector candidate. |
| ultralytics | 8.4.262 | AGPL-3.0: avoid unless the whole project is AGPL-compatible. |

Detector training data: [RDD2022](https://github.com/sekilab/RoadDamageDetector) has an India subset and a
pothole class (D40), licensed CC BY-SA 4.0 - credit it, and check share-alike before publishing weights.

## Plan

Each phase is shippable and gets its own implementation plan after approval.

| Phase | Work | Done when |
|---|---|---|
| 0 Foundation | Licence (#42); Python 3.12 and current pins (#32); pure functions and `pyproject.toml` (#35); #36 | `pip install .` works and CI passes on the new versions |
| 1 Jolts (#43) | Read high-rate (50 Hz or more) phone logs; port the adaptive detector with attribution; labelled ride data; keep OBD 1 Hz logs for engine features only | Precision and recall reported on a labelled ride |
| 2 Camera (#44, #45, #46) | ONNX pothole model; sample frames in memory; match to jolts by time and GPS; blur faces and plates | Benchmark of frames per second and accuracy, committed |
| 3 Public (#47) | Browser demo on GitHub Pages; GeoJSON export; user-reviewed complaint draft | A new person gets a report from a sample file with no install |

Note on speed: no timing has been measured yet. Candidate wins to benchmark are reading video
sequentially instead of seeking and writing a JPEG per sampled frame (`Function/Traffic/Frames.py`),
loading models once, and vectorising per-row loops.

## Constraints

- Location traces and road images are personal data. Process on the device; strip or blur before any export.
  India's DPDP Rules 2025 phase in, with core duties expected in May 2027 (secondary sources; confirm before relying).
- Browsers generally stop motion sensing when the screen is off, so the browser demo analyses recordings
  and does not record rides. (Unverified on current phones; test in Phase 3.)

## Decided

Approach B. Licence: MIT (#42, PR #49).

## Open questions for PSP

1. Can you record a labelled ride with a high-rate sensor logger? Phase 1 depends on it.
2. Is InfraTrackADAS (#35) still a consumer? Phase 0 keeps the existing function signatures until told otherwise.

## Left to the builder

Model choice after a load-and-benchmark spike, module layout, browser runtime (OpenCV.js or ONNX Runtime Web).
