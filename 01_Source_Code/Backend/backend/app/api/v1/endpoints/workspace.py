"""Stable workspace router; implementation is grouped by responsibility."""
from fastapi import APIRouter
from backend.app.api.v1.endpoints.workspaces import account, staff, department

# Retain public helpers and callable names used by existing clients and tests.
from backend.app.api.v1.endpoints.workspaces.common import capabilities, scope_filter, department_scope
from backend.app.api.v1.endpoints.workspaces.account import PUBLIC_STATES, access, role_context, timeline, notifications, read_notification
from backend.app.api.v1.endpoints.workspaces.staff import queue, staff_grievances, department_options, incident_relationships
from backend.app.api.v1.endpoints.workspaces.department import assignee_options, department_detail, support_directory, support_requests

router = APIRouter()
for module in (account, staff, department):
    router.include_router(module.router)
