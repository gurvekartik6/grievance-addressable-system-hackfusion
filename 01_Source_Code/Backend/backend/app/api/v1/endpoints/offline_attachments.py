"""Resumable, owner-scoped multipart uploads for private grievance evidence."""
import asyncio
import base64
import re
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select, text

from backend.app.core.auth import principal
from backend.app.core.rate_limits import take_quota
from backend.app.infrastructure.database.session import get_db_session
from backend.app.models.registry import (
    EvidenceRecord, GrievanceAttachment, OfflineAttachmentUpload,
)
from backend.app.services.civic_access import audit, evidence_case
from backend.app.infrastructure import object_storage

router = APIRouter()
CHUNK_SIZE = 5 * 1024 * 1024
MAX_SIZE = 15 * 1024 * 1024
ALLOWED_TYPES = {"image/jpeg", "image/png"}


class Initiate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    grievance_id: UUID
    attachment_id: UUID
    file_name: str = Field(min_length=1, max_length=180)
    content_type: str = Field(min_length=1, max_length=120)
    size_bytes: int = Field(gt=0, le=MAX_SIZE)
    sha256_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    document_type: str | None = Field(default=None, min_length=1, max_length=160)


class PartRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    part_number: int = Field(ge=1, le=3)


class PartEntry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    part_number: int = Field(ge=1, le=3)
    etag: str = Field(min_length=1, max_length=256)


class Complete(BaseModel):
    model_config = ConfigDict(extra="forbid")
    parts: list[PartEntry] = Field(default_factory=list, max_length=3)


def _fail(status: int, message: str):
    raise HTTPException(status, message)


def _part_count(size: int) -> int:
    return (size + CHUNK_SIZE - 1) // CHUNK_SIZE


