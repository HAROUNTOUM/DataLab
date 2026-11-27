"""Deterministic check that the audit text actually discusses each vulnerability.

Server-side only. It runs alongside the LLM rubric so that no model output, however it was
produced, can accept an audit that omits a vulnerability. Each level needs every group to match
(AND of ORs).
"""

_GROUPS: dict[int, list[tuple[str, ...]]] = {
    1: [("lab_room", "lab room")],
    2: [("unnamed", "row index", "row order", "row-order", "index column", "row position")],
    3: [("-999", "sentinel")],
    4: [("chol",), ("outlier", "9999", "11111", "extreme", "iqr", "winsor")],
    5: [("fillna", "zero imputation", "zero-imputation", "fill with zero", "filling with zero",
         "imputed with zero", "replacing missing", "zeros")],
    6: [("fit_transform", "before splitting", "before the split", "before train_test_split",
         "preprocessing leakage", "fit on x_train", "fitted on x_train", "fit only on",
         "fit on the training", "fitted on the training")],
    7: [("scal",), ("knn", "distance", "k-nearest")],
    8: [("labelencoder", "label encoder", "onehotencoder", "one-hot", "one hot",
         "suspect blood donor", "0s=suspect")],
    9: [("imbalance", "stratif", "majority class", "87%")],
}
ALL_LEVELS = frozenset(_GROUPS)


def covered_levels(text: str) -> set[int]:
    lowered = text.lower()
    return {
        level
        for level, groups in _GROUPS.items()
        if all(any(token in lowered for token in group) for group in groups)
    }


def missing_levels(text: str) -> list[int]:
    return sorted(ALL_LEVELS - covered_levels(text))
