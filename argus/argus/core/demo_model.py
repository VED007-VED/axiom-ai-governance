"""
ARGUS Demo Credit Scoring Model wrapper.

Delegates to `argus.core.ml_engines` while preserving all backwards-compatible
exports expected by unit tests, scripts, and downstream routers.
"""
from dataclasses import dataclass, field

from argus.core.ml_engines import (
    CREDIT_FEATURES,
    DOMAIN_SPECS,
    generate_domain_evaluation_batch,
    get_domain_model_info,
    predict_for_domain,
    train_domain_model,
)

FEATURE_NAMES = list(CREDIT_FEATURES)
FEATURE_DEFAULTS = dict(DOMAIN_SPECS["credit"]["defaults"])
FEATURE_DESCRIPTIONS = dict(DOMAIN_SPECS["credit"]["descriptions"])


@dataclass
class ModelMetadata:
    """Metadata about the trained credit scoring model."""
    model_type: str = "GradientBoostingClassifier"
    framework: str = "scikit-learn 1.4.2"
    feature_names: list = field(default_factory=lambda: list(FEATURE_NAMES))
    output_type: str = "binary_classification"
    output_labels: dict = field(default_factory=lambda: {"0": "no_default", "1": "default"})
    n_estimators: int = 120
    max_depth: int = 4
    learning_rate: float = 0.08
    training_samples: int = 0
    test_samples: int = 0
    train_auc: float = 0.0
    test_auc: float = 0.0
    test_accuracy: float = 0.0
    test_precision: float = 0.0
    test_recall: float = 0.0
    trained_at: str = ""
    model_hash: str = ""
    disclaimer: str = DOMAIN_SPECS["credit"]["disclaimer"]


def _to_legacy_metadata(meta) -> ModelMetadata:
    return ModelMetadata(
        model_type=meta.model_type,
        framework=meta.framework,
        feature_names=list(meta.feature_names),
        output_type=meta.output_type,
        output_labels=dict(meta.output_labels),
        n_estimators=int(meta.hyperparameters.get("n_estimators", 120)),
        max_depth=int(meta.hyperparameters.get("max_depth", 4)),
        learning_rate=float(meta.hyperparameters.get("learning_rate", 0.08)),
        training_samples=meta.training_samples,
        test_samples=meta.test_samples,
        train_auc=meta.train_auc,
        test_auc=meta.test_auc,
        test_accuracy=meta.test_accuracy,
        test_precision=meta.test_precision,
        test_recall=meta.test_recall,
        trained_at=meta.trained_at,
        model_hash=meta.model_hash,
        disclaimer=meta.disclaimer,
    )


def train_model(force_retrain: bool = False) -> tuple:
    """Train or load the demo credit scoring model and return (model, ModelMetadata)."""
    model, meta = train_domain_model("credit", force_retrain=force_retrain)
    return model, _to_legacy_metadata(meta)


def load_model() -> tuple:
    """Load the trained credit model and metadata from disk (or train if stale/missing)."""
    return train_model(force_retrain=False)


def predict_single(features: dict) -> dict:
    """Run a single credit scoring prediction with local feature attributions."""
    return predict_for_domain("credit", features)


def generate_evaluation_batch(
    n_samples: int = 1000,
    seed: int = 99,
    drift_magnitude: float = 0.4,
) -> dict:
    """Generate a real batch evaluation payload using trained credit model predictions."""
    batch = generate_domain_evaluation_batch(
        domain="credit",
        n_samples=n_samples,
        seed=seed,
        drift_magnitude=drift_magnitude,
    )
    meta = batch.get("_meta", {})
    batch["_meta"] = {
        "n_samples": meta.get("n_samples", n_samples),
        "default_rate": meta.get("positive_rate", 0.0),
        "predicted_default_rate": meta.get("predicted_positive_rate", 0.0),
        "model_auc": meta.get("model_auc", 0.0),
        "model_accuracy": meta.get("model_accuracy", 0.0),
    }
    return batch


def get_model_info() -> dict:
    """Return full real credit scoring model metadata."""
    return get_domain_model_info("credit")
