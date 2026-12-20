"""Download the training datasets into ./datasets (gitignored; never commit images).

  python ml/scripts/download_data.py oasis    # Kaggle ninadaithal/imagesoasis (~1.3 GB). Needs ~/.kaggle/kaggle.json
  python ml/scripts/download_data.py falah    # Hugging Face Falah/Alzheimer_MRI (~6.4k images, 128x128)

By downloading OASIS-derived data you accept the OASIS Data Use Agreement
(non-commercial academic use, no redistribution, cite Marcus et al. 2007).
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

FALAH_LABELS = {0: "MildDemented", 1: "ModerateDemented", 2: "NonDemented", 3: "VeryMildDemented"}


def download_oasis(out: Path) -> None:
    if shutil.which("kaggle") is None:
        sys.exit("kaggle CLI not found: pip install kaggle, then put kaggle.json in ~/.kaggle/")
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["kaggle", "datasets", "download", "-d", "ninadaithal/imagesoasis", "-p", str(out), "--unzip"],
        check=True,
    )
    print(f"OASIS images extracted under {out}")


def download_falah(out: Path) -> None:
    from datasets import load_dataset

    ds = load_dataset("Falah/Alzheimer_MRI")
    for split in ds:
        for i, row in enumerate(ds[split]):
            cls = FALAH_LABELS[int(row["label"])]
            d = out / split / cls
            d.mkdir(parents=True, exist_ok=True)
            row["image"].convert("L").save(d / f"{split}_{i:05d}.png")
        print(f"{split}: {len(ds[split])} images")
    print(f"Falah/Alzheimer_MRI saved under {out}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dataset", choices=["oasis", "falah"])
    ap.add_argument("--root", default="datasets")
    args = ap.parse_args()
    root = Path(args.root)
    if args.dataset == "oasis":
        download_oasis(root / "oasis")
    else:
        download_falah(root / "falah")


if __name__ == "__main__":
    main()
