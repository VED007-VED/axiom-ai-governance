"""
Monitoring router - fairness/drift evaluation, alert management,
unified compliance scorecards, and remediation task workflows.
"""
import logging
import traceback
import uuid
from datetime import datetime, timedelta
from typing import Optional

import numpy as np
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from argus.api.deps import get_current_user, get_session
from argus.config import settings
from argus.core.agents.drift_monitor import DriftFairnessMonitor
from argus.core.compliance import compute_compliance_summary
from argus.core.ml_engines import (
    compute_drift_distribution_details,
    compute_group_fairness_breakdown,
)
from argus.core.registry.models import AISystem, GovernanceAlert, RemediationTask
from argus.core.registry.service import RegistryService
from argus.core.schemas import (
    AlertResolveRequest,
    AlertResponse,
    ComplianceSummary,
    EvaluationRequest,
    EvaluationResponse,
    FairnessSnapshotResponse,
    RemediationTaskCreate,
    RemediationTaskUpdate,
    ViolationSchema,
)

logger = logging.getLogger(__name__)
router = APIRouter()

drift_monitor = DriftFairnessMonitor(settings)


@router.post("/evaluate", response_model=EvaluationResponse)
async def evaluate_system(
    request: EvaluationRequest,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """Run fairness and drift evaluation for a system and persist snapshots and alerts."""
    try:
        system_uuid = await RegistryService.get_system_uuid(session, request.system_id)
        if not system_uuid:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"System not found: {request.system_id}",
            )

        logger.info(f"Starting evaluation for {request.system_id}")

        y_true = np.array(request.y_true, dtype=int)
        y_pred = np.array(request.y_pred, dtype=int)
        y_proba = np.array(request.y_proba, dtype=float)

        if len(y_true) != len(y_pred) or len(y_pred) != len(y_proba):
            raise ValueError("Length mismatch in y_true, y_pred, y_proba")

        report = drift_monitor.evaluate(
            system_id=request.system_id,
            y_true=y_true.tolist(),
            y_pred=y_pred.tolist(),
            y_proba=y_proba.tolist(),
            sensitive_feature_name=request.sensitive_feature_name,
            sensitive_feature_values=request.sensitive_feature_values,
            reference_data=request.reference_data,
            current_data=request.current_data,
        )

        group_metrics = compute_group_fairness_breakdown(
            y_true.tolist(),
            y_pred.tolist(),
            y_proba.tolist(),
            request.sensitive_feature_values,
        )
        drift_details = compute_drift_distribution_details(
            request.reference_data,
            request.current_data,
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
                "sensitive_feature_name": request.sensitive_feature_name,
                "sample_size": report.sample_size,
                "evaluated_at": report.evaluated_at,
            },
        )

        alerts_created = 0
        for violation in report.violations:
            fairness_context = {}
            if violation.violation_type == "FAIRNESS":
                fairness_context = {
                    "protected_attribute": request.sensitive_feature_name,
                    "compared_groups": list(dict.fromkeys(request.sensitive_feature_values)),
                    "affected_feature": request.sensitive_feature_name,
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

        logger.info(f"Evaluation complete: {alerts_created} alerts created")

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

        return EvaluationResponse(
            system_id=request.system_id,
            snapshot=snapshot_response,
            violations=violations_response,
            alerts_created=alerts_created,
            group_metrics=group_metrics,
            drift_details=drift_details,
            summary=(
                f"Evaluated {len(y_true)} samples. DP: {report.demographic_parity_diff:.4f}, "
                f"EO: {report.equalized_odds_diff:.4f}, PSI: {report.psi_overall:.4f}"
            ),
        )

    except ValueError as e:
        logger.error(f"Invalid evaluation data: {e}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid data: {str(e)}",
        )
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Evaluation failed: {e}\n{traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Evaluation failed: {str(e)}",
        )


@router.get("/systems/{system_id}/snapshots", response_model=list[FairnessSnapshotResponse])
async def get_fairness_snapshots(
    system_id: str,
    limit: int = 30,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """Get fairness metric history for a system."""
    try:
        snapshots = await RegistryService.get_fairness_history(session, system_id, limit=limit)
        return [FairnessSnapshotResponse.model_validate(s) for s in snapshots]
    except Exception as e:
        logger.error(f"Failed to retrieve snapshots: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve snapshots",
        )


@router.get("/alerts", response_model=list[AlertResponse])
async def get_alerts(
    system_id: Optional[str] = None,
    severity: Optional[str] = None,
    resolved: bool = False,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """Get governance alerts with optional filtering."""
    try:
        alerts = await RegistryService.get_alerts(
            session,
            system_id=system_id,
            severity=severity,
            resolved=resolved,
        )
        return [AlertResponse.model_validate(a) for a in alerts]
    except Exception as e:
        logger.error(f"Failed to retrieve alerts: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve alerts",
        )


@router.get("/alerts/{alert_id}", response_model=AlertResponse)
async def get_alert(
    alert_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """Get a specific alert by ID."""
    try:
        try:
            alert_uuid = uuid.UUID(alert_id)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid alert ID format",
            )

        result = await session.execute(
            select(GovernanceAlert).where(GovernanceAlert.id == alert_uuid)
        )
        alert = result.scalar_one_or_none()
        if not alert:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Alert not found: {alert_id}",
            )
        return AlertResponse.model_validate(alert)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to retrieve alert: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve alert",
        )


@router.post("/alerts/{alert_id}/resolve", response_model=AlertResponse)
async def resolve_alert(
    alert_id: str,
    request: AlertResolveRequest,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """Mark an alert as resolved."""
    try:
        alert = await RegistryService.resolve_alert(session, alert_id)
        if not alert:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Alert not found: {alert_id}",
            )
        logger.info(f"Alert resolved: {alert_id} (by {request.resolved_by})")
        return AlertResponse.model_validate(alert)
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to resolve alert: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to resolve alert",
        )