@router.post("/offline/attachments/initiate")
async def initiate(data: Initiate, response: Response,
                   actor=Depends(principal), db=Depends(get_db_session)):
    response.headers["Cache-Control"] = "no-store"
    if not actor.user_id or not actor.allows("citizen:self"):
        _fail(403, "Citizen permission required")
    if data.content_type.lower() not in ALLOWED_TYPES:
        _fail(415, "Only JPEG and PNG evidence is supported")
    if not re.fullmatch(r"[^/\\\\]{1,180}", data.file_name):
        _fail(422, "Invalid file name")
    if data.document_type is not None and not data.document_type.strip():
        _fail(422, "Document type cannot be blank")
    await take_quota(str(actor.user_id), "offline_attachment_initiate", 10)
    async with db.begin():
        await db.execute(
            text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
            {"key": "offline-evidence:" + str(data.grievance_id)},
        )
        existing = await db.scalar(select(OfflineAttachmentUpload).where(
            OfflineAttachmentUpload.attachment_id == data.attachment_id,
            OfflineAttachmentUpload.uploaded_by_user_id == actor.user_id,
        ))
        if existing:
            await evidence_case(db, existing.grievance_id, actor, True)
            attachment = await db.get(GrievanceAttachment, existing.attachment_id)
            existing_type = ((attachment.extracted_metadata or {}).get("document_type")
                             if attachment and isinstance(attachment.extracted_metadata, dict) else None)
            if (existing.grievance_id != data.grievance_id or existing.size_bytes != data.size_bytes
                    or existing.sha256_hash != data.sha256_hash or existing.status == "aborted"
                    or existing_type != data.document_type):
                _fail(409, "Attachment ID is already bound to another upload")
            return {"attachment_id": str(data.attachment_id),
                    "part_size": CHUNK_SIZE, "part_count": _part_count(existing.size_bytes),
                    "status": existing.status}
        photo_count = await db.scalar(select(func.count()).select_from(EvidenceRecord).where(
            EvidenceRecord.subject_type == "grievance",
            EvidenceRecord.subject_id == data.grievance_id,
            EvidenceRecord.evidence_type == "citizen_photo",
            EvidenceRecord.source_type == "CITIZEN_UPLOAD",
            EvidenceRecord.provenance["attachment_id"].astext.is_(None),
        ))
        attachment_count = await db.scalar(select(func.count()).select_from(GrievanceAttachment).where(
            GrievanceAttachment.grievance_id == data.grievance_id,
            GrievanceAttachment.processing_status.in_(["uploading", "pending", "available"]),
        ))
        if (photo_count or 0) + (attachment_count or 0) >= 3:
            _fail(409, "Citizen evidence limit reached")
    async with db.begin():
        grievance, category, _ = await evidence_case(db, data.grievance_id, actor, True)
        if grievance.status in ('closed', 'resolved', 'disputed', 'resolution_proposed'):
            _fail(409, 'Evidence upload is unavailable in the current grievance state')
        if data.document_type:
            from backend.app.services.governance import active_policy
            from backend.app.domain.policy import category_policy
            policy = await active_policy(db, category.id)
            config = category_policy(policy.rules, category)
            required = {str(value).casefold() for value in config.get("required_documents", [])}
            if required and data.document_type.casefold() not in required:
                _fail(422, "Document type is not required by the active department policy")
    key = f"grievances/{data.grievance_id}/evidence/{uuid4().hex}"
    upload_id = await asyncio.to_thread(
        object_storage.create_multipart, key, data.content_type.lower(),
        data.sha256_hash, str(actor.user_id),
    )
    attachment_id = data.attachment_id
    try:
        async with db.begin():
            await db.execute(text("SELECT pg_advisory_xact_lock(hashtext(:key))"),
                             {"key": "offline-evidence:" + str(data.grievance_id)})
            grievance, category, _ = await evidence_case(db, data.grievance_id, actor, True)
            if grievance.status in ('closed', 'resolved', 'disputed', 'resolution_proposed'):
                _fail(409, 'Evidence upload is unavailable in the current grievance state')
            if data.document_type:
                from backend.app.services.governance import active_policy
                from backend.app.domain.policy import category_policy
                policy = await active_policy(db, category.id)
                config = category_policy(policy.rules, category)
                required = {str(value).casefold() for value in config.get("required_documents", [])}
                if required and data.document_type.casefold() not in required:
                    _fail(422, "Document type is not required by the active department policy")
            existing = await db.scalar(select(OfflineAttachmentUpload).where(
                OfflineAttachmentUpload.attachment_id == attachment_id))
            if existing:
                _fail(409, "Attachment ID already exists")
            photo_count = await db.scalar(select(func.count()).select_from(EvidenceRecord).where(
                EvidenceRecord.subject_type == "grievance",
                EvidenceRecord.subject_id == data.grievance_id,
                EvidenceRecord.evidence_type == "citizen_photo",
                EvidenceRecord.source_type == "CITIZEN_UPLOAD",
                EvidenceRecord.provenance["attachment_id"].astext.is_(None),
            ))
            attachment_count = await db.scalar(select(func.count()).select_from(GrievanceAttachment).where(
                GrievanceAttachment.grievance_id == data.grievance_id,
                GrievanceAttachment.processing_status.in_(["uploading", "pending", "available"]),
            ))
            if (photo_count or 0) + (attachment_count or 0) >= 3:
                _fail(409, "Citizen evidence limit reached")
            db.add(GrievanceAttachment(
                id=attachment_id, grievance_id=data.grievance_id,
                uploaded_by_user_id=actor.user_id, object_key=key,
                original_filename=data.file_name, content_type=data.content_type.lower(),
                size_bytes=data.size_bytes, sha256_hash=data.sha256_hash,
                processing_status="uploading", extracted_metadata={"document_type": data.document_type},
            ))
            db.add(OfflineAttachmentUpload(
                id=uuid4(), grievance_id=data.grievance_id,
                uploaded_by_user_id=actor.user_id, attachment_id=attachment_id,
                object_key=key, multipart_upload_id=upload_id,
                original_filename=data.file_name, content_type=data.content_type.lower(),
                size_bytes=data.size_bytes, sha256_hash=data.sha256_hash,
                status="initiated", completed_parts=[],
                expires_at=datetime.now(timezone.utc) + timedelta(days=2),
            ))
            audit(db, actor, "citizen.attachment_upload_started",
                  "grievance", data.grievance_id,
                  after={"attachment_id": str(attachment_id), "size_bytes": data.size_bytes})
    except Exception:
        await asyncio.to_thread(object_storage.abort_multipart, key, upload_id)
        raise
    return {"attachment_id": str(attachment_id), "part_size": CHUNK_SIZE,
            "part_count": _part_count(data.size_bytes), "status": "initiated"}



@router.get("/citizen/grievances/{grievance_id}/evidence-requirements")
async def evidence_requirements(grievance_id: UUID, response: Response,
                                actor=Depends(principal), db=Depends(get_db_session)):
    response.headers["Cache-Control"] = "no-store"
    async with db.begin():
        grievance, category, _ = await evidence_case(db, grievance_id, actor, True)
        from backend.app.services.governance import active_policy
        from backend.app.domain.policy import category_policy
        policy = await active_policy(db, category.id)
        config = category_policy(policy.rules, category)
        required = list(config.get("required_documents", []))
        rows = (await db.scalars(select(EvidenceRecord.provenance["document_type"].astext).where(
            EvidenceRecord.subject_type == "grievance",
            EvidenceRecord.subject_id == grievance.id,
            EvidenceRecord.source_type == "CITIZEN_UPLOAD",
            EvidenceRecord.provenance["document_type"].astext.is_not(None),
            EvidenceRecord.verification_status != "rejected",
        ))).all()
        uploaded = sorted({str(value) for value in rows if value})
    return {"required_documents": required, "uploaded_document_types": uploaded,
            "policy_version": "V" + str(policy.version)}


