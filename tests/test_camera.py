import hashlib
import json

import numpy as np
import pandas as pd
import pytest

cv2 = pytest.importorskip("cv2")

from vehicaldiag import camera  # noqa: E402


def video(path, frames=20, fps=10, size=(64, 48)):
    writer = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"MJPG"), fps, size)
    for i in range(frames):
        writer.write(np.full((size[1], size[0], 3), i * 10 % 256, np.uint8))
    writer.release()
    return path


class Net:
    """Stands in for a cv2.dnn net: returns fixed outputs and remembers the input."""

    def __init__(self, *outputs):
        self.outputs = outputs

    def setInput(self, blob):
        self.blob = blob

    def forward(self, names=None):
        return [o[None] if o.ndim == 2 else o for o in self.outputs][0] if names is None else list(self.outputs)


def test_frames_are_sampled_in_memory_at_the_asked_interval(tmp_path):
    got = list(camera.sample_frames(video(tmp_path / "a.avi"), every=0.5))
    assert [round(t, 1) for t, _ in got] == [0.0, 0.5, 1.0, 1.5]
    assert [int(round(f.mean() / 10)) for _, f in got] == [0, 5, 10, 15]
    assert list(tmp_path.iterdir()) == [tmp_path / "a.avi"]


def test_an_unreadable_video_is_an_error(tmp_path):
    with pytest.raises(ValueError, match="video"):
        list(camera.sample_frames(tmp_path / "missing.mp4"))


def test_pothole_boxes_are_scaled_to_the_frame_and_thresholded():
    rows = np.array([[0.25, 0.5, 0.5, 1.0, 0.9, 0], [0.0, 0.0, 0.1, 0.1, 0.2, 0]], np.float32)
    net = Net(rows)
    found = camera.detect_potholes(net, np.full((100, 200, 3), (255, 0, 0), np.uint8))
    assert [(round(s, 2), box) for s, box in found] == [(0.9, (50, 50, 100, 100))]
    # RGB, raw 0-255, stretched to 384 x 384
    assert net.blob.shape == (1, 3, 384, 384)
    assert net.blob[0, :, 0, 0].tolist() == [0, 0, 255]


def test_a_jolt_matches_a_pothole_seen_shortly_before_it():
    # video starts 10 s into the log
    got = camera.match_jolts([15.0, 30.0], [1.0, 4.8, 5.3, 6.0], offset=10.0)
    assert got == [[0, 1, 2], []]


def test_pixelate_destroys_detail_inside_the_box_only():
    frame = np.random.default_rng(0).integers(0, 256, (100, 100, 3), np.uint8)
    out = camera.pixelate(frame, [(40, 40, 60, 60)], pad=0.0)
    assert len(np.unique(out[40:60, 40:60].reshape(-1, 3), axis=0)) <= 16
    mask = np.ones((100, 100), bool)
    mask[40:60, 40:60] = False
    assert np.array_equal(out[mask], frame[mask])
    assert not np.array_equal(out, frame)


def test_pixelate_pads_and_clips_to_the_frame():
    frame = np.random.default_rng(0).integers(0, 256, (50, 50, 3), np.uint8)
    out = camera.pixelate(frame, [(-10, -10, 10, 10), (100, 100, 120, 120)], pad=0.2)
    assert not np.array_equal(out[10:14, 0:10], frame[10:14, 0:10])
    assert np.array_equal(out[20:, 20:], frame[20:, 20:])


def test_a_confident_plate_prior_decodes_to_its_box():
    loc, conf, iou = np.zeros((4385, 14), np.float32), np.zeros((4385, 2), np.float32), np.zeros((4385, 1), np.float32)
    conf[0, 1] = iou[0, 0] = 1.0
    for column, corner in ((4, (-1, -1)), (6, (1, -1)), (10, (1, 1)), (12, (-1, 1))):
        loc[0, column:column + 2] = np.array(corner) * 5.0  # half the prior size once scaled by 0.1
    plates = camera.find_plates(Net(loc, conf, iou), np.zeros((240, 320, 3), np.uint8))
    assert (-1, -1, 9, 9) in plates  # prior 0 is 10 px square, centred at (4, 4)


