"""Single source of truth for labels and normalisation constants."""

# Order == model output index == Postgres enum public.ad_class order.
CLASSES: tuple[str, ...] = (
    "NonDemented",
    "VeryMildDemented",
    "MildDemented",
    "ModerateDemented",
)
NUM_CLASSES = len(CLASSES)

# Clinical Dementia Rating used by OASIS to derive each class.
CLASS_CDR: dict[str, float] = {
    "NonDemented": 0.0,
    "VeryMildDemented": 0.5,
    "MildDemented": 1.0,
    "ModerateDemented": 2.0,
}

CLASS_DISPLAY: dict[str, str] = {
    "NonDemented": "Non-Demented",
    "VeryMildDemented": "Very Mild Dementia",
    "MildDemented": "Mild Dementia",
    "ModerateDemented": "Moderate Dementia",
}

INPUT_SIZE = 224
IMAGENET_MEAN = (0.485, 0.456, 0.406)
IMAGENET_STD = (0.229, 0.224, 0.225)

MODEL_NAMES = ("resnet18", "swin_tiny")
TIMM_IDS: dict[str, str] = {
    "resnet18": "resnet18",
    "swin_tiny": "swin_tiny_patch4_window7_224",
}


def normalize_label(raw: str) -> str:
    """Map dataset folder / label names to a canonical class name.

    Handles e.g. "Non Demented", "NonDemented", "Very mild Dementia",
    "VeryMildDemented", "Mild Dementia", "Moderate Dementia", "ModerateDemented".
    """
    key = raw.lower().replace("_", "").replace("-", "").replace(" ", "")
    if key.startswith("non"):
        return "NonDemented"
    if key.startswith("verymild"):
        return "VeryMildDemented"
    if key.startswith("mild"):
        return "MildDemented"
    if key.startswith("moderate"):
        return "ModerateDemented"
    raise ValueError(f"Unrecognised class label: {raw!r}")
