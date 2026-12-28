# ABOUTME: Checks the detection scoring used by the camera benchmark.
# ABOUTME: Hand-made boxes with known precision, recall and average precision.
import runpy
from pathlib import Path

import pytest

pytest.importorskip("cv2")

_benchmark = runpy.run_path(str(Path(__file__).parents[1] / "benchmarks" / "camera_benchmark.py"))
score = _benchmark["score"]


def test_precision_recall_and_ap50_count_each_labelled_box_once():
    truth = [[(0, 0, 10, 10), (50, 50, 60, 60)], []]
    found = [[(0.9, (0, 0, 10, 10)), (0.8, (0, 0, 10, 10))], [(0.6, (5, 5, 9, 9))]]
    result = score(found, truth, threshold=0.7)
    assert (result["precision"], result["recall"]) == (0.5, 0.5)
    assert result["ap50"] == pytest.approx(0.5)


def test_a_box_that_overlaps_less_than_half_is_a_miss():
    result = score([[(0.9, (0, 0, 10, 4))]], [[(0, 0, 10, 10)]], threshold=0.45)
    assert (result["precision"], result["recall"], result["ap50"]) == (0.0, 0.0, 0.0)
