"""HTTP/API acceptance on a disposable PostgreSQL database, with locally signed OIDC tokens."""
import asyncio
import os
from datetime import datetime, timezone, timedelta
from uuid import uuid4, UUID
import pytest

pytestmark=pytest.mark.skipif(os.getenv("RUN_DB_INTEGRATION")!="1",reason="Disposable PostgreSQL only")

def test_signed_identity_multi_role_grievance_lifecycle(monkeypatch):
    import httpx
    import jwt
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.hazmat.primitives import serialization
    from sqlalchemy import select
    from backend.app.main import app
    from backend.app.core.config import settings
    from backend.app.infrastructure.database.session import AsyncSessionFactory
    from backend.app.infrastructure.database.engine import dispose_database_engine
    from backend.app.models.registry import Department,GrievanceCategory,PolicyVersion,User,ExternalIdentity,UserRole,Role,Permission,RolePermission,Grievance,OutboxEvent,WorkflowExecution,Notification,AuditLog,Assignment,HumanReview
    from backend.app.api.v1.endpoints.enrollment import ensure_demo_role
    from backend.app.services.enrichment import enrich
    from backend.app.services.execution import notify
    from scripts.isolated_target import require_isolated_target
    require_isolated_target(settings.database_url)
    private=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    public=private.public_key().public_bytes(serialization.Encoding.PEM,serialization.PublicFormat.SubjectPublicKeyInfo).decode()
    for key,value in {"oidc_issuer":"https://acceptance.example.test/","oidc_audience":"release-acceptance","oidc_jwks_url":"","oidc_public_key":public,"oidc_provider":"release-acceptance","oidc_auto_provision_citizens":True}.items():
        monkeypatch.setattr(settings,key,value)
    subjects={role:"test-"+role+"-"+uuid4().hex for role in ("admin","citizen","reviewer","primary","support","arbiter","outsider","legacy","newdept")}
    def token(role,audience="release-acceptance",verified=True):
        now=datetime.now(timezone.utc)
        return jwt.encode({"sub":subjects[role],"email":subjects[role]+"@staff.local.org","email_verified":verified,"iss":settings.oidc_issuer,"aud":audience,"iat":now,"exp":now+timedelta(minutes=10)},private,algorithm="RS256")
    async def run():
        d,s,c,a=[uuid4() for _ in range(4)]
        try:
            async with AsyncSessionFactory() as db:
                async with db.begin():
                    db.add_all([Department(id=d,code=d.hex,name=f"Synthetic Z primary {d.hex}"),Department(id=s,code=s.hex,name=f"Synthetic A support {s.hex}"),User(id=a,display_name="Synthetic admin")])
                    await db.flush()
                    db.add(GrievanceCategory(id=c,code=c.hex,name="Synthetic category",responsible_department_id=d,sla_days=5))
                    await db.flush()
                    db.add(PolicyVersion(policy_key=f"category:{c}",version=1,status="active",rules={"schema_version":1,"require_human_review":True},effective_from=datetime.now(timezone.utc)))
                    citizen_role=await db.scalar(select(Role).where(Role.code=="self_registered_citizen"))
                    if citizen_role is None:
                        citizen_role=Role(code="self_registered_citizen",name="Citizen")
                        db.add(citizen_role)
                        await db.flush()
                    perm=await db.scalar(select(Permission).where(Permission.code=="citizen:self"))
                    if perm is None:
                        perm=Permission(code="citizen:self")
                        db.add(perm)
                        await db.flush()
                    grant=await db.scalar(select(RolePermission).where(RolePermission.role_id==citizen_role.id,RolePermission.permission_id==perm.id))
                    if grant is None: db.add(RolePermission(role_id=citizen_role.id,permission_id=perm.id))
                    admin_role=await ensure_demo_role(db,"admin")
                    db.add_all([ExternalIdentity(user_id=a,provider=settings.oidc_provider,subject=subjects["admin"]),UserRole(user_id=a,role_id=admin_role.id)])
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url="http://test") as client:
                async def call(role,method,path,body=None,status=200,extra=None):
                    headers={"Authorization":"Bearer "+token(role)} if role else {}
                    headers.update(extra or {})
                    response=await client.request(method,"/api/v1"+path,json=body,headers=headers)
                    assert response.status_code==status,(method,path,response.status_code,response.text[:500])
                    return response.json()
                await call(None,"GET","/workspace/access",status=401)
                wrong=await client.get("/api/v1/workspace/access",headers={"Authorization":"Bearer "+token("citizen","wrong-audience")})
                assert wrong.status_code==401
                assert (await call("admin","GET","/workspace/access"))["admin"]
                # Exercise actual department forms and errors through HTTP, including a fresh directory.
                depts = "/admin/staff-departments"
                new = {"code":"qa-dept_02","name":"   Test   Services  "}
                await call("citizen","POST",depts,new,403)
                created = await call("admin","POST",depts,new,201)
                assert created["name"]=="Test Services" and created["code"]=="QA-DEPT_02"
                assert created in await call("admin","GET",depts)
                assert (await call("admin","POST",depts,{**new,"name":"Other"},409))["message"]=="Department code already exists"
                assert (await call("admin","POST",depts,{"name":"TEST  services","code":"other"},409))["message"]=="Department name already exists"
                url=depts+"/"+created["id"]+"/contact-email"
                contact={"email":"Desk@staff.local.org"}
                await call("citizen","PUT",url,contact,403)
                await call("admin","PUT",url,{"email":"desk@staff..org"},422)
                assert (await call("admin","PUT",url,contact))["email"]=="desk@staff.local.org"
                await call("admin","PUT",url,{"email":"desk2@staff.local.org"})
                directory=await call("admin","GET","/admin/department-contact-directory")
                assert [r["email"] for r in directory if r["department_id"]==created["id"]]==["desk2@staff.local.org"]
                assert not any(row["email"]=="desk2@staff.local.org" for row in await call("admin","GET","/admin/staff-accounts"))
                # Simulate an old login with a missing email and a different historic grant.
                legacy_user,legacy_role,fresh_dept=uuid4(),uuid4(),uuid4()
                async with AsyncSessionFactory() as db,db.begin():
                    db.add_all([User(id=legacy_user,display_name="Legacy"),
                        Role(id=legacy_role,code="demo_department",name="Old department"),
                        Department(id=fresh_dept,code=fresh_dept.hex,name="Fresh "+fresh_dept.hex)])
                    await db.flush()
                    permission=await db.scalar(select(Permission.id).where(Permission.code=="review:decide"))
                    db.add_all([RolePermission(role_id=legacy_role,permission_id=permission),
                        ExternalIdentity(user_id=legacy_user,provider=settings.oidc_provider,subject=subjects["legacy"]),
                        UserRole(user_id=legacy_user,role_id=legacy_role,scope_department_id=d)])
                assert not any((await call("legacy","GET","/workspace/access")).values())
                retire_id=uuid4()
                work_id,resolution_id=uuid4(),uuid4()
                async with AsyncSessionFactory() as db,db.begin():
                    db.add(User(id=retire_id,display_name="Legacy reset"))
                    db.add_all([Grievance(id=work_id,public_reference="T-"+work_id.hex,category_id=c,title="Test",description="Synthetic",status="assigned"),Grievance(id=resolution_id,public_reference="T-"+resolution_id.hex,category_id=c,title="Test",description="Synthetic",status="resolution_proposed")])
                    await db.flush()
                    db.add_all([UserRole(user_id=retire_id,role_id=legacy_role,scope_department_id=d),
                        ExternalIdentity(user_id=retire_id,provider="oidc",subject="auth0|synthetic"),
                        Assignment(grievance_id=work_id,department_id=d,assignee_user_id=retire_id,status="assigned"),
                        Assignment(grievance_id=resolution_id,department_id=d,assignee_user_id=retire_id,status="assigned"),
                        HumanReview(subject_type="grievance",subject_id=work_id,review_type="triage",status="pending",assigned_reviewer_id=retire_id)])
                endpoint="/admin/staff-accounts/"+str(retire_id)+"/retire-legacy"
                await call("citizen","POST",endpoint,status=403)
                staff=next(x for x in await call("admin","GET","/admin/staff-accounts") if x["id"]==str(retire_id))
                assert staff["identities"]==[{"provider":"oidc","subject":"auth0|synthetic"}]
                retired=await call("admin","POST",endpoint)
                assert retired=={"status":"inactive","returned":1,"preserved_resolutions":1,"released_reviews":1}
                assert (await call("admin","POST",endpoint))["returned"]==0
                async with AsyncSessionFactory() as db:
                    assert not (await db.get(User,retire_id)).is_active
                    assert (await db.get(Grievance,resolution_id)).status=="resolution_proposed"
                    work=await db.scalar(select(Assignment).where(Assignment.grievance_id==work_id))
                    resolved=await db.scalar(select(Assignment).where(Assignment.grievance_id==resolution_id))
                    assert work.assignee_user_id is None and resolved.assignee_user_id==retire_id
                    assert (await db.scalar(select(HumanReview).where(HumanReview.subject_id==work_id))).assigned_reviewer_id is None
                old=next(row for row in await call("admin","GET","/admin/staff-accounts") if row["id"]==str(legacy_user))
                assert old["legacy"] and old["email"]==subjects["legacy"]+"@staff.local.org"
                await call("admin","POST","/admin/staff-accounts/"+old["id"]+"/update",
                    {"portal":"officer","active":True,"department_id":str(s)})
                assert (await call("legacy","GET","/workspace/access"))["officer"]
                approved_email={"name":"New department","portal":"department","department_id":str(fresh_dept),
                    "email":subjects["newdept"]+"@staff.local.org"}
                await call("admin","POST","/admin/staff-email-approvals",approved_email,409)
                department_invite=await call("admin","POST","/admin/staff-invitations",{
                    "portal":"department","department_id":str(fresh_dept),
                    "email":subjects["newdept"]+"@staff.local.org"},201)
                conflict=await call("admin","POST","/admin/staff-invitations",{
                    "portal":"department","department_id":str(fresh_dept),"email":"other@staff.local.org"},409)
                assert conflict["message"]=="Department administrator already active or pending"
                wrong_portal=await call("newdept","POST","/workspace/enroll",{
                    "portal":"officer","display_name":"Wrong portal","invitation":department_invite["invitation"]},403)
                assert wrong_portal["message"]=="Use the Department administrator portal for this code."
                other_user=await call("outsider","POST","/workspace/enroll",{
                    "portal":"officer","display_name":"Other","invitation":department_invite["invitation"]},403)
                assert "Department administrator" not in other_user["message"]
                listing=await call("admin","GET","/admin/staff-invitations")
                assert department_invite["invitation"] not in str(listing)
                assert any(row["id"]==department_invite["id"] and row["status"]=="pending" for row in listing)
                wrong_email=await call("outsider","POST","/workspace/enroll",{
                    "portal":"department","display_name":"Wrong","invitation":department_invite["invitation"]},403)
                assert wrong_email["message"]=="Sign in with the verified email used for this invitation."
                unverified=await call("newdept","POST","/workspace/enroll",{
                    "portal":"department","display_name":"Unverified","invitation":department_invite["invitation"]},403,
                    {"Authorization":"Bearer "+token("newdept",verified=False)})
                assert unverified["message"]=="Verified sign-in email required"
                await call("newdept","POST","/workspace/enroll",{
                    "portal":"department","display_name":"New department",
                    "invitation":"  "+department_invite["invitation"]+"\n"})
                assert (await call("newdept","GET","/workspace/access"))["department"]
                assert (await call("newdept","GET","/department/officers"))["department_id"]==str(fresh_dept)
                # Both orderings must reserve the same normalized address, even across departments.
                invites="/admin/staff-invitations"
                approvals="/admin/staff-email-approvals"
                ticket={"portal":"officer","department_id":created["id"],"email":"one@staff.local.org"}
                direct={**ticket,"department_id":str(fresh_dept),"email":"ONE@staff.local.org","name":"Officer"}
                issued=await call("admin","POST",invites,ticket,201)
                assert (await call("newdept","POST",approvals,direct,409))["message"]=="Staff email already approved"
                await call("admin","POST",invites+"/"+issued["id"]+"/revoke")
                revoked=await call("outsider","POST","/workspace/enroll",{
                    "portal":"officer","display_name":"Officer","invitation":issued["invitation"]},403)
                assert "expired" in revoked["message"]
                await call("newdept","POST",approvals,direct,201)
                await call("admin","POST",invites,ticket,409)
                pending=next(r for r in await call("admin","GET",approvals) if r["email"]==ticket["email"])
                await call("newdept","POST",approvals+"/"+pending["id"]+"/revoke")
                await call("admin","POST",invites,ticket,201)
                await call("admin","POST","/admin/staff-accounts/"+old["id"]+"/update",
                    {"portal":"officer","active":False,"department_id":str(uuid4())},422)
                for role in ("citizen","outsider"):
                    assert (await call(role,"GET","/workspace/access"))["citizen"]
                await call("citizen","POST","/admin/staff-invitations",{"portal":"department"},403)
                await call("admin","POST","/admin/staff-invitations",{"portal":"department"},422)
                for role,portal,department in (("reviewer","department",d),("primary","officer",d),("support","department",s)):
                    invite=await call("admin","POST","/admin/staff-invitations",{
                        "portal":portal,"department_id":str(department),
                        "email":subjects[role]+"@staff.local.org"},201)
                    # Reserve the unused address before first sign-in. Access stays citizen until redemption.
                    assert (await call(role,"GET","/workspace/access"))["citizen"]
                    await call("outsider","POST","/workspace/enroll",{
                        "portal":portal,"display_name":"Synthetic mismatch",
                        "invitation":invite["invitation"]},403)
                    await call(role,"POST","/workspace/enroll",{"portal":portal,"display_name":"Synthetic "+role,"invitation":invite["invitation"]})
                    access=await call(role,"GET","/workspace/access")
                    assert access[portal] and not access["citizen"] and not access["admin"]
                    await call("outsider","POST","/workspace/enroll",{"portal":portal,"display_name":"Synthetic replay","invitation":invite["invitation"]},403)
                await call("citizen","PUT","/citizen/profile",{"full_name":"Synthetic citizen","preferred_language":"gu"})
                fields={"description":"Synthetic road issue","locality_reference":"Demo locality","category_candidate":str(c)}
                guidance=await call("citizen","POST","/citizen/intake-assistance",fields)
                assert guidance["submission_authorized"] is False and guidance["external_processing"] is False
                assert guidance["next_prompt"]=="Review your details and save the draft."
                await call("reviewer","POST","/citizen/intake-assistance",fields,403)
                draft=await call("citizen","POST","/citizen/drafts",{"language":"gu","input_mode":"text","draft_fields":fields},201)
                path="/citizen/drafts/"+draft["draft_id"]
                await call("outsider","GET",path,status=404)
                confirm={"expected_draft_version":draft["version"],"citizen_confirmed":True,"confirmed_fields":fields}
                receipt=await call("citizen","POST",path+"/confirm",confirm,extra={"Idempotency-Key":uuid4().hex})
                gid=UUID(receipt["grievance_id"]); base="/officer/grievances/"+str(gid); citizen="/citizen/grievances/"+str(gid)
                history_path="/workspace/grievances/"+str(gid)+"/history"
                citizen_history=await call("citizen","GET",history_path)
                submitted=next(item for item in citizen_history["events"] if item["type"]=="case_submitted")
                assert submitted["submitted_by"]=="You" and submitted["current_department"]==f"Synthetic Z primary {d.hex}"
                reviewer_history=await call("reviewer","GET",history_path)
                assert any(item["type"]=="case_submitted" for item in reviewer_history["events"])
                await call("primary","GET",history_path,status=404)
                await call("outsider","GET",history_path,status=404)
                admin_history=await call("admin","GET",history_path)
                assert any(item["type"]=="case_submitted" for item in admin_history["events"])
                await call("newdept","GET","/workspace/grievances/"+str(gid)+"/assignee-options",status=403)
                await call("primary","GET","/workspace/grievances/"+str(gid)+"/assignee-options",status=403)
                queue=await call("reviewer","GET","/workspace/grievances?mode=department")
                assert any(x["id"]==str(gid) for x in queue)
                assert not await call("primary","GET","/workspace/grievances?mode=officer")
                await call("outsider","GET",citizen+"/lifecycle",status=404)
                await call("reviewer","POST",base+"/assignment",{"version":1},409)
                async with AsyncSessionFactory() as db:
                    async with db.begin():
                        event=await db.scalar(select(OutboxEvent).where(OutboxEvent.aggregate_id==gid,OutboxEvent.event_type=="grievance.submitted"))
                        await enrich(db,event)
                case=await call("reviewer","GET",base+"/lifecycle")
                assert case["status"]=="triage"
                progress=await call("citizen","GET",citizen+"/agent-progress")
                assert progress["workflow_execution"]["status"]=="completed"
                step_keys = {step["key"] for step in progress["workflow_execution"]["steps"]}
                assert {"advisory", "classification", "policy", "risk", "recommendation"} <= step_keys
                assert all(step["status"] == "completed" for step in progress["workflow_execution"]["steps"])
                await call("outsider","GET",citizen+"/agent-progress",status=404)
                await call("support","GET",base+"/intelligence",status=404)
                await call("reviewer","GET",base+"/intelligence")
                clarification=await call("reviewer","POST",base+"/clarification",{"version":case["version"],"text":"Synthetic clarification?"})
                await call("citizen","POST",citizen+"/clarification",{"version":clarification["version"],"text":"Synthetic answer"})
                case=await call("reviewer","GET",base+"/lifecycle")
                assert any(x["response"]=="Synthetic answer" for x in case["clarifications"])
                review=await call("reviewer","POST",base+"/review",{"expected_grievance_version":case["version"]})
                tasks=await call("reviewer","GET","/officer/review-tasks?offset=0&limit=100")
                assert any(t["review_id"]==review["review_id"] for t in tasks)
                async with AsyncSessionFactory() as db:
                    async with db.begin():
                        event=await db.scalar(select(OutboxEvent).where(OutboxEvent.aggregate_id==gid,OutboxEvent.event_type=="review.requested"))
                        await notify(db,event)
                notes=await call("reviewer","GET","/workspace/notifications")
                assert notes
                await call("outsider","POST","/workspace/notifications/"+notes[0]["id"]+"/read",status=404)
                await call("reviewer","POST","/workspace/notifications/"+notes[0]["id"]+"/read")
                rejected=await call("reviewer","POST","/review-tasks/"+review["review_id"]+"/decisions",{"expected_grievance_version":review["version"],"decision":"reject","reason_code":"EVIDENCE_INSUFFICIENT","reason_summary":"Synthetic request for further evidence"})
                assert rejected["status"]=="triage"
                await call("reviewer","POST",base+"/assignment",{"version":rejected["version"]},409)
                review=await call("reviewer","POST",base+"/review",{"expected_grievance_version":rejected["version"]})
                decision_body={"expected_grievance_version":review["version"],"decision":"approve_for_assignment","reason_code":"EVIDENCE_SUFFICIENT","reason_summary":"Synthetic approval"}
                decision_path="/api/v1/review-tasks/"+review["review_id"]+"/decisions"
                attempts=await asyncio.gather(*(client.post(decision_path,json=decision_body,headers={"Authorization":"Bearer "+token(role)}) for role in ("reviewer","admin")))
                assert sorted(x.status_code for x in attempts) in ([200,403],[200,409])
                decision=next(x.json() for x in attempts if x.status_code==200)
                plan=await call("reviewer","GET",base+"/action-plan")
                assert plan["steps"]==["Confirm approved assignment"] and plan["execution_authorized"] is False
                await call("support","GET",base+"/action-plan",status=403)
                assigned=await call("reviewer","POST",base+"/assignment",{"version":decision["version"]})
                detail=await call("reviewer","GET","/workspace/grievances/"+str(gid)+"/department-detail")
                assert detail["version"]==assigned["version"]
                await call("reviewer","POST",base+"/work-orders",{"version":assigned["version"],"department_id":str(d),"title":"Unassigned","instructions":"Must be rejected","dependencies":[]},409)
                options=await call("reviewer","GET","/workspace/grievances/"+str(gid)+"/assignee-options")
                designated_id=next(x["id"] for x in options if x["name"]=="Synthetic primary")
                assigned=await call("reviewer","POST",base+"/assignment/designate",{"version":detail["version"],"assignee_user_id":designated_id,"reason":"Synthetic assignment"})
                order_body={"version":assigned["version"],"department_id":str(d),"title":"Primary synthetic work","instructions":"Synthetic work only","dependencies":[]}
                await call("primary","POST",base+"/work-orders",order_body,409)
                await call("admin","POST","/admin/staff-accounts/"+designated_id+"/update",{"active":False,"department_ids":[str(d)]},409)
                acknowledged=await call("primary","POST",base+"/assignment/acknowledge",{"version":assigned["version"]})
                primary_history=await call("primary","GET",history_path)
                assert any(item["type"]=="case_submitted" for item in primary_history["events"])
                await call("primary","POST",base+"/assignment/acknowledge",{"version":assigned["version"]},409)
                order=await call("primary","POST",base+"/work-orders",{**order_body,"version":acknowledged["version"]})
                oid=order["order_id"]
                started=await call("primary","PATCH",base+"/work-orders/"+oid,{"version":1,"status":"in_progress"})
                await call("primary","PATCH",base+"/work-orders/"+oid,{"version":1,"status":"completed"},409)
                case=await call("primary","GET","/workspace/grievances/"+str(gid)+"/department-detail")
                before_support=await call("primary","GET","/workspace/support-requests")
                assert not any(row["case_id"]==str(gid) for row in before_support)
                await call("reviewer","POST",base+"/support-requests",{"version":case["version"],"department_id":str(s)},422)
                support_reason="The issue requires a separate municipal coordination action beyond the primary department's remit."
                support_task="Inspect the municipal access obstruction and clear the affected public approach."
                requested=await call("reviewer","POST",base+"/support-departments",{
                    "version":case["version"],"department_id":str(s),
                    "justification":support_reason,"required_action":support_task})
                assert requested["status"]=="suggested"
                await call("reviewer","POST",base+"/support-requests",{
                    "version":requested["version"],"department_id":str(s),
                    "justification":support_reason,"required_action":support_task},409)
                pending_routes=await call("support","GET","/workspace/support-requests")
                pending_route=next(row for row in pending_routes if row["case_id"]==str(gid))
                assert pending_route["status"]=="suggested"
                assert pending_route["justification"]==support_reason
                assert pending_route["required_action"]==support_task
                await call("reviewer","POST",base+"/support-requests/accept",{"version":requested["version"],"department_id":str(s)},403)
                await call("primary","POST",base+"/resolution/propose",{"version":requested["version"],"text":"Premature resolution"},409)
                accepted=await call("support","POST",base+"/support-requests/accept",{"version":requested["version"],"department_id":str(s)})
                await call("primary","POST",base+"/resolution/propose",{"version":accepted["version"],"text":"Premature resolution"},409)
                support_order=await call("support","POST",base+"/work-orders",{"version":accepted["version"],"department_id":str(s),"title":"Supporting synthetic work","instructions":"Synthetic supporting work","dependencies":[oid]})
                so=support_order["order_id"]
                support_queue=await call("support","GET","/officer/work-orders?case_id="+str(gid))
                assert any(o["id"]==so and o["primary_access"] is False for o in support_queue)
                primary_queue=await call("primary","GET","/officer/work-orders?case_id="+str(gid))
                assert any(o["id"]==oid and o["primary_access"] is True for o in primary_queue)
                routes=await call("support","GET","/workspace/support-requests")
                assert any(row["case_id"]==str(gid) and row["execution_ready"] is True for row in routes)
                await call("primary","PATCH",base+"/work-orders/"+so,{"version":1,"status":"in_progress"},403)
                await call("support","PATCH",base+"/work-orders/"+so,{"version":1,"status":"in_progress"},409)
                await call("primary","PATCH",base+"/work-orders/"+oid,{"version":started["version"],"status":"completed"})
                started=await call("support","PATCH",base+"/work-orders/"+so,{"version":1,"status":"in_progress"})
                await call("support","PATCH",base+"/work-orders/"+so,{"version":started["version"],"status":"completed"})
                detail=await call("primary","GET","/workspace/grievances/"+str(gid)+"/department-detail")
                assert detail["work_order_total"]==detail["work_order_completed"]==2 and not detail["support_blocked"]
                await call("primary","POST",base+"/resolution/propose",{"version":detail["version"],"text":"No evidence"},422)
                await call("primary","POST",base+"/resolution/propose",{"version":detail["version"],"text":"Incomplete evidence","evidence_items":[{"order_id":oid,"observation":"Primary only"}]},422)
                proposed=await call("primary","POST",base+"/resolution/propose",{"version":detail["version"],"text":"Synthetic resolution","evidence_items":[{"order_id":oid,"observation":"Primary evidence"},{"order_id":so,"observation":"Supporting evidence"}]})
                resolved=await call("reviewer","POST",base+"/resolution/approve",{"version":proposed["version"]})
                disputed=await call("citizen","POST",citizen+"/resolution/dispute",{"version":resolved["version"],"text":"Synthetic issue remains"})
                await call("reviewer","POST",base+"/resolution/dispute-review",{"version":disputed["version"],"text":"Synthetic review","outcome":"reopen"},403)
                reopened=await call("admin","POST",base+"/resolution/dispute-review",{"version":disputed["version"],"text":"Independent synthetic review","outcome":"reopen"})
                assert reopened["status"]=="reopened"
                claim={"version":reopened["version"],"assignee_user_id":designated_id,"reason":"Approved follow-up"}
                await call("reviewer","POST",base+"/assign-officer",{**claim,"assignee_user_id":str(a)},409)
                assert (await call("reviewer","GET",base+"/lifecycle"))["status"]=="reopened"
                assigned=await call("reviewer","POST",base+"/assign-officer",claim)
                await call("reviewer","POST",base+"/assign-officer",claim,409)
                assert any(x["id"]==str(gid) for x in await call("primary","GET","/workspace/grievances?mode=officer"))
                await call("reviewer","POST",base+"/accept",{"version":assigned["version"]},403)
                changed=await call("reviewer","POST","/department/officers/"+designated_id+"/status",{"active":False})
                assert changed["returned"]==1
                people=await call("reviewer","GET","/workspace/grievances/"+str(gid)+"/assignee-options")
                assert not people[0]["active"] and not people[0]["available"]
                await call("reviewer","POST",base+"/assign-officer",{**claim,"version":assigned["version"]+1},409)
                await call("primary","GET","/workspace/access",status=403)
                await call("reviewer","POST","/department/officers/"+designated_id+"/status",{"active":True})
                queue=await call("reviewer","GET","/workspace/grievances?mode=department&state=unassigned")
                claim["version"]=next(x["version"] for x in queue if x["id"]==str(gid))
                assigned=await call("reviewer","POST",base+"/assign-officer",claim)
                order=await call("primary","POST",base+"/accept",{"version":assigned["version"]})
                await call("primary","POST",base+"/accept",{"version":assigned["version"]},409)
                fresh_detail=await call("primary","GET","/workspace/grievances/"+str(gid)+"/department-detail")
                assert fresh_detail["work_order_total"]==1 and not fresh_detail["support_blocked"]
                fresh=order["order_id"]
                started=await call("primary","PATCH",base+"/work-orders/"+fresh,{"version":1,"status":"in_progress"})
                detail=await call("primary","GET","/workspace/grievances/"+str(gid)+"/department-detail")
                await call("primary","POST",base+"/submit-resolution",{"version":detail["version"],"text":"Old cycle evidence","evidence_items":[{"order_id":oid,"observation":"Old evidence"}]},422)
                proposed=await call("primary","POST",base+"/submit-resolution",{"version":detail["version"],"text":"Synthetic follow-up resolution","evidence_items":[{"order_id":fresh,"observation":"Fresh evidence"}]})
                resolved=await call("reviewer","POST",base+"/resolution/approve",{"version":proposed["version"]})
                closed=await call("citizen","POST",citizen+"/resolution/accept",{"version":resolved["version"]})
                assert closed["status"]=="closed"
                assert (await call("primary","GET","/workspace/completed-work"))["count"]==1
                await call("citizen","GET","/workspace/completed-work",status=403)
                assert not any(row["id"]==str(gid) for row in await call("primary","GET","/workspace/grievances?mode=officer"))
                timeline=await call("citizen","GET","/citizen/grievances/"+receipt["tracking_reference"]+"/timeline")
                assert timeline[-1]["status"]=="closed"
                await call("citizen","GET","/admin/operations",status=403)
                await call("admin","GET","/admin/operations")
                await call("citizen","GET","/admin/service-performance",status=403)
                perf=await call("admin","GET","/admin/service-performance")
                assert set(perf)=={"totals","departments","months","cells","as_of"}
                by_department={row["department"]:row for row in perf["departments"]}
                assert f"Synthetic Z primary {d.hex}" in by_department
                assert f"Synthetic A support {s.hex}" in by_department
                assert by_department[f"Synthetic A support {s.hex}"]=={
                    "department":f"Synthetic A support {s.hex}",
                    "total":0,"resolved":0,"pending":0,"overdue":0}
                # A department with fewer than five eligible records remains listed,
                # while its small-cohort metrics are suppressed.
                assert by_department[f"Synthetic Z primary {d.hex}"]["total"] is None
                assert by_department[f"Synthetic Z primary {d.hex}"]["pending"] is None
                # Order by true totals before privacy suppression: one record
                # must remain above the zero-record department without disclosure.
                ranked=[row["department"] for row in perf["departments"]]
                assert ranked.index(f"Synthetic Z primary {d.hex}") < ranked.index(f"Synthetic A support {s.hex}")
                assert all(row["count"]>=5 for row in perf["cells"])
                await call("admin","GET","/admin/service-health")
                await call("admin","GET","/admin/operations/failures")
                await call("admin","GET","/admin/staff-invitations")
                accounts=await call("admin","GET","/admin/staff-accounts")
                primary=next(x for x in accounts if x["name"]=="Synthetic primary" and str(d) in x["department_ids"])
                await call("admin","POST","/admin/staff-accounts/"+primary["id"]+"/update",{"active":True,"department_ids":[]},422)
                await call("admin","POST","/admin/staff-accounts/"+primary["id"]+"/update",{"active":True,"department_ids":[str(d),str(s)]},422)
                await call("admin","POST","/admin/staff-accounts/"+primary["id"]+"/update",{"active":False,"department_ids":[str(d)]})
                await call("primary","GET","/workspace/access",status=403)
                await call("reviewer","POST","/department/officers/"+designated_id+"/status",{"active":True})
                await call("support","POST","/department/officers/"+designated_id+"/status",{"active":False},404)
                await call("admin","POST","/admin/staff-invitations",{
                    "portal":"department","department_id":str(d),
                    "email":"another@staff.local.org"},409)
                await call("admin","POST","/admin/staff-invitations",{"portal":"admin"},409)
                team=await call("reviewer","GET","/department/officers")
                assert len(team["officers"])==1 and team["officers"][0]["email"]==subjects["primary"]+"@staff.local.org"
                await call("primary","GET","/department/officers",status=403)
                await call("reviewer","POST","/admin/staff-email-approvals",{"email":subjects["arbiter"]+"@staff.local.org","name":"Second officer","portal":"officer","department_id":str(d)},201)
                assert (await call("arbiter","GET","/workspace/access"))["officer"]
                assert len((await call("reviewer","GET","/department/officers"))["officers"])==2
                async with AsyncSessionFactory() as db:
                    assert (await db.get(Grievance,gid)).status=="closed"
                    assert not await db.scalar(select(Assignment.id).where(Assignment.grievance_id==gid,Assignment.status=="assigned"))
                    assert await db.scalar(select(WorkflowExecution.id).where(WorkflowExecution.subject_id==gid))
                    assert await db.scalar(select(AuditLog.id).where(AuditLog.subject_id==gid,AuditLog.action=="lifecycle.closed"))
        finally:
            await dispose_database_engine()
    asyncio.run(run())

