"""Authenticated, bounded command endpoint for offline-first synchronization.

Each command commits independently. The response contains a canonical result per
operation; clients retry unknown outcomes with the same operation_id.
"""
import json
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import or_, select
from sqlalchemy.dialects.postgresql import insert
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session
from backend.app.models.registry import (
    Citizen,
    Grievance,
    GrievanceAttachment,
    GrievanceCategory,
    GrievanceStatusHistory,
    IdempotencyRecord,
)
from backend.app.services.worker_isolation import case_filter

router = APIRouter()


class OfflineCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation_id: UUID
    command_type: str = Field(min_length=1, max_length=80)
    entity_type: str | None = Field(default=None, min_length=1, max_length=80)
    entity_id: UUID | None = None
    payload_version: int = Field(default=1, ge=1, le=1)
    base_version: int | None = Field(default=None, ge=0)
    payload: dict[str, Any]
    depends_on: list[UUID] = Field(default_factory=list, max_length=20)


class OfflineBatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    protocol_version: int = Field(ge=1, le=1)
    operations: list[OfflineCommand] = Field(min_length=1, max_length=20)


@router.post("/offline/sync")
async def synchronize(data: OfflineBatch, response: Response,
                      actor=Depends(principal), db=Depends(get_db_session)):
    response.headers["Cache-Control"] = "no-store"
    if not actor.user_id:
        raise HTTPException(403, "Authenticated user required")
    if sum(len(json.dumps(item.payload, default=str)) for item in data.operations) > 250_000:
        raise HTTPException(413, "Offline batch exceeds the payload limit")
    ids = [item.operation_id for item in data.operations]
    if len(set(ids)) != len(ids):
        raise HTTPException(422, "Duplicate operation IDs in batch")
    if any(item.operation_id in item.depends_on or len(set(item.depends_on)) != len(item.depends_on) for item in data.operations):
        raise HTTPException(422, "Invalid offline operation dependencies")

    results = []
    acknowledged_in_batch: set[UUID] = set()
    for item in data.operations:
        dependency_pending = any(dep in ids and dep not in acknowledged_in_batch for dep in item.depends_on)
        if not dependency_pending:
            for dependency in item.depends_on:
                completed_dependency = await db.scalar(select(IdempotencyRecord.id).where(
                    IdempotencyRecord.idempotency_key == "offline:" + str(dependency),
                    IdempotencyRecord.status == "completed",
                    or_(IdempotencyRecord.scope.like(f"user:{actor.user_id}:%"),
                        IdempotencyRecord.scope == f"citizen:{actor.user_id}:draft_create"),
                ).limit(1))
                if completed_dependency is None:
                    dependency_pending = True
                    break
        if dependency_pending:
            results.append({"operation_id": str(item.operation_id), "outcome": "deferred",
                            "error_code": "DEPENDENCY_NOT_ACKNOWLEDGED"})
            continue
        try:
            payload = item.payload
            key = "offline:" + str(item.operation_id)
            expected_entity = (
                "citizen_profile" if item.command_type == "CITIZEN_SAVE_PROFILE" else
                "grievance_draft" if item.command_type in ("CITIZEN_CREATE_DRAFT", "CITIZEN_CONFIRM_DRAFT") else
                "grievance" if item.command_type in (
                    "DEPARTMENT_ASSIGN_OFFICER", "OFFICER_CREATE_WORK_ORDER", "OFFICER_UPDATE_WORK_ORDER",
                    "OFFICER_PROPOSE_RESOLUTION", "OFFICER_APPROVE_RESOLUTION",
                    "CITIZEN_ACCEPT_RESOLUTION", "CITIZEN_DISPUTE_RESOLUTION",
                ) else None
            )
            if expected_entity is None or (item.entity_type is not None and item.entity_type != expected_entity):
                raise HTTPException(422, "Offline command entity type mismatch")
            version_value = payload.get("expected_draft_version") if item.command_type == "CITIZEN_CONFIRM_DRAFT" else payload.get("version")
            versioned = item.command_type not in ("CITIZEN_SAVE_PROFILE", "CITIZEN_CREATE_DRAFT")
            if versioned and (not isinstance(version_value, int) or isinstance(version_value, bool)
                              or (item.base_version is not None and item.base_version != version_value)):
                raise HTTPException(409, "Offline base version does not match the submitted command version")
            if not versioned and item.base_version is not None:
                raise HTTPException(422, "Unexpected base version for this offline command")
            if item.command_type == "CITIZEN_SAVE_PROFILE":
                if not actor.allows("citizen:self"):
                    raise HTTPException(403, "Citizen permission required")
                from backend.app.schemas.citizen import Profile
                from backend.app.services.citizen_service import CitizenService
                from backend.app.services.idempotency import execute_idempotent
                body = Profile.model_validate(payload)
                async def save_profile_operation():
                    stmt = insert(Citizen).values(user_id=actor.user_id, citizen_reference=uuid4().hex, **body.model_dump())
                    await db.execute(stmt.on_conflict_do_update(index_elements=[Citizen.user_id], set_=body.model_dump()))
                    profile = await db.scalar(select(Citizen).where(Citizen.user_id == actor.user_id))
                    return {"full_name": profile.full_name, "preferred_language": profile.preferred_language}
                result = await execute_idempotent(
                    db, actor_id=actor.user_id, scope="citizen.profile.save", key=key,
                    request_value=body.model_dump(mode="json"), operation=save_profile_operation,
                )
            elif item.command_type == "CITIZEN_CREATE_DRAFT":
                from backend.app.schemas.citizen import DraftCreate
                from backend.app.services.citizen_service import CitizenService
                if not actor.allows("citizen:self"):
                    raise HTTPException(403, "Citizen permission required")
                result = await CitizenService(db, actor.user_id).create_draft(
                    DraftCreate.model_validate(payload), key=key
                )
            elif item.command_type == "CITIZEN_CONFIRM_DRAFT":
                if not actor.allows("citizen:self") or item.entity_id is None:
                    raise HTTPException(403, "Citizen draft confirmation permission required")
                from backend.app.models.registry import IdempotencyRecord
                from backend.app.schemas.citizen import Confirm
                from backend.app.services.citizen_service import CitizenService
                async with db.begin():
                    draft_id = item.entity_id
                    if item.depends_on:
                        dependency = item.depends_on[0]
                        created = await db.scalar(select(IdempotencyRecord).where(
                            IdempotencyRecord.scope == f"citizen:{actor.user_id}:draft_create",
                            IdempotencyRecord.idempotency_key == "offline:" + str(dependency),
                            IdempotencyRecord.status == "completed",
                            IdempotencyRecord.resource_type == "grievance_draft",
                        ))
                        if not created or not created.resource_id:
                            raise HTTPException(409, "Offline draft creation has not been acknowledged")
                        draft_id = created.resource_id
                    body = Confirm.model_validate(payload)
                    result = await CitizenService(db, actor.user_id).confirm(
                        draft_id, body, key, transaction=False
                    )
            elif item.command_type == "DEPARTMENT_ASSIGN_OFFICER":
                if item.entity_id is None:
                    raise HTTPException(422, "Grievance reference required")
                from backend.app.api.v1.endpoints.execution import OfficerDesignation, assign_officer
                result = await assign_officer(item.entity_id, OfficerDesignation.model_validate(payload),
                                              key, actor, db)
            elif item.command_type == "OFFICER_CREATE_WORK_ORDER":
                if item.entity_id is None:
                    raise HTTPException(422, "Grievance reference required")
                from backend.app.api.v1.endpoints.execution import Order
                from backend.app.services import execution
                from backend.app.services.idempotency import execute_idempotent
                body = Order.model_validate(payload)
                result = await execute_idempotent(db, actor_id=actor.user_id,
                    scope="officer.work_order.create", key=key,
                    request_value={"grievance_id": str(item.entity_id), "body": body.model_dump(mode="json")},
                    operation=lambda: execution.create_order(db, item.entity_id, body, actor, transaction=False))
            elif item.command_type == "OFFICER_UPDATE_WORK_ORDER":
                if item.entity_id is None:
                    raise HTTPException(422, "Grievance reference required")
                from backend.app.api.v1.endpoints.execution import Update
                from backend.app.services import execution
                from backend.app.services.idempotency import execute_idempotent
                order_id = UUID(str(payload.get("order_id", "")))
                body = Update.model_validate({"version": payload.get("version"), "status": payload.get("status")})
                result = await execute_idempotent(db, actor_id=actor.user_id,
                    scope="officer.work_order.update", key=key,
                    request_value={"grievance_id": str(item.entity_id), "work_order_id": str(order_id),
                                   "body": body.model_dump(mode="json")},
                    operation=lambda: execution.update_order(db, item.entity_id, order_id, body, actor, transaction=False))
            elif item.command_type in ("OFFICER_PROPOSE_RESOLUTION", "OFFICER_APPROVE_RESOLUTION"):
                if item.entity_id is None:
                    raise HTTPException(422, "Grievance reference required")
                from backend.app.api.v1.endpoints.lifecycle import ResolutionAction, ResolutionProposal
                from backend.app.services.idempotency import execute_idempotent
                from backend.app.services.resolution import operate
                action = "propose" if item.command_type == "OFFICER_PROPOSE_RESOLUTION" else "approve"
                body = (ResolutionProposal if action == "propose" else ResolutionAction).model_validate(payload)
                if action == "propose" and any(
                    getattr(item, "before_photo", None) or getattr(item, "after_photo", None)
                    for item in body.evidence_items
                ):
                    raise HTTPException(422, "Use resumable evidence uploads for offline photos")
                result = await execute_idempotent(db, actor_id=actor.user_id,
                    scope="officer.resolution." + action, key=key,
                    request_value={"grievance_id": str(item.entity_id), "body": body.model_dump(mode="json")},
                    operation=lambda: operate(db, item.entity_id, body, actor, action, transaction=False))
            elif item.command_type in ("CITIZEN_ACCEPT_RESOLUTION", "CITIZEN_DISPUTE_RESOLUTION"):
                if item.entity_id is None:
                    raise HTTPException(422, "Grievance reference required")
                from backend.app.api.v1.endpoints.lifecycle import ResolutionAction
                from backend.app.services.idempotency import execute_idempotent
                from backend.app.services.resolution import operate
                body = ResolutionAction.model_validate(payload)
                action = "accept" if item.command_type == "CITIZEN_ACCEPT_RESOLUTION" else "dispute"
                result = await execute_idempotent(db, actor_id=actor.user_id,
                    scope="citizen.resolution." + action, key=key,
                    request_value={"grievance_id": str(item.entity_id), "body": body.model_dump(mode="json")},
                    operation=lambda: operate(db, item.entity_id, body, actor, action, transaction=False))
            else:
                results.append({"operation_id": str(item.operation_id), "outcome": "rejected",
                                "error_code": "UNSUPPORTED_OFFLINE_COMMAND"})
                continue
            acknowledged_in_batch.add(item.operation_id)
            results.append({"operation_id": str(item.operation_id), "outcome": "acknowledged",
                            "receipt": result})
        except HTTPException as exc:
            outcome = "conflict" if exc.status_code == 409 else "rejected"
            results.append({"operation_id": str(item.operation_id), "outcome": outcome,
                            "error_code": "SERVER_CONFLICT" if outcome == "conflict" else "SERVER_REJECTED"})
        except (ValidationError, ValueError, TypeError):
            results.append({"operation_id": str(item.operation_id), "outcome": "rejected",
                            "error_code": "INVALID_COMMAND_PAYLOAD"})
    return {"protocol_version": 1, "results": results}


