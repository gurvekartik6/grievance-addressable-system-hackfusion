"""Transactional, simulated tool effects. No external recipients or network calls."""
from datetime import datetime,timezone,timedelta
from uuid import uuid4,uuid5,NAMESPACE_URL
from sqlalchemy import select,func,text,cast,String
from sqlalchemy.dialects.postgresql import insert
from backend.app.services.action_audit import automated_event
from backend.app.core.config import settings
from backend.app.models.registry import (Grievance,GrievanceCategory,GrievanceRelation,Assignment,User,UserRole,RolePermission,Permission,OfficerProfile,DepartmentMembership,Department,Notification,OutboxEvent,AuditLog,GrievanceDepartment,GrievanceStatusHistory,SLARecord,Citizen)
from backend.app.agents.local_intelligence import policy_signal
from backend.app.agents.assistance import protected_description
from backend.app.agents.active_history import history_rows,duration_from_rows
from backend.app.agents.incident_matching import locality_key,lexical_scores,semantic_scores
from backend.app.services.tool_records import record_tool
from backend.app.services.worker_isolation import case_filter,staff_filter

def protected(g,c):
    return bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding or protected_description(g.description))

async def group(db,g,c):
    started=datetime.now(timezone.utc)
    from backend.app.services.incident_coordination import eligible, compatible
    if not eligible(g,c):return
    # Serialize per category, bounded recent candidates. No changes to references/statuses.
    await db.execute(text('SELECT pg_advisory_xact_lock(hashtext(:key))'),{'key':'incident:'+str(c.id)})
    candidates=(await db.scalars(select(Grievance).where(case_filter(),Grievance.id!=g.id,Grievance.category_id==c.id,locality_key(Grievance.locality_code)==locality_key(g.locality_code),Grievance.submitted_at>=g.submitted_at-timedelta(days=3),Grievance.submitted_at<=g.submitted_at,Grievance.is_sensitive.is_(False),Grievance.identity_hidden.is_(False),Grievance.source_grievance_id.is_(None),Grievance.status.not_in(['closed','resolved'])).order_by(Grievance.submitted_at,Grievance.id).limit(50))).all()
    candidates=[old for old in candidates if eligible(old,c)]
    lexical=lexical_scores(g.description,[old.description for old in candidates])
    semantic=[]
    if candidates and not any(value>=0.88 for value in lexical) and settings.local_embedding_model_path:
        import asyncio
        try:
            semantic=await asyncio.wait_for(asyncio.to_thread(semantic_scores,settings.local_embedding_model_path,g.description,[old.description for old in candidates]),timeout=10)
        except Exception:
            semantic=[]
    for i,old in enumerate(candidates):
        score=lexical[i];basis='token_cosine_normalized_locality_72h'
        if score<0.88:
            if not semantic or semantic[i]<0.94:continue
            score=semantic[i];basis='local_semantic_normalized_locality_72h'
        root=await db.scalar(select(GrievanceRelation.target_grievance_id).where(GrievanceRelation.source_grievance_id==old.id,GrievanceRelation.relation_type=='related_incident',GrievanceRelation.confirmation_status.in_(['suggested','confirmed'])).limit(1)) or old.id
        if root==g.id:continue
        root_case=await db.scalar(select(Grievance).where(Grievance.id==root,case_filter(),
            locality_key(Grievance.locality_code)==locality_key(g.locality_code)))
        if not root_case or not compatible(g,root_case,c):continue
        inserted=await db.scalar(insert(GrievanceRelation).values(source_grievance_id=g.id,target_grievance_id=root,relation_type='related_incident',confidence=round(score,4),confirmation_status='suggested',evidence={'basis':basis,'individual_tracking_preserved':True,'confidence_calibrated':False}).on_conflict_do_nothing(index_elements=['source_grievance_id','target_grievance_id','relation_type']).returning(GrievanceRelation.id))
        if inserted:
            await record_tool(db,grievance_id=g.id,event_id=inserted,tool='incident_grouping',confidence=round(score,4),started_at=started)
        return

