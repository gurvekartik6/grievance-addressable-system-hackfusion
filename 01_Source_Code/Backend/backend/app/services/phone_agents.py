"""Only generic updates leave the service. No grievance text or identity."""
import re

MESSAGES = {
    'en': ('Complaint registered.', 'Resolution available.', 'Complaint closed.', 'Complaint updated.'),
    'hi': ('शिकायत दर्ज हुई।', 'समाधान उपलब्ध है।', 'शिकायत बंद हुई।', 'शिकायत में बदलाव हुआ।'),
    'mr': ('तक्रार नोंदवली.', 'उत्तर उपलब्ध आहे.', 'तक्रार बंद झाली.', 'तक्रार अद्ययावत झाली.'),
    'gu': ('ફરિયાદ નોંધાઈ.', 'ઉકેલ ઉપલબ્ધ છે.', 'ફરિયાદ બંધ થઈ.', 'ફરિયાદમાં ફેરફાર થયો.'),
    'te': ('ఫిర్యాదు నమోదైంది.', 'పరిష్కారం అందుబాటులో ఉంది.', 'ఫిర్యాదు ముగిసింది.', 'ఫిర్యాదు నవీకరించబడింది.'),
}


def sms_agent(event, language):
    from backend.app.agents.tracing import trace_step
    with trace_step('sms_agent_compose', model='template-router', provider='local',
                    rationale='Select fixed localized SMS template; recipient and message excluded.'):
        return _sms_agent(event, language)


def _sms_agent(event, language):
    index = {'grievance.submitted': 0, 'lifecycle.resolved': 1, 'lifecycle.closed': 2}.get(event, 3)
    return 'JanSahayak AI: ' + MESSAGES.get(language, MESSAGES['en'])[index]


def whatsapp_agent(target, sender, templates, language, event, reply=None):
    from backend.app.agents.tracing import trace_step
    with trace_step('whatsapp_agent_compose', model='approved-template-router', provider='local',
                    rationale='Select approved WhatsApp template; address and message excluded.'):
        return _whatsapp_agent(target, sender, templates, language, event, reply)


def _whatsapp_agent(target, sender, templates, language, event, reply=None):
    if not re.fullmatch(r'\+[1-9][0-9]{7,14}', sender):
        raise ValueError('Invalid WhatsApp sender')
    fields = {'From': 'whatsapp:' + sender, 'To': 'whatsapp:' + target}
    if reply:
        return {**fields, 'Body': reply}
    sid = templates.get(f'{event}:{language}') or templates.get(language)
    if not sid or not re.fullmatch(r'HX[0-9a-fA-F]{32}', sid):
        raise ValueError('Approved template missing')
    return {**fields, 'ContentSid': sid}
