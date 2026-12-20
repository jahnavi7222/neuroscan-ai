"""Datasets, augmentation, and class weights (requires the `train` extra).

Images are passed through `alzmri.preprocess.prepare_gray` (the exact code the API runs),
then augmented, then normalised.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import torch
from PIL import Image
from torch.utils.data import Dataset
from torchvision.transforms import v2 as T

from alzmri.constants import CLASSES, IMAGENET_MEAN, IMAGENET_STD, INPUT_SIZE
from alzmri.preprocess import prepare_gray

CLASS_TO_IDX = {c: i for i, c in enumerate(CLASSES)}


def train_transform(size: int = INPUT_SIZE) -> T.Compose:
    return T.Compose([
        T.RandomResizedCrop(size, scale=(0.9, 1.0), ratio=(0.95, 1.05), antialias=True),
        T.RandomHorizontalFlip(),
        T.RandomRotation(10),
        T.ColorJitter(brightness=0.1, contrast=0.1),
        T.ToDtype(torch.float32, scale=True),
        T.Normalize(IMAGENET_MEAN, IMAGENET_STD),
    ])


def eval_transform() -> T.Compose:
    return T.Compose([T.ToDtype(torch.float32, scale=True), T.Normalize(IMAGENET_MEAN, IMAGENET_STD)])


class MRISliceDataset(Dataset):
    """Reads rows of a split manifest (columns: relpath, label, split, subject_id)."""

    def __init__(self, manifest: pd.DataFrame, root: str | Path, transform=None, size: int = INPUT_SIZE):
        self.df = manifest.reset_index(drop=True)
        self.root = Path(root)
        self.transform = transform or eval_transform()
        self.size = size
        self.labels = self.df["label"].map(CLASS_TO_IDX).to_numpy()

    def __len__(self) -> int:
        return len(self.df)

    def load_gray224(self, i: int) -> np.ndarray:
        with Image.open(self.root / self.df.at[i, "relpath"]) as im:
            gray = np.asarray(im.convert("L"))
        return prepare_gray(gray, size=self.size).resized

    def __getitem__(self, i: int):
        g = self.load_gray224(i)
        x = torch.from_numpy(np.repeat(g[None, ...], 3, axis=0))  # uint8 3xHxW
        return self.transform(x), int(self.labels[i])


def class_weights(labels: np.ndarray, num_classes: int = len(CLASSES), power: float = 0.5) -> torch.Tensor:
    """Inverse-frequency weights softened by `power` (0.5 = sqrt), normalised to mean 1.
    Classes absent from training get weight 0."""
    counts = np.bincount(labels, minlength=num_classes).astype(np.float64)
    w = np.where(counts > 0, (counts.sum() / np.maximum(counts, 1)) ** power, 0.0)
    w = w / w[w > 0].mean()
    return torch.tensor(w, dtype=torch.float32)


def load_manifest(path: str | Path, split: str | None = None, limit_per_class: int | None = None,
                  seed: int = 42) -> pd.DataFrame:
    df = pd.read_csv(path)
    if split:
        df = df[df["split"] == split]
    if limit_per_class:
        df = (df.groupby("label", group_keys=False)
                .apply(lambda g: g.sample(min(len(g), limit_per_class), random_state=seed)))
    return df.reset_index(drop=True)