async def enqueue_simulated(db,event,channel,*,user_id=None,citizen_id=None):
    if not (settings.isolated_demo_mode or settings.simulated_channels):return
    if (user_id is None)==(citizen_id is None): raise ValueError('Exactly one recipient required')
    g=await db.get(Grievance,event.aggregate_id)
    c=await db.get(GrievanceCategory,g.category_id) if g else None
    if not g or not c or protected(g,c): return
    recipient=await db.get(User,user_id) if user_id else await db.get(Citizen,citizen_id)
    if not recipient:return
    lang=recipient.preferred_language
    from backend.app.services.message_templates import message_for
    nid=uuid5(NAMESPACE_URL,f'jansahayak:simulation:{event.id}:{channel}:{user_id or citizen_id}')
    inserted=await db.scalar(insert(Notification).values(id=nid,recipient_user_id=user_id,citizen_id=citizen_id,channel=channel,template_key=event.event_type,status='pending',payload={'simulated':True,'event_id':str(event.id),'reference':g.public_reference,'language':lang,'message':message_for(event.event_type,lang)}).on_conflict_do_nothing(index_elements=['id']).returning(Notification.id))
    if inserted: db.add(OutboxEvent(aggregate_type='notification',aggregate_id=nid,event_type='communication.simulate',payload={'notification_id':str(nid)}))

async def simulate_delivery(db,event):
    n=await db.scalar(select(Notification).where(Notification.id==event.aggregate_id).with_for_update())
    if not n or n.status in ('simulated_delivered','cancelled'):return
    if not (settings.isolated_demo_mode or settings.simulated_channels):raise ValueError('Simulation disabled')
    if not (n.payload or {}).get('simulated') or n.channel not in ('email','whatsapp','sms','mock_webhook'): raise ValueError('Unsupported delivery')
    payload=dict(n.payload or {})
    # Revalidate the source and current privacy policy at delivery time.
    from uuid import UUID
    try:
        source_id=UUID(str(payload['event_id']))
    except (ValueError,TypeError,KeyError):
        raise ValueError('Invalid simulated event reference') from None
    source=await db.get(OutboxEvent,source_id)
    if not source or source.aggregate_type!='grievance' or source.event_type!=n.template_key:
        raise ValueError('Invalid simulated event reference')
    g=await db.scalar(select(Grievance).where(Grievance.id==source.aggregate_id,case_filter()))
    c=await db.get(GrievanceCategory,g.category_id) if g else None
    if not g or not c or protected(g,c) or payload.get('reference')!=g.public_reference or (n.citizen_id and (n.citizen_id!=g.citizen_id or n.recipient_user_id)):
        n.status='cancelled';n.last_error='Delivery no longer authorized';return
    if n.recipient_user_id:
        recipient=await db.scalar(select(User).where(User.id==n.recipient_user_id,staff_filter(User.id),User.is_active.is_(True),User.is_service_account.is_(False)))
        if not recipient:
            n.status='cancelled';n.last_error='Recipient unavailable';return
    # Retry cycles do not erase cumulative delivery attempts.
    total=int((event.payload or {}).get('prior_attempts',0))+event.attempt_count
    n.status='simulated_delivered';n.attempt_count=total;n.sent_at=datetime.now(timezone.utc);n.provider_reference='simulation:'+str(n.id);n.last_error=None
    if n.channel=='mock_webhook':
        from backend.app.services.mock_n8n import dispatch
        n.payload={**payload,'workflow_result':dispatch(n.template_key,payload,n.id)}
    db.add(automated_event(actor_type='AI_SYSTEM',action_name='communication.simulated_delivery',subject_type='notification',subject_id=n.id,policy_outcome='simulation_only',sanitized_summary='Local simulated adapter completed; no external delivery.',outcome='success'))
    db.add(AuditLog(actor_type='system',action='communication.simulated_delivery',subject_type='notification',subject_id=n.id,after_snapshot={'channel':n.channel,'status':n.status,'attempts':n.attempt_count}))