@router.post("/offline/attachments/{attachment_id}/part-url")
async def part_url(attachment_id: UUID, data: PartRequest, response: Response,
                   actor=Depends(principal), db=Depends(get_db_session)):
    response.headers["Cache-Control"] = "no-store"
    async with db.begin():
        session = await db.scalar(select(OfflineAttachmentUpload).where(
            OfflineAttachmentUpload.attachment_id == attachment_id,
            OfflineAttachmentUpload.uploaded_by_user_id == actor.user_id,
        ).with_for_update())
        if not session or session.status not in ("initiated", "uploading"):
            _fail(404, "Upload session unavailable")
        if session.expires_at <= datetime.now(timezone.utc):
            _fail(410, "Upload session expired")
        await evidence_case(db, session.grievance_id, actor, True)
        if data.part_number > _part_count(session.size_bytes):
            _fail(422, "Part number exceeds expected upload size")
        session.status = "uploading"
        key, upload_id = session.object_key, session.multipart_upload_id
    url = await asyncio.to_thread(object_storage.part_url, key, upload_id, data.part_number)
    return {"url": url, "part_number": data.part_number,
            "expires_in": 600}


@router.get("/offline/attachments/{attachment_id}/parts")
async def list_uploaded_parts(attachment_id: UUID, response: Response,
                              actor=Depends(principal), db=Depends(get_db_session)):
    response.headers["Cache-Control"] = "no-store"
    async with db.begin():
        session = await db.scalar(select(OfflineAttachmentUpload).where(
            OfflineAttachmentUpload.attachment_id == attachment_id,
            OfflineAttachmentUpload.uploaded_by_user_id == actor.user_id,
        ))
        if not session or session.status not in ("initiated", "uploading"):
            _fail(404, "Upload session unavailable")
        if session.expires_at <= datetime.now(timezone.utc):
            _fail(410, "Upload session expired")
        await evidence_case(db, session.grievance_id, actor, True)
        key, upload_id, expected_hash = session.object_key, session.multipart_upload_id, session.sha256_hash
    head = await asyncio.to_thread(object_storage.head_if_exists, key)
    if head and head.get("Metadata", {}).get("original-sha256") == expected_hash:
        return {"parts": session.completed_parts or [], "part_count": _part_count(session.size_bytes), "completed": True}
    parts = await asyncio.to_thread(object_storage.list_parts, key, upload_id)
    return {"parts": parts, "part_count": _part_count(session.size_bytes), "completed": False}


