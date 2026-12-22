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


LOCALIZED_BODIES = {
    "hi": [
        "आपके विभाग की सूची में नई शिकायत है। उसकी समीक्षा करके उचित अधिकारी नियुक्त करें।",
        "आपको शिकायत सौंपी गई है। अधिकारी कार्यक्षेत्र में उसकी समीक्षा करें और नियुक्ति स्वीकार करें।",
        "आपको शिकायत फिर से सौंपी गई है। अधिकारी कार्यक्षेत्र में उसकी समीक्षा करें।",
        "योग्य अधिकारी उपलब्ध नहीं था। विभाग की सूची में शिकायत की समीक्षा करें।",
        "अधिकारी ने शिकायत की नियुक्ति स्वीकार कर ली है।",
        "शिकायत की सेवा समयसीमा की समीक्षा आवश्यक है। अपने कार्यक्षेत्र में वर्तमान स्थिति देखें।",
        "प्रस्तावित समाधान समीक्षा के लिए उपलब्ध है।",
        "शिकायत का समाधान आपके खाते में उपलब्ध है।",
        "शिकायत फिर खोली गई है और आगे कार्रवाई आवश्यक है।",
        "आपकी शिकायत के लिए अतिरिक्त जानकारी मांगी गई है।",
        "शिकायत बंद हो गई है। खाते में उसका इतिहास देखें।"
    ],
    "mr": [
        "आपल्या विभागाच्या यादीत नवीन तक्रार आहे. तिचे परीक्षण करून योग्य अधिकारी नियुक्त करा.",
        "आपल्याला तक्रार सोपवली आहे. अधिकारी कार्यक्षेत्रात तिचे परीक्षण करून नियुक्ती स्वीकारा.",
        "आपल्याला तक्रार पुन्हा सोपवली आहे. अधिकारी कार्यक्षेत्रात तिचे परीक्षण करा.",
        "पात्र अधिकारी उपलब्ध नव्हता. विभागाच्या यादीत तक्रारीचे परीक्षण करा.",
        "अधिकाऱ्याने तक्रारीची नियुक्ती स्वीकारली आहे.",
        "तक्रारीच्या सेवा मुदतीचे परीक्षण आवश्यक आहे. कार्यक्षेत्रात सद्यस्थिती तपासा.",
        "प्रस्तावित निराकरण परीक्षणासाठी उपलब्ध आहे.",
        "तक्रारीचे निराकरण आपल्या खात्यात उपलब्ध आहे.",
        "तक्रार पुन्हा उघडली आहे आणि पुढील कार्यवाही आवश्यक आहे.",
        "आपल्या तक्रारीसाठी अतिरिक्त माहिती मागवली आहे.",
        "तक्रार बंद झाली आहे. खात्यात तिचा इतिहास पहा."
    ],
    "gu": [
        "તમારા વિભાગની યાદીમાં નવી ફરિયાદ છે. તેની સમીક્ષા કરીને યોગ્ય અધિકારી નિયુક્ત કરો.",
        "તમને ફરિયાદ સોંપવામાં આવી છે. અધિકારી કાર્યક્ષેત્રમાં સમીક્ષા કરીને સોંપણી સ્વીકારો.",
        "તમને ફરિયાદ ફરી સોંપવામાં આવી છે. અધિકારી કાર્યક્ષેત્રમાં તેની સમીક્ષા કરો.",
        "યોગ્ય અધિકારી ઉપલબ્ધ ન હતો. વિભાગની યાદીમાં ફરિયાદની સમીક્ષા કરો.",
        "અધિકારીએ ફરિયાદની સોંપણી સ્વીકારી છે.",
        "ફરિયાદની સેવા સમયમર્યાદાની સમીક્ષા જરૂરી છે. કાર્યક્ષેત્રમાં વર્તમાન સ્થિતિ તપાસો.",
        "પ્રસ્તાવિત ઉકેલ સમીક્ષા માટે ઉપલબ્ધ છે.",
        "ફરિયાદનો ઉકેલ તમારા ખાતામાં ઉપલબ્ધ છે.",
        "ફરિયાદ ફરી ખોલવામાં આવી છે અને વધુ કાર્યવાહી જરૂરી છે.",
        "તમારી ફરિયાદ માટે વધારાની માહિતી માંગવામાં આવી છે.",
        "ફરિયાદ બંધ થઈ છે. ખાતામાં તેનો ઇતિહાસ જુઓ."
    ],
    "te": [
        "మీ విభాగం జాబితాలో కొత్త ఫిర్యాదు ఉంది. దానిని సమీక్షించి తగిన అధికారిని నియమించండి.",
        "మీకు ఫిర్యాదు కేటాయించబడింది. అధికారి కార్యక్షేత్రంలో సమీక్షించి కేటాయింపును అంగీకరించండి.",
        "మీకు ఫిర్యాదు తిరిగి కేటాయించబడింది. అధికారి కార్యక్షేత్రంలో సమీక్షించండి.",
        "అర్హత గల అధికారి అందుబాటులో లేరు. విభాగం జాబితాలో ఫిర్యాదును సమీక్షించండి.",
        "అధికారి ఫిర్యాదు కేటాయింపును అంగీకరించారు.",
        "ఫిర్యాదు సేవా గడువును సమీక్షించాలి. కార్యక్షేత్రంలో ప్రస్తుత స్థితిని చూడండి.",
        "ప్రతిపాదిత పరిష్కారం సమీక్షకు అందుబాటులో ఉంది.",
        "ఫిర్యాదు పరిష్కారం మీ ఖాతాలో అందుబాటులో ఉంది.",
        "ఫిర్యాదు తిరిగి తెరవబడింది. తదుపరి చర్య అవసరం.",
        "మీ ఫిర్యాదుకు అదనపు సమాచారం కోరబడింది.",
        "ఫిర్యాదు ముగిసింది. ఖాతాలో దాని చరిత్రను చూడండి."
    ]
}
FIELD_LABELS = {
    "en": [
        "Tracking ID",
        "Department",
        "Category",
        "Status",
        "Priority",
        "SLA deadline (UTC)",
        "Open dashboard"
    ],
    "hi": [
        "ट्रैकिंग आईडी",
        "विभाग",
        "श्रेणी",
        "स्थिति",
        "प्राथमिकता",
        "सेवा समयसीमा (UTC)",
        "डैशबोर्ड खोलें"
    ],
    "mr": [
        "ट्रॅकिंग आयडी",
        "विभाग",
        "श्रेणी",
        "स्थिती",
        "प्राधान्य",
        "सेवा मुदत (UTC)",
        "डॅशबोर्ड उघडा"
    ],
    "gu": [
        "ટ્રેકિંગ આઈડી",
        "વિભાગ",
        "શ્રેણી",
        "સ્થિતિ",
        "પ્રાથમિકતા",
        "સેવા સમયમર્યાદા (UTC)",
        "ડેશબોર્ડ ખોલો"
    ],
    "te": [
        "ట్రాకింగ్ ఐడీ",
        "విభాగం",
        "వర్గం",
        "స్థితి",
        "ప్రాధాన్యత",
        "సేవా గడువు (UTC)",
        "డ్యాష్‌బోర్డ్ తెరవండి"
    ]
}
CITIZEN_ASSIGNMENT = {
    "hi": [
        "अधिकारी नियुक्ति लंबित",
        "आपकी शिकायत अधिकारी की नियुक्ति की प्रतीक्षा में है।",
        "आपकी शिकायत के लिए अधिकारी नियुक्त",
        "आपकी शिकायत के लिए अधिकारी नियुक्त किया गया है।"
    ],
    "mr": [
        "अधिकारी नियुक्ती प्रलंबित",
        "आपली तक्रार अधिकारी नियुक्तीच्या प्रतीक्षेत आहे.",
        "आपल्या तक्रारीसाठी अधिकारी नियुक्त",
        "आपल्या तक्रारीसाठी अधिकारी नियुक्त केला आहे."
    ],
    "gu": [
        "અધિકારીની નિમણૂક બાકી",
        "તમારી ફરિયાદ અધિકારીની નિમણૂકની રાહ જોઈ રહી છે.",
        "તમારી ફરિયાદ માટે અધિકારી નિયુક્ત",
        "તમારી ફરિયાદ માટે અધિકારી નિયુક્ત કરવામાં આવ્યા છે."
    ],
    "te": [
        "అధికారి నియామకం పెండింగ్",
        "మీ ఫిర్యాదు అధికారి నియామకం కోసం వేచి ఉంది.",
        "మీ ఫిర్యాదుకు అధికారి నియమించబడ్డారు",
        "మీ ఫిర్యాదుకు అధికారిని నియమించారు."
    ]
}


