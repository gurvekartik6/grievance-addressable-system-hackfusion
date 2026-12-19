from contextlib import nullcontext
"""Human resolution and citizen acceptance; serialized on the grievance."""
from datetime import datetime, timezone
from uuid import uuid4
from fastapi import HTTPException
from sqlalchemy import select, and_, or_
from backend.app.models.registry import Citizen, ResolutionRecord, CitizenDispute, WorkOrder, Assignment, GrievanceDepartment
from backend.app.services.governance import context, active_policy, transition, authorize
from backend.app.services.execution import approved, authorize as execution_authorize, acknowledged_assignment, cycle_order_filter, unfinished_support
from backend.app.domain.policy import evaluate

def conflict():
    raise HTTPException(409, "Resolution state or version conflict")

async def operate(db, gid, data, actor, action, *, transaction=True):
    async with (db.begin() if transaction else nullcontext()):
        g,c,d = await context(db,gid)
        if action in ("accept","dispute"):
            owner = await db.get(Citizen,g.citizen_id) if g.citizen_id else None
            if not actor.user_id or not owner or owner.user_id != actor.user_id or not actor.allows("citizen:self"):
                raise HTTPException(403,"Citizen permission required")
        elif action == "propose":
            execution_authorize(actor,d,g,c)
            from backend.app.services.field_access import require_assigned
            await require_assigned(db,actor,gid)
        else:
            authorize(actor,d,bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding))
        expected = {"propose":"in_progress","approve":"resolution_proposed","accept":"resolved","dispute":"resolved"}
        if g.version != data.version or g.status != expected[action]:
            conflict()
        p = await active_policy(db,c.id)
        try:
            evaluate(p.rules,g,c)
        except ValueError:
            conflict()
        r = await db.scalar(select(ResolutionRecord).where(ResolutionRecord.grievance_id==gid))
        if action == "propose":
            await approved(db,g,c,d)
            assignment=await acknowledged_assignment(db,gid,d)
            if assignment.assignee_user_id!=actor.user_id:
                raise HTTPException(403,'Assigned officer required')
            orders = (await db.scalars(select(WorkOrder).where(WorkOrder.grievance_id==gid,cycle_order_filter(assignment)))).all()
            if not orders or any(o.status!="completed" for o in orders) or not data.text.strip():
                conflict()
            routes=(await db.scalars(select(GrievanceDepartment).where(GrievanceDepartment.grievance_id==gid,GrievanceDepartment.involvement_type=='supporting'))).all()
            if unfinished_support(routes,orders):
                raise HTTPException(409,'Pending or unfinished departmental support')
            evidence_items=[]
            allowed_orders={o.id for o in orders}
            if not getattr(data,'evidence_items',[]):
                raise HTTPException(422,'Resolution evidence required')
            photo_count=0
            for item in getattr(data,"evidence_items",[]):
                if item.order_id not in allowed_orders or not item.observation.strip():
                    raise HTTPException(422,"Evidence must reference completed work on this grievance")
                before=(getattr(item,"before_observation",None) or "").strip()
                after=(getattr(item,"after_observation",None) or "").strip()
                if bool(before)!=bool(after):
                    raise HTTPException(422,"Before and after observations must be paired")
                entry={"order_id":str(item.order_id),"observation":item.observation.strip(),"recorded_by":str(actor.user_id),"recorded_at":datetime.now(timezone.utc).isoformat()}
                if before and after:
                    entry.update(before_observation=before,after_observation=after,evidence_kind="officer_reported_comparison")
                before_photo=getattr(item,'before_photo',None)
                after_photo=getattr(item,'after_photo',None)
                if before_photo or after_photo:
                    from backend.app.agents.assistance import protected_description
                    if g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding or protected_description(g.description):
                        raise HTTPException(422,'Photos unavailable for protected cases')
                    photo_count+=1
                    if photo_count>1:raise HTTPException(422,'One photo pair per proposal')
                    from backend.app.services.photo_evidence import store_pair
                    entry['photo_pair']=await store_pair(db,g,item.order_id,actor,before_photo,after_photo)
                evidence_items.append(entry)
            # Every department completing current-cycle work must have evidence.
            observed={item['order_id'] for item in evidence_items}
            if {o.department_id for o in orders if str(o.id) in observed}!={o.department_id for o in orders}:
                raise HTTPException(422,'Evidence required for every participating department')
            if r:
                previous=r.evidence or {}
                old_ids=set(previous.get("order_ids",[]))
                if not old_ids or any(str(o.id) in old_ids for o in orders):
                    conflict()
                history=[*previous.get("revisions",[]),{"summary":r.resolution_summary,"proposer":str(r.resolved_by_user_id),"resolved_at":r.resolved_at.isoformat(),"evidence":{k:v for k,v in previous.items() if k!="revisions"}}]
                r.resolution_code=None
                r.resolution_summary=data.text.strip()
                r.resolved_by_user_id=actor.user_id
                r.resolved_at=datetime.now(timezone.utc)
                r.citizen_confirmed=False
                r.evidence={"policy_id":str(p.id),"policy_version":p.version,"order_ids":[str(o.id) for o in orders],"revisions":history,"observations":evidence_items}
            else:
                r = ResolutionRecord(id=uuid4(),grievance_id=gid,resolved_by_user_id=actor.user_id,resolution_summary=data.text.strip(),resolved_at=datetime.now(timezone.utc),citizen_confirmed=False,evidence={"policy_id":str(p.id),"policy_version":p.version,"order_ids":[str(o.id) for o in orders],"observations":evidence_items})
                db.add(r)
            target="resolution_proposed"
        else:
            if not r:
                conflict()
            if action == "approve":
                if r.resolved_by_user_id==actor.user_id:
                    raise HTTPException(403,"Independent reviewer required")
                if (r.evidence or {}).get("policy_id")!=str(p.id) or (r.evidence or {}).get("policy_version")!=p.version:
                    conflict()
                await acknowledged_assignment(db,gid,d)
                r.resolved_at=datetime.now(timezone.utc)
                r.evidence={**r.evidence,"approved_by":str(actor.user_id)}
                # Work is complete when the independent reviewer approves the resolution.
                assignments=(await db.scalars(select(Assignment).where(Assignment.grievance_id==gid,Assignment.status=='assigned'))).all()
                for assignment in assignments:
                    assignment.status='completed'
                    assignment.completed_at=datetime.now(timezone.utc)
                    assignment.version+=1
                target="resolved"
            elif action == "accept":
                r.citizen_confirmed=True
                target="closed"
            else:
                if not data.text.strip():
                    raise HTTPException(422,"Dispute reason required")
                db.add(CitizenDispute(id=uuid4(),grievance_id=gid,citizen_id=g.citizen_id,submitted_by_user_id=actor.user_id,dispute_reason=data.text.strip(),resolution_summary_id=r.id))
                # Reopen immediately on citizen dispute; fresh independent review is still required before new work.
                r.citizen_confirmed=False
                target="reopened"
        transition(db,g,target,actor,p,"lifecycle."+target)
        return {"status":target,"version":g.version,"resolution_id":str(r.id)}

