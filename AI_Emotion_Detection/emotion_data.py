"""Labels and data loading shared by training, evaluation and the server.

The paper uses six classes. FERPlus has eight: in the paper's dataset, contempt
and disgust were merged into fear, and the same merge is applied here.
"""
import hashlib
import io
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

LABELS = ["anger", "fear", "happiness", "neutral", "sadness", "surprise"]
FERPLUS_LABELS = ["anger", "contempt", "disgust", "fear", "happiness", "neutral", "sadness", "surprise"]
MERGED = {"contempt": "fear", "disgust": "fear"}


def to_six_classes(probabilities):
    """Map model output of shape (..., 6) or (..., 8) to the six paper classes."""
    p = np.asarray(probabilities)
    if p.shape[-1] == len(LABELS):
        return p
    if p.shape[-1] != len(FERPLUS_LABELS):
        raise ValueError(f"Expected 6 or 8 outputs, got {p.shape[-1]}")
    out = np.zeros(p.shape[:-1] + (len(LABELS),), p.dtype)
    for i, name in enumerate(FERPLUS_LABELS):
        out[..., LABELS.index(MERGED.get(name, name))] += p[..., i]
    return out


def load_split(source, split, labels=LABELS):
    """Read <split>/<emotion>/*.png|jpg from a folder or a .zip file.

    Returns images (uint8, N x 48 x 48 x 1), label indices, a mask of GAN images
    (files named generated_*), and a hash of each file.
    """
    from PIL import Image

    source = Path(source)
    if source.suffix == ".zip":
        archive = zipfile.ZipFile(source)
        entries = [(n.split("/"), n) for n in archive.namelist()]
        read, workers = archive.read, 1
    else:
        entries = [(p.parts, p) for p in source.rglob("*")]
        read, workers = Path.read_bytes, 8  # many tiny files: disk access is slow

    items = []
    for parts, ref in entries:
        if len(parts) < 3 or parts[-3] != split or not parts[-1].lower().endswith((".png", ".jpg")):
            continue
        name = parts[-2] if parts[-2] in labels else MERGED.get(parts[-2])
        if name in labels:
            items.append((labels.index(name), parts[-1], ref))
    if not items:
        raise SystemExit(f"No images found in {source} for split '{split}'")
    items.sort(key=lambda item: item[:2])

    def load(item):
        raw = read(item[2])
        image = Image.open(io.BytesIO(raw)).convert("L").resize((48, 48), Image.NEAREST)
        return np.asarray(image, "uint8"), hashlib.sha256(raw).digest()

    with ThreadPoolExecutor(workers) as pool:
        x, hashes = zip(*pool.map(load, items))
    y = np.array([item[0] for item in items])
    synthetic = np.array([item[1].startswith("generated") for item in items])
    return np.stack(x)[..., None], y, synthetic, list(hashes)


def split_train_validation(y, synthetic, fraction=0.2, seed=42):
    """Random split, stratified by class and by real/GAN images."""
    rng = np.random.default_rng(seed)
    validation = np.zeros(len(y), bool)
    for label in np.unique(y):
        for source in (False, True):
            index = np.flatnonzero((y == label) & (synthetic == source))
            validation[rng.permutation(index)[: int(fraction * len(index))]] = True
    return np.flatnonzero(~validation), np.flatnonzero(validation)
