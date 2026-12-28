# ABOUTME: Checks how RDD2022 India labels are read and how the images are split.
# ABOUTME: Uses small made-up XML files and images, no download.
import json

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")

import prepare  # noqa: E402
import rdd_india  # noqa: E402


def annotation(path, *objects, width=100, height=80):
    boxes = "".join(
        f"<object><name>{name}</name><bndbox><xmin>{a}</xmin><ymin>{b}</ymin>"
        f"<xmax>{c}</xmax><ymax>{d}</ymax></bndbox></object>" for name, (a, b, c, d) in objects)
    path.write_text(f"<annotation><size><width>{width}</width><height>{height}</height></size>{boxes}</annotation>",
                    encoding="utf-8")
    return path


def test_each_damage_code_maps_to_its_class_and_others_are_ignored(tmp_path):
    xml = annotation(tmp_path / "a.xml", *((code, (1, 2, 30, 40)) for code in ("D44", "D40", "D00", "D10", "D20")))
    assert [label for label, _ in rdd_india.labelled_damage(xml)] == [0, 1, 2, 3]
    assert rdd_india.labelled_potholes(xml) == [(1.0, 2.0, 30.0, 40.0)]


def test_boxes_are_clipped_to_the_image_and_empty_ones_dropped(tmp_path):
    xml = annotation(tmp_path / "a.xml", ("D40", (-5, 70, 130, 90)), ("D40", (50, 10, 40, 30)),
                     ("D40", (101, 5, 120, 20)))
    assert rdd_india.labelled_potholes(xml) == [(0.0, 70.0, 100.0, 80.0)]


def pictures(folder, count):
    rng = np.random.default_rng(0)
    paths = []
    for i in range(count):
        image = cv2.resize(rng.integers(0, 200, (8, 8), np.uint8), (64, 64))
        paths.append(folder / f"India_{i:06d}.png")
        cv2.imwrite(str(paths[-1]), image)
    return paths


def test_the_split_is_70_10_20_and_the_same_every_time(tmp_path):
    images = pictures(tmp_path, 400)
    split = rdd_india.split_groups(images)
    assert split == rdd_india.split_groups(list(reversed(images)))
    share = {part: sum(v == part for v in split.values()) / 400 for part in ("train", "valid", "test")}
    assert share["train"] == pytest.approx(0.7, abs=0.08)
    assert share["valid"] == pytest.approx(0.1, abs=0.05)
    assert share["test"] == pytest.approx(0.2, abs=0.06)


def test_near_duplicate_images_land_in_the_same_part(tmp_path):
    images = pictures(tmp_path, 40)
    copies = []
    for path in images:
        copy = tmp_path / f"copy_{path.name}"
        cv2.imwrite(str(copy), cv2.imread(str(path), 0) + 20)
        copies.append(copy)
    split = rdd_india.split_groups(images + copies)
    assert all(split[a.name] == split[b.name] for a, b in zip(images, copies))


def test_the_coco_file_lists_images_without_damage(tmp_path):
    images = pictures(tmp_path, 2)
    pairs = [(images[0], annotation(tmp_path / "0.xml", ("D20", (10, 10, 30, 50)), width=64, height=64)),
             (images[1], annotation(tmp_path / "1.xml", width=64, height=64))]
    prepare.write_coco(pairs, tmp_path / "train")
    coco = json.loads((tmp_path / "train" / "_annotations.coco.json").read_text(encoding="utf-8"))
    assert [c["id"] for c in coco["categories"]] == [0, 1, 2, 3]
    assert [i["file_name"] for i in coco["images"]] == [p.name for p in images]
    assert [(a["image_id"], a["category_id"], a["bbox"]) for a in coco["annotations"]] == [(1, 3, [10, 10, 20, 40])]
    assert all((tmp_path / "train" / p.name).is_file() for p in images)
