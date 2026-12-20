"""Build a leakage-free train/val/test manifest.

Grouped datasets (OASIS, synthetic): every slice of a subject lands in the SAME split,
allocated per class so each split keeps the class balance. Tiny classes
(e.g. OASIS ModerateDemented with ~2 subjects) get 1 subject in test before val.

Falah/Alzheimer_MRI has no subject IDs: its given train/test split is kept and 15% of
train becomes validation (stratified). Its leakage is quantified by audit_leakage.py.

  python ml/scripts/make_splits.py --dataset oasis --root datasets/oasis
  python ml/scripts/make_splits.py --dataset falah --root datasets/falah
  python ml/scripts/make_splits.py --dataset synthetic --root datasets/synthetic
"""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from alzmri.constants import CLASSES, normalize_label

IMG_EXT = {".png", ".jpg", ".jpeg"}
SUBJECT_RE = re.compile(r"(OAS1_\d{4}|SYN_\d{4})")


def list_images(root: Path) -> list[Path]:
    return sorted(p for p in root.rglob("*") if p.suffix.lower() in IMG_EXT)


def label_from_path(p: Path) -> str:
    for part in reversed(p.parts[:-1]):
        try:
            return normalize_label(part)
        except ValueError:
            continue
    raise ValueError(f"no class folder in path {p}")


def allocate(n: int, val_frac: float, test_frac: float) -> tuple[int, int, int]:
    if n <= 1:
        return n, 0, 0
    if n == 2:
        return 1, 0, 1
    n_test = max(1, round(n * test_frac))
    n_val = max(1, round(n * val_frac))
    return n - n_test - n_val, n_val, n_test


def grouped_split(root: Path, val_frac: float, test_frac: float, seed: int,
                  slice_min: int | None, slice_max: int | None) -> pd.DataFrame:
    rows = []
    for p in list_images(root):
        m = SUBJECT_RE.search(p.name)
        if not m:
            continue
        sl = re.search(r"_(\d+)\.(png|jpe?g)$", p.name, re.I)
        slice_no = int(sl.group(1)) if sl else None
        if slice_no is not None and ((slice_min and slice_no < slice_min) or (slice_max and slice_no > slice_max)):
            continue
        rows.append({"relpath": p.relative_to(root).as_posix(), "subject_id": m.group(1),
                     "label": label_from_path(p.relative_to(root))})
    df = pd.DataFrame(rows)
    if df.empty:
        raise SystemExit(f"no images with subject IDs found under {root}")

    subj_label = df.groupby("subject_id")["label"].agg(lambda s: Counter(s).most_common(1)[0][0])
    inconsistent = df.groupby("subject_id")["label"].nunique()
    if (inconsistent > 1).any():
        print(f"warning: {int((inconsistent > 1).sum())} subjects have mixed labels; using majority label")
        df["label"] = df["subject_id"].map(subj_label)

    rng = np.random.default_rng(seed)
    split_of: dict[str, str] = {}
    for cls in CLASSES:
        subjects = sorted(subj_label[subj_label == cls].index)
        rng.shuffle(subjects)
        n_tr, n_va, _ = allocate(len(subjects), val_frac, test_frac)
        for i, s in enumerate(subjects):
            split_of[s] = "train" if i < n_tr else "val" if i < n_tr + n_va else "test"
    df["split"] = df["subject_id"].map(split_of)
    return df


def falah_split(root: Path, val_frac: float, seed: int) -> pd.DataFrame:
    rows = []
    for p in list_images(root):
        rel = p.relative_to(root)
        rows.append({"relpath": rel.as_posix(), "subject_id": "", "label": label_from_path(rel),
                     "split": "test" if rel.parts[0] == "test" else "train"})
    df = pd.DataFrame(rows)
    rng = np.random.default_rng(seed)
    for cls in CLASSES:
        idx = df.index[(df["split"] == "train") & (df["label"] == cls)].to_numpy()
        rng.shuffle(idx)
        df.loc[idx[: round(len(idx) * val_frac)], "split"] = "val"
    return df


def summarise(df: pd.DataFrame, dataset: str) -> dict:
    out = {"dataset": dataset, "total_images": int(len(df)), "splits": {}}
    for split in ("train", "val", "test"):
        part = df[df["split"] == split]
        out["splits"][split] = {
            "images": int(len(part)),
            "subjects": int(part["subject_id"].replace("", np.nan).nunique()),
            "per_class": {c: int((part["label"] == c).sum()) for c in CLASSES},
            "subjects_per_class": {
                c: int(part.loc[part["label"] == c, "subject_id"].replace("", np.nan).nunique()) for c in CLASSES
            },
        }
    if df["subject_id"].ne("").any():
        sets = {s: set(df.loc[df["split"] == s, "subject_id"]) for s in ("train", "val", "test")}
        out["subject_overlap"] = {
            "train_val": len(sets["train"] & sets["val"]),
            "train_test": len(sets["train"] & sets["test"]),
            "val_test": len(sets["val"] & sets["test"]),
        }
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", required=True, choices=["oasis", "falah", "synthetic"])
    ap.add_argument("--root", required=True)
    ap.add_argument("--out-dir", default="data/manifests")
    ap.add_argument("--val-frac", type=float, default=0.15)
    ap.add_argument("--test-frac", type=float, default=0.15)
    ap.add_argument("--slice-min", type=int, default=None, help="drop slices below this index (OASIS edge slices)")
    ap.add_argument("--slice-max", type=int, default=None)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    root = Path(args.root)
    if args.dataset == "falah":
        df = falah_split(root, args.val_frac, args.seed)
    else:
        df = grouped_split(root, args.val_frac, args.test_frac, args.seed, args.slice_min, args.slice_max)

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    df = df.sort_values(["split", "label", "relpath"])[["relpath", "subject_id", "label", "split"]]
    df.to_csv(out_dir / f"{args.dataset}_split.csv", index=False)
    summary = summarise(df, args.dataset)
    (out_dir / f"{args.dataset}_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))
    if summary.get("subject_overlap") and any(summary["subject_overlap"].values()):
        raise SystemExit("subject leakage detected between splits")


if __name__ == "__main__":
    main()
