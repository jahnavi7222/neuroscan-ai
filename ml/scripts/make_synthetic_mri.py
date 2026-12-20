"""Generate SYNTHETIC axial "MRI-like" phantom slices for tests, CI, and smoke training.

These are NOT medical images. Class-dependent changes loosely mimic AD atrophy
(enlarged ventricles, widened sulci, smaller brain) so a smoke model can learn
something and the full pipeline can be exercised without licensed OASIS data.

Output: <out>/<ClassName>/SYN_<subject>_MR1_slice_<k>.png   (subject IDs allow group splits)

    python ml/scripts/make_synthetic_mri.py --out datasets/synthetic --subjects-per-class 12 --slices 6
"""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np

from alzmri.constants import CLASSES
from alzmri.synthetic import phantom


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="datasets/synthetic")
    ap.add_argument("--subjects-per-class", type=int, default=12)
    ap.add_argument("--slices", type=int, default=6)
    ap.add_argument("--seed", type=int, default=7)
    args = ap.parse_args()

    rng = np.random.default_rng(args.seed)
    out = Path(args.out)
    subject = 0
    for ci, cls in enumerate(CLASSES):
        (out / cls).mkdir(parents=True, exist_ok=True)
        for _ in range(args.subjects_per_class):
            subject += 1
            shift = rng.normal(0, 4, size=2)
            for k in range(args.slices):
                img = phantom(ci, rng, shift)
                cv2.imwrite(str(out / cls / f"SYN_{subject:04d}_MR1_slice_{100 + k}.png"), img)
    print(f"wrote {subject * args.slices} synthetic slices to {out}")


if __name__ == "__main__":
    main()
