# Data & Model Weights Licensing

## OASIS-1
Training data is derived from the **OASIS-1 cross-sectional** dataset.

> Marcus, D. S., Wang, T. H., Parker, J., Csernansky, J. G., Morris, J. C., & Buckner, R. L. (2007).
> Open Access Series of Imaging Studies (OASIS): Cross-sectional MRI data in young, middle aged,
> nondemented, and demented older adults. *Journal of Cognitive Neuroscience*, 19(9), 1498–1507.
> https://doi.org/10.1162/jocn.2007.19.9.1498

OASIS data use terms (https://sites.wustl.edu/oasisbrains/home/access/) permit
**non-commercial, academic research use only** and prohibit redistribution to
third parties. Therefore:

- **No MRI images are committed to this repository.** `data/manifests/` contains
  only file names, subject IDs, labels, and split assignments.
- Each user must obtain the data themselves (see `ml/README.md`) and accept the
  OASIS data use agreement.
- Trained weights are stored in a **private** Hugging Face model repository and
  are used only to serve this academic demo.

## Falah/Alzheimer_MRI (secondary benchmark)
Hugging Face dataset `Falah/Alzheimer_MRI` (tagged Apache-2.0, origin believed to be
OASIS-derived Kaggle "Alzheimer's Dataset (4 class of images)"). Used only to
report numbers comparable with earlier work; treated under the same OASIS terms.
