"""Deterministic, privacy-preserving transactional email agent."""
from html import escape

MESSAGES = {
    "en": ("Grievance registered", "Your grievance has been registered successfully.", "Account update", "An update is available in your account.", "Sign in to JanSahayak AI to view the details."),
    "hi": ("शिकायत दर्ज हुई", "आपकी शिकायत सफलतापूर्वक दर्ज हो गई है।", "खाते की सूचना", "आपके खाते में नई सूचना उपलब्ध है।", "विवरण देखने के लिए JanSahayak AI में साइन इन करें।"),
    "mr": ("तक्रार नोंदवली", "आपली तक्रार यशस्वीरीत्या नोंदवली आहे.", "खात्याची सूचना", "आपल्या खात्यात नवीन सूचना उपलब्ध आहे.", "तपशील पाहण्यासाठी JanSahayak AI मध्ये साइन इन करा."),
    "gu": ("ફરિયાદ નોંધાઈ", "તમારી ફરિયાદ સફળતાપૂર્વક નોંધાઈ છે.", "ખાતાની માહિતી", "તમારા ખાતામાં નવી માહિતી ઉપલબ્ધ છે.", "વિગતો જોવા JanSahayak AI માં સાઇન ઇન કરો."),
    "te": ("ఫిర్యాదు నమోదైంది", "మీ ఫిర్యాదు విజయవంతంగా నమోదైంది.", "ఖాతా సమాచారం", "మీ ఖాతాలో కొత్త సమాచారం అందుబాటులో ఉంది.", "వివరాల కోసం JanSahayak AI లో సైన్ ఇన్ చేయండి."),
}


# Fixed event labels: never interpolate complaint descriptions or citizen identities.
EVENT_MESSAGES = {
    "grievance.submitted": ("New grievance received", "A new grievance is available in your department queue. Review it and arrange the appropriate assignment."),
    "execution.officer_designated": ("New grievance assigned to you", "A grievance has been assigned to you. Review and acknowledge the assignment in your officer workspace."),
    "execution.officer_reassigned": ("Grievance reassigned to you", "A grievance has been reassigned to you. Review the assignment in your officer workspace."),
    "execution.assignment_unavailable": ("Officer assignment required", "A grievance requires attention because an eligible officer was not available. Review the department queue."),
    "execution.assignment_acknowledged": ("Assignment acknowledged", "An officer has acknowledged a grievance assignment."),
    "execution.sla_alert": ("Grievance SLA alert", "A grievance requires review of its service deadline. Check the current SLA status in your workspace."),
    "lifecycle.resolution_proposed": ("Resolution submitted for review", "A proposed grievance resolution is available for review."),
    "lifecycle.resolved": ("Grievance resolution available", "A grievance resolution is available in your account."),
    "lifecycle.reopened": ("Grievance reopened", "A grievance has been reopened and requires further attention."),
    "lifecycle.clarification_requested": ("Additional information required", "Additional information has been requested for your grievance."),
    "lifecycle.closed": ("Grievance closed", "Your grievance has been closed. You can review its history in your account."),
}

