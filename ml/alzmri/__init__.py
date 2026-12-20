"""alzmri — Alzheimer's disease MRI classification toolkit.

Modules that only need numpy/OpenCV (`constants`, `preprocess`, `cam`, `calibration`)
are shared by training and the inference API. `models`, `data`, and `metrics`
require the `train` extra.
"""

from alzmri.constants import CLASSES, NUM_CLASSES

__all__ = ["CLASSES", "NUM_CLASSES"]
__version__ = "0.1.0"