async def no_officer(db,g,p):
    existing=await db.scalar(select(OutboxEvent.id).where(OutboxEvent.aggregate_id==g.id,OutboxEvent.event_type=='execution.assignment_unavailable',OutboxEvent.payload['version'].astext==str(g.version)).limit(1))
    if existing:return
    db.add_all([AuditLog(actor_type='system',action='execution.assignment_unavailable',subject_type='grievance',subject_id=g.id,policy_reference=str(p.id),after_snapshot={'version':g.version}),OutboxEvent(aggregate_type='grievance',aggregate_id=g.id,event_type='execution.assignment_unavailable',payload={'version':g.version})])

async def auto_assign(db,event):
    started=datetime.now(timezone.utc)
    # Human approval remains mandatory under the deployed category policy.
    # A named department administrator selects the officer in production.
    if not settings.isolated_demo_mode:return
    from backend.app.services.execution import approved
    from backend.app.services.governance import context
    g,c,d=await context(db,event.aggregate_id)
    if g.source_grievance_id is not None or g.status!='assignment_pending' or protected(g,c) or g.priority not in ('low','normal','medium'):return
    if event.event_type in ('review.decision_recorded','execution.assignment_unavailable') and (event.payload or {}).get('version')!=g.version:return
    master=(c.policy_metadata or {}).get('record')
    signal=policy_signal(g.description,c,master)
    if signal.get('protected') or signal.get('urgent') is not False:return
    # Current human approval authorizes routing even when the category cannot auto-resolve.
    if signal.get('confidence_heuristic',0)<0.85:return
    p=await approved(db,g,c,d)
    dep=await db.get(Department,d)
    if not dep or not dep.is_active:return
    if not settings.isolated_demo_mode and not dep.is_real_contact:return
    await db.execute(text('SELECT pg_advisory_xact_lock(hashtext(:key))'),{'key':'autoassign:'+str(d)})
    grant=select(UserRole.user_id).join(RolePermission,RolePermission.role_id==UserRole.role_id).join(Permission,Permission.id==RolePermission.permission_id).where(Permission.code=='execution:write',UserRole.scope_department_id==d)
    officers=(await db.execute(select(User,OfficerProfile).join(OfficerProfile,OfficerProfile.user_id==User.id).join(DepartmentMembership,DepartmentMembership.user_id==User.id).where(staff_filter(User.id),User.id.in_(grant),User.is_active.is_(True),User.is_service_account.is_(False),OfficerProfile.is_available.is_(True),DepartmentMembership.department_id==d,DepartmentMembership.membership_role=='officer').order_by(User.id))).all()
    workloads=dict((await db.execute(select(Assignment.assignee_user_id,func.count()).where(Assignment.assignee_user_id.in_([u.id for u,_ in officers]),Assignment.status=='assigned').group_by(Assignment.assignee_user_id))).all()) if officers else {}
    choices=[]
    for user,profile in officers:
        count=workloads.get(user.id,0)
        if count<profile.max_active_workload:choices.append((count,str(user.id),user,profile))
    if not choices:
        await no_officer(db,g,p)
        return
    from backend.app.services.incident_coordination import preferred_root
    root=await preferred_root(db,g,c)
    preferred=await db.scalar(select(Assignment.assignee_user_id).where(Assignment.grievance_id==root,Assignment.department_id==d,Assignment.status=='assigned').limit(1)) if root else None
    for _,__,candidate,profile in sorted(choices,key=lambda row:(row[2].id!=preferred,row[0],row[1])):
        user=await db.scalar(select(User).where(User.id==candidate.id).with_for_update())
        if not user or not user.is_active or user.is_service_account:continue
        if not await db.scalar(select(User.id).where(staff_filter(User.id),User.id==user.id,User.id.in_(grant))):continue
        if not await db.scalar(select(DepartmentMembership.id).where(DepartmentMembership.user_id==user.id,DepartmentMembership.department_id==d,DepartmentMembership.membership_role=='officer').limit(1)):continue
        count=await db.scalar(select(func.count()).select_from(Assignment).where(Assignment.assignee_user_id==user.id,Assignment.status=='assigned'))
        current_profile=await db.scalar(select(OfficerProfile).where(OfficerProfile.user_id==user.id).with_for_update())
        if current_profile and current_profile.is_available and count<current_profile.max_active_workload:break
    else:
        await no_officer(db,g,p)
        return
    route=await db.scalar(select(GrievanceDepartment).where(GrievanceDepartment.grievance_id==g.id,GrievanceDepartment.department_id==d))
    route.confirmation_status='confirmed'
    a=Assignment(id=uuid4(),grievance_id=g.id,department_id=d,assignee_user_id=user.id,assignment_reason='Agent dispatch after recorded human approval; lowest eligible workload')
    db.add(a);old=g.status;g.status='assigned';g.version+=1
    await record_tool(db,grievance_id=g.id,event_id=event.id,tool='assign_officer',policy_id=p.id,confidence=signal['confidence_heuristic'],started_at=started)
    db.add_all([GrievanceStatusHistory(grievance_id=g.id,previous_status=old,new_status=g.status),AuditLog(actor_type='system',action='execution.agent_assigned',subject_type='grievance',subject_id=g.id,policy_reference=str(p.id),after_snapshot={'version':g.version,'assignment_id':str(a.id)}),OutboxEvent(aggregate_type='grievance',aggregate_id=g.id,event_type='execution.officer_designated',payload={'assignment_id':str(a.id),'version':g.version})])

