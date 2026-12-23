"""Authenticated, bounded command endpoint for offline-first synchronization.

Each command commits independently. The response contains a canonical result per
operation; clients retry unknown outcomes with the same operation_id.
"""
import json
from typing import Any
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from backend.app.core.auth import principal
from backend.app.infrastructure.database.session import get_db_session

router = APIRouter()


class OfflineCommand(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation_id: UUID
    command_type: str = Field(min_length=1, max_length=80)
    entity_id: UUID | None = None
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

    results = []
    acknowledged_in_batch: set[UUID] = set()
    for item in data.operations:
        if any(dep in ids and dep not in acknowledged_in_batch for dep in item.depends_on):
            results.append({"operation_id": str(item.operation_id), "outcome": "deferred",
                            "error_code": "DEPENDENCY_NOT_ACKNOWLEDGED"})
            continue
        try:
            payload = item.payload
            key = "offline:" + str(item.operation_id)
            if item.command_type == "CITIZEN_CREATE_DRAFT":
                from backend.app.core.auth import Principal
                from backend.app.schemas.citizen import DraftCreate
                from backend.app.services.citizen_service import CitizenService
                if not actor.allows("citizen:self"):
                    raise HTTPException(403, "Citizen permission required")
                result = await CitizenService(db, actor.user_id).create_draft(
                    DraftCreate.model_validate(payload), key=key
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
