"""
Hybrid NLP + Symptom-Chip + Body-Part classification pipelines for PharmaSafe Mode 1.
Uses pure scikit-learn ColumnTransformer + TF-IDF (word n-grams + char_wb n-grams + chips)
so artifacts serialize cleanly with joblib and run in <2 ms on CPU.
"""

from __future__ import annotations

from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.svm import LinearSVC


def build_feature_extractor() -> ColumnTransformer:
    return ColumnTransformer(
        transformers=[
            (
                "word_tfidf",
                TfidfVectorizer(
                    ngram_range=(1, 2),
                    sublinear_tf=True,
                    min_df=1,
                    max_features=20000,
                    strip_accents="unicode",
                ),
                "text",
            ),
            (
                "char_tfidf",
                TfidfVectorizer(
                    analyzer="char_wb",
                    ngram_range=(3, 5),
                    sublinear_tf=True,
                    min_df=2,
                    max_features=25000,
                ),
                "text",
            ),
            (
                "chip_body_tfidf",
                TfidfVectorizer(
                    token_pattern=r"[a-z0-9_]+",
                    lowercase=True,
                    min_df=1,
                ),
                "meta_tokens",
            ),
        ],
        transformer_weights={
            "word_tfidf": 1.0,
            "char_tfidf": 0.75,
            "chip_body_tfidf": 1.25,
        },
    )


def build_candidate_pipelines(seed: int = 42) -> dict[str, Pipeline]:
    return {
        "logreg_c2": Pipeline(
            [
                ("features", build_feature_extractor()),
                (
                    "clf",
                    LogisticRegression(
                        C=2.0,
                        class_weight="balanced",
                        max_iter=2000,
                        random_state=seed,
                    ),
                ),
            ]
        ),
        "logreg_c5": Pipeline(
            [
                ("features", build_feature_extractor()),
                (
                    "clf",
                    LogisticRegression(
                        C=5.0,
                        class_weight="balanced",
                        max_iter=2000,
                        random_state=seed,
                    ),
                ),
            ]
        ),
        "calibrated_linearsvc": Pipeline(
            [
                ("features", build_feature_extractor()),
                (
                    "clf",
                    CalibratedClassifierCV(
                        estimator=LinearSVC(
                            C=1.0,
                            class_weight="balanced",
                            random_state=seed,
                        ),
                        cv=3,
                        method="sigmoid",
                    ),
                ),
            ]
        ),
    }
