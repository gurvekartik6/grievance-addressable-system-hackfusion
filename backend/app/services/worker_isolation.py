"""Restrict an isolated worker to explicitly provisioned mock accounts."""
from sqlalchemy import select, cast, String, true, and_, or_
from sqlalchemy.orm import aliased
from backend.app.core.config import settings
from backend.app.models.registry import Citizen, ExternalIdentity, Grievance, Notification, OutboxEvent, User

def mock_users():
    return select(User.id).join(ExternalIdentity,ExternalIdentity.user_id==User.id).where(
        User.is_active.is_(True),User.is_service_account.is_(False),
        User.email.like('%@jansahayak.example'),ExternalIdentity.provider=='isolated_mock',
        ExternalIdentity.subject==cast(User.id,String)).correlate(None)

def mock_citizens():
    return select(Citizen.id).join(User,User.id==Citizen.user_id).where(
        User.id.in_(mock_users()),User.email=='citizen@jansahayak.example').correlate(None)

def case_filter():
    if not settings.isolated_demo_mode:return true()
    return and_(Grievance.citizen_id.in_(mock_citizens()),Grievance.source_grievance_id.is_(None))

def staff_filter(column):
    return column.in_(mock_users()) if settings.isolated_demo_mode else true()

def event_filter():
    if not settings.isolated_demo_mode:return true()
    cases=select(Grievance.id).where(case_filter())
    source=aliased(OutboxEvent)
    notifications=select(Notification.id).join(source,cast(source.id,String)==Notification.payload['event_id'].astext).where(
        source.aggregate_type=='grievance',source.aggregate_id.in_(cases),
        Notification.payload['simulated'].astext=='true',
        or_(Notification.recipient_user_id.in_(mock_users()),Notification.citizen_id.in_(mock_citizens())))
    return or_(and_(OutboxEvent.aggregate_type=='grievance',OutboxEvent.aggregate_id.in_(cases)),
        and_(OutboxEvent.aggregate_type=='notification',OutboxEvent.event_type=='communication.simulate',OutboxEvent.aggregate_id.in_(notifications)))
