from contextlib import nullcontext
import hashlib
import json
from datetime import datetime, timezone, timedelta
from uuid import uuid4
from fastapi import HTTPException
from sqlalchemy import select, or_
from sqlalchemy.dialects.postgresql import insert
from backend.app.models.registry import (Citizen, User, GrievanceDraft, Grievance, GrievanceCategory, Department,
    GrievanceDepartment, GrievanceStatusHistory, SLARecord, AuditLog, OutboxEvent, IdempotencyRecord)
from backend.app.core.config import settings
from backend.app.domain.grievance import missing_fields, sla_due, validate_transition
from backend.app.agents.assistance import protected_description

def should_queue_citizen_receipt(account, protected: bool) -> bool:
    """Only queue a receipt for a non-protected case and a bound citizen email."""
    return bool(
        not protected
        and settings.live_channels
        and settings.resend_api_key
        and settings.resend_from_email
        and account is not None
        and account.email
    )


def queue_citizen_receipt(db, grievance_id, account, protected: bool) -> bool:
    """Add the privacy-minimal receipt to the caller's grievance transaction."""
    if not should_queue_citizen_receipt(account, protected):
        return False
    from backend.app.services.channel_consent import fingerprint, normalized
    binding = fingerprint('email', normalized('email',account.email))
    if not binding:
        return False
    db.add(OutboxEvent(
        aggregate_type='grievance', aggregate_id=grievance_id,
        event_type='citizen.email_receipt', payload={'binding':binding}
    ))
    return True


