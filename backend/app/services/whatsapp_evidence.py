"""Only signed Twilio attachment metadata may reach this service."""
import base64
import re
import httpx
from backend.app.core.config import settings

MAX_BYTES = 5 * 1024 * 1024

async def evidence_data(fields):
    if fields.get('Latitude') or fields.get('Longitude'):
        if fields.get('NumMedia','0') != '0':
            raise ValueError('Send one attachment')
        return {'latitude':float(fields.get('Latitude','')), 'longitude':float(fields.get('Longitude',''))}
    if fields.get('NumMedia') != '1':
        raise ValueError('Send one photo')
    sid = fields.get('MessageSid','')
    account = settings.twilio_account_sid
    if not re.fullmatch(r'(SM|MM)[0-9a-fA-F]{32}',sid) or not re.fullmatch(r'AC[0-9a-fA-F]{32}',account):
        raise ValueError('Invalid media identity')
    prefix = f'https://api.twilio.com/2010-04-01/Accounts/{account}/Messages/{sid}/Media/'
    url = fields.get('MediaUrl0','')
    if not url.startswith(prefix) or not re.fullmatch(r'ME[0-9a-fA-F]{32}',url[len(prefix):]):
        raise ValueError('Invalid media URL')
    if fields.get('MediaContentType0') not in ('image/jpeg','image/png'):
        raise ValueError('Unsupported photo')
    try:
        async with httpx.AsyncClient(timeout=8,follow_redirects=False) as client:
            async with client.stream('GET',url,auth=(account,settings.twilio_auth_token)) as response:
                if response.status_code != 200 or response.headers.get('content-type','').split(';')[0] not in ('image/jpeg','image/png'):
                    raise ValueError('Media unavailable')
                raw=bytearray()
                async for chunk in response.aiter_bytes():
                    raw.extend(chunk)
                    if len(raw)>MAX_BYTES:
                        raise ValueError('Photo too large')
    except httpx.HTTPError as exc:
        raise ValueError('Media unavailable') from exc
    import asyncio
    from backend.app.services.photo_evidence import sanitize_photo
    encoded, _ = await asyncio.wait_for(asyncio.to_thread(sanitize_photo, base64.b64encode(raw).decode('ascii'), max_input=((MAX_BYTES+2)//3)*4), timeout=8)
    return {'photo':encoded}
