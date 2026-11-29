Clarify accurately when asked:
- Random splitting is not always wrong: fine for independent samples, misleading for highly similar or related ones.
- Leakage = outside information improperly influences evaluation (test score unreliable). Overfitting = learning training-specific patterns that do not generalize. Different things.
- High accuracy is not always good: not with imbalanced classes or a non-independent test set.
- Validation tunes the model; test gives the final unbiased estimate.
- Random Forest needs numeric columns, so raw strings must become features.
