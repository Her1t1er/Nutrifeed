"""Train the NutriFeed food classifier (MobileNetV2 transfer learning). Run in Google Colab or on a GPU host,
NEVER inside the API.

Pipeline
--------
1. MobileNetV2 pretrained on ImageNet, original classification head removed (include_top=False).
2. New head: GlobalAveragePooling -> Dropout -> Dense(n_classes) (softmax, or sigmoid with --multi-label).
3. Train the head with the backbone frozen.
4. Fine-tune the top of the backbone (layers from --finetune-from) with a small learning rate.
5. Evaluate on the held-out TEST split (top-1, top-3, macro-F1, per class).
6. Export ``model.keras`` + ``model_config.json`` + ``evaluation.json`` for registration in the API.

Preprocessing is imported from ``app/ai/preprocessing.py`` - the exact code the API uses at inference time.

Data layouts accepted (``--data-dir``)
--------------------------------------
a) A NutriFeed dataset export (``datasets/<version>/``) or training-job package: ``manifest.csv`` with
   columns example_id, split, labels (``|``-separated food codes), file.
b) Class folders for the initial dataset: ``<data-dir>/{train,validation,test}/<food_code>/*.jpg``.

Colab example
-------------
    !pip install "tensorflow>=2.16" pillow numpy
    # upload/clone the backend folder so that app/ai/preprocessing.py is importable
    !python backend/training/train_mobilenetv2.py --data-dir /content/data --output /content/out \\
        --version mobilenetv2-2027.01.0
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np

BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

from app.ai.preprocessing import PREPROCESSING_ID, load_rgb, preprocess_pil  # noqa: E402

SPLITS = ("train", "validation", "test")


# --- data -----------------------------------------------------------------------------------

def read_examples(data_dir: Path, labels: list[str], multi_label: bool) -> dict[str, list[tuple[Path, list[str]]]]:
    out: dict[str, list[tuple[Path, list[str]]]] = {s: [] for s in SPLITS}
    manifest = data_dir / "manifest.csv"
    if manifest.is_file():
        with manifest.open(encoding="utf-8") as fh:
            for row in csv.DictReader(fh):
                ex_labels = [lbl for lbl in row["labels"].split("|") if lbl]
                if not set(ex_labels) <= set(labels):
                    continue
                if not multi_label and len(ex_labels) != 1:
                    continue  # a single-label classifier is only trained on single-food photos
                out[row["split"]].append((data_dir / row["file"], ex_labels))
    else:
        for split in SPLITS:
            for label in labels:
                for p in sorted((data_dir / split / label).glob("*")):
                    if p.suffix.lower() in {".jpg", ".jpeg", ".png"}:
                        out[split].append((p, [label]))
    return out


def encode(examples, labels, input_size, multi_label):
    index = {lbl: i for i, lbl in enumerate(labels)}
    x = np.zeros((len(examples), input_size, input_size, 3), dtype=np.float32)
    y = np.zeros((len(examples), len(labels)), dtype=np.float32)
    for i, (path, ex_labels) in enumerate(examples):
        x[i] = preprocess_pil(load_rgb(path.read_bytes()), input_size)  # SAME function as the API
        for lbl in ex_labels:
            y[i, index[lbl]] = 1.0
    return x, (y if multi_label else y.argmax(axis=1))


# --- model ----------------------------------------------------------------------------------

def build_model(tf, n_classes: int, input_size: int, multi_label: bool, dropout: float):
    base = tf.keras.applications.MobileNetV2(input_shape=(input_size, input_size, 3), include_top=False,
                                             weights="imagenet")
    base.trainable = False
    inputs = tf.keras.Input(shape=(input_size, input_size, 3), name="image")  # already preprocessed to [-1, 1]
    x = base(inputs, training=False)  # keep BatchNorm in inference mode while fine-tuning
    x = tf.keras.layers.GlobalAveragePooling2D()(x)
    x = tf.keras.layers.Dropout(dropout)(x)
    outputs = tf.keras.layers.Dense(n_classes, activation="sigmoid" if multi_label else "softmax",
                                    name="food_probabilities")(x)
    return tf.keras.Model(inputs, outputs, name="nutrifeed_mobilenetv2"), base


def augmenter(tf):
    return tf.keras.Sequential([tf.keras.layers.RandomFlip("horizontal"), tf.keras.layers.RandomRotation(0.08),
                                tf.keras.layers.RandomZoom(0.15), tf.keras.layers.RandomTranslation(0.08, 0.08)],
                               name="augmentation")


def dataset(tf, x, y, batch, training):
    ds = tf.data.Dataset.from_tensor_slices((x, y))
    if training:
        aug = augmenter(tf)
        ds = ds.shuffle(len(x), seed=42).batch(batch).map(lambda a, b: (aug(a, training=True), b),
                                                           num_parallel_calls=tf.data.AUTOTUNE)
    else:
        ds = ds.batch(batch)
    return ds.prefetch(tf.data.AUTOTUNE)


# --- evaluation -----------------------------------------------------------------------------

def evaluate(probs: np.ndarray, y, labels: list[str], multi_label: bool, threshold: float) -> dict:
    n = len(labels)
    if multi_label:
        pred = probs >= threshold
        truth = y.astype(bool)
        exact = float((pred == truth).all(axis=1).mean())
        top1 = float(truth[np.arange(len(y)), probs.argmax(axis=1)].mean())  # top suggestion is a correct food
        top3_idx = np.argsort(-probs, axis=1)[:, :3]
        top3 = float(np.mean([truth[i, top3_idx[i]].any() for i in range(len(y))]))
        tp = (pred & truth).sum(0); fp = (pred & ~truth).sum(0); fn = (~pred & truth).sum(0)
        extra = {"exact_match_ratio": round(exact, 4)}
    else:
        order = np.argsort(-probs, axis=1)
        top1 = float((order[:, 0] == y).mean())
        top3 = float(np.mean([y[i] in order[i, :3] for i in range(len(y))]))
        pred = order[:, 0]
        tp = np.array([np.sum((pred == c) & (y == c)) for c in range(n)])
        fp = np.array([np.sum((pred == c) & (y != c)) for c in range(n)])
        fn = np.array([np.sum((pred != c) & (y == c)) for c in range(n)])
        extra = {}
    precision = np.divide(tp, tp + fp, out=np.zeros(n), where=(tp + fp) > 0)
    recall = np.divide(tp, tp + fn, out=np.zeros(n), where=(tp + fn) > 0)
    f1 = np.divide(2 * precision * recall, precision + recall, out=np.zeros(n), where=(precision + recall) > 0)
    support = (y.sum(0) if multi_label else np.bincount(y, minlength=n)).astype(int)
    return {"top1_accuracy": round(top1, 4), "top3_accuracy": round(top3, 4),
            "macro_f1": round(float(f1[support > 0].mean()) if (support > 0).any() else 0.0, 4),
            "test_examples": int(len(y)), **extra,
            "per_class": {labels[c]: {"precision": round(float(precision[c]), 4), "recall": round(float(recall[c]), 4),
                                      "f1": round(float(f1[c]), 4), "support": int(support[c])} for c in range(n)}}


# --- main -----------------------------------------------------------------------------------

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-dir", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--version", required=True, help="Unique model version, e.g. mobilenetv2-2027.01.0")
    ap.add_argument("--labels-file", type=Path, help="JSON with a 'labels' list (default: labels.json in the "
                                                    "data dir, else app/ai/class_labels.json)")
    ap.add_argument("--multi-label", action="store_true", help="Sigmoid head for photos with several foods")
    ap.add_argument("--threshold", type=float, default=0.5, help="Decision threshold for --multi-label")
    ap.add_argument("--input-size", type=int, default=224)
    ap.add_argument("--batch-size", type=int, default=32)
    ap.add_argument("--epochs-head", type=int, default=10)
    ap.add_argument("--epochs-finetune", type=int, default=10)
    ap.add_argument("--finetune-from", type=int, default=100, help="Unfreeze backbone layers from this index")
    ap.add_argument("--lr-head", type=float, default=1e-3)
    ap.add_argument("--lr-finetune", type=float, default=1e-5)
    ap.add_argument("--dropout", type=float, default=0.2)
    args = ap.parse_args()

    import tensorflow as tf
    tf.keras.utils.set_random_seed(42)

    labels_file = args.labels_file or (args.data_dir / "labels.json")
    if not labels_file.is_file():
        labels_file = BACKEND_DIR / "app" / "ai" / "class_labels.json"
    labels = json.loads(labels_file.read_text(encoding="utf-8"))["labels"]
    examples = read_examples(args.data_dir, labels, args.multi_label)
    for split in SPLITS:
        print(f"{split}: {len(examples[split])} images")
        if not examples[split]:
            raise SystemExit(f"The '{split}' split is empty - collect more data before training.")

    data = {s: encode(examples[s], labels, args.input_size, args.multi_label) for s in SPLITS}
    model, base = build_model(tf, len(labels), args.input_size, args.multi_label, args.dropout)
    loss = "binary_crossentropy" if args.multi_label else "sparse_categorical_crossentropy"
    metrics = [tf.keras.metrics.AUC(multi_label=True, name="auc")] if args.multi_label else [
        "accuracy", tf.keras.metrics.SparseTopKCategoricalAccuracy(k=3, name="top3")]
    train_ds = dataset(tf, *data["train"], args.batch_size, True)
    val_ds = dataset(tf, *data["validation"], args.batch_size, False)
    stop = tf.keras.callbacks.EarlyStopping(monitor="val_loss", patience=3, restore_best_weights=True)

    # Phase 1: train the new head only.
    model.compile(optimizer=tf.keras.optimizers.Adam(args.lr_head), loss=loss, metrics=metrics)
    model.fit(train_ds, validation_data=val_ds, epochs=args.epochs_head, callbacks=[stop])

    # Phase 2: fine-tune the upper backbone layers with a small learning rate.
    if args.epochs_finetune > 0:
        base.trainable = True
        for layer in base.layers[:args.finetune_from]:
            layer.trainable = False
        model.compile(optimizer=tf.keras.optimizers.Adam(args.lr_finetune), loss=loss, metrics=metrics)
        model.fit(train_ds, validation_data=val_ds, epochs=args.epochs_finetune, callbacks=[stop])

    x_test, y_test = data["test"]
    probs = model.predict(x_test, batch_size=args.batch_size)
    report = evaluate(probs, y_test, labels, args.multi_label, args.threshold)
    print(json.dumps({k: v for k, v in report.items() if k != "per_class"}, indent=2))

    out = args.output / args.version
    out.mkdir(parents=True, exist_ok=True)
    model.save(out / "model.keras")
    (out / "model_config.json").write_text(json.dumps({
        "version": args.version, "architecture": "mobilenet_v2",
        "task_type": "multi_label" if args.multi_label else "single_label",
        "input_size": args.input_size, "preprocessing": PREPROCESSING_ID, "class_labels": labels,
        "multi_label_threshold": args.threshold if args.multi_label else None, "model_file": "model.keras",
        "training": {k: str(v) for k, v in vars(args).items()},
    }, indent=2), encoding="utf-8")
    (out / "evaluation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Exported to {out}")


if __name__ == "__main__":
    main()
