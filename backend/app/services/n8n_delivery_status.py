"""Durable, best-effort export of provider-confirmed delivery states to n8n."""
import asyncio,json,logging
from datetime import datetime,timezone,timedelta
from urllib.parse import urlsplit
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError,URLError
from sqlalchemy import select
from backend.app.core.config import settings
from backend.app.models.registry import OutboxEvent
logger=logging.getLogger(__name__)
EVENT="communication.delivery_status"
def configured():
    try:
        u=urlsplit(settings.n8n_delivery_status_webhook_url)
        return bool(u.scheme=="https" and u.hostname and not u.username and not u.password and not u.fragment and u.port in (None,443) and settings.n8n_delivery_status_webhook_token)
    except ValueError:return False
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def post_status(url,token,event_id,payload):
    body=json.dumps(payload,separators=(",",":"),sort_keys=True).encode()
    req=Request(url,data=body,headers={"Content-Type":"application/json","Accept":"application/json","Authorization":"Bearer "+token,"Idempotency-Key":str(event_id),"User-Agent":"JanSahayak-Delivery-Status/1.0"},method="POST")
    with build_opener(NoRedirect()).open(req,timeout=8) as response:
        raw=response.read(8193)
        if len(raw)>8192:raise ValueError("Oversized n8n acknowledgement")
        result=json.loads(raw)
        if not isinstance(result,dict) or result.get("received") is not True or result.get("event_id")!=str(event_id):raise ValueError("Unverified n8n acknowledgement")
    return True
async def process_one(factory):
    if not configured():return False
    now=datetime.now(timezone.utc)
    async with factory() as db:
        async with db.begin():
            event=await db.scalar(select(OutboxEvent).where(OutboxEvent.event_type==EVENT,OutboxEvent.status.in_(("pending","processing")),OutboxEvent.available_at<=now).order_by(OutboxEvent.created_at,OutboxEvent.id).limit(1).with_for_update(skip_locked=True))
            if not event:return False
            event.status="processing";event.attempt_count+=1;attempt=event.attempt_count;event.available_at=now+timedelta(seconds=60);event_id=event.id;payload=dict(event.payload or {})
    try:
        await asyncio.to_thread(post_status,settings.n8n_delivery_status_webhook_url,settings.n8n_delivery_status_webhook_token,event_id,payload)
    except (HTTPError,URLError,TimeoutError,OSError,ValueError,TypeError,json.JSONDecodeError) as exc:
        reason=type(exc).__name__
        http_status=exc.code if isinstance(exc,HTTPError) else None
        destination=urlsplit(settings.n8n_delivery_status_webhook_url)
        destination_label=(destination.hostname or "unknown")+destination.path
        async with factory() as db:
            async with db.begin():
                event=await db.get(OutboxEvent,event_id,with_for_update=True)
                if event and event.status=="processing":
                    if attempt>=8:event.status="dead_letter";event.last_error="n8n status export failed ("+reason+")"
                    else:
                        delay=(5,15,60,180,600,1800,3600)[attempt-1]
                        event.status="pending";event.available_at=datetime.now(timezone.utc)+timedelta(seconds=delay);event.last_error="n8n status export retry ("+reason+")"
        logger.warning("n8n delivery-status export unavailable event_id=%s error=%s http_status=%s destination=%s",event_id,reason,http_status,destination_label)
        return True
    async with factory() as db:
        async with db.begin():
            event=await db.get(OutboxEvent,event_id,with_for_update=True)
            if event and event.status=="processing":event.status="published";event.published_at=datetime.now(timezone.utc);event.last_error=None
    return True
