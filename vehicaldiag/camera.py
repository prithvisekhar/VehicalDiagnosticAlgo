# ABOUTME: Finds potholes in a ride video, blurs faces and number plates, and ties frames to jolts.
# ABOUTME: Runs RF-DETR and YuNet ONNX models on the device with OpenCV; needs the camera extra.
import argparse
import hashlib
import json
import math
import os
import urllib.request
import warnings
from itertools import product
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

from vehicaldiag.jolts import detect_jolts

_POTHOLE = "https://huggingface.co/infra-intelligence/pothole-rfdetr-nano/resolve/c4f5c3345dce248c8cc6abd655258f670debbdc1/"
_ZOO = "https://media.githubusercontent.com/media/opencv/opencv_zoo/48b10fa505aeb51fbd127fc60a5c660040e823b7/models/"
MODELS = {
    "pothole_rfdetr_nano_v4_r1.onnx": (  # Apache-2.0
        _POTHOLE + "pothole_rfdetr_nano_v4_r1.onnx",
        "41059ced7b6b58d7308d2d216e18f9ae56d9138f1623f711634d0266c0edbd02"),
    "face_detection_yunet_2023mar.onnx": (  # MIT
        _ZOO + "face_detection_yunet/face_detection_yunet_2023mar.onnx",
        "8f2383e4dd3cfbb4553ea8718107fc0423210dc964f9f4280604804ed2552fa4"),
    "license_plate_detection_lpd_yunet_2023mar.onnx": (  # Apache-2.0
        _ZOO + "license_plate_detection_yunet/license_plate_detection_lpd_yunet_2023mar.onnx",
        "6d4978a7b6d25514d5e24811b82bfb511d166bdd8ca3b03aa63c1623d4d039c7"),
}
POTHOLE_SCORE = 0.45  # the model's operating threshold
# Private detail: blurring too much is cheap, so these sit below the usual thresholds.
FACE_SCORE = 0.6
PLATE_SCORE = 0.5
PLATE_INPUT = (320, 240)


