# Pothole Detector Fine-Tuning Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A pothole detector that works on Indian roads, shipped as a drop-in replacement for the model in `vehicaldiag/camera.py`.

**Architecture:** Fine-tune RF-DETR Nano from Roboflow's COCO weights on RDD2022 India (four damage classes; potholes are the one judged), on the local GPU. Export to ONNX with a wrapper that keeps the current input and `dets6` output, so `detect_potholes` does not change. Judge it once on images it never saw.

**Tech Stack:** Python 3.12, `rfdetr[train,onnx]==1.14.1` (Apache-2.0), PyTorch with CUDA, OpenCV 5.1.0 `cv2.dnn`.

**Spec:** `docs/superpowers/specs/2026-12-27-road-evidence-roadmap-design.md` (Phase 2, issue #46). Current numbers: `benchmarks/camera.md`.

## Where things stand

On 1,786 India images the current model scores precision 0.25, recall 0.08, AP50 0.06. It saw one Indian box in training. The data has about 3,000 Indian D40 boxes in 7,144 images.

## Global Constraints

- Input `image`: float32 `[1,3,384,384]`, RGB, raw 0-255, stretched to square; normalization inside the graph.
- Output `dets6`: `[1,300,6]` rows `[x1,y1,x2,y2,score,class_id]`, coordinates 0-1, score already sigmoid.
- The exported model loads in OpenCV 5.1.0 `cv2.dnn`. ONNX opset 17.
- Start from the official RF-DETR Nano COCO weights. Do not load third-party `.pth` files (pickle can run code).
- Classes, in this order: `0` pothole (D40), `1` longitudinal crack (D00), `2` transverse crack (D10), `3` alligator crack (D20). `detect_potholes` keeps class `0` only; the current model emits only `0`.
- RF-DETR Nano, Small, Medium and Large only; `rfdetr[plus]` and Ultralytics are not Apache-2.0.
- Data: `FelipeS09/urmind-rdd2022` at revision `d9f37c430d051ea0f217e79a6588e969ef014f95` (CC BY 4.0). Not `dronefreak/RDD2022`, whose India "pothole" boxes mark road paint.
- Data, checkpoints and environment live in `C:\Users\prithvisekhar.pagala\Personal_Workspace\pothole-training\`, outside the repository. No images or weights are committed.
- Training dependencies go in `training/requirements.txt`, not in the package or CI lock.
- Publishing weights needs PSP's approval.

## Success bar (confirmed by PSP 2026-12-28)

On the test split, at a threshold chosen on the validation split: **precision at least 0.50 and recall at least 0.40**. That is about what the current model does on Japanese roads. If the result misses the bar, report it and stop; do not tune against the test split.

## Review Focus

- Near-duplicate photos on both sides of the split make the score look better than it is: group them before splitting.
- The threshold or epoch picked using test images: choose both on validation only.
- An export that loads but computes something else: compare `cv2.dnn` with PyTorch on real images, not only shapes.
- XML boxes that are empty, inverted or outside the image: clip, and drop boxes with no area.
- Bad weather, night and glare are barely present in the data: say so in the results, do not claim them.

---

### Task 1: Prove the export before training anything

The riskiest step is getting a trained model back into OpenCV, so it goes first, using COCO weights.

**Files:** Create `training/export.py`, `training/requirements.in`, `training/requirements.txt`, `training/README.md`.

**Interfaces:** Produces `export_dets6(model: rfdetr.RFDETRNano, out: Path) -> Path` and the command `python training/export.py CHECKPOINT OUT.onnx`.

- [ ] Create the environment: `uv venv --python 3.12`, then `uv pip install "rfdetr[train,onnx]==1.14.1" --torch-backend=auto`. Expected: `torch.cuda.is_available()` is `True`.
- [ ] Lock it into `training/requirements.txt`.
- [ ] Read the 1.14.1 export source, then write a `torch.nn.Module` around the network that does the ImageNet normalization, sigmoid, best class per query and `cxcywh` to `xyxy`.
- [ ] Export the COCO-weight model and run it in `cv2.dnn` and PyTorch on 5 road photos. Expected: scores and boxes within `1e-3`.
- [ ] If `cv2.dnn` cannot load it, try `dynamo=False` and opset 17. If it still fails, stop and ask: adding onnxruntime is a new runtime dependency.
- [ ] Commit.

### Task 2: Fixed split and a fair baseline

**Files:** Create `benchmarks/rdd_india.py`, `tests/test_rdd_india.py`, `training/prepare.py`. Modify `benchmarks/camera_benchmark.py`, `tests/test_camera_benchmark.py`, `benchmarks/camera.md`.

**Interfaces:**
- `download_india(folder: Path) -> list[tuple[Path, Path]]` (image, XML), all 7,144.
- `labelled_damage(xml: Path) -> list[tuple[int, tuple[float, float, float, float]]]` (class id, box) and `labelled_potholes(xml: Path)` (class 0 boxes), moved from the benchmark, clipped to the image, zero-area boxes dropped.
- `split_groups(images: list[Path]) -> dict[str, str]` (file name to `"train"`, `"valid"` or `"test"`): 70/10/20, deterministic from the file name, near-duplicates together.
- `python training/prepare.py DATA` writes `train/`, `valid/`, `test/`, each with `_annotations.coco.json` with the four categories. Images without damage stay in, with no annotations.

- [ ] Failing tests: the same name always lands in the same split; two copies of one image (one slightly brightened) land together; an out-of-bounds box is clipped and an inverted one dropped; the COCO file lists an image with no damage; each D-code maps to its class id and other codes are ignored.
- [ ] Implement. Group by correlation of 32x32 grey thumbnails of 0.975 or more (0.95 chained 998 unrelated images); look at 20 grouped pairs and adjust the threshold if they are not duplicates.
- [ ] Run the tests. Expected: all pass.
- [ ] Change the benchmark to score the `test` split, rerun it on the current model, and put the new baseline in `benchmarks/camera.md` with the image and box counts.
- [ ] Commit.

### Task 3: Train

**Files:** Create `training/train.py`. Modify `training/README.md`.

**Interfaces:** `python training/train.py DATA OUT [--epochs N]` writes checkpoints to `OUT` and uses `train` and `valid` only.

- [ ] Run one epoch with `batch_size="auto"`, `seed=42`. Record the epoch time and peak GPU memory, and tell PSP how long the full run will take.
- [ ] Full run: 50 epochs with early stopping. Keep the laptop plugged in; continue from `last.ckpt` with `resume` if it stops.
- [ ] Expected: validation AP50 well above the baseline. If it stays below 0.2 after 10 epochs, stop and check the boxes by drawing them before changing any setting.
- [ ] Commit the script and settings.

### Task 4: Judge it once

**Files:** Modify `benchmarks/camera_benchmark.py` (add `--model PATH` and `--split valid|test`), `benchmarks/camera.md`.

- [ ] Export the best checkpoint with Task 1's script and check parity again.
- [ ] Pick the threshold on `valid`: the highest recall with precision at least 0.50.
- [ ] Score `test` once at that threshold. Record precision, recall, AP50, speed and the baseline side by side. Add AP50 for each crack class, with its box count; they have no pass mark.
- [ ] Draw 20 test images with labels and detections, look at them, and write down what it misses.
- [ ] Compare with the success bar. If missed, report to PSP with options (more data from Japan and Czech D40, a larger input size, RF-DETR Small) and stop.
- [ ] Commit.

### Task 5: Ship it (only if the bar is met and PSP approves publishing)

**Files:** Modify `vehicaldiag/camera.py` (`MODELS`, `POTHOLE_SCORE`), `tests/test_camera.py`, `README.md`, `benchmarks/camera.md`.

- [ ] Ask PSP to approve publishing the ONNX file as a GitHub release asset, licensed Apache-2.0, with attribution to RF-DETR (Roboflow) and RDD2022 (Arya et al.; figshare says CC BY 4.0, the authors' GitHub says CC BY-SA 4.0).
- [ ] Failing test: `POTHOLE_SCORE` equals the chosen threshold.
- [ ] Failing test: `detect_potholes` drops rows whose class is not `0`; make it pass.
- [ ] Point `MODELS` at the release asset with its SHA-256; replace the accuracy warning in the README with the measured numbers.
- [ ] Run all tests and one end-to-end run from an empty model folder. Expected: it downloads, passes the hash check and writes evidence.
- [ ] Commit and push to PR #53.

## Not covered

Sign placement and road width (separate design), night and rain data, collecting your own labelled footage, severity from the image, the browser demo.