@router.get("/offline/snapshot")
async def offline_snapshot(response: Response, offset: int = 0, limit: int = 100,
                           actor=Depends(principal), db=Depends(get_db_session)):
    """Return a bounded, freshly authorized server snapshot for the current device."""
    response.headers["Cache-Control"] = "no-store"
    if not actor.user_id:
        raise HTTPException(403, "Authenticated user required")
    if offset < 0 or offset > 10000 or limit < 1 or limit > 100:
        raise HTTPException(422, "Invalid snapshot page")
    server_time = datetime.now(timezone.utc)
    if actor.allows("citizen:self"):
        rows = (await db.execute(
            select(Grievance, GrievanceCategory.name)
            .join(Citizen, Citizen.id == Grievance.citizen_id)
            .join(GrievanceCategory, GrievanceCategory.id == Grievance.category_id)
            .where(Citizen.user_id == actor.user_id, case_filter())
            .order_by(Grievance.updated_at.desc(), Grievance.id)
            .offset(offset).limit(limit + 1)
        )).all()
        page = rows[:limit]
        ids = [row[0].id for row in page]
        events = (await db.execute(
            select(GrievanceStatusHistory)
            .where(GrievanceStatusHistory.grievance_id.in_(ids))
            .order_by(GrievanceStatusHistory.created_at, GrievanceStatusHistory.id)
        )).scalars().all() if ids else []
        event_map = {}
        for event in events:
            event_map.setdefault(str(event.grievance_id), []).append({
                "status": event.new_status, "at": event.created_at,
            })
        attachments = (await db.execute(
            select(GrievanceAttachment.id, GrievanceAttachment.grievance_id,
                   GrievanceAttachment.original_filename, GrievanceAttachment.content_type,
                   GrievanceAttachment.size_bytes, GrievanceAttachment.processing_status)
            .where(GrievanceAttachment.grievance_id.in_(ids))
        )).all() if ids else []
        attachment_map = {}
        for item in attachments:
            attachment_map.setdefault(str(item.grievance_id), []).append({
                "id": str(item.id), "file_name": item.original_filename,
                "content_type": item.content_type, "size_bytes": item.size_bytes,
                "status": item.processing_status,
            })
        grievances = [{
            "id": str(g.id), "reference": g.public_reference, "status": g.status,
            "version": g.version, "title": g.title, "description": g.description,
            "category": category, "locality": g.locality_code, "priority": g.priority,
            "submitted_at": g.submitted_at, "due_at": g.due_at,
            "timeline": event_map.get(str(g.id), []),
            "attachments": attachment_map.get(str(g.id), []),
        } for g, category in page]
        return {"protocol_version": 1, "role": "citizen", "server_time": server_time,
                "grievances": grievances, "work_orders": [],
                "has_more": len(rows) > limit, "next_offset": offset + len(page)}

    from backend.app.api.v1.endpoints.workspaces.common import capabilities
    caps = capabilities(actor)
    if not (caps.get("department") or caps.get("officer")):
        raise HTTPException(403, "Offline snapshots are not enabled for this role")
    mode = "department" if caps.get("department") else "officer"
    from backend.app.api.v1.endpoints.workspaces.staff import staff_grievances, queue
    grievances = await staff_grievances(
        mode=mode, offset=offset, limit=limit, search=None, state=None, actor=actor, db=db,
    )
    work_orders = await queue(offset=offset, limit=limit, actor=actor, db=db, case_id=None)
    return {"protocol_version": 1, "role": mode, "server_time": server_time,
            "grievances": grievances, "work_orders": work_orders,
            "has_more": len(grievances) == limit or len(work_orders) == limit,
            "next_offset": offset + limit}