def test_a_large_frame_is_searched_for_plates_in_tiles():
    seen = []

    class Counting(Net):
        def setInput(self, blob):
            seen.append(blob.shape)

    empty = [np.zeros((4385, n), np.float32) for n in (14, 2, 1)]
    camera.find_plates(Counting(*empty), np.zeros((720, 1280, 3), np.uint8))
    assert set(seen) == {(1, 3, 240, 320)}
    assert len(seen) > 16


def test_only_blurred_frames_reach_the_disk(tmp_path):
    out = tmp_path / "out"
    camera.run(video(tmp_path / "a.avi"), out,
               find_potholes=lambda f: [(0.9, (0, 0, 8, 8))] if f.mean() > 140 else [],
               find_private=lambda f: [(0, 0, 64, 48)])
    evidence = json.loads((out / "evidence.json").read_text(encoding="utf-8"))
    assert [s["seconds_into_video"] for s in evidence["sightings"]] == [1.5]
    assert sorted(p.name for p in out.iterdir()) == ["000001.50.jpg", "evidence.json"]


def ride_log(bumps, seconds=40):
    t = np.arange(0, seconds, 0.01)
    az = np.full(len(t), 9.81)
    for at in bumps:
        az[int(at * 100):int(at * 100) + 4] += 30
    log = pd.DataFrame({"t": t, "ax": 0.0, "ay": 0.0, "az": az, "lat": np.nan, "lon": np.nan})
    log.loc[log["t"] < 10, ["lat", "lon"]] = [12.9, 77.6]
    return log


def test_with_a_log_only_frames_matched_to_a_jolt_are_saved(tmp_path):
    out = tmp_path / "out"
    camera.run(video(tmp_path / "a.avi", frames=100), out, log=ride_log([5.0, 30.0]), every=1.0,
               find_potholes=lambda f: [(0.9, (0, 0, 8, 8))], find_private=lambda f: [])
    evidence = json.loads((out / "evidence.json").read_text(encoding="utf-8"))
    first, second = evidence["jolts"]
    assert first["images"] == [f"00000{n}.00.jpg" for n in (1, 2, 3, 4, 5)]
    assert second["images"] == []
    assert (first["lat"], first["lon"]) == (12.9, 77.6)
    assert (second["lat"], second["lon"]) == (None, None)
    assert sorted(p.name for p in out.glob("*.jpg")) == first["images"]


def test_run_will_not_write_into_a_folder_that_has_files(tmp_path):
    (tmp_path / "keep.txt").write_text("x")
    ride = video(tmp_path / "a.avi")
    with pytest.raises(ValueError, match="empty"):
        camera.run(ride, tmp_path, find_potholes=lambda f: [], find_private=lambda f: [])


def test_a_model_with_the_wrong_hash_is_rejected_and_not_kept(tmp_path, monkeypatch):
    source = tmp_path / "source.onnx"
    source.write_bytes(b"not the model")
    monkeypatch.setattr(camera, "MODELS", {"m.onnx": (source.as_uri(), "0" * 64)})
    with pytest.raises(ValueError, match="hash"):
        camera.fetch_models(tmp_path / "models")
    assert list((tmp_path / "models").iterdir()) == []
    good = hashlib.sha256(source.read_bytes()).hexdigest()
    monkeypatch.setattr(camera, "MODELS", {"m.onnx": (source.as_uri(), good)})
    assert camera.fetch_models(tmp_path / "models")["m.onnx"].read_bytes() == b"not the model"


def test_a_detection_too_large_to_be_a_plate_is_ignored():
    loc, conf, iou = np.zeros((4385, 14), np.float32), np.zeros((4385, 2), np.float32), np.zeros((4385, 1), np.float32)
    conf[0, 1] = iou[0, 0] = 1.0
    for column, corner in ((4, (-1, -1)), (6, (1, -1)), (10, (1, 1)), (12, (-1, 1))):
        loc[0, column:column + 2] = np.array(corner) * 100.0  # 200 px square, from a 320 x 240 input
    assert camera.find_plates(Net(loc, conf, iou), np.zeros((240, 320, 3), np.uint8)) == []