LOCALIZED_EVENTS = {
    "hi": {
        "grievance.submitted": "नई शिकायत",
        "execution.officer_designated": "अधिकारी नियुक्त",
        "execution.officer_reassigned": "अधिकारी पुनर्नियुक्त",
        "execution.assignment_unavailable": "अधिकारी नियुक्ति लंबित",
        "execution.assignment_acknowledged": "नियुक्ति स्वीकार हुई",
        "execution.sla_alert": "सेवा समयसीमा सूचना",
        "lifecycle.resolution_proposed": "समाधान समीक्षा हेतु",
        "lifecycle.resolved": "समाधान उपलब्ध",
        "lifecycle.reopened": "शिकायत फिर खोली गई",
        "lifecycle.clarification_requested": "अतिरिक्त जानकारी आवश्यक",
        "lifecycle.closed": "शिकायत बंद"
    },
    "mr": {
        "grievance.submitted": "नवीन तक्रार",
        "execution.officer_designated": "अधिकारी नियुक्त",
        "execution.officer_reassigned": "अधिकारी पुनर्नियुक्त",
        "execution.assignment_unavailable": "अधिकारी नियुक्ती प्रलंबित",
        "execution.assignment_acknowledged": "नियुक्ती स्वीकारली",
        "execution.sla_alert": "सेवा मुदतीची सूचना",
        "lifecycle.resolution_proposed": "निराकरण पुनरावलोकनासाठी",
        "lifecycle.resolved": "निराकरण उपलब्ध",
        "lifecycle.reopened": "तक्रार पुन्हा उघडली",
        "lifecycle.clarification_requested": "अधिक माहिती आवश्यक",
        "lifecycle.closed": "तक्रार बंद"
    },
    "gu": {
        "grievance.submitted": "નવી ફરિયાદ",
        "execution.officer_designated": "અધિકારી નિયુક્ત",
        "execution.officer_reassigned": "અધિકારી ફરી નિયુક્ત",
        "execution.assignment_unavailable": "અધિકારીની નિમણૂક બાકી",
        "execution.assignment_acknowledged": "નિમણૂક સ્વીકારાઈ",
        "execution.sla_alert": "સેવા સમયમર્યાદા સૂચના",
        "lifecycle.resolution_proposed": "ઉકેલ સમીક્ષા માટે",
        "lifecycle.resolved": "ઉકેલ ઉપલબ્ધ",
        "lifecycle.reopened": "ફરિયાદ ફરી ખોલાઈ",
        "lifecycle.clarification_requested": "વધુ માહિતી જરૂરી",
        "lifecycle.closed": "ફરિયાદ બંધ"
    },
    "te": {
        "grievance.submitted": "కొత్త ఫిర్యాదు",
        "execution.officer_designated": "అధికారి నియామకం",
        "execution.officer_reassigned": "అధికారి పునర్నియామకం",
        "execution.assignment_unavailable": "అధికారి నియామకం పెండింగ్",
        "execution.assignment_acknowledged": "నియామకం ఆమోదించబడింది",
        "execution.sla_alert": "సేవ గడువు హెచ్చరిక",
        "lifecycle.resolution_proposed": "సమీక్షకు పరిష్కారం",
        "lifecycle.resolved": "పరిష్కారం అందుబాటులో ఉంది",
        "lifecycle.reopened": "ఫిర్యాదు తిరిగి తెరవబడింది",
        "lifecycle.clarification_requested": "అదనపు సమాచారం అవసరం",
        "lifecycle.closed": "ఫిర్యాదు ముగిసింది"
    }
}


def compose(event, language="en", *, citizen=False, reply=None, details=None, staff_role=None):
    """Never include complaint text, personal details or untrusted HTML."""
    lang = str(language or "en").lower().replace("_", "-").split("-")[0]
    registered, confirmation, update, notice, action = MESSAGES.get(lang, MESSAGES["en"])
    subject, message = (registered, confirmation) if citizen and event == "grievance.submitted" else (update, notice)
    if not (citizen and event == "grievance.submitted") and event in EVENT_MESSAGES:
        subject, message = EVENT_MESSAGES[event]
        if citizen and event == "execution.assignment_unavailable":
            subject, message = "Grievance assignment pending", "Your grievance is awaiting officer assignment."
        elif citizen and event in ("execution.officer_designated", "execution.officer_reassigned"):
            subject, message = "Officer assigned to your grievance", "An officer has been assigned to your grievance."
    if lang in LOCALIZED_EVENTS and event in LOCALIZED_EVENTS[lang] and not (citizen and event == "grievance.submitted"):
        subject = LOCALIZED_EVENTS[lang][event]
        message = subject + ". " + notice
    if reply:
        message = reply
    details = details or {}
    fields = [(str(k), str(v)) for k, v in details.items() if v is not None]
    summary = "\n".join(f"{k}: {v}" for k, v in fields)
    dashboard = "https://grievance-addressable-system-hackfu.vercel.app/" + ("citizen" if citizen else {"demo_admin": "admin", "staff_department": "department", "staff_officer": "officer", "staff_restricted_officer": "officer"}.get(staff_role, ""))
    rows = "".join(f'<tr><th style="text-align:left;padding:8px">{escape(k)}</th><td style="padding:8px;overflow-wrap:anywhere">{escape(v)}</td></tr>' for k, v in fields)
    text = f"{message}\n\n{summary}\n\n{action}\n{dashboard}\n\nJanSahayak AI"
    html = (
        '<div style="font-family:Arial,sans-serif;max-width:600px;margin:auto;padding:24px;color:#172033">'
        '<h2 style="color:#174a7e">JanSahayak AI</h2>'
        f'<h3>{escape(subject)}</h3><p>{escape(message)}</p><table style="width:100%;border-collapse:collapse;background:#f1f5f9">{rows}</table><p>{escape(action)}</p><p><a href="{dashboard}" style="display:inline-block;background:#174a7e;color:white;padding:12px 20px;border-radius:6px;text-decoration:none">JanSahayak AI</a></p>'
        '<hr><p>JanSahayak AI</p></div>'
    )
    return {"subject": f"JanSahayak AI — {subject}", "text": text, "html": html}
