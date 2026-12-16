"""Transactional, simulated tool effects. No external recipients or network calls."""
from datetime import datetime,timezone,timedelta
from uuid import uuid4
from sqlalchemy import select,func,text
from sqlalchemy.dialects.postgresql import insert
from backend.app.core.config import settings
from backend.app.models.registry import (Grievance,GrievanceCategory,GrievanceRelation,Assignment,User,UserRole,RolePermission,Permission,OfficerProfile,DepartmentMembership,Department,Notification,OutboxEvent,AuditLog,GrievanceDepartment,GrievanceStatusHistory,SLARecord)
from backend.app.agents.local_intelligence import source,policy_signal,similarity,historical_duration

def protected(g,c):
    return bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding)

async def group(db,g,c):
    if protected(g,c) or not g.locality_code: return
    # Serialize per category, bounded recent candidates. No changes to references/statuses.
    await db.execute(text('SELECT pg_advisory_xact_lock(hashtext(:key))'),{'key':'incident:'+str(c.id)})
    candidates=(await db.scalars(select(Grievance).where(Grievance.id!=g.id,Grievance.category_id==c.id,Grievance.locality_code==g.locality_code,Grievance.submitted_at>=g.submitted_at-timedelta(days=3),Grievance.submitted_at<=g.submitted_at,Grievance.is_sensitive.is_(False),Grievance.identity_hidden.is_(False),Grievance.source_grievance_id.is_(None),Grievance.status.not_in(['closed','resolved'])).order_by(Grievance.submitted_at,Grievance.id).limit(50))).all()
    for old in candidates:
        score=similarity(g.description,old.description)
        if score<0.88:continue
        root=await db.scalar(select(GrievanceRelation.target_grievance_id).where(GrievanceRelation.source_grievance_id==old.id,GrievanceRelation.relation_type=='related_incident').limit(1)) or old.id
        if root==g.id:continue
        await db.execute(insert(GrievanceRelation).values(source_grievance_id=g.id,target_grievance_id=root,relation_type='related_incident',confidence=round(score,4),confirmation_status='suggested',evidence={'basis':'token_cosine_exact_locality_72h','individual_tracking_preserved':True}).on_conflict_do_nothing(index_elements=['source_grievance_id','target_grievance_id','relation_type']))
        return

async def enqueue_simulated(db,event,channel,*,user_id=None,citizen_id=None):
    if not (settings.isolated_demo_mode or settings.simulated_channels):return
    nid=uuid4()
    db.add(Notification(id=nid,recipient_user_id=user_id,citizen_id=citizen_id,channel=channel,template_key=event.event_type,status='pending',payload={'simulated':True,'event_id':str(event.id)}))
    db.add(OutboxEvent(aggregate_type='notification',aggregate_id=nid,event_type='communication.simulate',payload={'notification_id':str(nid)}))

async def simulate_delivery(db,event):
    n=await db.scalar(select(Notification).where(Notification.id==event.aggregate_id).with_for_update())
    if not n or n.status=='simulated_delivered':return
    if not (n.payload or {}).get('simulated') or n.channel not in ('email','whatsapp','sms','mock_webhook'): raise ValueError('Unsupported delivery')
    n.status='simulated_delivered';n.attempt_count=event.attempt_count;n.sent_at=datetime.now(timezone.utc);n.provider_reference='simulation:'+str(n.id);n.last_error=None
    db.add(AuditLog(actor_type='system',action='communication.simulated_delivery',subject_type='notification',subject_id=n.id,after_snapshot={'channel':n.channel,'status':n.status,'attempts':n.attempt_count}))