async def predictive_monitor(db):
    if not settings.predictive_sla_enabled:return False
    now=datetime.now(timezone.utc)
    async with db.begin():
        rows=(await db.execute(select(Grievance,SLARecord,GrievanceCategory).join(SLARecord,SLARecord.grievance_id==Grievance.id).join(GrievanceCategory,GrievanceCategory.id==Grievance.category_id).where(case_filter(),Grievance.status.in_(['submitted','enrichment_pending','triage','human_review','assignment_pending','assigned','in_progress','awaiting_dependency']),SLARecord.status=='on_track',SLARecord.target_at>now+timedelta(hours=24),Grievance.is_sensitive.is_(False),Grievance.identity_hidden.is_(False),GrievanceCategory.sensitive.is_(False),GrievanceCategory.identity_hiding.is_(False)).where(func.coalesce(SLARecord.calculation_snapshot['predictive_checked_at'].astext,'')<(now-timedelta(minutes=5)).isoformat()).order_by(func.coalesce(SLARecord.calculation_snapshot['predictive_checked_at'].astext,''),SLARecord.target_at).limit(50).with_for_update(skip_locked=True,of=Grievance))).all()
        from backend.app.services.predictive_context import workload,case_context
        from backend.app.agents.predictive_risk import assess_delay,recurrence
        from backend.app.services.incident_coordination import eligible
        history_cache={}
        workload_cache={}
        for g,s,c in rows:
            s.calculation_snapshot={**(s.calculation_snapshot or {}),'predictive_checked_at':now.isoformat()}
            if not eligible(g,c) or not c.source_category_id or not c.responsible_department_id:continue
            if c.source_category_id not in history_cache:
                history=await history_rows(db,c.source_category_id)
                history_cache[c.source_category_id]=(history,duration_from_rows(history))
            history,(typical,n)=history_cache[c.source_category_id]
            department=c.responsible_department_id
            if department not in workload_cache:workload_cache[department]=await workload(db,department)
            active,capacity=workload_cache[department]
            age,stage_age,blocked=await case_context(db,g,now)
            rec=recurrence(history,g.locality_code)
            result=assess_delay(typical=typical,sample=n,remaining=(s.target_at-now).total_seconds()/86400,
                age=age,stage_age=stage_age,active=active,capacity=capacity,blocked=blocked,
                recurrence_days=rec['historical_occurrence_days'])
            s.calculation_snapshot={**s.calculation_snapshot,'predictive_advisory':result}
            if not result['warning']:continue
            s.status='warning';s.warning_at=now
            await record_tool(db,grievance_id=g.id,event_id=s.id,tool='predictive_sla',policy_id=s.policy_version_id,started_at=now)
            db.add_all([AuditLog(actor_type='system',action='execution.predictive_warning',subject_type='grievance',subject_id=g.id,after_snapshot={'method':result['method'],'reasons':result['reasons']}),
                OutboxEvent(aggregate_type='grievance',aggregate_id=g.id,event_type='execution.sla_alert',payload={'status':'warning','reason':'predictive_advisory'})])
            return True
    return False

