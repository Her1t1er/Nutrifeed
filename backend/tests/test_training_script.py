"""The training script's data loading and metrics run without TensorFlow, so they are tested here."""

import importlib.util
from pathlib import Path

import numpy as np

from app.ai.preprocessing import preprocess_bytes
from tests.conftest import image_bytes

SCRIPT = Path(__file__).resolve().parents[1] / "training" / "train_mobilenetv2.py"
spec = importlib.util.spec_from_file_location("train_mobilenetv2", SCRIPT)
train = importlib.util.module_from_spec(spec)
spec.loader.exec_module(train)

LABELS = ["ubugari", "isombe", "dodo"]


def test_single_label_metrics():
    probs = np.array([[0.7, 0.2, 0.1], [0.5, 0.3, 0.2], [0.1, 0.1, 0.8], [0.2, 0.5, 0.3]])
    y = np.array([0, 1, 2, 2])
    m = train.evaluate(probs, y, LABELS, multi_label=False, threshold=0.5)
    assert m["top1_accuracy"] == 0.5 and m["top3_accuracy"] == 1.0
    assert m["per_class"]["dodo"]["recall"] == 0.5 and m["per_class"]["ubugari"]["precision"] == 0.5


def test_multi_label_metrics():
    probs = np.array([[0.9, 0.8, 0.1], [0.2, 0.9, 0.7]])
    y = np.array([[1, 1, 0], [0, 1, 0]], dtype=np.float32)
    m = train.evaluate(probs, y, LABELS, multi_label=True, threshold=0.5)
    assert m["top1_accuracy"] == 1.0 and m["exact_match_ratio"] == 0.5


def test_reads_manifest_and_uses_api_preprocessing(tmp_path):
    (tmp_path / "train").mkdir()
    data = image_bytes(seed=3)
    (tmp_path / "train" / "a.jpg").write_bytes(data)
    (tmp_path / "train" / "b.jpg").write_bytes(data)
    (tmp_path / "manifest.csv").write_text(
        "example_id,split,labels,file,sha256,duplicate_group\n"
        "a,train,ubugari,train/a.jpg,x,g1\n"
        "b,train,ubugari|dodo,train/b.jpg,y,g2\n")
    single = train.read_examples(tmp_path, LABELS, multi_label=False)
    assert [p.name for p, _ in single["train"]] == ["a.jpg"]  # multi-food photos skipped for single-label
    multi = train.read_examples(tmp_path, LABELS, multi_label=True)
    x, y = train.encode(multi["train"], LABELS, 224, multi_label=True)
    assert y.tolist() == [[1, 0, 0], [1, 0, 1]]
    assert np.array_equal(x[0], preprocess_bytes(data, 224)[0])  # identical to inference preprocessing
