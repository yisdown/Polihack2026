import csv

import numpy as np

from scripts.benchmark_vision import load_labels, orient_frame, prepare


def test_portrait_video_orientation_and_proportional_jpeg():
    image = np.zeros((1080, 1920, 3), dtype=np.uint8)
    image[0, 0] = (0, 0, 255)
    portrait = orient_frame(image, 90)
    assert portrait.shape[:2] == (1920, 1080)
    assert tuple(portrait[0, -1]) == (0, 0, 255)
    decoded, jpeg_bytes = prepare(portrait, 640, 960, .82)
    assert decoded.shape[:2] == (960, 540)
    assert 0 < jpeg_bytes < 1_500_000


def test_label_csv_uses_normalized_boxes_and_explicit_empty_frames(tmp_path):
    path = tmp_path / "labels.csv"
    with path.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow(("source", "frame_index", "x1", "y1", "x2", "y2"))
        writer.writerow(("clip.MOV", 0, .1, .2, .3, .4))
        writer.writerow(("clip.MOV", 8, "", "", "", "",))
    labels = load_labels(path)
    assert labels[("clip.MOV", 0)] == (.1, .2, .3, .4)
    assert labels[("clip.MOV", 8)] is None