def _sha256(path):
    with open(path, "rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def fetch_models(folder):
    """Paths to the models, downloading any that are missing. Every file must match its hash."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name, (url, digest) in MODELS.items():
        path = folder / name
        if not path.exists():
            print(f"downloading {name}")
            part = folder / (name + ".part")
            try:
                urllib.request.urlretrieve(url, part)
                if _sha256(part) != digest:
                    raise ValueError(f"{name}: downloaded file does not match its hash")
                os.replace(part, path)
            finally:
                part.unlink(missing_ok=True)
        elif _sha256(path) != digest:
            raise ValueError(f"{path} does not match its hash; move it away to download it again")
        paths[name] = path
    return paths


def sample_frames(path, every=0.5):
    """(seconds into the video, frame) once per interval, without writing anything."""
    capture = cv2.VideoCapture(str(path)) if Path(path).is_file() else None
    if capture is None or not capture.isOpened():
        raise ValueError(f"cannot open video: {path}")
    try:
        fps = capture.get(cv2.CAP_PROP_FPS) or 30.0
        index, due = 0, 0.0
        while capture.grab():
            # phone video can have a variable frame rate, so prefer the frame's own time
            t = capture.get(cv2.CAP_PROP_POS_MSEC) / 1000 or index / fps
            index += 1
            if t + 0.5 / fps < due:
                continue
            ok, frame = capture.retrieve()
            if ok:
                yield t, frame
                due = max(due + every, t + every / 2)
        expected = capture.get(cv2.CAP_PROP_FRAME_COUNT)  # an estimate, so allow some slack
        if index < 0.95 * expected - 1:
            warnings.warn(f"the video ended early, after {index} of about {int(expected)} frames; "
                          "it may be damaged", stacklevel=2)
    finally:
        capture.release()


def detect_potholes(net, frame, threshold=POTHOLE_SCORE):
    """[(score, (x1, y1, x2, y2))] in frame pixels."""
    height, width = frame.shape[:2]
    net.setInput(cv2.dnn.blobFromImage(frame, size=(384, 384), swapRB=True))
    rows = net.forward().reshape(-1, 6)
    scale = np.array([width, height, width, height])
    return [(float(row[4]), tuple(int(v) for v in np.rint(row[:4] * scale)))
            for row in rows if row[4] >= threshold]


def find_faces(detector, frame):
    detector.setInputSize((frame.shape[1], frame.shape[0]))
    faces = detector.detect(frame)[1]
    if faces is None:
        return []
    return [(int(x), int(y), int(x + w), int(y + h)) for x, y, w, h in faces[:, :4]]


def _plate_priors():
    """Anchor boxes (centre x, centre y, width, height) in pixels of a PLATE_INPUT image."""
    width, height = PLATE_INPUT
    priors = []
    levels = [(8, (10, 16, 24)), (16, (32, 48)), (32, (64, 96)), (64, (128, 192, 256))]
    rows, columns = (height + 1) // 2 // 2, (width + 1) // 2 // 2
    for step, sizes in levels:
        rows, columns = rows // 2, columns // 2
        for i, j, size in product(range(rows), range(columns), sizes):
            priors.append(((j + 0.5) * step, (i + 0.5) * step, size, size))
    return np.array(priors, np.float32)


_PRIORS = _plate_priors()


def _detailed(region):
    """Whether a region has sharp edges, as lettering does and open sky does not."""
    if region.size == 0:
        return False
    grey = cv2.resize(cv2.cvtColor(region, cv2.COLOR_BGR2GRAY), (64, 32), interpolation=cv2.INTER_AREA)
    return float((np.abs(np.diff(grey.astype(float), axis=1)) > 30).mean()) >= 0.05


def _plates_in(net, image):
    """Plate boxes in an image of PLATE_INPUT size."""
    net.setInput(cv2.dnn.blobFromImage(image))
    loc, conf, iou = (o.reshape(len(_PRIORS), -1) for o in net.forward(["loc", "conf", "iou"]))
    scores = np.sqrt(conf[:, 1] * np.clip(iou[:, 0], 0, 1))
    keep = scores >= PLATE_SCORE
    priors = _PRIORS[keep]
    boxes = []
    for prior, row in zip(priors, loc[keep]):
        corners = prior[:2] + row[[4, 5, 6, 7, 10, 11, 12, 13]].reshape(4, 2) * 0.1 * prior[2:]
        x1, y1 = corners.min(axis=0)
        x2, y2 = corners.max(axis=0)
        # The model draws loose boxes round close plates, and huge ones on open sky.
        small = x2 - x1 <= PLATE_INPUT[0] / 2 and y2 - y1 <= PLATE_INPUT[1] / 3
        if small or _detailed(image[max(int(y1), 0):max(int(y2), 0), max(int(x1), 0):max(int(x2), 0)]):
            boxes.append((float(x1), float(y1), float(x2), float(y2)))
    return boxes


def _starts(length, tile):
    """Tile positions covering a side, each overlapping the next by at least a quarter."""
    if length <= tile:
        return [0]
    count = math.ceil((length - tile) / (tile * 0.75)) + 1
    return [round(i * (length - tile) / (count - 1)) for i in range(count)]


def find_plates(net, frame):
    """Plate boxes, searched in tiles of the frame at several sizes.

    Doubling finds plates too small to see at native size. Halving, until the frame fits one tile,
    shows close plates to the model at sizes it can find.
    """
    tile_w, tile_h = PLATE_INPUT
    boxes, scale = [], 2.0
    while True:
        image = frame if scale == 1 else cv2.resize(frame, None, fx=scale, fy=scale)
        height, width = image.shape[:2]
        for y, x in product(_starts(height, tile_h), _starts(width, tile_w)):
            tile = image[y:y + tile_h, x:x + tile_w]
            tile = cv2.copyMakeBorder(tile, 0, tile_h - tile.shape[0], 0, tile_w - tile.shape[1],
                                      cv2.BORDER_CONSTANT)
            boxes += [((x1 + x) / scale, (y1 + y) / scale, (x2 + x) / scale, (y2 + y) / scale)
                      for x1, y1, x2, y2 in _plates_in(net, tile)]
        if scale <= 1 and width <= tile_w and height <= tile_h:
            return [tuple(round(v) for v in box) for box in boxes]
        scale /= 2


def pixelate(frame, boxes, pad=0.2):
    """A copy of the frame with each box, slightly enlarged, reduced to a few flat blocks."""
    out = frame.copy()
    height, width = frame.shape[:2]
    for x1, y1, x2, y2 in boxes:
        dx, dy = (x2 - x1) * pad, (y2 - y1) * pad
        x1, x2 = max(int(x1 - dx), 0), min(math.ceil(x2 + dx), width)
        y1, y2 = max(int(y1 - dy), 0), min(math.ceil(y2 + dy), height)
        if x2 <= x1 or y2 <= y1:
            continue
        small = cv2.resize(out[y1:y2, x1:x2], (4, 4), interpolation=cv2.INTER_AREA)
        out[y1:y2, x1:x2] = cv2.resize(small, (x2 - x1, y2 - y1), interpolation=cv2.INTER_NEAREST)
    return out


def match_jolts(jolt_times, sighting_times, offset=0.0, lead=4.0, slack=0.5):
    """For each jolt, the sightings seen up to `lead` s before it (or `slack` s after).

    Jolt times are seconds into the log, sighting times seconds into the video, and `offset`
    is when the video starts in the log.
    """
    return [[i for i, seen in enumerate(sighting_times) if -slack <= jolt - (seen + offset) <= lead]
            for jolt in jolt_times]


def _number(value):
    return None if pd.isna(value) else float(value)


def _check_output(out):
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise ValueError(f"the output must be a new or empty folder: {out}")


def run(video, out, find_potholes, find_private, log=None, offset=0.0, every=0.5):
    """Writes blurred pothole frames and evidence.json into `out`, which must be new or empty."""
    out = Path(out)
    _check_output(out)
    jolts = None if log is None else detect_jolts(log)
    sightings, last = [], 0.0
    for t, frame in sample_frames(video, every):
        last = t
        seen = round(t, 2)
        if jolts is not None and not any(match_jolts(jolts["t"], [seen], offset)):
            continue  # no jolt this frame could show, so there is nothing to look for
        potholes = find_potholes(frame)
        if not potholes:
            continue
        ok, jpeg = cv2.imencode(".jpg", pixelate(frame, find_private(frame)))
        if not ok:
            raise ValueError("could not encode a frame")
        name = f"{t:09.2f}.jpg"
        out.mkdir(parents=True, exist_ok=True)
        (out / name).write_bytes(jpeg.tobytes())
        sightings.append({"image": name, "seconds_into_video": seen,
                          "potholes": [{"score": round(s, 3), "box": list(b)} for s, b in potholes]})
    evidence = {"sightings": sightings}
    if jolts is not None:
        matches = match_jolts(jolts["t"], [s["seconds_into_video"] for s in sightings], offset)
        # a jolt the video covers has a moment in [0, last] that could have shown it
        evidence["jolts_during_video"] = sum(
            any(match_jolts([t], [min(max(t - offset, 0.0), last)], offset)) for t in jolts["t"])
        evidence["jolts"] = [
            {"seconds_into_ride": round(float(j.t), 2), "severity": j.severity, "score": int(j.score),
             "lat": _number(j.lat), "lon": _number(j.lon),
             "images": [sightings[i]["image"] for i in match]}
            for j, match in zip(jolts.itertuples(index=False), matches)]
    out.mkdir(parents=True, exist_ok=True)
    (out / "evidence.json").write_text(json.dumps(evidence), encoding="utf-8")
    return evidence


def load_detectors(folder):
    """(find_potholes, find_private) backed by the models in `folder`."""
    # loaded from memory: OpenCV cannot open model paths with non-English characters on Windows
    pothole, face, plate = (np.fromfile(path, np.uint8) for path in fetch_models(folder).values())
    pothole_net = cv2.dnn.readNetFromONNX(pothole)
    face_detector = cv2.FaceDetectorYN.create("onnx", face, np.empty(0, np.uint8), (320, 320), FACE_SCORE)
    plate_net = cv2.dnn.readNetFromONNX(plate)
    return (lambda frame: detect_potholes(pothole_net, frame),
            lambda frame: find_faces(face_detector, frame) + find_plates(plate_net, frame))


def main(argv=None):
    parser = argparse.ArgumentParser(description="Collect blurred pothole evidence from a ride video.")
    parser.add_argument("video")
    parser.add_argument("-o", "--output", required=True, help="new or empty folder to write into")
    parser.add_argument("--log", help="accelerometer CSV of the same ride, to keep only jolt frames")
    parser.add_argument("--offset", type=float, default=0.0,
                        help="seconds from the start of the log to the start of the video")
    parser.add_argument("--every", type=float, default=0.5, help="seconds between sampled frames")
    parser.add_argument("--models", default=Path.home() / ".cache" / "vehicaldiag",
                        help="folder for model files (about 112 MB, downloaded once)")
    args = parser.parse_args(argv)
    if not args.every > 0:
        parser.error("--every must be more than 0")
    try:
        _check_output(Path(args.output))
        log = None if args.log is None else pd.read_csv(args.log)
        evidence = run(args.video, args.output, *load_detectors(args.models),
                       log=log, offset=args.offset, every=args.every)
    except (ValueError, OSError, cv2.error) as error:
        parser.error(str(error))
    if "jolts" in evidence:
        total, during = len(evidence["jolts"]), evidence["jolts_during_video"]
        matched = sum(bool(jolt["images"]) for jolt in evidence["jolts"])
        print(f"{total} jolts in the log, {during} while the video was running, {matched} with a frame.")
        if total and not during:
            print("No jolt falls within the video: check --offset.")
    print(f"{len(evidence['sightings'])} frames written to {args.output}. "
          "Look at each one before sharing it: blurring can miss faces and number plates.")


if __name__ == "__main__":
    main()