def test_small_plates_are_also_searched_for_in_an_enlarged_frame():
    loc, conf, iou = np.zeros((4385, 14), np.float32), np.zeros((4385, 2), np.float32), np.zeros((4385, 1), np.float32)
    conf[0, 1] = iou[0, 0] = 1.0
    for column, corner in ((4, (-1, -1)), (6, (1, -1)), (10, (1, 1)), (12, (-1, 1))):
        loc[0, column:column + 2] = np.array(corner) * 5.0
    plates = camera.find_plates(Net(loc, conf, iou), np.zeros((240, 320, 3), np.uint8))
    # a hit in the doubled frame comes back at half size in frame pixels
    assert any(x2 - x1 <= 5 for x1, _, x2, _ in plates)


def one_small_box():
    loc, conf, iou = np.zeros((4385, 14), np.float32), np.zeros((4385, 2), np.float32), np.zeros((4385, 1), np.float32)
    conf[0, 1] = iou[0, 0] = 1.0
    for column, corner in ((4, (-1, -1)), (6, (1, -1)), (10, (1, 1)), (12, (-1, 1))):
        loc[0, column:column + 2] = np.array(corner) * 5.0
    return Net(loc, conf, iou)


@pytest.mark.parametrize("size", [(1080, 1920), (3840, 2160)])
def test_close_plates_are_searched_for_in_shrunken_frames(size):
    plates = camera.find_plates(one_small_box(), np.zeros((size[1], size[0], 3), np.uint8))
    # the 10 px hit covers 80 px or more of the frame when the frame was shrunk eightfold
    assert any(x2 - x1 >= 80 for x1, _, x2, _ in plates)


def test_a_video_that_ends_early_is_reported(tmp_path):
    whole = video(tmp_path / "a.avi", frames=100, size=(320, 240)).read_bytes()
    short = tmp_path / "short.avi"
    short.write_bytes(whole[:len(whole) // 3])
    with pytest.warns(UserWarning, match="ended early"):
        list(camera.sample_frames(short))


def test_evidence_counts_the_jolts_the_video_covers(tmp_path):
    for offset, during in ((0.0, 1), (500.0, 0)):
        evidence = camera.run(video(tmp_path / "a.avi", frames=100), tmp_path / str(during), log=ride_log([5.0]),
                              offset=offset, find_potholes=lambda f: [], find_private=lambda f: [])
        assert evidence["jolts_during_video"] == during


def test_every_saved_image_belongs_to_a_jolt(tmp_path):
    log = ride_log([5.0])
    jolt = camera.detect_jolts(log)["t"][0]
    # the frame at 0.0333 s is just inside the window before rounding and just outside after
    evidence = camera.run(video(tmp_path / "a.avi", fps=30), tmp_path / "out", log=log, every=1 / 30,
                          offset=jolt - 4.032, find_potholes=lambda f: [(0.9, (0, 0, 8, 8))],
                          find_private=lambda f: [])
    assert {s["image"] for s in evidence["sightings"]} == set(evidence["jolts"][0]["images"])


def test_a_file_as_output_is_rejected_before_any_download(tmp_path):
    (tmp_path / "out").write_text("x")
    arguments = [str(video(tmp_path / "a.avi")), "-o", str(tmp_path / "out"), "--models", str(tmp_path / "models")]
    with pytest.raises(SystemExit):
        camera.main(arguments)
    assert not (tmp_path / "models").exists()


def test_frames_are_on_disk_before_the_video_is_finished(tmp_path):
    out = tmp_path / "out"
    saved = []

    def find_potholes(frame):
        saved.append(len(list(out.glob("*.jpg"))))
        return [(0.9, (0, 0, 8, 8))]

    camera.run(video(tmp_path / "a.avi"), out, find_potholes=find_potholes, find_private=lambda f: [])
    assert saved == [0, 1, 2, 3]


def test_a_large_detection_with_detail_inside_is_kept():
    net = one_small_box()
    for column, corner in ((4, (-1, -1)), (6, (1, -1)), (10, (1, 1)), (12, (-1, 1))):
        net.outputs[0][0, column:column + 2] = np.array(corner) * 100.0
    frame = np.zeros((240, 320, 3), np.uint8)
    frame[:, ::12] = 255  # lettering-like edges
    assert any(x2 - x1 >= 200 for x1, _, x2, _ in camera.find_plates(net, frame))
