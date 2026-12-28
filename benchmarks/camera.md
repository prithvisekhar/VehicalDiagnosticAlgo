# Camera pothole benchmark

Accuracy measured 2026-12-28, speed 2026-12-27, with `python benchmarks/camera_benchmark.py DATA_FOLDER`.

## Accuracy

Model: `pothole_rfdetr_nano_v4_r1` (RF-DETR nano, Apache-2.0). Images: the test part of the fixed 70/10/20 split of the annotated India images in an [XML copy of RDD2022](https://huggingface.co/datasets/FelipeS09/urmind-rdd2022) (CC BY 4.0): 1,437 images, 297 with potholes, 591 boxes labelled D40. A detection counts when it overlaps a labelled box by at least 50%. Near-duplicate photos are kept in one part of the split (`benchmarks/rdd_india.py`).

| Score threshold | Precision | Recall |
|---|---|---|
| 0.20 | 0.14 | 0.10 |
| 0.30 | 0.18 | 0.09 |
| 0.45 (default) | 0.22 | 0.07 |
| 0.60 | 0.31 | 0.06 |

AP50: 0.055.

**This is too weak to rely on for Indian roads.** Lowering the threshold barely helps.

- The model saw one Indian box in training. Its author reports AP50 0.70 on 29 images from other countries.
- As a one-off check on this pipeline (not part of the benchmark script), 80 Japanese images that contain potholes scored precision 0.79, recall 0.44, AP50 0.56. Some of them may have been in the model's training set, and leaving out pothole-free images flatters precision, so read it only as evidence that the pipeline works.
- D40 labels on Indian roads include broad, shallow surface damage, not just distinct holes.

The 4-class YOLO copy `dronefreak/RDD2022` is not usable for this: its class named "pothole" marks worn road paint in India, not D40.

## Speed

CPU only (Intel laptop, 24 threads), OpenCV 5.1.0 `cv2.dnn`, two frames sampled per second of video.

| Video | Pothole detection per frame | Face and plate search per exported frame | Processing per minute of video, no potholes | Every frame exported |
|---|---|---|---|---|
| 1280x720 | 94 ms | 0.78 s | 12 s | 106 s |
| 1920x1080 | 88 ms | 1.76 s | 11 s | 223 s |

The test videos are still images encoded as video, so decoding phone footage may cost more.

## Blurring

Unit tests check that boxed areas are destroyed and the rest is untouched. There are no labelled faces or plates here, so **the miss rate on real plates and faces is not measured**.

- Plate check with synthetic plates 100 to 400 px wide pasted into frames of five sizes: nearly all were covered, apart from some in a 320x240 frame and one size at 1920x1080. Synthetic plates are easier than real ones.
- On real Indian frames, some clearly visible plates are still missed. The plate model is trained on Chinese plates.
- **It blurs a lot that is not a plate.** The model draws loose boxes round close plates and huge ones on scenery. A large box is kept when it has sharp detail inside, so walls, signs, trees and cloud edges often get pixelated. On 100 frames the plate search boxed 5.7% of the image on average and up to 61%. Dropping all large boxes instead leaves most close plates readable.

Check every image before sharing it.
