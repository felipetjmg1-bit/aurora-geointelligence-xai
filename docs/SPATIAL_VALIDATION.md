# Supervised baseline and spatial validation

The optional module aurora_geointelligence.model_validation adds a CPU RandomForest baseline for labeled samples. It is separate from the current unsupervised GeoTIFF workflow.

## Input contract
- features: numeric matrix shaped (samples, features), such as calibrated spectral bands and documented indices.
- labels: trusted reference class per sample.
- spatial_groups: spatial block identifier per sample. Samples from one block remain in one partition.
- Do not use individual pixel IDs as groups. Build blocks from projected coordinates or a documented tile/grid scheme.

## Example
~~~python
import numpy as np
from aurora_geointelligence.model_validation import evaluate_spatial_classifier

result = evaluate_spatial_classifier(
    features=np.load("features.npy"),
    labels=np.load("labels.npy"),
    spatial_groups=np.load("spatial_blocks.npy"),
    test_size=0.2,
)
~~~

The report contains accuracy, macro-F1, confusion matrix, per-class metrics, train/test group counts and permutation-based feature sensitivity. This measures dependence of the fitted model on each input column; it is not causal attribution, Grad-CAM or SHAP.

## Scientific safeguards
1. Document sensor, acquisition date, preprocessing, band order, label source, label quality and class definitions.
2. Construct spatial blocks before splitting; do not tune block size against the test score.
3. Keep held-out spatial groups untouched during feature selection and hyperparameter tuning.
4. Report class imbalance, per-class precision/recall/F1 and confusion matrix, not accuracy alone.
5. Use an independent geographic region or time period for external validation where possible.
6. Do not interpret this RandomForest baseline as Prithvi, SatMAE or Clay. Foundation-model adapters require separate work on weights, license, sensor/band compatibility and CPU memory/runtime.

This is a research evaluation component. It does not provide validated land-cover maps by itself.
