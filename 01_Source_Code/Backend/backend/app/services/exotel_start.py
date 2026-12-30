"""Validate AgentStream metadata without exposing credentials in errors."""
import hmac
import re


def caller_number(value):
    if not isinstance(value, str):
        return None
    number = re.sub(r'[ ()-]', '', value)
    if re.fullmatch(r'(?:0|91|0091)?[6-9][0-9]{9}', number):
        return '+91' + number[-10:]
    return number if re.fullmatch(r'\+[1-9][0-9]{7,14}', number) else None


def rejection(message, account, secret):
    start = message.get('start')
    if message.get('event') != 'start' or not isinstance(start, dict):
        return 'invalid_start'
    if not start.get('stream_sid') or message.get('stream_sid', start['stream_sid']) != start['stream_sid']:
        return 'stream_mismatch'
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,128}', str(start.get('call_sid') or '')):
        return 'invalid_call_id'
    if not account or start.get('account_sid') != account:
        return 'account_mismatch'
    params = start.get('custom_parameters')
    token = params.get('secret') if isinstance(params, dict) else None
    if not token:
        return 'missing_secret'
    if len(secret)<32 or not isinstance(token,str) or not hmac.compare_digest(token.encode(),secret.encode()):
        return 'invalid_secret'
    media = start.get('media_format')
    if not isinstance(media,dict) or str(media.get('sample_rate'))!='8000':
        return 'unsupported_rate'
    if not caller_number(start.get('from')):
        return 'caller_unavailable'
    return None
