"""Tests for the six-class labels and the train/validation split. No model needed."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "AI_Emotion_Detection"))

import numpy as np
import pytest
from emotion_data import FERPLUS_LABELS, LABELS, split_train_validation, to_six_classes


def test_ferplus_output_maps_to_the_six_paper_classes():
    p = np.eye(len(FERPLUS_LABELS))
    names = [LABELS[i] for i in to_six_classes(p).argmax(1)]
    assert names == ["anger", "fear", "fear", "fear", "happiness", "neutral", "sadness", "surprise"]
    assert np.allclose(to_six_classes(p).sum(1), 1)


def test_six_class_output_is_unchanged_and_other_sizes_are_rejected():
    p = np.eye(6)
    assert (to_six_classes(p) == p).all()
    with pytest.raises(ValueError):
        to_six_classes(np.eye(7))


def test_split_keeps_real_and_gan_images_of_every_class_on_both_sides():
    # Fear as in the balanced dataset: fewer real images than 20% of the class
    y = np.array([1] * 7512 + [2] * 7528)
    synthetic = np.array([False] * 1008 + [True] * 6504 + [False] * 7528)
    train, validation = split_train_validation(y, synthetic)
    assert not set(train) & set(validation) and len(train) + len(validation) == len(y)
    assert ((y[train] == 1) & ~synthetic[train]).sum() == 1008 - 201
    assert ((y[validation] == 1) & ~synthetic[validation]).sum() == 201