@router.get("/systems/{system_id}/compliance", response_model=ComplianceSummary)
async def get_compliance_status(
    system_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """Get unified, explainable compliance status summary for a system."""
    try:
        system = await RegistryService.get_system(session, system_id)
        if not system:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"System not found: {system_id}",
            )

        summary = await compute_compliance_summary(session, system)
        return ComplianceSummary(**summary)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to get compliance status: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve compliance status",
        )


@router.get("/remediation-tasks")
async def list_remediation_tasks(
    system_id: Optional[str] = None,
    status_filter: Optional[str] = None,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """List remediation tasks with resolved system metadata."""
    tasks = await RegistryService.list_remediation_tasks(
        session, system_id=system_id, status=status_filter
    )
    sys_res = await session.execute(select(AISystem))
    systems_by_uuid = {s.id: s for s in sys_res.scalars().all()}
    return [
        {
            "id": str(t.id),
            "system_uuid": str(t.system_id),
            "system_id": systems_by_uuid[t.system_id].system_id if t.system_id in systems_by_uuid else str(t.system_id),
            "system_name": systems_by_uuid[t.system_id].name if t.system_id in systems_by_uuid else "Unknown System",
            "title": t.title,
            "description": t.description,
            "status": t.status.value if hasattr(t.status, "value") else str(t.status),
            "assigned_to": t.assigned_to,
            "due_date": t.due_date.isoformat() if t.due_date else None,
            "resolved_at": t.resolved_at.isoformat() if t.resolved_at else None,
            "created_at": t.created_at.isoformat() if t.created_at else None,
        }
        for t in tasks
    ]


@router.post("/remediation-tasks", status_code=status.HTTP_201_CREATED)
async def create_remediation_task(
    request: RemediationTaskCreate,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """Create a remediation task for a registered AI system."""
    system = await RegistryService.get_system(session, request.system_id)
    if not system:
        raise HTTPException(status_code=404, detail=f"System not found: {request.system_id}")
    task = await RegistryService.create_remediation_task(
        session,
        system_id_uuid=system.id,
        title=request.title,
        description=request.description or f"Remediation task assigned for {system.name}.",
        due_date=datetime.utcnow() + timedelta(days=request.due_days),
        assigned_to=request.assigned_to or system.owner_team,
    )
    return {
        "id": str(task.id),
        "system_id": system.system_id,
        "system_name": system.name,
        "title": task.title,
        "description": task.description,
        "status": task.status.value if hasattr(task.status, "value") else str(task.status),
        "assigned_to": task.assigned_to,
        "due_date": task.due_date.isoformat() if task.due_date else None,
        "created_at": task.created_at.isoformat() if task.created_at else None,
    }


@router.patch("/remediation-tasks/{task_id}")
async def update_remediation_task(
    task_id: str,
    request: RemediationTaskUpdate,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """Update remediation task status or owner."""
    try:
        task = await RegistryService.update_remediation_task(
            session, task_id, status_str=request.status, assigned_to=request.assigned_to
        )
    except KeyError:
        raise HTTPException(status_code=400, detail=f"Invalid remediation status: {request.status}")
    if not task:
        raise HTTPException(status_code=404, detail=f"Remediation task not found: {task_id}")
    return {
        "id": str(task.id),
        "status": task.status.value if hasattr(task.status, "value") else str(task.status),
        "assigned_to": task.assigned_to,
        "resolved_at": task.resolved_at.isoformat() if task.resolved_at else None,
    }
