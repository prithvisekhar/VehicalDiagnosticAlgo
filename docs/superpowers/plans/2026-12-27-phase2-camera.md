# Phase 2: Camera Evidence Implementation Plan

**Goal:** From a ride video, keep blurred frames that show a pothole and tie them to detected jolts (issue #46).

**Spec:** `docs/superpowers/specs/2026-12-27-road-evidence-roadmap-design.md`

## Spike results

- `pothole_rfdetr_nano_v4_r1.onnx` (Apache-2.0), YuNet face and YuNet licence plate (OpenCV Zoo) all load in OpenCV 5.1.0 `cv2.dnn`. ONNX Runtime is not needed: pothole scores match it within 5e-7.
- Weights are downloaded on first use from pinned revisions and verified by SHA-256. They are not committed.

## Decisions

- One module, `vehicaldiag/camera.py`. OpenCV is an optional extra (`pip install .[camera]`).
- Frames are decoded in order and kept in memory; only blurred evidence frames are written.
- Matching is by time: the camera sees a pothole before the wheel reaches it, so a jolt matches a sighting `-0.5 s` to `+4 s` after it. `--offset` is the video start in seconds after the log start. Location comes from the jolt, because video files carry no per-frame GPS.
- With `--log`, only frames matched to a jolt are saved.
- Blur is coarse pixelation of padded boxes. Plates are searched in tiles at native and doubled size as well as the whole frame, and detections too large to be a plate are dropped.

## Tasks (test first)

- [x] `sample_frames`, `detect_potholes`, `match_jolts`
- [x] `pixelate`, `find_faces`, `find_plates`
- [x] `fetch_models`, `run` and the command line
- [x] `benchmarks/camera_benchmark.py` and committed results (speed; precision, recall and AP50 on RDD2022 India)

## Not covered

- Browser demo (Phase 3), tracking the same pothole across frames, automatic clock sync, severity from the image.
