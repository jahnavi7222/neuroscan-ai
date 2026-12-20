"""Download a model bundle from the (private) Hugging Face repo and verify sha256.

  HF_TOKEN=... python services/api/scripts/fetch_models.py --repo <user>/neuroscan-models \
      --version 1.0.0 --revision <commit> --dest services/api/models
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
from pathlib import Path

from huggingface_hub import snapshot_download


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=os.environ.get("HF_REPO"))
    ap.add_argument("--version", default=os.environ.get("MODEL_VERSION"))
    ap.add_argument("--revision", default=os.environ.get("HF_REVISION", "main"))
    ap.add_argument("--dest", default="/app/models")
    args = ap.parse_args()
    if not (args.repo and args.version):
        raise SystemExit("--repo and --version are required")

    path = snapshot_download(args.repo, revision=args.revision, allow_patterns=[f"v{args.version}/*"],
                             token=os.environ.get("HF_TOKEN") or None)
    src, dst = Path(path) / f"v{args.version}", Path(args.dest)
    dst.mkdir(parents=True, exist_ok=True)
    for f in src.iterdir():
        shutil.copy2(f, dst / f.name)
    for name in ("resnet18", "swin_tiny"):
        head = json.loads((dst / f"{name}.head.json").read_text())
        digest = hashlib.sha256((dst / f"{name}.onnx").read_bytes()).hexdigest()
        if digest != head["onnx_sha256"]:
            raise SystemExit(f"{name}: sha256 mismatch ({digest} != {head['onnx_sha256']})")
    print(f"model bundle v{args.version} @ {args.revision} verified in {dst}")


if __name__ == "__main__":
    main()
