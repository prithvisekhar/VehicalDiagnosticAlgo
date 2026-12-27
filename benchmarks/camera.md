# Camera pothole benchmark

Measured 2026-12-27 with `python benchmarks/camera_benchmark.py DATA_FOLDER`.

## Accuracy

Model: `pothole_rfdetr_nano_v4_r1` (RF-DETR nano, Apache-2.0). Images: every 4th annotated India image in an [XML copy of RDD2022](https://huggingface.co/datasets/FelipeS09/urmind-rdd2022) (CC BY 4.0): 1,786 images, 369 with potholes, 754 boxes labelled D40. A detection counts when it overlaps a labelled box by at least 50%.

| Score threshold | Precision | Recall |
|---|---|---|
| 0.20 | 0.18 | 0.12 |
| 0.30 | 0.23 | 0.11 |
| 0.45 (default) | 0.25 | 0.08 |
| 0.60 | 0.36 | 0.07 |

AP50: 0.06.

**This is too weak to rely on for Indian roads.** Lowering the threshold barely helps.

- The model saw one Indian box in training. Its author reports AP50 0.70 on 29 images from other countries.
- As a check on this pipeline, 80 Japanese images that contain potholes scored precision 0.79, recall 0.44, AP50 0.56. Some of them may have been in the model's training set, and leaving out pothole-free images flatters precision, so read it only as evidence that the pipeline works.
- D40 labels on Indian roads include broad, shallow surface damage, not just distinct holes.

The 4-class YOLO copy `dronefreak/RDD2022` is not usable for this: its class named "pothole" marks worn road paint in India, not D40.

## Speed

CPU only (Intel laptop, 24 threads), OpenCV 5.1.0 `cv2.dnn`, two frames sampled per second of video.

| Video | Pothole detection per frame | Face and plate search per exported frame | Processing per minute of video, no potholes | Every frame exported |
|---|---|---|---|---|
| 1280x720 | 92 ms | 0.76 s | 12 s | 103 s |
| 1920x1080 | 93 ms | 1.66 s | 12 s | 212 s |

The test videos are still images encoded as video, so decoding phone footage may cost more.

## Blurring

Unit tests check that boxed areas are destroyed and the rest is untouched. There are no labelled faces or plates here, so **the miss rate is not measured**. Looking at a sample of Indian frames:

- Some plates are found and some clearly visible ones are missed. The plate model is trained on Chinese plates.
- Shop signs and truck panels are sometimes pixelated, which is harmless.
- The plate model also fires on open sky with huge boxes; anything too large to be a plate is ignored.

Check every image before sharing it.