async def review_dispute(db,gid,data,actor):
    """Review a single pending dispute; reopening requires fresh work."""
    async with db.begin():
        g,c,d=await context(db,gid)
        authorize(actor,d,bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding))
        if g.status not in ("disputed","reopened") or g.version!=data.version:
            conflict()
        p=await active_policy(db,c.id)
        try:
            evaluate(p.rules,g,c)
        except ValueError:
            conflict()
        r=await db.scalar(select(ResolutionRecord).where(ResolutionRecord.grievance_id==gid))
        disputes=(await db.scalars(select(CitizenDispute).where(CitizenDispute.grievance_id==gid,CitizenDispute.status=="submitted").limit(2))).all()
        if not r or len(disputes)!=1 or disputes[0].resolution_summary_id!=r.id:
            conflict()
        dispute=disputes[0]
        if actor.user_id in (r.resolved_by_user_id,dispute.submitted_by_user_id) or str(actor.user_id)==(r.evidence or {}).get("approved_by"):
            raise HTTPException(403,"Independent dispute reviewer required")
        if data.outcome not in ("reopen","uphold") or not data.text.strip():
            raise HTTPException(422,"Review outcome and reason required")
        # New disputes already reopened the case. An acknowledgement cannot reverse the citizen action.
        if g.status=="reopened" and data.outcome!="reopen":
            raise HTTPException(409,"Reopened grievance requires a fresh work cycle")
        dispute.status="reviewed"
        dispute.review_outcome=data.outcome
        dispute.reviewed_by_user_id=actor.user_id
        dispute.reviewed_at=datetime.now(timezone.utc)
        # Preserve the original resolution and decision rationale in restricted evidence.
        r.evidence={**(r.evidence or {}),"dispute_reviews":[*(r.evidence or {}).get("dispute_reviews",[]),{"dispute_id":str(dispute.id),"outcome":data.outcome,"reason":data.text.strip(),"reviewer":str(actor.user_id),"policy_id":str(p.id),"policy_version":p.version}]}
        if data.outcome=="reopen":
            # Close prior support requests; a new cycle must request support afresh.
            routes=(await db.scalars(select(GrievanceDepartment).where(GrievanceDepartment.grievance_id==gid,GrievanceDepartment.involvement_type=='supporting',GrievanceDepartment.confirmation_status.in_(['confirmed','suggested'])))).all()
            r.evidence['closed_support_departments']=[str(route.department_id) for route in routes]
            # Assign a new dictionary so SQLAlchemy persists JSON changes.
            r.evidence={**r.evidence}
            for route in routes: route.confirmation_status='cancelled'
            assignments=(await db.scalars(select(Assignment).where(Assignment.grievance_id==gid,Assignment.status=="assigned"))).all()
            for assignment in assignments:
                assignment.status="completed"
                assignment.completed_at=datetime.now(timezone.utc)
                assignment.version+=1
        target="reopened" if data.outcome=="reopen" else "resolved"
        event="lifecycle.dispute_reviewed" if g.status=="reopened" else "lifecycle."+target
        transition(db,g,target,actor,p,event)
        return {"status":target,"version":g.version,"dispute_id":str(dispute.id)}
