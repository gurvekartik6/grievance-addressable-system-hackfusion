"""Only signed Twilio attachment metadata may reach this service."""
import base64
import re
import httpx
from urllib.parse import urlsplit
import asyncio
from backend.app.core.config import settings

MAX_BYTES = 5 * 1024 * 1024

def trusted_url(url, hosts):
    u=urlsplit(url)
    return u.scheme=='https' and u.hostname in hosts and not u.username and not u.password and u.port in (None,443) and not u.fragment

async def download(url, *, auth=None, headers=None, hosts):
    async with httpx.AsyncClient(timeout=8,follow_redirects=False,trust_env=False) as client:
        for hop in range(3):
            if not trusted_url(url,hosts):raise ValueError('Untrusted media host')
            async with client.stream('GET',url,auth=auth,headers=headers) as response:
                if response.status_code in (301,302,303,307,308):
                    url=response.headers.get('location','')
                    auth=None
                    headers=None
                    continue
                if response.status_code!=200 or response.headers.get('content-type','').split(';')[0] not in ('image/jpeg','image/png'):
                    raise ValueError('Media unavailable')
                raw=bytearray()
                async for chunk in response.aiter_bytes():
                    raw.extend(chunk)
                    if len(raw)>MAX_BYTES:raise ValueError('Photo too large')
                return raw
        raise ValueError('Too many redirects')

async def cleaned(raw):
    from backend.app.services.photo_evidence import sanitize_photo
    try:
        encoded,_=await asyncio.wait_for(asyncio.to_thread(sanitize_photo,base64.b64encode(raw).decode('ascii'),max_input=((MAX_BYTES+2)//3)*4),timeout=8)
    except TimeoutError as exc:raise ValueError('Photo processing timed out') from exc
    return {'photo':encoded}

async def meta_data(fields):
    if fields.get('type')=='location':
        point=fields.get('location') or {}
        return {'latitude':float(point['latitude']), 'longitude':float(point['longitude'])}
    media=fields.get('image') or {}
    mid=media.get('id','')
    version=settings.whatsapp_graph_version
    if not re.fullmatch(r'\d{1,40}',mid) or not re.fullmatch(r'v\d+\.\d+',version):raise ValueError('Invalid media identity')
    headers={'Authorization':'Bearer '+settings.whatsapp_access_token}
    async with httpx.AsyncClient(timeout=8,follow_redirects=False,trust_env=False) as client:
        response=await client.get(f'https://graph.facebook.com/{version}/{mid}',headers=headers,params={'phone_number_id':settings.whatsapp_phone_number_id})
        if response.status_code!=200:raise ValueError('Media unavailable')
        info=response.json()
    url=info.get('url','')
    if not trusted_url(url,{'lookaside.fbsbx.com'}):raise ValueError('Untrusted Meta media host')
    return await cleaned(await download(url,headers=headers,hosts={'lookaside.fbsbx.com'}))

async def evidence_data(fields):
    if fields.get('provider')=='meta':
        try:return await meta_data(fields)
        except (httpx.HTTPError,KeyError,TypeError) as exc:raise ValueError('Invalid Meta attachment') from exc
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
        raw=await download(url,auth=(account,settings.twilio_auth_token),hosts={'api.twilio.com','media.twiliocdn.com','mms.twiliocdn.com'})
    except httpx.HTTPError as exc:raise ValueError('Media unavailable') from exc
    return await cleaned(raw)
