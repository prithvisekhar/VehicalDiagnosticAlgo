# ABOUTME: Measures pothole detection accuracy on the RDD2022 India test split and speed per stage.
# ABOUTME: Run: python benchmarks/camera_benchmark.py DATA_FOLDER  (downloads about 7100 images).
import argparse
import json
import platform
import statistics
import sys
import tempfile
import time
from pathlib import Path

import cv2
import numpy as np

from vehicaldiag import camera

sys.path.insert(0, str(Path(__file__).resolve().parent))

import rdd_india  # noqa: E402


def _overlap(a, b):
    width = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    height = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    both = width * height
    either = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - both
    return both / either if either else 0.0


def score(found, truth, threshold):
    """Precision and recall at `threshold`, and AP at 50% overlap over every detection.

    `found` is one [(score, box)] list per image and `truth` one [box] list per image.
    """
    ranked = sorted(((s, i, box) for i, image in enumerate(found) for s, box in image), reverse=True)
    unmatched = [list(boxes) for boxes in truth]
    hits, scores = [], []
    for s, i, box in ranked:
        best = max(unmatched[i], key=lambda t: _overlap(box, t), default=None)
        hit = best is not None and _overlap(box, best) >= 0.5
        if hit:
            unmatched[i].remove(best)
        hits.append(hit)
        scores.append(s)
    total = sum(len(boxes) for boxes in truth)
    true_positives = np.cumsum(hits)
    precision = true_positives / np.arange(1, len(hits) + 1)
    recall = true_positives / max(total, 1)
    envelope = np.maximum.accumulate(precision[::-1])[::-1]
    ap = float(np.sum(np.diff(recall, prepend=0.0) * envelope))
    count = sum(s >= threshold for s in scores)
    correct = sum(hits[:count])
    return {"threshold": threshold, "precision": float(correct / count) if count else 0.0,
            "recall": float(correct / total) if total else 0.0, "ap50": ap}


def _milliseconds(function, frames):
    function(frames[0])  # the first call also builds the network
    times = []
    for frame in frames:
        start = time.perf_counter()
        function(frame)
        times.append((time.perf_counter() - start) * 1000)
    return round(statistics.median(times), 1)


def speed(net, find_private, frames):
    result = {}
    for width, height in ((1280, 720), (1920, 1080)):
        sized = [cv2.resize(f, (width, height)) for f in frames]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "ride.mp4"
            writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), 30, (width, height))
            for i in range(300):
                writer.write(sized[i // 30 % len(sized)])
            writer.release()
            start = time.perf_counter()
            for _ in camera.sample_frames(path):
                pass  # only the decoding time matters
            decode = (time.perf_counter() - start) / 10 * 1000
        potholes = _milliseconds(lambda f: camera.detect_potholes(net, f), sized)
        private = _milliseconds(find_private, sized)
        result[f"{width}x{height}"] = {
            "pothole_ms_per_frame": potholes,
            "blur_search_ms_per_exported_frame": private,
            "decode_ms_per_video_second": round(decode, 1),
            # two sampled frames a second; blur search only runs on frames with a pothole
            "processing_seconds_per_video_minute_no_potholes": round((decode + 2 * potholes) * 60 / 1000, 1),
            "processing_seconds_per_video_minute_all_potholes":
                round((decode + 2 * (potholes + private)) * 60 / 1000, 1),
        }
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description="Benchmark the camera pothole detector.")
    parser.add_argument("data", type=Path, help="folder for the downloaded images")
    parser.add_argument("--models", type=Path, default=Path.home() / ".cache" / "vehicaldiag")
    args = parser.parse_args(argv)
    pairs = rdd_india.download_india(args.data)
    split = rdd_india.split_groups([image for image, _ in pairs])
    images, labels = zip(*(p for p in pairs if split[p[0].name] == "test"))
    pothole_path = camera.fetch_models(args.models)["pothole_rfdetr_nano_v4_r1.onnx"]
    net = cv2.dnn.readNetFromONNX(str(pothole_path))
    _, find_private = camera.load_detectors(args.models)
    found, truth, sample = [], [], []
    for image, label in zip(images, labels):
        frame = cv2.imread(str(image))
        found.append(camera.detect_potholes(net, frame, threshold=0.01))
        truth.append(rdd_india.labelled_potholes(label))
        if truth[-1] and len(sample) < 20:
            sample.append(frame)
    print(json.dumps({
        "images": len(images),
        "images_with_potholes": sum(map(bool, truth)),
        "labelled_potholes": sum(map(len, truth)),
        "accuracy": [score(found, truth, t) for t in (0.2, 0.3, camera.POTHOLE_SCORE, 0.6)],
        "speed": speed(net, find_private, sample),
        "machine": f"{platform.processor()}, OpenCV {cv2.__version__}, CPU only",
    }, indent=2))


if __name__ == "__main__":
    main()
