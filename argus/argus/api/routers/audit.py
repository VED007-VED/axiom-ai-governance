"""
Audit router - audit dossier generation, ledger retrieval, download, and cryptographic verification.
"""
import hashlib
import logging
import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from argus.api.deps import get_current_user, get_session
from argus.config import settings
from argus.core.agents.audit_generator import AuditGeneratorAgent
from argus.core.registry.models import AISystem, AuditRecord
from argus.core.registry.service import RegistryService
from argus.core.schemas import AuditRecordResponse, AuditRequest

logger = logging.getLogger(__name__)
router = APIRouter()

audit_generator = None


def _serialize_audit_record(
    record: AuditRecord,
    system_map: Optional[dict] = None,
) -> AuditRecordResponse:
    """Convert an ORM audit record into the API response schema with human-readable system context."""
    sys_obj = system_map.get(record.system_id) if system_map else None
    return AuditRecordResponse(
        id=str(record.id),
        system_id=str(record.system_id),
        system_slug=getattr(sys_obj, "system_id", None) if sys_obj else None,
        system_name=getattr(sys_obj, "name", None) if sys_obj else None,
        generated_by=record.generated_by,
        pdf_path=record.pdf_path,
        content_hash=record.content_hash,
        compliance_summary=record.compliance_summary,
        generated_at=record.generated_at,
    )


def _resolve_pdf_path(raw_path: str) -> Optional[Path]:
    """Resolve PDF path across host/container working directory layouts."""
    candidate = Path(raw_path)
    if candidate.exists():
        return candidate
    fallback = Path(settings.audit_output_dir) / candidate.name
    if fallback.exists():
        return fallback
    return None


@router.post("/generate-dossier", response_model=AuditRecordResponse, status_code=status.HTTP_201_CREATED)
async def generate_dossier(
    request: AuditRequest,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """Generate a complete regulator-ready PDF audit dossier for a system."""
    try:
        system = await RegistryService.get_system(session, request.system_id)
        if not system:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"System not found: {request.system_id}",
            )

        logger.info(f"Generating audit dossier for {request.system_id} (requested by {request.requested_by})")

        global audit_generator
        if audit_generator is None:
            audit_generator = AuditGeneratorAgent(settings)

        record = await audit_generator.generate(
            session,
            request.system_id,
            requested_by=request.requested_by,
        )

        if not record:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to generate audit dossier",
            )

        return _serialize_audit_record(record, {system.id: system})

    except HTTPException:
        raise
    except Exception as e:
        import traceback
        logger.error(f"Failed to generate audit dossier: {e}\n{traceback.format_exc()}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to generate audit dossier",
        )


@router.get("/records", response_model=list[AuditRecordResponse])
async def get_audit_records(
    system_id: Optional[str] = None,
    limit: int = 100,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """Get all audit records with optional system filtering."""
    try:
        query = select(AuditRecord).order_by(AuditRecord.generated_at.desc()).limit(limit)

        if system_id:
            system = await RegistryService.get_system(session, system_id)
            if system:
                query = query.where(AuditRecord.system_id == system.id)
            else:
                return []

        result = await session.execute(query)
        records = result.scalars().all()

        sys_res = await session.execute(select(AISystem))
        system_map = {s.id: s for s in sys_res.scalars().all()}

        return [_serialize_audit_record(r, system_map) for r in records]

    except Exception as e:
        logger.error(f"Failed to retrieve audit records: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve audit records",
        )


@router.get("/records/{record_id}", response_model=AuditRecordResponse)
async def get_audit_record(
    record_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """Get a specific audit record by ID."""
    try:
        try:
            record_uuid = uuid.UUID(record_id)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid record ID format",
            )

        result = await session.execute(select(AuditRecord).where(AuditRecord.id == record_uuid))
        record = result.scalar_one_or_none()
        if not record:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Audit record not found: {record_id}",
            )

        sys_res = await session.execute(select(AISystem).where(AISystem.id == record.system_id))
        sys_obj = sys_res.scalar_one_or_none()
        return _serialize_audit_record(record, {record.system_id: sys_obj} if sys_obj else None)

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to retrieve audit record: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve audit record",
        )


@router.get("/records/{record_id}/download")
async def download_audit_pdf(
    record_id: str,
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """Download the PDF audit dossier."""
    try:
        try:
            record_uuid = uuid.UUID(record_id)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid record ID format",
            )

        result = await session.execute(select(AuditRecord).where(AuditRecord.id == record_uuid))
        record = result.scalar_one_or_none()

        if not record:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Audit record not found: {record_id}",
            )

        if not record.pdf_path:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="PDF not available for this record",
            )

        pdf_path = _resolve_pdf_path(record.pdf_path)
        if not pdf_path:
            logger.error(f"PDF file not found: {record.pdf_path}")
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="PDF file not found on disk",
            )

        return FileResponse(
            path=pdf_path,
            filename=pdf_path.name,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{pdf_path.name}"'},
        )

    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Failed to download audit PDF: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to download PDF",
        )


@router.post("/records/{record_id}/verify")
async def verify_audit_pdf(
    record_id: str,
    file: UploadFile = File(...),
    session: AsyncSession = Depends(get_session),
    current_user: dict = Depends(get_current_user),
):
    """Cryptographically verify an uploaded PDF's SHA-256 hash against the stored ledger record."""
    try:
        try:
            record_uuid = uuid.UUID(record_id)
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid record ID format")

        result = await session.execute(select(AuditRecord).where(AuditRecord.id == record_uuid))
        record = result.scalar_one_or_none()
        if not record:
            raise HTTPException(status_code=404, detail=f"Audit record not found: {record_id}")

        content = await file.read()
        computed = hashlib.sha256(content).hexdigest()
        expected = (record.content_hash or "").strip().lower()
        verified = bool(expected) and computed == expected
        return {
            "record_id": record_id,
            "verified": verified,
            "computed_sha256": computed,
            "expected_sha256": expected,
            "file_size_bytes": len(content),
        }
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Audit verification failed: {e}")
        raise HTTPException(status_code=500, detail="Verification failed")
