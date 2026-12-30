"""Bounded citizen assistance, public-infrastructure evidence and governed jurisdiction transfer."""

import asyncio
import base64
import hmac
import secrets
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import String, cast, func, or_, select, text

from backend.app.agents.assistance import protected_description, rank_imported_categories
from backend.app.core.rate_limits import take_quota
from backend.app.models.registry import (
    Assignment,
    AuditLog,
    Citizen,
    Department,
    EvidenceRecord,
    Grievance,
    GrievanceCategory,
    GrievanceDepartment,
    GrievanceRelation,
    GrievanceStatusHistory,
    HumanReview,
    IdempotencyRecord,
    Notification,
    OutboxEvent,
    Permission,
    RolePermission,
    SLARecord,
    User,
    UserRole,
    WorkflowExecution,
    WorkOrder,
)
from backend.app.services.citizen_service import CitizenService
from backend.app.services.field_access import field_only, require_assigned
from backend.app.services.governance import active_policy, context
from backend.app.services.photo_evidence import sanitize_photo
from backend.app.services.worker_isolation import case_filter, staff_filter

CONSENT = "civic:assisted_consent"
TRANSFER = "civic:jurisdiction_transfer"


def now():
    return datetime.now(timezone.utc)


def fail(status=409, message="Case state or version conflict"¶»§q«^uá¥ÍÑÌ ¤°(€€€€€€€Í•±•Ğ¡!Õµ…¹I•Ù¥•Ü¹¥¤¹İ¡•É”¡!Õµ…¹I•Ù¥•Ü¹ÍÕ‰©•Ñ}¥€ôôœ¹¥¤¹•á¥ÍÑÌ ¤°(€€€€¤(€€€¥˜…İ…¥Ğ‘ˆ¹Í…±…È¡Í•±•Ğ¡‰±½­•¤¤è(€€€€€€€™…¥° ĞÀä°€‰QÉ…¹Í™•ÈÉ•ÅÕ¥É•Ì…¸½É‘¥¹…ÉäÕ¹…ÍÍ¥¹•ÑÉ¥…”…Í”ˆ¤(€€€¥˜…İ…¥Ğ‘ˆ¹Í…±…È (€€€€€€€Í•±•Ğ¡]½É­™±½İá•ÕÑ¥½¸¹¥¤(€€€€€€€€¹İ¡•É” (€€€€€€€€€€€]½É­™±½İá•ÕÑ¥½¸¹ÍÕ‰©•Ñ}ÑåÁ”€ôô€‰É¥•Ù…¹”ˆ°(€€€€€€€€€€€]½É­™±½İá•ÕÑ¥½¸¹ÍÕ‰©•Ñ}¥€ôôœ¹¥°(€€€€€€€€€€€]½É­™±½İá•ÕÑ¥½¸¹ÍÑ…ÑÕÌ¹¥¹|¡l‰Á•¹‘¥¹œˆ°€‰ÉÕ¹¹¥¹œˆ°€‰Á…ÕÍ•‰t¤°(€€€€€€€€¤(€€€€€€€€¹±¥µ¥Ğ Ä¤(€€€€¤è(€€€€€€€™…¥° ¤(€€€¥˜…İ…¥Ğ‘ˆ¹Í…±…È (€€€€€€€Í•±•Ğ¡É¥•Ù…¹•I•±…Ñ¥½¸¹¥¤(€€€€€€€€¹İ¡•É” (€€€€€€€€€€€½É| (€€€€€€€€€€€€€€€É¥•Ù…¹•I•±…Ñ¥½¸¹Í½ÕÉ•}É¥•Ù…¹•}¥€ôôœ¹¥°(€€€€€€€€€€€€€€€É¥•Ù…¹•I•±…Ñ¥½¸¹Ñ…É•Ñ}É¥•Ù…¹•}¥€ôôœ¹¥°(€€€€€€€€€€€€¤°(€€€€€€€€€€€É¥•Ù…¹•I•±…Ñ¥½¸¹½¹™¥Éµ…Ñ¥½¹}ÍÑ…ÑÕÌ€ôô€‰½¹™¥Éµ•ˆ°(€€€€€€€€¤(€€€€€€€€¹±¥µ¥Ğ Ä¤(€€€€¤è(€€€€€€€™…¥° ĞÀä°€‰%¹¥‘•¹ĞÉ½ÕÀÉ•ÅÕ¥É•Ì¥¹‘•Á•¹‘•¹ĞÉ•Ù¥•Üˆ¤(€€€É½ÕÑ•Ì€ô€ (€€€€€€€…İ…¥Ğ‘ˆ¹Í…±…ÉÌ (€€€€€€€€€€€Í•±•Ğ¡É¥•Ù…¹••Á…ÉÑµ•¹Ğ¤(€€€€€€€€€€€€¹İ¡•É”¡É¥•Ù…¹••Á…ÉÑµ•¹Ğ¹É¥•Ù…¹•}¥€ôôœ¹¥¤(€€€€€€€€€€€€¹İ¥Ñ¡}™½É}ÕÁ‘…Ñ” ¤(€€€€€€€€¤(€€€€¤¹…±° ¤(€€€¥˜±•¸¡É½ÕÑ•Ì¤€„ô€Ä½ÈÉ½ÕÑ•ÍlÁt¹‘•Á…ÉÑµ•¹Ñ}¥€„ô½ÈÉ½ÕÑ•ÍlÁt¹¥¹Ù½±Ù•µ•¹Ñ}ÑåÁ”€„ô€‰ÁÉ¥µ…Éäˆè(€€€€€€€™…¥° ¤(€€€É•ÑÕÉ¸É½ÕÑ•ÍlÁt(()…Íå¹Œ‘•˜Ñ…É•ÑÌ¡‘ˆ°œ°Œ°¤è(€€€É½İÌ€ô€ (€€€€€€€…İ…¥Ğ‘ˆ¹•á•ÕÑ” (€€€€€€€€€€€Í•±•Ğ¡É¥•Ù…¹•…Ñ•½Éä°•Á…ÉÑµ•¹Ğ¹¹…µ”¤(€€€€€€€€€€€€¹©½¥¸¡•Á…ÉÑµ•¹Ğ°•Á…ÉÑµ•¹Ğ¹¥€ôôÉ¥•Ù…¹•…Ñ•½Éä¹É•ÍÁ½¹Í¥‰±•}‘•Á…ÉÑµ•¹Ñ}¥¤(€€€€€€€€€€€€¹İ¡•É” (€€€€€€€‚ÚîÆ­y