@router.post("/offline/attachments/{attachment_id}/complete")
async def complete(attachment_id: UUID, data: Complete, response: Response,
                   actor=Depends(principal), db=Depends(get_db_session)):
    response.headers["Cache-Control"] = "no-store"
    async with db.begin():
        session = await db.scalar(select(OfflineAttachmentUpload).where(
            OfflineAttachmentUpload.attachment_id == attachment_id,
            OfflineAttachmentUpload.uploaded_by_user_id == actor.user_id,
        ).with_for_update())
        if not session:
            _fail(404, "Upload session unavailable")
        if session.status == "completed":
            return {"status": "uploaded", "attachment_id": str(attachment_id)}
        if session.status not in ("initiated", "uploading") or session.expires_at <= datetime.now(timezone.utc):
            _fail(410, "Upload session expired or unavailable")
        grievance, _, _ = await evidence_case(db, session.grievance_id, actor, True)
        if grievance.status in ('closed', 'resolved', 'disputed', 'resolution_proposed'):
            _fail(409, 'Evidence upload is unavailable in the current grievance state')
        expected_size = session.size_bytes
        expected_hash = session.sha256_hash
        key, upload_id = session.object_key, session.multipart_upload_id
    canonical = session.completed_parts or []
    head = await asyncio.to_thread(object_storage.head_if_exists, key)
    sanitized = None
    if head and head.get("Metadata", {}).get("original-sha256") == expected_hash:
        # S3 completion and sanitization already succeeded; only the DB commit was lost.
        sanitized_hash = head.get("Metadata", {}).get("sha256")
        sanitized = await asyncio.to_thread(object_storage.read_object, key)
        if sha256(sanitized).hexdigest() != sanitized_hash:
            _fail(422, "Previously completed evidence failed integrity verification")
    else:
        actual = await asyncio.to_thread(object_storage.list_parts, key, upload_id)
        supplied = sorted((item.model_dump() for item in data.parts), key=lambda item: item["part_number"])
        actual = sorted(actual, key=lambda item: item["part_number"])
        if len(actual) != _part_count(expected_size) or len(supplied) != len(actual):
            _fail(409, "Upload is incomplete; resume missing parts")
        total = 0
        canonical = []
        for index, (client_part, server_part) in enumerate(zip(supplied, actual), start=1):
            if set(client_part) != {"part_number", "etag"}:
                _fail(422, "Invalid multipart manifest")
            if client_part["part_number"] != index or server_part["part_number"] != index:
                _fail(409, "Multipart part sequence is invalid")
            if client_part["etag"].strip('"') != server_part["etag"].strip('"'):
                _fail(409, "Uploaded part checksum does not match storage")
            expected_part_size = min(CHUNK_SIZE, expected_size - (index - 1) * CHUNK_SIZE)
            if server_part["size"] != expected_part_size:
                _fail(409, "Uploaded part size does not match expected size")
            total += server_part["size"]
            canonical.append({"part_number": index, "etag": server_part["etag"]})
        if total != expected_size:
            _fail(409, "Uploaded object size does not match declaration")
        await asyncio.to_thread(object_storage.complete_multipart, key, upload_id, canonical)
        head = await asyncio.to_thread(object_storage.head_object, key)
        metadata = head.get("Metadata", {})
        if head.get("ContentLength") != expected_size or metadata.get("sha256") != expected_hash:
            _fail(422, "Stored evidence metadata failed integrity verification")
        raw = await asyncio.to_thread(object_storage.read_object, key)
        if len(raw) != expected_size or sha256(raw).hexdigest() != expected_hash:
            _fail(422, "Uploaded evidence checksum mismatch")
        try:
            from backend.app.services.photo_evidence import sanitize_photo
            encoded, sanitized_hash = await asyncio.to_thread(
                sanitize_photo, base64.b64encode(raw).decode("ascii"), max_input=20 * 1024 * 1024
            )
            sanitized = base64.b64decode(encoded, validate=True)
        except (ValueError, TypeError):
            _fail(422, "Evidence image is invalid or exceeds safe image limits")
        await asyncio.to_thread(
            object_storage.replace_with_sanitized_image, key, sanitized, expected_hash, sanitized_hash
        )
    async with db.begin():
        session = await db.scalar(select(OfflineAttachmentUpload).where(
            OfflineAttachmentUpload.attachment_id == attachment_id,
            OfflineAttachmentUpload.uploaded_by_user_id == actor.user_id,
        ).with_for_update())
        if not session:
            _fail(404, "Upload session unavailable")
        await evidence_case(db, session.grievance_id, actor, True)
        attachment = await db.get(GrievanceAttachment, attachment_id)
        if not attachment or attachment.object_key != key:
            _fail(409, "Attachment record mismatch")
        attachment.processing_status = "pending"
        attachment.content_type = "image/jpeg"
        attachment.size_bytes = len(sanitized)
        attachment.sha256_hash = sanitized_hash
        session.status = "completed"
        session.completed_parts = canonical
        db.add(EvidenceRecord(
            subject_type="grievance", subject_id=session.grievance_id,
            evidence_type="citizen_photo", source_type="CITIZEN_UPLOAD",
            source_reference=key, content_hash=sanitized_hash,
            summary="Citizen-uploaded public infrastructure evidence; unverified.",
            provenance={"object_key": key, "attachment_id": str(attachment_id),
                        "document_type": (attachment.extracted_metadata or {}).get("document_type"),
                        "storage": "private_s3"},
            verification_status="unverified",
        ))
        audit(db, actor, "citizen.attachment_upload_completed",
              "grievance", session.grievance_id,
              after={"attachment_id": str(attachment_id), "size_bytes": len(sanitized)})
    return {"status": "uploaded", "attachment_id": str(attachment_id),
            "verification": "unverified"}


@router.get("/workspace/grievances/{grievance_id}/attachments/{attachment_id}/download")
async def download(grievance_id: UUID, attachment_id: UUID, response: Response,
                   actor=Depends(principal), db=Depends(get_db_session)):
    response.headers["Cache-Control"] = "no-store"
    async with db.begin():
        await evidence_case(db, grievance_id, actor, False)
        attachment = await db.scalar(select(GrievanceAttachment).where(
            GrievanceAttachment.id == attachment_id,
            GrievanceAttachment.grievance_id == grievance_id,
        ))
        if not attachment or attachment.processing_status not in ("pending", "available"):
            _fail(404, "Evidence unavailable")
        key = attachment.object_key
    url = await asyncio.to_thread(object_storage.download_url, key)
    return {"url": url, "expires_in": 600, "verification": "unverified"}