async def retry_unavailable_assignment(db):
    """Bounded, durable retry of an already escalated case; never bypass approval."""
    if not settings.isolated_demo_mode:
        return await reassess_production_assignment(db)
    from fastapi import HTTPException
    now=datetime.now(timezone.utc)
    async with db.begin():
        event=await db.scalar(select(OutboxEvent).join(Grievance,Grievance.id==OutboxEvent.aggregate_id).where(case_filter(),OutboxEvent.event_type=='execution.assignment_unavailable',OutboxEvent.status=='published',Grievance.status=='assignment_pending',OutboxEvent.payload['version'].astext==cast(Grievance.version,String),OutboxEvent.published_at<=now-timedelta(minutes=1),func.coalesce(OutboxEvent.payload['retry_checked_at'].astext,'')<(now-timedelta(minutes=1)).isoformat()).order_by(func.coalesce(OutboxEvent.payload['retry_checked_at'].astext,''),OutboxEvent.id).limit(1).with_for_update(skip_locked=True,of=OutboxEvent))
        if event is None:return False
        event.payload={**event.payload,'retry_checked_at':now.isoformat()}
        try:
            async with db.begin_nested():
                await auto_assign(db,event)
                await db.flush()
        except HTTPException as exc:
            if exc.status_code not in (404,409):raise
            # A changed approval or routing requires the existing human review path.
        return True


async def reassess_production_assignment(db):
    """Check one unassigned case per iteration; never assign or change clearance."""
    from fastapi import HTTPException
    from backend.app.services.governance import active_policy
    from backend.app.services.staff_roles import roster
    now=datetime.now(timezone.utc)
    checked=func.coalesce(SLARecord.calculation_snapshot['assignment_checked_at'].astext,'')
    async with db.begin():
        row=(await db.execute(select(Grievance,SLARecord,GrievanceCategory)
            .join(SLARecord,SLARecord.grievance_id==Grievance.id)
            .join(GrievanceCategory,GrievanceCategory.id==Grievance.category_id)
            .where(case_filter(),Grievance.status.in_(['triage','human_review','assignment_pending','reopened']),
                GrievanceCategory.responsible_department_id.is_not(None),
                checked<(now-timedelta(minutes=5)).isoformat(),
                ~select(Assignment.id).where(Assignment.grievance_id==Grievance.id,
                    Assignment.status=='assigned',Assignment.assignee_user_id.is_not(None)).exists())
            .order_by(checked, SLARecord.target_at,Grievance.id).limit(1)
            .with_for_update(skip_locked=True,of=Grievance))).first()
        if row is None:return False
        g,s,c=row
        s.calculation_snapshot={**(s.calculation_snapshot or {}),'assignment_checked_at':now.isoformat()}
        d=c.responsible_department_id
        if not await db.scalar(select(GrievanceDepartment.id).where(GrievanceDepartment.grievance_id==g.id,
                GrievanceDepartment.department_id==d,GrievanceDepartment.involvement_type=='primary').limit(1)):
            return True
        if not any(u['available'] for u in await roster(db,d,protected(g,c))):
            try:
                p=await active_policy(db,c.id)
            except HTTPException as exc:
                if exc.status_code!=409:raise
                return True
            await no_officer(db,g,p)
        return True
