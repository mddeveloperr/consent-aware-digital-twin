"""Evaluate an emotion model on the paper's six classes.

Usage: python evaluate_model.py MODEL.h5 DATASET [--ferplus]

DATASET is a folder or .zip with train/<emotion>/ and test/<emotion>/. Results are
given separately for:
  paper test set        every test image, including GAN images if there are any
  real images           GAN images (generated_*) left out: use this one to compare models
  GAN images            GAN images only
  real, no duplicates   also leaves out exact copies of training images
--ferplus scores an eight-output model on the eight FERPlus classes instead.
"""
import argparse

import numpy as np

from emotion_data import FERPLUS_LABELS, LABELS, load_split, to_six_classes


def evaluate(model, dataset, ferplus=False):
    from sklearn.metrics import classification_report

    labels = FERPLUS_LABELS if ferplus else LABELS
    x, y, synthetic, hashes = load_split(dataset, "test", labels)
    seen = set(load_split(dataset, "train", labels)[3])
    duplicate = np.array([h in seen for h in hashes])
    probabilities = model.predict(x.astype("float32") / 255, batch_size=256, verbose=0)
    predicted = (probabilities if ferplus else to_six_classes(probabilities)).argmax(1)

    groups = {"real images": ~synthetic, "real, no duplicates": ~synthetic & ~duplicate}
    if synthetic.any():
        groups = {"paper test set": np.ones(len(y), bool), **groups, "GAN images": synthetic}
    results = {}
    for name, keep in groups.items():
        options = dict(labels=range(len(labels)), target_names=labels, zero_division=0)
        accuracy = float((y[keep] == predicted[keep]).mean())
        print(f"\n{name}: n={keep.sum()}, accuracy={accuracy:.4f}")
        print(classification_report(y[keep], predicted[keep], digits=4, **options))
        results[name] = {"n": int(keep.sum()), "accuracy": accuracy,
                         "report": classification_report(y[keep], predicted[keep], output_dict=True, **options)}
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("model")
    parser.add_argument("dataset")
    parser.add_argument("--ferplus", action="store_true")
    args = parser.parse_args()
    import tensorflow as tf

    evaluate(tf.keras.models.load_model(args.model, compile=False), args.dataset, args.ferplus)
