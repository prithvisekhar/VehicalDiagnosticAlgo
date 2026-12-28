# ABOUTME: Builds the train, valid and test folders in COCO format from RDD2022 India.
# ABOUTME: Run: python training/prepare.py DATA_FOLDER
import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "benchmarks"))

import rdd_india  # noqa: E402


def write_coco(pairs, folder):
    """Copies the images of [(image, xml)] into `folder` and writes _annotations.coco.json."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    images, annotations = [], []
    for number, (image, xml) in enumerate(pairs, 1):
        root = rdd_india.ElementTree.parse(xml).getroot()
        shutil.copyfile(image, folder / Path(image).name)
        images.append({"id": number, "file_name": Path(image).name,
                       "width": int(float(root.findtext("size/width"))),
                       "height": int(float(root.findtext("size/height")))})
        for label, (x1, y1, x2, y2) in rdd_india.labelled_damage(xml):
            annotations.append({"id": len(annotations) + 1, "image_id": number, "category_id": label,
                                "bbox": [x1, y1, x2 - x1, y2 - y1], "area": (x2 - x1) * (y2 - y1),
                                "iscrowd": 0})
    categories = [{"id": i, "name": name, "supercategory": "damage"} for i, name in enumerate(rdd_india.CLASSES)]
    (folder / "_annotations.coco.json").write_text(
        json.dumps({"images": images, "annotations": annotations, "categories": categories}), encoding="utf-8")
    return len(images), annotations


def main(argv=None):
    parser = argparse.ArgumentParser(description="Prepare RDD2022 India for training.")
    parser.add_argument("data", type=Path, help="folder for the download and the COCO folders")
    args = parser.parse_args(argv)
    pairs = rdd_india.download_india(args.data / "raw")
    split = rdd_india.split_groups([image for image, _ in pairs])
    for part in ("train", "valid", "test"):
        count, annotations = write_coco([p for p in pairs if split[p[0].name] == part], args.data / "coco" / part)
        boxes = {name: sum(a["category_id"] == i for a in annotations) for i, name in enumerate(rdd_india.CLASSES)}
        print(f"{part}: {count} images, {boxes}")


if __name__ == "__main__":
    main()