async def auto_assign(db,event):
    # Human approval remains mandatory under the deployed category policy.
    # Automatic dispatch/designation only on the isolated database.
    if not settings.isolated_demo_mode:return
    from backend.app.services.execution import approved
    from backend.app.services.governance import context
    g,c,d=await context(db,event.aggregate_id)
    if g.status!='assignment_pending' or protected(g,c):return
    master=next((r for r in source()['grievance_category_master.csv'] if r['category_id']==c.source_category_id),None)
    if not policy_signal(g.description,c,master)['automatic_routing_candidate']:return
    p=await approved(db,g,c,d)
    dep=await db.get(Department,d)
    if not dep or not dep.is_active:return
    await db.execute(text('SELECT pg_advisory_xact_lock(hashtext(:key))'),{'key':'autoassign:'+str(d)})
    grant=select(UserRole.user_id).join(RolePermission,RolePermission.role_id==UserRole.role_id).join(Permission,Permission.id==RolePermission.permission_id).where(Permission.code=='execution:write',UserRole.scope_department_id==d)
    officers=(await db.execute(select(User,OfficerProfile).join(OfficerProfile,OfficerProfile.user_id==User.id).join(DepartmentMembership,DepartmentMembership.user_id==User.id).where(User.id.in_(grant),User.is_active.is_(True),User.is_service_account.is_(False),OfficerProfile.is_available.is_(True),DepartmentMembership.department_id==d,DepartmentMembership.membership_role=='officer').order_by(User.id))).all()
    choices=[]
    for user,profile in officers:
        count=await db.scalar(select(func.count()).select_from(Assignment).where(Assignment.assignee_user_id==user.id,Assignment.status=='assigned'))
        if count<profile.max_active_workload:choices.append((count,str(user.id),user,profile))
    if not choices:return
    for _,__,candidate,profile in sorted(choices,key=lambda row:(row[0],row[1])):
        user=await db.scalar(select(User).where(User.id==candidate.id).with_for_update())
        if not user or not user.is_active:continue
        count=await db.scalar(select(func.count()).select_from(Assignment).where(Assignment.assignee_user_id==user.id,Assignment.status=='assigned'))
        if count<profile.max_active_workload:break
    else:return
    route=await db.scalar(select(GrievanceDepartment).where(GrievanceDepartment.grievance_id==g.id,GrievanceDepartment.department_id==d))
    route.confirmation_status='confirmed'
    a=Assignment(id=uuid4(),grievance_id=g.id,department_id=d,assignee_user_id=user.id,assignment_reason='Agent dispatch after recorded human approval; lowest eligible workload')
    db.add(a);old=g.status;g.status='assigned';g.version+=1
    db.add_all([GrievanceStatusHistory(grievance_id=g.id,previous_status=old,new_status=g.status),AuditLog(actor_type='system',action='execution.agent_assigned',subject_type='grievance',subject_id=g.id,policy_reference=str(p.id),after_snapshot={'version':g.version,'assignment_id':str(a.id)}),OutboxEvent(aggregate_type='grievance',aggregate_id=g.id,event_type='execution.officer_designated',payload={'assignment_id':str(a.id),'version':g.version})])

async def predictive_monitor(db):
    if not (settings.isolated_demo_mode or settings.simulated_channels):return False
    now=datetime.now(timezone.utc)
    async with db.begin():
        rows=(await db.execute(select(Grievance,SLARecord,GrievanceCategory).join(SLARecord,SLARecord.grievance_id==Grievance.id).join(GrievanceCategory,GrievanceCategory.id==Grievance.category_id).where(Grievance.status.in_(['submitted','enrichment_pending','triage','human_review','assignment_pending','assigned','in_progress','awaiting_dependency']),SLARecord.status=='on_track',SLARecord.target_at>now+timedelta(hours=24),Grievance.is_sensitive.is_(False),Grievance.identity_hidden.is_(False),GrievanceCategory.sensitive.is_(False),GrievanceCategory.identity_hiding.is_(False)).order_by(SLARecord.target_at).limit(50).with_for_update(skip_locked=True,of=Grievance))).all()
        for g,s,c in rows:
            typical,n=historical_duration(c.source_category_id)
            if typical is None:continue
            remaining=(s.target_at-now).total_seconds()/86400
            if typical<remaining:continue
            s.status='warning';s.warning_at=now;s.calculation_snapshot={**(s.calculation_snapshot or {}),'historical_median_days':typical,'historical_sample':n,'method':'synthetic_median_early_warning'}
            db.add_all([AuditLog(actor_type='system',action='execution.predictive_warning',subject_type='grievance',subject_id=g.id,after_snapshot={'historical_median_days':typical,'sample':n}),OutboxEvent(aggregate_type='grievance',aggregate_id=g.id,event_type='execution.sla_alert',payload={'status':'warning','reason':'historical_median'})])
            return True
    return False
