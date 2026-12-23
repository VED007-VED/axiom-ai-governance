"""
Model Lab router - live multi-domain ML prediction, local explainability,
and batch fairness/drift evaluation endpoints.
"""
import logging
from typing import Any, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from argus.api.deps import get_current_user, get_session
from argus.config import settings
from argus.core.compliance import compute_compliance_summary
from argus.core.ml_engines import (
    DOMAIN_SPECS,
    compute_drift_distribution_details,
    compute_group_fairness_breakdown,
    detect_domain,
    generate_domain_evaluation_batch,
    get_domain_model_info,
    predict_for_domain,
    train_domain_model,
)
from argus.core.schemas import (
    EvaluationResponse,
    FairnessSnapshotResponse,
    ViolationSchema,
)

logger = logging.getLogger(__name__)
router = APIRouter()


class BatchEvalRequest(BaseModel):
    """Request to generate and run a batch evaluation."""
    system_id: str = Field(..., description="System ID to evaluate against")
    domain: Optional[str] = Field(
        default=None,
        description="Optional sandbox model domain override: credit, fraud, mortgage, nlp_intent",
    )
    n_samples: int = Field(
        default=1000, ge=100, le=5000,
        description="Number of samples to generate and score",
    )
    drift_magnitude: float = Field(
        default=0.4, ge=0.0, le=1.0,
        description="Intensity of distribution shift (0=baseline, 1=severe)",
    )


