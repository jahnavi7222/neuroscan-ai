import subprocess
import sys
from pathlib import Path

import pandas as pd

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from make_splits import allocate  # noqa: E402


def test_allocate_edge_cases():
    assert allocate(1, 0.15, 0.15) == (1, 0, 0)
    assert allocate(2, 0.15, 0.15) == (1, 0, 1)  # e.g. OASIS ModerateDemented
    assert allocate(3, 0.15, 0.15) == (1, 1, 1)
    tr, va, te = allocate(100, 0.15, 0.15)
    assert (tr, va, te) == (70, 15, 15)


def test_grouped_split_has_no_subject_leakage(tmp_path):
    data = tmp_path / "syn"
    subprocess.run([sys.executable, str(SCRIPTS / "make_synthetic_mri.py"), "--out", str(data),
                    "--subjects-per-class", "7", "--slices", "3"], check=True)
    subprocess.run([sys.executable, str(SCRIPTS / "make_splits.py"), "--dataset", "synthetic",
                    "--root", str(data), "--out-dir", str(tmp_path)], check=True)
    df = pd.read_csv(tmp_path / "synthetic_split.csv")
    assert len(df) == 4 * 7 * 3
    per_subject = df.groupby("subject_id")["split"].nunique()
    assert (per_subject == 1).all()
    assert set(df["split"]) == {"train", "val", "test"}
    for split in ("train", "val", "test"):
        assert df.loc[df["split"] == split, "label"].nunique() == 4
