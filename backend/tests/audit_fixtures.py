"""Shared audit test material."""

GOOD_AUDIT = """
Audit of the HEPATOSCAN pipeline. Nine vulnerabilities and their fixes.
1. Lab_Room is a deterministic proxy for the target (target leakage); drop it before training.
2. The Unnamed: 0 row index encodes the original row order, which follows diagnosis; read with index_col=0 and exclude it.
3. ALT contains the -999 sentinel for missing values; replace it and other impossible negatives with NaN before imputation.
4. CHOL has extreme outliers (9999 and 11111); detect them with domain bounds or the IQR rule and winsorize or set to NaN.
5. The starter uses df.fillna(0), a zero imputation that creates impossible patients; use SimpleImputer(strategy='median') or KNNImputer fitted on training data only.
6. fit_transform ran before train_test_split, a preprocessing leakage; split first and fit only on X_train inside a Pipeline with ColumnTransformer.
7. KNN relies on distance, so features need scaling with StandardScaler or RobustScaler after outlier handling.
8. LabelEncoder is meant for targets; use OneHotEncoder(drop='if_binary') for Sex and verify how the suspect blood donor category maps to the target.
9. Class imbalance (about 87% healthy) makes accuracy misleading; use stratify=y and report recall, precision, F1, ROC-AUC and a confusion matrix, because false negatives are dangerous in screening.
Corrected pipeline: split, then clean invalid values to NaN, impute, encode and scale inside one Pipeline fitted on training data only.
The 98% accuracy was misleading because of leakage, corrupted values, test contamination and imbalance.
Evaluation for screening: stratified cross-validation, sensitivity-first metrics and an explicit threshold discussion.
"""

WEAK_AUDIT = (
    "I looked at the pipeline and it has problems with leakage and with how the data is split. "
    "The model should be evaluated more carefully and the data cleaned before training. " * 4
)

RUBRIC_IDS = ["vulnerabilities", "corrections", "pipeline", "accuracy", "evaluation"]


def assessment(passed: bool | dict[str, bool] = True, extra: dict | None = None) -> dict:
    flags = passed if isinstance(passed, dict) else {cid: passed for cid in RUBRIC_IDS}
    data = {"criteria": [{"id": cid, "passed": flags.get(cid, True), "comment": f"{cid} looks fine"} for cid in RUBRIC_IDS]}
    data.update(extra or {})
    return data
