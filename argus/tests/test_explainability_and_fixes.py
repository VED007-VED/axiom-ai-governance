"""Tests for multi-domain ML engines, local explainability, classifier negation, Q&A Annex routing, and unified compliance."""
import pytest
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

from langchain.schema import Document

from argus.api.routers import qa, registry
from argus.core.agents import risk_classifier
from argus.core.ml_engines import (
    compute_drift_distribution_details,
    compute_group_fairness_breakdown,
    detect_domain,
    generate_domain_evaluation_batch,
    get_domain_model_info,
    predict_for_domain,
)
from argus.core.schemas import QARequest


def test_all_four_real_ml_domains_train_and_explain():
    for domain in ("credit", "fraud", "mortgage", "nlp_intent"):
        info = get_domain_model_info(domain)
        assert info["has_local_model"] is True
        assert info["training_metrics"]["test_auc"] > 0.70
        assert info["training_metrics"]["test_accuracy"] > 0.70
        assert len(info["model_hash"]) == 64

        pred = predict_for_domain(domain, info["feature_defaults"])
        assert "feature_contributions" in pred and len(pred["feature_contributions"]) > 0
        assert "counterfactuals" in pred and len(pred["counterfactuals"]) > 0


def test_fraud_and_nlp_batch_evaluations_and_breakdowns():
    for domain in ("fraud", "mortgage", "nlp_intent"):
        batch = generate_domain_evaluation_batch(domain=domain, n_samples=200, drift_magnitude=0.5)
        assert len(batch["y_true"]) == 200
        groups = compute_group_fairness_breakdown(
            batch["y_true"], batch["y_pred"], batch["y_proba"], batch["sensitive_feature_values"]
        )
        assert len(groups) >= 2
        assert all("positive_prediction_rate" in g and "true_positive_rate" in g for g in groups)
        drift = compute_drift_distribution_details(
            batch["reference_data"], batch["current_data"], {"f": 0.1}
        )
        assert isinstance(drift, list)


def test_domain_detection():
    assert detect_domain("Apex Retail Credit Decisioning Engine v2.4", "Evaluates loan default") == "credit"
    assert detect_domain("Apex Sentinel Transaction Fraud & AML Shield", "SEPA fraud detection") == "fraud"
    assert detect_domain("Apex Mortgage Underwriter AI v1.8", "Computes LTV limits") == "mortgage"
    assert detect_domain("Apex Virtual Financial Advisor (Aura)", "Conversational assistant") == "nlp_intent"
    assert detect_domain("Custom Image Inspection Bot", "Detects manufacturing defects in steel") is None


def test_fallback_classifier_handles_chatbot_negation_and_fraud_carveout(complete_prohibition_screen):
    agent = risk_classifier.RiskClassifierAgent.__new__(risk_classifier.RiskClassifierAgent)
    passages = complete_prohibition_screen + [
        Document(page_content="Article 50", metadata={"section_type": "article", "article_number": 50}),
        Document(page_content="Annex III", metadata={"section_type": "annex", "annex_id": "III", "annex_point": "5", "annex_subpoint": "b"}),
    ]
    chatbot = agent._fallback_classification(
        "EU_AI_ACT",
        "Apex Virtual Financial Advisor (Aura)",
        "Conversational generative AI assistant guiding clients without executing credit decisions.",
        "nlp",
        "multiclass",
        retrieved_passages=passages,
    )
    assert chatbot.risk_tier == "LIMITED_RISK"
    assert any("Article 50" in c["article"] for c in chatbot.citations)

    fraud = agent._fallback_classification(
        "EU_AI_ACT",
        "Apex Sentinel Transaction Fraud & AML Shield",
        "Real-time fraud detection and AML money mule screening for SEPA payments.",
        "random_forest",
        "binary_classification",
        retrieved_passages=passages,
    )
    assert fraud.risk_tier == "MINIMAL_RISK"
    assert any("Annex III" in c["article"] for c in fraud.exclusions_checked)


@pytest.mark.asyncio
async def test_qa_routes_annex_iii_question_to_retriever(monkeypatch):
    calls = []
    doc = Document(
        page_content="Annex III - High-risk AI systems\n5(b) AI systems intended to evaluate creditworthiness.",
        metadata={"section_type": "annex", "annex_id": "III", "annex_point": "5", "annex_subpoint": "b", "citation": "Annex III, point 5(b)", "source": "eu_ai_act.pdf", "page_number": 124},
    )

    def retrieve(fw, q, k=5, filter=None):
        calls.append(filter)
        return [doc]

    monkeypatch.setattr(qa, "RegulatoryRetriever", lambda _: SimpleNamespace(retrieve=retrieve, engine=SimpleNamespace(dispose=lambda: None)))
    result = await qa.answer_question(QARequest(question="What are the obligations under Annex III point 5(b)?"), None, {})
    assert result.query_type == "compliance_query"
    assert result.status != "declined"
    assert calls[0] == {"section_type": "annex", "annex_id": "III", "annex_point": "5", "annex_subpoint": "b"}
    assert len(result.citations) >= 1


@pytest.mark.asyncio
async def test_reclassify_lazy_init_does_not_crash_with_none(monkeypatch):
    monkeypatch.setattr(registry, "risk_classifier_agent", None)
    fake_system = SimpleNamespace(
        id=uuid4(),
        system_id="sys-1",
        name="Test Credit Model",
        version="1.0.0",
        purpose="Evaluates creditworthiness of retail applicants.",
        model_type="gradient_boosting",
        output_type="binary_classification",
        owner_team="Credit",
        owner_email=None,
        data_sources=["bureau"],
        affected_demographics=["age"],
        jurisdictions=["EU"],
        risk_tier="HIGH_RISK",
        risk_classification_reasoning="Assessed",
        regulatory_citations={},
        model_card="# Card",
        monitoring_enabled=True,
        registered_at="2026-01-01T00:00:00",
        last_classified_at="2026-01-01T00:00:00",
    )
    monkeypatch.setattr(registry.RegistryService, "get_system", AsyncMock(return_value=fake_system))
    monkeypatch.setattr(registry.RegistryService, "update_classification", AsyncMock(return_value=fake_system))
    monkeypatch.setattr(
        registry,
        "RiskClassifierAgent",
        lambda _: SimpleNamespace(classify=AsyncMock(return_value=SimpleNamespace(overall_risk_tier="HIGH_RISK", to_dict=lambda: {}))),
    )
    res = await registry.reclassify_system("sys-1", session=object(), current_user={"username": "test"})
    assert res.system_id == "sys-1"
