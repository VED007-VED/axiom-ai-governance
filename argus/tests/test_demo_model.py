"""
Unit and integration tests for the ARGUS credit scoring demo model and model lab.
Verifies real scikit-learn model training, inference, and drift/fairness evaluation.
"""
import pytest
from argus.core.demo_model import (
    FEATURE_NAMES,
    FEATURE_DEFAULTS,
    train_model,
    load_model,
    predict_single,
    generate_evaluation_batch,
    get_model_info,
)
from argus.core.agents.drift_monitor import DriftFairnessMonitor
from argus.config import settings


def test_model_training_and_metadata():
    """Verify demo model trains with scikit-learn and returns valid metadata."""
    model, metadata = train_model(force_retrain=False)
    assert model is not None
    assert metadata.model_type == "GradientBoostingClassifier"
    assert 0.0 < metadata.test_auc <= 1.0
    assert metadata.test_accuracy > 0.70
    assert len(metadata.model_hash) == 64  # Valid SHA-256 hex string
    assert "DEMONSTRATION" in metadata.disclaimer


def test_predict_single_returns_real_probabilities():
    """Verify single prediction outputs non-hardcoded probabilities and valid risk bands."""
    low_risk_features = {
        "RevolvingUtilizationOfUnsecuredLines": 0.10,
        "age": 55,
        "NumberOfTime30_59DaysPastDueNotWorse": 0,
        "DebtRatio": 0.15,
        "MonthlyIncome": 10000.0,
        "NumberOfOpenCreditLinesAndLoans": 10,
        "NumberOfTimes90DaysLate": 0,
        "NumberRealEstateLoansOrLines": 2,
        "NumberOfTime60_89DaysPastDueNotWorse": 0,
        "NumberOfDependents": 1,
    }
    low_res = predict_single(low_risk_features)
    assert low_res["prediction"] in (0, 1)
    assert 0.0 <= low_res["default_probability"] <= 1.0
    assert low_res["risk_band"] in ("LOW", "MEDIUM", "HIGH", "VERY HIGH")
    assert "disclaimer" in low_res

    high_risk_features = {
        "RevolvingUtilizationOfUnsecuredLines": 1.5,
        "age": 22,
        "NumberOfTime30_59DaysPastDueNotWorse": 3,
        "DebtRatio": 0.90,
        "MonthlyIncome": 1500.0,
        "NumberOfOpenCreditLinesAndLoans": 3,
        "NumberOfTimes90DaysLate": 2,
        "NumberRealEstateLoansOrLines": 0,
        "NumberOfTime60_89DaysPastDueNotWorse": 2,
        "NumberOfDependents": 0,
    }
    high_res = predict_single(high_risk_features)
    # High risk applicant should have strictly higher default probability than prime applicant
    assert high_res["default_probability"] > low_res["default_probability"]


def test_batch_evaluation_generation_and_monitoring():
    """Verify generated batch feeds successfully into DriftFairnessMonitor."""
    batch = generate_evaluation_batch(n_samples=300, seed=123, drift_magnitude=0.5)

    assert len(batch["y_true"]) == 300
    assert len(batch["y_pred"]) == 300
    assert len(batch["y_proba"]) == 300
    assert batch["sensitive_feature_name"] == "age_group"
    assert len(batch["sensitive_feature_values"]) == 300
    assert len(batch["reference_data"]) > 0
    assert len(batch["current_data"]) > 0

    monitor = DriftFairnessMonitor(settings)
    report = monitor.evaluate(
        system_id="test_credit_sys",
        y_true=batch["y_true"],
        y_pred=batch["y_pred"],
        y_proba=batch["y_proba"],
        sensitive_feature_name=batch["sensitive_feature_name"],
        sensitive_feature_values=batch["sensitive_feature_values"],
        reference_data=batch["reference_data"],
        current_data=batch["current_data"],
    )

    assert report.sample_size == 300
    assert report.demographic_parity_diff >= 0.0
    assert report.equalized_odds_diff >= 0.0
    assert report.psi_overall >= 0.0
    assert len(report.psi_per_feature) > 0


def test_model_info_endpoint_data():
    """Verify get_model_info returns all required inspection attributes."""
    info = get_model_info()
    assert info["model_type"] == "GradientBoostingClassifier"
    assert len(info["feature_names"]) == 10
    assert len(info["feature_importances"]) == 10
    assert "test_auc" in info["training_metrics"]
    assert "DEMONSTRATION" in info["disclaimer"]
