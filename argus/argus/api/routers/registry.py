"""
Registry router - AI system registration, classification, model cards, and regulatory updates.
"""
import logging
import tempfile
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from argus.api.deps import get_current_user, get_session
from argus.config import settings
from argus.core.agents.reg_propagation import RegPropagationAgent
from argus.core.agents.registrar import RegistrarAgent
from argus.core.agents.risk_classifier import RiskClassifierAgent
from argus.core.registry.service import DuplicateRegistrationError, RegistryService
from argus.core.schemas import (
    AISystemCreate,
    AISystemResponse,
    AISystemSummary,
    RegulatoryUpdateSubmit,
)

logger = logging.getLogger(__name__)
router = APIRouter()

# Agents instantiated lazily to avoid heavy imports at module import time
registrar_agent = None
risk_classifier_agent = None


def _get_registrar_agent() -> RegistrarAgent:
    global registrar_agent
    if registrar_agent is None:
        registrar_agent = RegistrarAgent(settings)
    return registrar_agent


def _get_risk_classifier_agent() -> RiskClassifierAgent:
    global risk_classifier_agent
    if risk_classifier_agent is None:
        risk_classifier_agent = RiskClassifierAgent(settings)
    return risk_classifier_agent


def _serialize_summary(system) -> AISystemSummary:
    citations = getattr(system, "regulatory_citations", None) or {}
    needs_review = any(
        bool(item.get("needs_review", False))
        for item in citations.values()
        if isinstance(item, dict) and item.get("status", "assessed") != "not_assessed_no_corpus"
    )
    risk_tier = system.risk_tier.value if hasattr(system.risk_tier, "value") else str(system.risk_tier)
    return AISystemSummary(
        system_id=system.system_id,
        name=system.name,
        risk_tier=risk_tier,
        owner_team=system.owner_team,
        jurisdictions=system.jurisdictions or [],
        monitoring_enabled=bool(system.monitoring_enabled),
        registered_at=system.registered_at,
        version=getattr(system, "version", "1.0.0") or "1.0.0",
        purpose=(getattr(system, "purpose", "") or "")[:240],
        model_type=getattr(system, "model_type", None),
        needs_review=needs_review,
    )


@router.post("/systems", response_model=AISystemResponse, status_code=status.HTTP_201_CREATED)
async def register_system(
    payload: AISystemCreate,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """Register a new AI system with enrichment, risk classification, and model card generation."""
    try:
        logger.info(f"Registering system: {payload.name} (by {current_user['username']})")
        await RegistryService.ensure_registration_available(session, payload.name, payload.version)

        enriched_payload, model_card = await _get_registrar_agent().process(payload)
        logger.info(f"Registrar enrichment complete for {payload.name}")

        classification_result = await _get_risk_classifier_agent().classify(
            system_id=enriched_payload.name,
            name=enriched_payload.name,
            purpose=enriched_payload.purpose,
            model_type=enriched_payload.model_type,
            output_type=enriched_payload.output_type,
            data_sources=enriched_payload.data_sources,
            affected_demographics=enriched_payload.affected_demographics,
            jurisdictions=enriched_payload.jurisdictions,
        )
        logger.info(f"Risk classification complete: {classification_result.overall_risk_tier}")

        system = await RegistryService.register_system(
            session,
            enriched_payload,
            classification_result.to_dict(),
            model_card,
        )
        logger.info(f"System registered: {system.system_id}")
        return AISystemResponse.model_validate(system)

    except DuplicateRegistrationError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e)) from None
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"System registration failed: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Registration failed: {str(e)}",
        )


@router.get("/systems", response_model=list[AISystemSummary])
async def list_systems(
    risk_tier: Optional[str] = None,
    jurisdiction: Optional[str] = None,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """List all registered AI systems with optional filtering."""
    try:
        systems = await RegistryService.list_systems(
            session,
            risk_tier=risk_tier,
            jurisdiction=jurisdiction,
        )
        return [_serialize_summary(s) for s in systems]
    except Exception as e:
        logger.error(f"Failed to list systems: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve systems",
        )


@router.get("/systems/{system_id}", response_model=AISystemResponse)
async def get_system(
    system_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """Get detailed information for a specific AI system."""
    try:
        system = await RegistryService.get_system(session, system_id)
        if not system:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"System not found: {system_id}",
            )
        return AISystemResponse.model_validate(system)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get system: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve system",
        )


@router.delete("/systems/{system_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_system(
    system_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """Soft delete an AI system (marks as inactive)."""
    try:
        deleted = await RegistryService.soft_delete(session, system_id)
        if not deleted:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"System not found: {system_id}",
            )
        logger.info(f"System deleted: {system_id} (by {current_user['username']})")
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to delete system: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete system",
        )


@router.post("/systems/{system_id}/reclassify", response_model=AISystemResponse)
async def reclassify_system(
    system_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """Re-run risk classification for a system."""
    try:
        system = await RegistryService.get_system(session, system_id)
        if not system:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"System not found: {system_id}",
            )

        classification_result = await _get_risk_classifier_agent().classify(
            system_id=system_id,
            name=system.name,
            purpose=system.purpose,
            model_type=system.model_type,
            output_type=system.output_type,
            data_sources=system.data_sources or [],
            affected_demographics=system.affected_demographics or [],
            jurisdictions=system.jurisdictions or ["EU"],
        )

        updated_system = await RegistryService.update_classification(
            session,
            system_id,
            classification_result.to_dict(),
        )

        logger.info(f"System reclassified: {system_id} -> {classification_result.overall_risk_tier}")
        return AISystemResponse.model_validate(updated_system)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to reclassify system: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to reclassify system: {str(e)}",
        )


@router.get("/systems/{system_id}/model-card")
async def get_model_card(
    system_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """Get the model card for a system in Markdown format."""
    try:
        system = await RegistryService.get_system(session, system_id)
        if not system:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"System not found: {system_id}",
            )

        return {
            "system_id": system_id,
            "model_card": system.model_card or "No model card available",
            "llm_provider": next((line.split(": ", 1)[1] for line in reversed((system.model_card or "").splitlines()) if line.startswith("LLM provider: ")), "none"),
            "llm_model": next((line.split(": ", 1)[1] for line in reversed((system.model_card or "").splitlines()) if line.startswith("LLM model: ")), None),
            "needs_review": next((line.split(": ", 1)[1].lower() == "true" for line in reversed((system.model_card or "").splitlines()) if line.startswith("Needs review: ")), True),
        }

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to retrieve model card: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve model card",
        )


@router.get("/regulatory-updates")
async def list_regulatory_updates(
    limit: int = 30,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """List ingested regulatory updates."""
    updates = await RegistryService.list_regulatory_updates(session, limit=limit)
    return [
        {
            "id": str(u.id),
            "framework": u.framework,
            "title": u.title,
            "summary": u.summary,
            "affected_articles": u.affected_articles or [],
            "ingested_at": u.ingested_at.isoformat() if u.ingested_at else None,
        }
        for u in updates
    ]


@router.post("/regulatory-updates/propagate", status_code=status.HTTP_201_CREATED)
async def propagate_regulatory_update(
    request: RegulatoryUpdateSubmit,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """Analyze a regulatory update and create remediation tasks and alerts for affected systems."""
    agent = RegPropagationAgent(settings)
    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_file = Path(tmp_dir) / "update.txt"
        tmp_file.write_text(request.content, encoding="utf-8")
        tasks_created = await agent.process_file(tmp_file, session)
    return {
        "status": "propagated",
        "tasks_created": tasks_created,
        "impact_assessment": agent.last_impact_result,
    }