class CitizenService:
    def __init__(self, session, user_id):
        self.db = session
        self.user_id = user_id

    async def profile(self):
        return await self.db.scalar(select(Citizen).where(Citizen.user_id == self.user_id))

    async def save_profile(self, data):
        async with self.db.begin():
            stmt = insert(Citizen).values(user_id=self.user_id, citizen_reference=uuid4().hex, **data.model_dump())
            await self.db.execute(stmt.on_conflict_do_update(index_elements=[Citizen.user_id], set_=data.model_dump()))
            return await self.profile()

    async def owned_draft(self, draft_id, lock=False):
        q = select(GrievanceDraft).where(GrievanceDraft.id == draft_id, GrievanceDraft.citizen_user_id == self.user_id)
        row = await self.db.scalar(q.with_for_update() if lock else q)
        if row is None:
            raise HTTPException(404, 'Draft not found')
        return row

    @staticmethod
    def draft_view(row):
        fields = row.draft_payload['fields']
        return dict(draft_id=str(row.id), version=row.version, status=row.draft_status, draft_fields=fields, missing_fields=missing_fields(fields))

    async def recover_draft(self, draft_id):
        row = await self.owned_draft(draft_id)
        result = self.draft_view(row)
        if row.draft_status == 'submitted' and row.grievance_id:
            g = await self.db.get(Grievance, row.grievance_id)
            if g:
                result['receipt'] = dict(grievance_id=str(g.id), tracking_reference=g.public_reference,
                                         status=g.status, submitted_at=g.submitted_at.isoformat())
        return result

    async def drafts(self, offset=0, limit=30):
        now = datetime.now(timezone.utc)
        q = select(GrievanceDraft).where(
            GrievanceDraft.citizen_user_id == self.user_id,
            or_(GrievanceDraft.draft_status == 'submitted',
                GrievanceDraft.draft_status.in_(['needs_clarification','awaiting_citizen_confirmation'])
                & or_(GrievanceDraft.expires_at.is_(None), GrievanceDraft.expires_at > now))
        ).order_by(GrievanceDraft.created_at.desc(), GrievanceDraft.id.desc()).offset(offset).limit(limit)
        rows = (await self.db.scalars(q)).all()
        return [dict(self.draft_view(row), created_at=row.created_at.isoformat()) for row in rows]

    async def create_draft(self, data, *, transaction=True, key=None):
        fields = data.draft_fields.model_dump(mode='json')
        async with (self.db.begin() if transaction else nullcontext()):
            record_id = None
            if key is not None:
                scope = f'citizen:{self.user_id}:draft_create'
                digest = hashlib.sha256(json.dumps(data.model_dump(mode='json'),sort_keys=True).encode()).hexdigest()
                stmt = insert(IdempotencyRecord).values(scope=scope,idempotency_key=key,request_hash=digest,status='in_progress').on_conflict_do_nothing(index_elements=['scope','idempotency_key']).returning(IdempotencyRecord.id)
                record_id = await self.db.scalar(stmt)
                if record_id is None:
                    old = await self.db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope==scope,IdempotencyRecord.idempotency_key==key))
                    if old is None or old.request_hash!=digest or old.status!='completed' or old.resource_type!='grievance_draft' or old.resource_id is None:
                        raise HTTPException(409,'Idempotency conflict')
                    # Never persist a second copy of complaint content in idempotency metadata.
                    return await self.recover_draft(old.resource_id)
            row = GrievanceDraft(citizen_user_id=self.user_id, language=data.language,
                draft_payload={'schema_version':1,'fields':fields,'input_mode':data.input_mode,'offline':bool(key and key.startswith('offline:')),'transcript':data.transcript}, version=1,
                draft_status='needs_clarification' if missing_fields(fields) else 'awaiting_citizen_confirmation',
                expires_at=datetime.now(timezone.utc)+timedelta(days=7))
            self.db.add(row)
            await self.db.flush()
            if record_id is not None:
                record = await self.db.get(IdempotencyRecord,record_id)
                record.status='completed';record.resource_type='grievance_draft';record.resource_id=row.id
                record.response_snapshot={'draft_id':str(row.id)}
            return self.draft_view(row)

    @staticmethod
    def check_editable(row, version):
        if row.draft_status not in ('needs_clarification','awaiting_citizen_confirmation') or row.version != version:
            raise HTTPException(409, 'Draft state or version conflict')
        if row.expires_at and row.expires_at <= datetime.now(timezone.utc):
            raise HTTPException(409, 'Draft expired')

    async def update_draft(self, draft_id, data, *, transaction=True):
        async with (self.db.begin() if transaction else nullcontext()):
            row = await self.owned_draft(draft_id, True)
            self.check_editable(row, data.expected_draft_version)
            fields = {**row.draft_payload['fields'], **data.draft_fields.model_dump(mode='json', exclude_unset=True)}
            row.draft_payload = {**row.draft_payload,'schema_version':1,'fields':fields}
            row.version += 1
            row.draft_status = 'needs_clarification' if missing_fields(fields) else 'awaiting_citizen_confirmation'
            return self.draft_view(row)

    async def confirm(self, draft_id, data, key, *, transaction=True, external=False, call_answers=None):
        scope = f'citizen:{self.user_id}:confirm' + (':external' if external else '')
        digest = hashlib.sha256(json.dumps({'draft':str(draft_id), 'body':data.model_dump(mode='json')}, sort_keys=True).encode()).hexdigest()
        async with (self.db.begin() if transaction else nullcontext()):
            # Unique key serializes concurrent retries, including different drafts.
            stmt = insert(IdempotencyRecord).values(scope=scope,idempotency_key=key,request_hash=digest,status='in_progress').on_conflict_do_nothing(index_elements=['scope','idempotency_key']).returning(IdempotencyRecord.id)
            record_id = await self.db.scalar(stmt)
            if record_id is None:
                old = await self.db.scalar(select(IdempotencyRecord).where(IdempotencyRecord.scope==scope,IdempotencyRecord.idempotency_key==key))
                if old.request_hash != digest or old.status != 'completed':
                    raise HTTPException(409,'Idempotency conflict')
                return old.response_snapshot
            row = await self.owned_draft(draft_id, True)
            self.check_editable(row, data.expected_draft_version)
            fields = {**row.draft_payload['fields'], **data.confirmed_fields.model_dump(mode='json',exclude_unset=True)}
            if missing_fields(fields):
                raise HTTPException(422,'Required grievance fields missing')
            citizen = await self.profile()
            if citizen is None:
                raise HTTPException(409,'Complete citizen profile first')
            from uuid import UUID
            category_id=UUID(fields['category_candidate'])
            category = await self.db.scalar(select(GrievanceCategory).where(GrievanceCategory.id==category_id).with_for_update(read=True).execution_options(populate_existing=True))
            if category is None or category.responsible_department_id is None:
                raise HTTPException(422,'Category routing unavailable')
            metadata=category.policy_metadata
            record=metadata.get('record') if isinstance(metadata,dict) else None
            imported_protection=bool((metadata is not None and not isinstance(metadata,dict)) or (isinstance(metadata,dict) and 'record' in metadata and (not isinstance(record,dict) or record.get('sensitive')!='FALSE' or record.get('identity_hiding')!='FALSE')))
            from backend.app.services.governance import active_policy
            from backend.app.domain.policy import category_policy
            policy = await active_policy(self.db, category.id)
            try:
                policy_settings = category_policy(policy.rules, category)
            except ValueError as exc:
                raise HTTPException(409, 'Department policy configuration unavailable') from exc
            protected=bool(
                category.sensitive or category.identity_hiding or imported_protection
                or policy_settings.get('sensitive') or policy_settings.get('identity_hiding')
                or protected_description(fields['description'])
            )
            if external and protected:
                raise HTTPException(409,'Continue securely in the portal')
            department = await self.db.scalar(select(Department).where(Department.id==category.responsible_department_id).with_for_update(read=True).execution_options(populate_existing=True))
            if department is None or not department.is_active:
                raise HTTPException(409,'Department unavailable')
            now = datetime.now(timezone.utc)
            sla_days = int(policy_settings.get('sla_days') or category.sla_days or 0)
            warning_hours = int(policy_settings.get('warning_hours') or 24)
            escalation_days = int(policy_settings.get('escalation_days') or 0)
            required_documents = list(policy_settings.get('required_documents') or [])
            try:
                due = sla_due(now, sla_days)
            except (ValueError, TypeError) as exc:
                raise HTTPException(409,'SLA configuration unavailable') from exc
            from backend.app.agents.local_intelligence import master_priority
            from backend.app.agents.intake_hints import review_priority
            base_priority=master_priority(category,fields['description'])
            priority=review_priority(base_priority,fields['description'],protected=protected)
            policy_priority = policy_settings.get('priority')
            if policy_priority in {'low', 'normal', 'medium', 'high', 'critical'}:
                rank = {'low': 0, 'normal': 1, 'medium': 2, 'high': 3, 'critical': 4}
                priority = max((priority, policy_priority), key=lambda value: rank[value])
            from backend.app.agents.locality_catalog import locality_display
            normalized_locality=locality_display(fields['locality_reference'])
            if not normalized_locality or len(normalized_locality)>100:
                normalized_locality=fields['locality_reference']
            g = Grievance(priority=priority,id=uuid4(),public_reference=uuid4().hex,citizen_id=citizen.id,category_id=category.id,
                title=fields['description'][:240],description=fields['description'],language=row.language,
                locality_code=normalized_locality,
                location_precision='point' if fields.get('latitude') is not None else 'landmark',
                location_data=({'latitude':fields['latitude'],'longitude':fields['longitude'],
                    'landmark':fields['locality_reference'],
                    'citizen_evidence':{'latitude':fields['latitude'],'longitude':fields['longitude'],
                        'landmark':fields['locality_reference'],'precision':'approximate','source':'citizen_reported'}}
                    if fields.get('latitude') is not None else None),
                status='submitted',submitted_at=now,due_at=due,
                is_sensitive=bool(category.sensitive or imported_protection or policy_settings.get('sensitive') or protected_description(fields['description'])),
                identity_hidden=bool(category.identity_hiding or imported_protection or policy_settings.get('identity_hiding') or protected_description(fields['description'])),
                extra_data={'department_policy': {
                    'policy_version_id': str(policy.id), 'policy_version': policy.version,
                    'required_documents': required_documents,
                    'require_human_review': bool(policy_settings.get('require_human_review', True)),
                }},
                version=1)
            if external and call_answers is not None:
                keys=('issue','locality_and_landmark','duration','people_affected','immediate_danger')
                g.extra_data={**(g.extra_data or {}),'call_intake':dict(zip(keys,call_answers,strict=True))}
            self.db.add(g)
            await self.db.flush()
            if data.public_sharing_consent:
                from backend.app.services.incident_coordination import eligible
                if eligible(g,category):
                    consent_scope='civic:community_public_consent:'+str(g.id)
                    consent_hash=hashlib.sha256((str(g.id)+':community-publication-v1').encode()).hexdigest()
                    self.db.add(IdempotencyRecord(scope=consent_scope,idempotency_key=str(g.id),
                        request_hash=consent_hash,resource_type='grievance',resource_id=self.user_id,
                        status='consented',response_snapshot={'consented_at':now.isoformat(),'consent_version':1}))
                    self.db.add(AuditLog(actor_user_id=self.user_id,actor_type='citizen',
                        action='community.public_consent_granted',subject_type='grievance',subject_id=g.id))
            self.db.add_all([
                GrievanceDepartment(grievance_id=g.id,department_id=department.id,involvement_type='primary',confirmation_status='suggested'),
                SLARecord(
                    grievance_id=g.id, target_at=due,
                    warning_at=due-timedelta(hours=warning_hours),
                    policy_version_id=policy.id,
                    calculation_snapshot={
                        'sla_days': sla_days, 'warning_hours': warning_hours,
                        'escalation_after_days': escalation_days,
                        'required_documents': required_documents,
                        'basis': 'calendar_days', 'base_priority': base_priority,
                        'reported_impact_review_priority': priority,
                        'policy_key': policy.policy_key, 'policy_version': policy.version,
                    },
                ),
                GrievanceStatusHistory(grievance_id=g.id,new_status='submitted',changed_by_user_id=self.user_id),
                AuditLog(actor_user_id=self.user_id,actor_type='citizen',action='grievance.submitted',subject_type='grievance',subject_id=g.id),
                OutboxEvent(aggregate_type='grievance',aggregate_id=g.id,event_type='grievance.submitted',payload={'grievance_id':str(g.id),'version':1,
                    **({'origin':'exotel'} if external and key.startswith('call:') else
                       {'origin':'offline'} if row.draft_payload.get('offline') else {})}),
            ])
            # Queue a privacy-minimal receipt only for an eligible case and a
            # verified OIDC email already bound to this exact citizen account.
            if settings.live_channels and settings.resend_api_key and settings.resend_from_email:
                account = await self.db.get(User, self.user_id)
                from backend.app.services.channel_consent import allowed
                if should_queue_citizen_receipt(account,protected) and await allowed(self.db,self.user_id,'email',claim=True):
                    queue_citizen_receipt(self.db, g.id, account, protected)
            row.draft_status='submitted'; row.version+=1; row.grievance_id=g.id
            row.draft_payload={'schema_version':1,'fields':fields}
            response=dict(grievance_id=str(g.id),tracking_reference=g.public_reference,status=g.status,submitted_at=now.isoformat(),enrichment_status='pending')
            record=await self.db.get(IdempotencyRecord,record_id)
            record.status='completed'; record.response_snapshot=response; record.resource_type='grievance'; record.resource_id=g.id
            return response

    @staticmethod
    def grievance_view(g):
        return dict(grievance_id=str(g.id),tracking_reference=g.public_reference,status=g.status,description=g.description,submitted_at=g.submitted_at,due_at=g.due_at,version=g.version)

    async def grievances(self, reference=None, offset=0, limit=50, prefix=None):
        from backend.app.models.registry import Assignment, OfficerProfile
        # One ownership-scoped page query. The subquery picks a single current
        # designation even when an earlier assignment remains in the history.
        designation = (
            select(OfficerProfile.designation)
            .join(Assignment, Assignment.assignee_user_id == OfficerProfile.user_id)
            .where(Assignment.grievance_id == Grievance.id,
                   Assignment.department_id == GrievanceCategory.responsible_department_id,
                   Assignment.status == 'assigned')
            .order_by(Assignment.assigned_at.desc(), Assignment.id)
            .limit(1).correlate(Grievance, GrievanceCategory).scalar_subquery()
        )
        q = (select(Grievance, GrievanceCategory, Department.name, designation)
             .join(Citizen, Grievance.citizen_id == Citizen.id)
             .outerjoin(GrievanceCategory, Grievance.category_id == GrievanceCategory.id)
             .outerjoin(Department, Department.id == GrievanceCategory.responsible_department_id)
             .where(Citizen.user_id == self.user_id))
        if reference is not None:
            q = q.where(Grievance.public_reference == reference).limit(1)
        else:
            if prefix is not None:
                q = q.where(Grievance.public_reference.startswith(prefix, autoescape=True))
            q = q.order_by(Grievance.submitted_at.desc(), Grievance.id).offset(offset).limit(limit)
        results = []
        for g, category, department, officer in (await self.db.execute(q)).all():
            hidden = (not category or g.is_sensitive or g.identity_hidden or category.sensitive
                      or category.identity_hiding or protected_description(g.description))
            results.append(dict(self.grievance_view(g), department_name=department,
                                category_name=category.name if category else None,
                                priority=g.priority, officer_designation=None if hidden else officer))
        if reference is not None:
            if not results:
                raise HTTPException(404, 'Grievance not found')
            return results[0]
        return results