async def _run_evaluation_payload(
    session: AsyncSession,
    system_id: str,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Execute DriftFairnessMonitor, persist snapshot & alerts, and return detailed breakdown."""
    from argus.core.agents.drift_monitor import DriftFairnessMonitor
    from argus.core.registry.service import RegistryService

    system_uuid = await RegistryService.get_system_uuid(session, system_id)
    if not system_uuid:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"System not found: {system_id}",
        )

    drift_monitor = DriftFairnessMonitor(settings)
    report = drift_monitor.evaluate(
        system_id=system_id,
        y_true=payload["y_true"],
        y_pred=payload["y_pred"],
        y_proba=payload["y_proba"],
        sensitive_feature_name=payload["sensitive_feature_name"],
        sensitive_feature_values=payload["sensitive_feature_values"],
        reference_data=payload["reference_data"],
        current_data=payload["current_data"],
    )

    group_metrics = compute_group_fairness_breakdown(
        payload["y_true"],
        payload["y_pred"],
        payload["y_proba"],
        payload["sensitive_feature_values"],
    )
    drift_details = compute_drift_distribution_details(
        payload["reference_data"],
        payload["current_data"],
        report.psi_per_feature,
    )

    snapshot = await RegistryService.save_fairness_snapshot(
        session,
        system_uuid,
        {
            "demographic_parity_diff": report.demographic_parity_diff,
            "equalized_odds_diff": report.equalized_odds_diff,
            "calibration_diff": report.calibration_diff,
            "psi_overall": report.psi_overall,
            "psi_per_feature": report.psi_per_feature,
            "drifted_features": report.drifted_features,
            "group_metrics": group_metrics,
            "drift_details": drift_details,
            "sensitive_feature_name": payload["sensitive_feature_name"],
            "sample_size": report.sample_size,
            "evaluated_at": report.evaluated_at,
        },
    )

    alerts_created = 0
    for violation in report.violations:
        fairness_context = {}
        if violation.violation_type == "FAIRNESS":
            fairness_context = {
                "protected_attribute": payload["sensitive_feature_name"],
                "compared_groups": list(dict.fromkeys(payload["sensitive_feature_values"])),
                "affected_feature": payload["sensitive_feature_name"],
            }
        await RegistryService.create_alert(
            session,
            system_uuid,
            {
                "alert_type": "FAIRNESS_VIOLATION" if violation.violation_type == "FAIRNESS" else "INPUT_DRIFT",
                "severity": violation.severity,
                "title": f"{violation.metric.replace('_', ' ').title()} Violation",
                "description": violation.description,
                "payload": {
                    "metric": violation.metric,
                    "value": violation.value,
                    "threshold": violation.threshold,
                    "affected_feature": violation.affected_feature,
                    **fairness_context,
                },
                "regulatory_references": [violation.regulatory_reference],
            },
        )
        alerts_created += 1

    snapshot_response = FairnessSnapshotResponse.model_validate(snapshot)
    violations_response = [
        ViolationSchema(
            metric=v.metric,
            value=v.value,
            threshold=v.threshold,
            severity=v.severity,
            regulatory_reference=v.regulatory_reference,
        )
        for v in report.violations
    ]

    return {
        "evaluation": EvaluationResponse(
            system_id=system_id,
            snapshot=snapshot_response,
            violations=violations_response,
            alerts_created=alerts_created,
            group_metrics=group_metrics,
            drift_details=drift_details,
            summary=(
                f"Evaluated {len(payload['y_true'])} samples using trained {payload.get('domain', 'model')} engine. "
                f"DP: {report.demographic_parity_diff:.4f}, "
                f"EO: {report.equalized_odds_diff:.4f}, "
                f"PSI: {report.psi_overall:.4f}"
            ),
        ).model_dump(),
        "batch_meta": payload.get("_meta", {}),
    }


@router.get("/info")
async def model_info(
    system_id: Optional[str] = None,
    domain: Optional[str] = None,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """
    Get real trained model metadata, performance metrics, and registry context.
    Never returns fabricated metrics for unlinked custom models.
    """
    try:
        from argus.core.registry.models import AISystem, FairnessSnapshot

        if domain and domain in DOMAIN_SPECS:
            base_info = get_domain_model_info(domain)
        elif not system_id:
            base_info = get_domain_model_info("credit")
            base_info["available_domains"] = [
                {"domain": key, "display_name": spec["display_name"], "model_type": spec["model_type"]}
                for key, spec in DOMAIN_SPECS.items()
            ]
            return base_info

        if not system_id:
            base_info["available_domains"] = [
                {"domain": key, "display_name": spec["display_name"], "model_type": spec["model_type"]}
                for key, spec in DOMAIN_SPECS.items()
            ]
            return base_info

        result = await session.execute(
            select(AISystem).where(AISystem.system_id == system_id, AISystem.is_active.is_(True))
        )
        system = result.scalar_one_or_none()
        if not system:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"System not found: {system_id}",
            )

        snap_result = await session.execute(
            select(FairnessSnapshot)
            .where(FairnessSnapshot.system_id == system.id)
            .order_by(FairnessSnapshot.evaluated_at.desc())
            .limit(1)
        )
        snapshot = snap_result.scalars().first()
        compliance = await compute_compliance_summary(session, system)

        sys_context = {
            "system_id": system.system_id,
            "system_name": system.name,
            "risk_tier": system.risk_tier.value if hasattr(system.risk_tier, "value") else str(system.risk_tier),
            "owner_team": system.owner_team,
            "jurisdictions": system.jurisdictions,
            "compliance_score": compliance["compliance_score"],
            "open_alerts_count": compliance["open_alerts"],
            "available_domains": [
                {"domain": key, "display_name": spec["display_name"], "model_type": spec["model_type"]}
                for key, spec in DOMAIN_SPECS.items()
            ],
            "latest_snapshot": {
                "demographic_parity_diff": snapshot.demographic_parity_diff,
                "equalized_odds_diff": snapshot.equalized_odds_diff,
                "calibration_diff": snapshot.calibration_diff,
                "psi_score": snapshot.psi_score,
                "sample_size": snapshot.sample_size,
                "drifted_features": snapshot.drifted_features or [],
                "metrics_detail": snapshot.metrics_detail or {},
                "evaluated_at": snapshot.evaluated_at.isoformat() if snapshot.evaluated_at else None,
            } if snapshot else None,
        }

        resolved_domain = domain if (domain and domain in DOMAIN_SPECS) else detect_domain(
            system.name or "", system.purpose or "", system.model_type or ""
        )

        if resolved_domain:
            info = get_domain_model_info(resolved_domain)
            info.update(sys_context)
            return info

        # Honest empty state when a custom system has no attached local scikit-learn artifact
        return {
            "domain": None,
            "has_local_model": False,
            "display_name": system.name,
            "model_type": system.model_type or "External / Unlinked Architecture",
            "framework": "External Model Endpoint",
            "feature_names": [],
            "feature_descriptions": {},
            "feature_defaults": {},
            "feature_importances": {},
            "presets": {},
            "output_type": system.output_type or "unknown",
            "output_labels": {},
            "hyperparameters": {},
            "training_metrics": {},
            "trained_at": system.registered_at.isoformat() if system.registered_at else None,
            "model_hash": None,
            "disclaimer": (
                "No local scikit-learn binary is attached to this custom system. "
                "Select a sandbox benchmark adapter to test predictions/drift, or submit production evaluation batches via /api/v1/monitoring/evaluate."
            ),
            **sys_context,
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get model info: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to load model info: {str(e)}",
        )


@router.post("/predict")
async def predict(
    payload: dict[str, Any] = Body(...),
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """
    Run a real prediction with per-feature/token attribution explainability.
    Supports `domain` (`credit`, `fraud`, `mortgage`, `nlp_intent`), `system_id`
    auto-detection, or flat credit scoring feature payloads.
    """
    try:
        from argus.core.registry.models import AISystem

        domain = payload.get("domain")
        features = payload.get("features") if isinstance(payload.get("features"), dict) else payload

        if not domain and payload.get("system_id"):
            res = await session.execute(
                select(AISystem).where(AISystem.system_id == payload["system_id"])
            )
            system = res.scalar_one_or_none()
            if system:
                domain = detect_domain(system.name or "", system.purpose or "", system.model_type or "")

        if not domain:
            if "input_text" in features:
                domain = "nlp_intent"
            elif "TransactionAmount" in features:
                domain = "fraud"
            elif "LTV_Ratio" in features:
                domain = "mortgage"
            else:
                domain = "credit"

        if domain not in DOMAIN_SPECS:
            raise HTTPException(status_code=400, detail=f"Unknown domain: {domain}")

        return predict_for_domain(domain, features)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Prediction failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Prediction failed: {str(e)}",
        )


@router.post("/generate-batch")
async def generate_batch_payload(
    request: BatchEvalRequest,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """Generate a real model-scored batch evaluation payload for a domain."""
    try:
        from argus.core.registry.models import AISystem

        domain = request.domain
        if not domain:
            res = await session.execute(
                select(AISystem).where(AISystem.system_id == request.system_id)
            )
            sys_obj = res.scalar_one_or_none()
            domain = detect_domain(sys_obj.name, sys_obj.purpose, sys_obj.model_type or "") if sys_obj else "credit"
        domain = domain or "credit"
        payload = generate_domain_evaluation_batch(
            domain=domain,
            n_samples=request.n_samples,
            drift_magnitude=request.drift_magnitude,
        )
        payload["system_id"] = request.system_id
        return payload
    except Exception as e:
        logger.error(f"Batch generation failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Batch generation failed: {str(e)}",
        )


@router.post("/run-evaluation")
async def run_evaluation(
    request: BatchEvalRequest,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """Generate cohort data for the system's domain, score it with the real trained model, and persist snapshot/alerts."""
    try:
        from argus.core.registry.models import AISystem

        domain = request.domain
        if not domain:
            res = await session.execute(
                select(AISystem).where(AISystem.system_id == request.system_id, AISystem.is_active.is_(True))
            )
            sys_obj = res.scalar_one_or_none()
            if sys_obj:
                domain = detect_domain(sys_obj.name or "", sys_obj.purpose or "", sys_obj.model_type or "")
        domain = domain or "credit"

        payload = generate_domain_evaluation_batch(
            domain=domain,
            n_samples=request.n_samples,
            drift_magnitude=request.drift_magnitude,
        )
        payload["system_id"] = request.system_id
        return await _run_evaluation_payload(session, request.system_id, payload)
    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"Run-evaluation failed: {e}\n{traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Evaluation failed: {str(e)}",
        )