def compose(event, language="en", *, citizen=False, reply=None, details=None, staff_role=None):
    """Never include complaint text, personal details or untrusted HTML."""
    lang = str(language or "en").lower().replace("_", "-").split("-")[0]
    if lang not in MESSAGES:
        lang = "en"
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
        message = LOCALIZED_BODIES[lang][list(EVENT_MESSAGES).index(event)]
        if citizen and event in ("execution.assignment_unavailable", "execution.officer_designated", "execution.officer_reassigned"):
            variants = CITIZEN_ASSIGNMENT[lang]
            subject, message = variants[:2] if event == "execution.assignment_unavailable" else variants[2:]
    if reply:
        message = reply
    details = details or {}
    labels = dict(zip(FIELD_LABELS["en"][:6], FIELD_LABELS[lang][:6]))
    button = FIELD_LABELS[lang][6]
    fields = [(labels.get(str(k), str(k)), str(v)) for k, v in details.items() if v is not None]
    summary = "\n".join(f"{k}: {v}" for k, v in fields)
    dashboard = "https://grievance-addressable-system-hackfu.vercel.app/" + ("citizen" if citizen else {"demo_admin": "admin", "staff_department": "department", "staff_officer": "officer", "staff_restricted_officer": "officer"}.get(staff_role, ""))
    rows = "".join(f'<tr><th style="text-align:left;padding:8px">{escape(k)}</th><td style="padding:8px;overflow-wrap:anywhere">{escape(v)}</td></tr>' for k, v in fields)
    text = f"{message}\n\n{summary}\n\n{action}\n{dashboard}\n\nJanSahayak AI"
    html = (
        '<div style="font-family:Arial,sans-serif;max-width:600px;margin:auto;padding:24px;color:#172033">'
        '<h2 style="color:#174a7e">JanSahayak AI</h2>'
        f'<h3>{escape(subject)}</h3><p>{escape(message)}</p><table style="width:100%;border-collapse:collapse;background:#f1f5f9">{rows}</table><p>{escape(action)}</p><p><a href="{dashboard}" style="display:inline-block;background:#174a7e;color:white;padding:12px 20px;border-radius:6px;text-decoration:none">{escape(button)}</a></p>'
        '<hr><p>JanSahayak AI</p></div>'
    )
    return {"subject": f"JanSahayak AI — {subject}", "text": text, "html": html}
