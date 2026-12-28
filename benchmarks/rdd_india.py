# ABOUTME: Downloads the RDD2022 India images, reads their damage boxes and splits them.
# ABOUTME: Shared by the camera benchmark and the training scripts, so both use one fixed split.
import hashlib
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from xml.etree import ElementTree

import cv2
import numpy as np

# CC BY 4.0 copy of RDD2022 that keeps the original Pascal VOC damage codes. It holds 7144 of
# the 7706 annotated India images.
REPO = "datasets/FelipeS09/urmind-rdd2022"
REVISION = "d9f37c430d051ea0f217e79a6588e969ef014f95"
INDIA = "data/RDD2022/India/train/"
# Class ids are the position here. Potholes are 0, the only id the current detector emits.
CLASSES = ("pothole", "longitudinal crack", "transverse crack", "alligator crack")
CODES = {"D40": 0, "D00": 1, "D10": 2, "D20": 3}
NEAR_DUPLICATE = 0.975  # correlation of grey thumbnails; lower values chain unrelated road views


def _download(name, folder):
    path = folder / name
    if path.exists():
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    url = f"https://huggingface.co/{REPO}/resolve/{REVISION}/{name}"
    for attempt in range(12):
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                data = response.read()
            break
        except OSError:
            if attempt == 11:
                raise
            time.sleep(30)
    part = path.with_name(path.name + ".part")
    part.write_bytes(data)
    part.replace(path)
    return path


def download_india(folder):
    """[(image, xml)] for every annotated India image, downloading what is missing."""
    folder = Path(folder)
    with urllib.request.urlopen(f"https://huggingface.co/api/{REPO}/revision/{REVISION}", timeout=60) as r:
        names = [entry["rfilename"] for entry in json.load(r)["siblings"]]
    images = sorted(n for n in names if n.startswith(INDIA + "images/") and n.endswith(".jpg"))
    root = folder.resolve()
    for name in images:  # the names come from the server
        if not (folder / name).resolve().is_relative_to(root):
            raise ValueError(f"unsafe file name: {name}")
    labels = [n.replace("/images/", "/annotations/xmls/").removesuffix(".jpg") + ".xml" for n in images]
    with ThreadPoolExecutor(8) as pool:
        files = list(pool.map(lambda n: _download(n, folder), images + labels))
    return list(zip(files[:len(images)], files[len(images):]))


def labelled_damage(xml):
    """[(class id, (x1, y1, x2, y2))] clipped to the image; other codes and empty boxes are dropped."""
    root = ElementTree.parse(xml).getroot()
    width, height = float(root.findtext("size/width")), float(root.findtext("size/height"))
    damage = []
    for item in root.iter("object"):
        label = CODES.get(item.findtext("name"))
        if label is None:
            continue
        x1, y1, x2, y2 = (float(item.findtext(f"bndbox/{side}")) for side in ("xmin", "ymin", "xmax", "ymax"))
        box = (max(x1, 0.0), max(y1, 0.0), min(x2, width), min(y2, height))
        if box[2] > box[0] and box[3] > box[1]:
            damage.append((label, box))
    return damage


def labelled_potholes(xml):
    return [box for label, box in labelled_damage(xml) if label == 0]


def _thumbnail(path):
    grey = cv2.resize(cv2.imread(str(path), cv2.IMREAD_GRAYSCALE), (32, 32), interpolation=cv2.INTER_AREA)
    values = grey.astype(np.float32).ravel()
    values -= values.mean()
    return values / max(float(np.linalg.norm(values)), 1e-6)


def split_groups(images):
    """{file name: "train", "valid" or "test"}, 70/10/20, with near-duplicates kept together."""
    images = sorted(images, key=lambda p: Path(p).name)
    with ThreadPoolExecutor(8) as pool:
        thumbnails = np.stack(list(pool.map(_thumbnail, images)))
    parent = list(range(len(images)))

    def first(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for start in range(0, len(images), 1000):
        similar = thumbnails[start:start + 1000] @ thumbnails.T
        for i, j in zip(*np.nonzero(similar >= NEAR_DUPLICATE)):
            a, b = first(start + int(i)), first(int(j))
            parent[max(a, b)] = min(a, b)
    split = {}
    for i, path in enumerate(images):
        # a group is named after its first file, so the part depends only on file names
        bucket = int(hashlib.sha256(Path(images[first(i)]).name.encode()).hexdigest(), 16) % 10
        split[Path(path).name] = "test" if bucket < 2 else "valid" if bucket == 2 else "train"
    return split
