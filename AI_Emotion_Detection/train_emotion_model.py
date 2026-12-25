"""Train the paper's six-class emotion CNN.

Usage: python train_emotion_model.py DATASET [--epochs 100] [--no-gan]

DATASET is a folder or .zip with train/<emotion>/ and test/<emotion>/. GAN images
must be named generated_*. --no-gan ignores them, which gives the paper's
"without GAN" baseline on the same real test images. A GPU is recommended.
"""
import argparse
import json
from pathlib import Path

import numpy as np
import tensorflow as tf
from tensorflow.keras import callbacks, layers

from emotion_data import LABELS, load_split, split_train_validation
from evaluate_model import evaluate


def build_model(filters=64):
    """Four convolutional blocks and two dense layers: 7,187,654 parameters."""
    model = tf.keras.Sequential([layers.Input((48, 48, 1))])
    for multiplier, dropout in ((1, 0.3), (2, 0.4), (4, 0.4), (8, 0.5)):
        for _ in range(2):
            model.add(layers.Conv2D(filters * multiplier, 3, padding="same", activation="relu"))
            model.add(layers.BatchNormalization())
        model.add(layers.MaxPooling2D())
        model.add(layers.Dropout(dropout))
    model.add(layers.Flatten())
    for units in (512, 256):
        model.add(layers.Dense(units, activation="relu"))
        model.add(layers.BatchNormalization())
        model.add(layers.Dropout(0.6))
    model.add(layers.Dense(len(LABELS), activation="softmax"))
    return model


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("dataset")
    parser.add_argument("--epochs", type=int, default=100)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--learning-rate", type=float, default=1e-3)
    parser.add_argument("--patience", type=int, default=10, help="early stopping, in epochs")
    parser.add_argument("--no-gan", action="store_true")
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--limit", type=int, help="use this many training images (quick check)")
    parser.add_argument("--output", default="models/emotion_model_6class.h5")
    args = parser.parse_args()
    tf.keras.utils.set_random_seed(args.seed)

    x, y, synthetic, _ = load_split(args.dataset, "train")
    if args.no_gan:
        x, y, synthetic = x[~synthetic], y[~synthetic], synthetic[~synthetic]
    if args.limit:
        keep = np.random.default_rng(args.seed).permutation(len(y))[: args.limit]
        x, y, synthetic = x[keep], y[keep], synthetic[keep]
    train, validation = split_train_validation(y, synthetic, seed=args.seed)
    print(f"{'class':<10} {'real':>6} {'GAN':>6}   (training images, after the validation split)")
    for i, label in enumerate(LABELS):
        part = synthetic[train][y[train] == i]
        print(f"{label:<10} {(~part).sum():>6} {part.sum():>6}")

    augment = tf.keras.preprocessing.image.ImageDataGenerator(
        rescale=1 / 255, rotation_range=30, width_shift_range=0.3, height_shift_range=0.3,
        horizontal_flip=True, zoom_range=0.3, shear_range=0.25, brightness_range=[0.7, 1.3],
    )
    targets = tf.keras.utils.to_categorical(y, len(LABELS))
    model = build_model()
    model.compile(tf.keras.optimizers.Adam(args.learning_rate), loss="categorical_crossentropy", metrics=["accuracy"])
    print(f"Parameters: {model.count_params():,}")
    history = model.fit(
        augment.flow(x[train].astype("float32"), targets[train], batch_size=args.batch_size, seed=args.seed),
        validation_data=(x[validation].astype("float32") / 255, targets[validation]),
        epochs=args.epochs,
        callbacks=[
            callbacks.EarlyStopping("val_accuracy", patience=args.patience, mode="max", restore_best_weights=True),
            callbacks.ReduceLROnPlateau("val_accuracy", factor=0.5, patience=3, mode="max", min_lr=1e-7),
        ],
        verbose=2,
    )

    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    model.save(output, include_optimizer=False)
    report = {
        "settings": vars(args),
        "history": {k: [float(v) for v in values] for k, values in history.history.items()},
        "results": evaluate(model, args.dataset),
    }
    output.with_suffix(".json").write_text(json.dumps(report, indent=2))
    print(f"Saved {output} and {output.with_suffix('.json')}")


if __name__ == "__main__":
    main()