def test_persistent_stage_resume_on_disposable_postgres():
    from backend.app.core.config import settings
    from scripts.isolated_target import require_isolated_target
    from scripts.data_validation.loader import load_all_datasets
    from backend.app.agents.durable_intake import checkpoint_connection,resume_intake
    from backend.app.agents.workflow import build_intake_graph
    from langgraph.checkpoint.postgres import PostgresSaver
    require_isolated_target(settings.database_url)
    data=load_all_datasets()
    row=data["grievance_category_master.csv"][0]
    context={"category_id":row["category_id"],"description":"Synthetic checkpoint-only secret marker","locality":"Synthetic location marker","sensitive":False,"identity_hidden":False,"policy_rules":{"schema_version":1,"require_human_review":True},"due_at":""}
    thread="acceptance-"+uuid4().hex
    config={"configurable":{"thread_id":thread}}
    with PostgresSaver.from_conn_string(checkpoint_connection()) as saver:
        saver.setup()
        graph=build_intake_graph(data,checkpointer=saver,local_context=context)
        graph.invoke({"stages":[]},config,interrupt_after=["policy"])
        state=graph.get_state(config)
        assert state.next==("retrieval",)
        stages=state.values["stages"]
        assert [x["key"] for x in stages]==["classification","policy"]
        assert "description" not in state.values and "locality" not in state.values
    result=resume_intake(data,context,thread)
    assert result["outcome"]=="human_review_required"
    assert result["stages"][:2]==stages
    assert len(result["stages"])==6
    assert resume_intake(data,context,thread)["stages"]==result["stages"]
