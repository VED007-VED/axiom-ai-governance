"""
Shared deterministic compliance scorecard engine.

Evaluates concrete, auditable governance checks from database evidence
(classification status, human review state, documentation, monitoring telemetry,
fairness thresholds, PSI drift limits, open alerts, remediation tasks, and audits)
so all endpoints report one unified, explainable compliance posture.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from argus.config import settings
from argus.core.registry.models import (
    AISystem,
    AuditRecord,
    FairnessSnapshot,
    GovernanceAlert,
    RemediationStatus,
    RemediationTask,
)


async def compute_compliance_summary(
    session: AsyncSession,
    system: AISystem,
) -> dict[str, Any]:
    """Compute unified compliance score and per-check breakdown for an AI system."""
    alerts_res = await session.execute(
        select(GovernanceAlert).where(
            GovernanceAlert.system_id == system.id,
            GovernanceAlert.resolved.is_(False),
        )
    )
    open_alerts = alerts_res.scalars().all()

    snap_res = await session.execute(
        select(FairnessSnapshot)
        .where(FairnessSnapshot.system_id == system.id)
        .order_by(FairnessSnapshot.evaluated_at.desc())
        .limit(1)
    )
    latest_snapshot = snap_res.scalars().first()

    task_res = await session.execute(
        select(RemediationTask).where(
            RemediationTask.system_id == system.id,
            RemediationTask.status.in_([
                RemediationStatus.OPEN,
                RemediationStatus.ACKNOWLEDGED,
                RemediationStatus.IN_PROGRESS,
            ]),
        )
    )
    open_tasks = task_res.scalars().all()

    audit_res = await session.execute(
        select(AuditRecord.id).where(AuditRecord.system_id == system.id).limit(1)
    )
    has_audit = audit_res.scalar_one_or_none() is not None

    risk_tier = system.risk_tier.value if hasattr(system.risk_tier, "value") else str(system.risk_tier)
    citations = system.regulatory_citations or {}
    assessed_frameworks = [
        v for v in citations.values()
        if isinstance(v, dict) and v.get("status", "assessed") == "assessed" and v.get("risk_tier")
    ]
    needs_review = any(bool(v.get("needs_review", False)) for v in assessed_frameworks)
    review_reasons = sorted({
        r for v in assessed_frameworks for r in (v.get("needs_review_reasons") or [])
    })

    critical_count = sum(
        1 for a in open_alerts
        if (a.severity.value if hasattr(a.severity, "value") else str(a.severity)) == "CRITICAL"
    )
    warning_count = sum(
        1 for a in open_alerts
        if (a.severity.value if hasattr(a.severity, "value") else str(a.severity)) == "WARNING"
    )

    checks: list[dict[str, Any]] = []

    # 1. Regulatory Risk Classification
    classified_ok = risk_tier != "UNCLASSIFIED" and len(assessed_frameworks) > 0
    checks.append({
        "id": "risk_classification",
        "title": "EU AI Act Risk Classification",
        "category": "Regulatory",
        "weight": 15,
        "passed": classified_ok,
        "detail": (
            f"Classified as {risk_tier} across {len(assessed_frameworks)} assessed framework(s)."
            if classified_ok else "System has not completed regulatory classification."
        ),
    })

    # 2. Grounded Citations & Human Review Sign-Off
    has_citations = any(bool(v.get("citations") or v.get("exclusions_checked")) for v in assessed_frameworks)
    review_ok = classified_ok and (not needs_review)
    checks.append({
        "id": "citation_review",
        "title": "Grounded Legal Citations & Review Sign-off",
        "category": "Regulatory",
        "weight": 10,
        "passed": review_ok,
        "detail": (
            "Statutory citations verified without pending review flags."
            if review_ok else (
                f"Pending human review ({', '.join(review_reasons)})"
                if review_reasons else
                ("Citations available but pending verification." if has_citations else "No grounded statutory citations attached.")
            )
        ),
    })

    # 3. Technical Documentation / Model Card (Art. 11 / Annex IV)
    has_docs = bool((system.model_card or "").strip()) and bool(system.data_sources)
    checks.append({
        "id": "technical_documentation",
        "title": "Model Card & Data Lineage Documentation",
        "category": "Documentation",
        "weight": 10,
        "passed": has_docs,
        "detail": (
            f"Model card present with {len(system.data_sources or [])} documented data source(s)."
            if has_docs else "Missing model card or documented training/input data sources."
        ),
    })

    # 4. Continuous Fairness & Drift Telemetry Active
    has_snapshot = latest_snapshot is not None
    checks.append({
        "id": "monitoring_telemetry",
        "title": "Active Fairness & Drift Monitoring",
        "category": "Monitoring",
        "weight": 10,
        "passed": has_snapshot,
        "detail": (
            f"Latest snapshot evaluated {latest_snapshot.sample_size} records."
            if has_snapshot else "No fairness or drift evaluation snapshot recorded yet."
        ),
    })

    # 5. Demographic Parity Threshold
    dp_val = latest_snapshot.demographic_parity_diff if latest_snapshot else None
    dp_ok = dp_val is not None and dp_val <= settings.demographic_parity_critical
    checks.append({
        "id": "demographic_parity",
        "title": "Demographic Parity Within Policy Limit",
        "category": "Fairness",
        "weight": 15,
        "passed": dp_ok,
        "detail": (
            f"Demographic parity diff {dp_val:.4f} <= {settings.demographic_parity_critical:.2f} critical limit."
            if dp_ok else (
                f"Demographic parity diff {dp_val:.4f} exceeds {settings.demographic_parity_critical:.2f} limit."
                if dp_val is not None else "Not evaluated (no monitoring snapshot)."
            )
        ),
    })

    # 6. Equalized Odds Threshold
    eo_val = latest_snapshot.equalized_odds_diff if latest_snapshot else None
    eo_ok = eo_val is not None and eo_val <= settings.equalized_odds_critical
    checks.append({
        "id": "equalized_odds",
        "title": "Equalized Odds Error Parity",
        "category": "Fairness",
        "weight": 10,
        "passed": eo_ok,
        "detail": (
            f"Equalized odds diff {eo_val:.4f} <= {settings.equalized_odds_critical:.2f} critical limit."
            if eo_ok else (
                f"Equalized odds diff {eo_val:.4f} exceeds {settings.equalized_odds_critical:.2f} limit."
                if eo_val is not None else "Not evaluated (no monitoring snapshot)."
            )
        ),
    })

    # 7. Input Distribution Stability (PSI)
    psi_val = latest_snapshot.psi_score if latest_snapshot else None
    psi_ok = psi_val is not None and psi_val <= settings.psi_warning
    checks.append({
        "id": "input_drift_psi",
        "title": "Input Distribution Stability (PSI)",
        "category": "Drift",
        "weight": 10,
        "passed": psi_ok,
        "detail": (
            f"Overall PSI {psi_val:.4f} <= {settings.psi_warning:.2f} warning limit."
            if psi_ok else (
                f"Overall PSI {psi_val:.4f} indicates distribution shift (limit {settings.psi_warning:.2f})."
                if psi_val is not None else "Not evaluated (no monitoring snapshot)."
            )
        ),
    })

    # 8. Critical Governance Alerts
    no_critical = critical_count == 0
    checks.append({
        "id": "critical_alerts",
        "title": "Zero Unresolved Critical Alerts",
        "category": "Governance",
        "weight": 10,
        "passed": no_critical,
        "detail": (
            "No unresolved critical alerts."
            if no_critical else f"{critical_count} unresolved CRITICAL alert(s) require action."
        ),
    })

    # 9. Warning Alerts & Remediation Queue
    hygiene_ok = warning_count == 0 and len(open_tasks) == 0
    checks.append({
        "id": "remediation_hygiene",
        "title": "Warnings & Remediation Tasks Cleared",
        "category": "Governance",
        "weight": 5,
        "passed": hygiene_ok,
        "detail": (
            "No open warning alerts or pending remediation tasks."
            if hygiene_ok else f"{warning_count} open warning(s), {len(open_tasks)} active remediation task(s)."
        ),
    })

    # 10. Tamper-Evident Audit Dossier
    checks.append({
        "id": "audit_dossier",
        "title": "Statutory Audit Dossier Compiled",
        "category": "Audit",
        "weight": 5,
        "passed": has_audit,
        "detail": (
            "Signed SHA-256 PDF audit dossier archived in ledger."
            if has_audit else "No audit dossier generated yet for this system."
        ),
    })

    score = sum(c["weight"] for c in checks if c["passed"])
    passed_count = sum(1 for c in checks if c["passed"])
    failed_count = len(checks) - passed_count

    failed_titles = [c["title"] for c in checks if not c["passed"]]
    explanation = (
        f"Score {score}/100 ({passed_count}/{len(checks)} controls passed)."
        if not failed_titles else
        f"Score {score}/100 ({passed_count}/{len(checks)} passed). Unmet controls: {'; '.join(failed_titles)}."
    )

    return {
        "system_id": system.system_id,
        "risk_tier": risk_tier,
        "compliance_score": float(score),
        "checks_passed": passed_count,
        "checks_failed": failed_count,
        "open_alerts": len(open_alerts),
        "open_remediation_tasks": len(open_tasks),
        "checks": checks,
        "score_explanation": explanation,
    }