async def advance_enrichment(session, grievance_id, expected_version, target, actor):
    """Internal command only; no public bypass of policy/human review."""
    if actor.user_id is None or not actor.allows('grievance:enrich'):
        raise HTTPException(403, 'Enrichment permission required')
    async with session.begin():
        g = await session.scalar(select(Grievance).where(Grievance.id == grievance_id).with_for_update())
        if g is None: raise HTTPException(404, 'Grievance not found')
        if g.version != expected_version: raise HTTPException(409, 'Version conflict')
        try: validate_transition(g.status, target)
        except ValueError as exc: raise HTTPException(409, 'Transition not enabled') from exc
        previous = g.status
        g.status = target
        g.version += 1
        session.add_all([
            GrievanceStatusHistory(grievance_id=g.id, previous_status=previous, new_status=target, changed_by_user_id=actor.user_id),
            AuditLog(actor_user_id=actor.user_id, actor_type='user', action='grievance.status_changed', subject_type='grievance', subject_id=g.id, before_snapshot={'status':previous}, after_snapshot={'status':target}),
            OutboxEvent(aggregate_type='grievance', aggregate_id=g.id, event_type='grievance.status_changed', payload={'grievance_id':str(g.id),'status':target,'version':g.version})])
        return {'status':g.status,'version':g.version}
