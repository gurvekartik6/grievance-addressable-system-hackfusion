"""Read bounded plain text from the fixed Resend receiving API after signature validation."""
import asyncio
import json
from email.utils import parseaddr
from urllib.request import Request,build_opener
from uuid import UUID
from backend.app.core.config import settings
from backend.app.services.channel_consent import normalized,unique_owner
from backend.app.services.live_communication import NoRedirect
from backend.app.services.external_intake import available

def fetch(email_id):
    request=Request('https://api.resend.com/emails/receiving/'+str(UUID(email_id)),
        headers={'Authorization':'Bearer '+settings.resend_api_key})
    with build_opener(NoRedirect()).open(request,timeout=8) as response:
        raw=response.read(131073)
        if len(raw)>131072:return {}
        value=json.loads(raw)
        return value if isinstance(value,dict) else {}

async def prepare(event):
    if not isinstance(event,dict) or event.get('type')!='email.received' or not available('email'):return
    data=event.get('data')
    if not isinstance(data,dict):return
    sender=normalized('email',parseaddr(str(data.get('from','')))[1])
    recipients=data.get('to')
    if not unique_owner('email',sender) or not isinstance(recipients,list) or settings.resend_receiving_address.lower() not in [str(x).lower() for x in recipients]:return
    try:
        result=await asyncio.to_thread(fetch,str(data.get('email_id','')))
    except (ValueError,TypeError):return
    except OSError:
        # Retry a signed webhook on provider network errors; do not record an empty processed event.
        from fastapi import HTTPException
        raise HTTPException(503,'Receiving provider temporarily unavailable') from None
    if normalized('email',parseaddr(str(result.get('from','')))[1])!=sender:return
    fetched_recipients=result.get('to')
    if not isinstance(fetched_recipients,list) or settings.resend_receiving_address.lower() not in [str(x).lower() for x in fetched_recipients]:return
    body=result.get('text')
    if isinstance(body,str) and len(body)<=6000:
        event['_verified_intake']={'sender':sender,'text':body}
