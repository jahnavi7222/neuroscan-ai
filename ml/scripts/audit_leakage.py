"""Quantify near-duplicate leakage between splits with perceptual hashes.

For each val/test image, finds the closest train image by pHash Hamming distance.
Distance <= threshold counts as a likely duplicate / adjacent slice of the same subject.

  python ml/scripts/audit_leakage.py --manifest data/manifests/falah_split.csv --root datasets/falah
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import imagehash
import numpy as np
import pandas as pd
from PIL import Image
from tqdm import tqdm


def phash_bits(path: Path) -> np.ndarray:
    with Image.open(path) as im:
        return imagehash.phash(im.convert("L"), hash_size=8).hash.flatten()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--root", required=True)
    ap.add_argument("--threshold", type=int, default=4)
    ap.add_argument("--max-per-split", type=int, default=5000, help="subsample for speed on large sets")
    args = ap.parse_args()

    df = pd.read_csv(args.manifest).fillna({"subject_id": ""})
    root = Path(args.root)
    rng = np.random.default_rng(0)

    def hashes(split: str) -> np.ndarray:
        part = df[df["split"] == split]
        if len(part) > args.max_per_split:
            part = part.iloc[rng.choice(len(part), args.max_per_split, replace=False)]
        return np.stack([phash_bits(root / p) for p in tqdm(part["relpath"], desc=split)])

    train = hashes("train").astype(np.uint8)
    report = {"manifest": args.manifest, "threshold": args.threshold}
    for split in ("val", "test"):
        other = hashes(split).astype(np.uint8)
        dists = np.array([np.min(np.count_nonzero(train != h, axis=1)) for h in other])
        report[split] = {
            "checked": int(len(other)),
            "near_duplicates": int((dists <= args.threshold).sum()),
            "near_duplicate_rate": round(float((dists <= args.threshold).mean()), 4),
            "exact_duplicates": int((dists == 0).sum()),
        }
    if df["subject_id"].ne("").any():
        s = {k: set(df.loc[df["split"] == k, "subject_id"]) for k in ("train", "val", "test")}
        report["subject_overlap_train_test"] = len(s["train"] & s["test"])
    out = Path(args.manifest).with_name(Path(args.manifest).stem.replace("_split", "") + "_leakage.json")
    out.write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