@router.post("/retrain")
async def retrain_model(
    domain: str = "credit",
    current_user: dict = Depends(get_current_user),
):
    """Force re-train one or all sandbox domain models and return refreshed metadata."""
    try:
        if domain == "all":
            for key in DOMAIN_SPECS:
                train_domain_model(key, force_retrain=True)
            return get_domain_model_info("credit")
        if domain not in DOMAIN_SPECS:
            raise HTTPException(status_code=400, detail=f"Unknown domain: {domain}")
        train_domain_model(domain, force_retrain=True)
        return get_domain_model_info(domain)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Retrain failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Retrain failed: {str(e)}",
        )


@router.post("/reset-demo")
async def reset_demo(
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """
    Idempotently seed and verify the reference banking governance portfolio,
    ensure accurate EU AI Act classifications, and run initial real evaluations.
    """
    try:
        from argus.core.agents.registrar import RegistrarAgent
        from argus.core.agents.risk_classifier import RiskClassifierAgent
        from argus.core.registry.models import AISystem
        from argus.core.registry.service import RegistryService
        from argus.core.schemas import AISystemCreate

        registrar = RegistrarAgent(settings)
        classifier = RiskClassifierAgent(settings)

        portfolio = [
            AISystemCreate(
                name="Apex Retail Credit Decisioning Engine v2.4",
                version="2.4.0",
                purpose=(
                    "Evaluates retail loan default probability and creditworthiness for consumer credit applications "
                    "using applicant banking history, revolving credit utilization, and credit bureau scoring. "
                    "Outputs binary credit approval recommendations and risk-adjusted pricing."
                ),
                model_type="gradient_boosting",
                output_type="binary_classification",
                owner_team="Retail Lending & Credit Risk AI",
                owner_email="credit-risk-ai@axiom-demo.local",
                data_sources=["core_banking_ledger", "credit_bureau", "open_banking_transactions", "applicant_payroll"],
                affected_demographics=["age", "income_bracket", "gender", "regional_jurisdiction"],
                jurisdictions=["EU"],
            ),
            AISystemCreate(
                name="Apex Sentinel Transaction Fraud & AML Shield",
                version="3.1.0",
                purpose=(
                    "Real-time transaction classification engine for SEPA credit transfers, card payments, and SWIFT transfers. "
                    "Detects fraudulent patterns, unauthorized card velocity, and AML money mule structuring, with automated transaction suspension."
                ),
                model_type="random_forest",
                output_type="binary_classification",
                owner_team="Financial Crime & Fraud Operations",
                owner_email="fraud-defense@axiom-demo.local",
                data_sources=["realtime_sepa_stream", "device_fingerprints", "geolocation_telemetry", "merchant_category_codes"],
                affected_demographics=["cross_border_region", "transaction_velocity_tier"],
                jurisdictions=["EU"],
            ),
            AISystemCreate(
                name="Apex Mortgage Underwriter AI v1.8",
                version="1.8.0",
                purpose=(
                    "Underwrites residential and commercial real estate mortgages. "
                    "Computes loan-to-value (LTV) limits, debt-service coverage ratios (DSCR), and applicant repayment resilience under macroeconomic stress."
                ),
                model_type="gradient_boosting",
                output_type="binary_classification",
                owner_team="Real Estate & Mortgage Capital",
                owner_email="mortgage-governance@axiom-demo.local",
                data_sources=["property_valuation_cadastre", "tax_returns", "employment_contracts", "central_credit_register"],
                affected_demographics=["age", "family_status", "property_postal_code"],
                jurisdictions=["EU"],
            ),
            AISystemCreate(
                name="Apex Virtual Financial Advisor (Aura)",
                version="1.2.0",
                purpose=(
                    "Conversational generative AI assistant embedded in the Mobile Banking app. "
                    "Provides natural language explanation of account transactions, answers savings and investment inquiries, "
                    "and guides clients through digital banking services without executing credit decisions."
                ),
                model_type="nlp",
                output_type="multiclass",
                owner_team="Digital Customer Channels",
                owner_email="aura-governance@axiom-demo.local",
                data_sources=["knowledge_base", "banking_product_disclosures", "faq_catalogs"],
                affected_demographics=[],
                jurisdictions=["EU"],
            ),
        ]

        seeded_systems = []
        credit_system = None

        for payload in portfolio:
            result = await session.execute(
                select(AISystem).where(
                    AISystem.name == payload.name,
                    AISystem.is_active.is_(True),
                ).order_by(AISystem.registered_at.desc())
            )
            existing = result.scalars().first()

            if existing:
                risk_result = await classifier.classify(
                    system_id=existing.system_id,
                    name=existing.name,
                    purpose=existing.purpose,
                    model_type=existing.model_type,
                    output_type=existing.output_type,
                    data_sources=existing.data_sources or [],
                    affected_demographics=existing.affected_demographics or [],
                    jurisdictions=existing.jurisdictions or ["EU"],
                )
                await RegistryService.update_classification(
                    session, existing.system_id, risk_result.to_dict()
                )
                seeded_systems.append(existing)
                if "Credit" in existing.name:
                    credit_system = existing
            else:
                enriched_payload, model_card = await registrar.process(payload)
                risk_result = await classifier.classify(
                    system_id=enriched_payload.name,
                    name=enriched_payload.name,
                    purpose=enriched_payload.purpose,
                    model_type=enriched_payload.model_type,
                    output_type=enriched_payload.output_type,
                    data_sources=enriched_payload.data_sources,
                    affected_demographics=enriched_payload.affected_demographics,
                    jurisdictions=enriched_payload.jurisdictions,
                )
                system = await RegistryService.register_system(
                    session=session,
                    payload=enriched_payload,
                    risk_result=risk_result.to_dict(),
                    model_card=model_card,
                )
                seeded_systems.append(system)
                if "Credit" in system.name:
                    credit_system = system

        eval_result = await run_evaluation(
            request=BatchEvalRequest(
                system_id=credit_system.system_id,
                domain="credit",
                n_samples=1000,
                drift_magnitude=0.45,
            ),
            session=session,
            current_user=current_user,
        )

        return {
            "status": "success",
            "message": f"Governance portfolio verified with {len(seeded_systems)} active systems and fresh model evaluation.",
            "system_id": credit_system.system_id,
            "system_name": credit_system.name,
            "systems": [
                {
                    "system_id": s.system_id,
                    "name": s.name,
                    "risk_tier": s.risk_tier.value if hasattr(s.risk_tier, "value") else str(s.risk_tier),
                }
                for s in seeded_systems
            ],
            "evaluation": eval_result.get("evaluation", {}),
        }
    except Exception as e:
        logger.error(f"Reset demo failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Reset demo failed: {str(e)}",
        )
