"""Authorized reference-only checkpoint operations; no domain transitions."""
import asyncio
import hashlib
import json
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.engine import make_url
from backend.app.core.config import settings
from backend.app.models.registry import HumanReview
from backend.app.services import governance
from backend.app.domain.policy import evaluate
from backend.app.agents.checkpoints import durable_reference_graph

def checkpoint_operation(thread, case_id, version, resume):
    from langgraph.types import Command
    url = make_url(settings.database_url)
    mode = settings.database_ssl
    if mode == "verify-full":
        import certifi
        query = {"sslmode":mode,"sslrootcert":certifi.where(),"connect_timeout":"10","options":"-c statement_timeout=15000 -c lock_timeout=5000"}
    else:
        query = {"sslmode":mode,"connect_timeout":"10","options":"-c statement_timeout=15000 -c lock_timeout=5000"}
    conn = url.set(drivername="postgresql",host=url.host.replace("-pooler.", "."),query=query).render_as_string(hide_password=False)
    # libpq URI decoding does not treat plus as a space.
    base, params = conn.split("?", 1)
    conn = base + "?" + params.replace("+", "%20")
    config = {"configurable":{"thread_id":thread}}
    with durable_reference_graph(conn) as graph:
        state = graph.get_state(config)
        if not state.values:
            if resume:
                raise HTTPException(409,"Checkpoint unavailable")
            graph.invoke({"case_id":case_id,"version":version},config)
            state = graph.get_state(config)
        if state.values.get("case_id") != case_id or state.values.get("version") != version:
            raise HTTPException(409,"Checkpoint reference conflict")
        if resume and state.next == ("review",):
            graph.invoke(Command(resume={"reconcile":True}),config)
            state = graph.get_state(config)
        if state.next == ("review",):
            outcome = "human_review_required"
        elif not state.next and state.values.get("outcome") == "manual_reconciliation_required":
            outcome = "manual_reconciliation_required"
        else:
            raise HTTPException(409,"Unexpected checkpoint state")
        return {"outcome":outcome,"execution_authorized":False,"version":version}

async def operate(db, review_id, version, actor, resume):
    async with db.begin():
        r = await db.scalar(select(HumanReview).where(HumanReview.id==review_id,HumanReview.subject_type=="grievance",HumanReview.review_type=="assignment").with_for_update())
        if r is None:
            raise HTTPException(404,"Review unavailable")
        g,c,d = await governance.context(db,r.subject_id)
        governance.authorize(actor,d,bool(g.is_sensitive or g.identity_hidden or c.sensitive or c.identity_hiding))
        if r.assigned_reviewer_id not in (None,actor.user_id):
            raise HTTPException(403,"Review assigned to another reviewer")
        if r.status!="pending" or g.status!="human_review" or g.version!=version or r.evidence_snapshot.get("grievance_version")!=version:
            raise HTTPException(409,"Review state or version conflict")
        p = await governance.active_policy(db,c.id)
        try:
            result = evaluate(p.rules,g,c)
        except ValueError:
            raise HTTPException(409,"Unsupported policy") from None
        if not governance.snapshot_matches(r.evidence_snapshot,p,d,result):
            raise HTTPException(409,"Policy or routing changed; review blocked")
        key = json.dumps([str(r.id),str(g.id),version,str(p.id),p.version,str(d),p.rules],sort_keys=True)
        thread = "review-v1-"+hashlib.sha256(key.encode()).hexdigest()
        task = asyncio.create_task(asyncio.to_thread(checkpoint_operation,thread,str(g.id),version,resume))
        try:
            return await asyncio.shield(task)
        except asyncio.CancelledError:
            await task
            raise
        except HTTPException:
            raise
        except Exception:
            raise HTTPException(503,"Checkpoint operation unavailable; reconcile before retrying") from None
