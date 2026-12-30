"""Bounded local assistance; recommendations never authorize execution."""
from functools import lru_cache
import unicodedata
import re
TERMS={
'C001':('pothole','damaged road','road damage','खड्ड','गड्ढ','रस्ता खराब','सड़क खराब'),
'C002':('footpath','sidewalk','पदपथ','फुटपाथ'),
'C003':('pipeline leak','pipe leak','water leakage','पाणी गळ','पाइप लीक'),
'C004':('no water','water supply','पाणी येत नाही','पाणीपुरवठा','पानी नहीं','जल आपूर्ति'),
'C005':('dirty water','water quality','गंदा पानी','दूषित पाणी'),
'C006':('garbage collection','waste collection','कचरा उचल','कचरा नहीं'),
'C007':('dumping','litter','garbage dump','कचऱ्याचा ढीग'),
'C008':('blocked drain','drainage','sewer','नाली','गटार','नाला'),
'C009':('streetlight','street light','street lamp','स्ट्रीट लाइट','पथदिवा','पथदिवे','पथदिव्य'),
'C010':('exposed wire','live wire','electrical hazard','उघडी तार','नंगी तार'),
'C011':('health centre','health center','आरोग्य केंद्र','स्वास्थ्य केंद्र'),
'C012':('unsafe sanitation','public toilet','सार्वजनिक शौचालय'),
'C013':('certificate delay','प्रमाणपत्र','दाखला'),
'C014':('land record','सातबारा','भूमि अभिलेख'),
'C015':('gram panchayat','ग्रामपंचायत','ग्राम पंचायत'),
'C016':('public park','park maintenance','उद्यान'),
'C017':('harassment','women safety','महिला सुरक्षा','छळ'),
'C018':('child protection','child safety','बाल सुरक्षा','बाल संरक्षण'),
'C019':('welfare scheme','पेंशन','कल्याण योजना'),
'C020':('school infrastructure','school building','शाळेची इमारत','स्कूल भवन'),
'C021':('bus stop','bus shelter','बस स्टॉप','बस थांबा'),
'C022':('agricultural extension','कृषि सेवा','कृषी सेवा'),
'C023':('irrigation','canal','सिंचन','नहर'),
'C024':('veterinary','पशुवैद्यकीय','पशु चिकित्सालय'),
'C025':('ration shop','ration card','राशन','रेशन'),
'C026':('immediate danger','public safety threat','तातडीचा धोका','तत्काल खतरा')}
TERMS.update({'C027':('flooding','storm damage','पूर','बाढ़','પૂર','వరద'),'C028':('wrong department','गलत विभाग','चुकीचा विभाग','ખોટો વિભાગ','తప్పు శాఖ'),'C029':('repeated unresolved','बार-बार','वारंवार','વારંવાર','పదేపదే'),'C030':('confidential medical','गोपनीय चिकित्सा','गोपनीय वैद्यकीय','ગોપનીય તબીબી','గోప్య వైద్య')})
REGIONAL={'C001':('ખાડા','ખરાબ રસ્તા','గుంత','పాడైన రోడ్డు'),'C002':('ફૂટપાથ','పాదచారి మార్గం'),'C003':('પાઇપ લીક','પાણી લીક','పైపు లీక్'),'C004':('પાણી પુરવઠો','પાણી નથી','నీటి సరఫరా','నీరు రావడం లేదు'),'C005':('ગંદુ પાણી','మురికి నీరు'),'C006':('કચરો ઉપાડ','કચરો ઉપાડવામાં','చెత్త సేకరణ'),'C007':('કચરાનો ઢગલો','చెత్త కుప్ప'),'C008':('ગટર','మురుగు కాలువ','మురుగునీటి కాలువ'),'C009':('શેરીની લાઇટ','સ્ટ્રીટ લાઇટ','వీధి దీపం'),'C010':('ખુલ્લો વાયર','విద్యుత్ తీగ'),'C017':('મહિલા સુરક્ષા','మహిళల భద్రత'),'C018':('બાળ સુરક્ષા','పిల్లల భద్రత'),'C025':('રેશન','రేషన్'),'C026':('તાત્કાલિક જોખમ','తక్షణ ప్రమాదం')}
for code,terms in REGIONAL.items(): TERMS[code]+=terms
# Additional regional vocabulary for services not covered by the initial dictionary.
for code, terms in {
'C011':('આરોગ્ય કેન્દ્ર','ఆరోగ్య కేంద్రం'),
'C012':('જાહેર શૌચાલય','పబ్లిక్ మరుగుదొడ్డి'),
'C013':('પ્રમાણપત્ર','ధృవపత్రం'),
'C014':('જમીન રેકોર્ડ','భూమి రికార్డు'),
'C015':('ગ્રામ પંચાયત','గ్రామ పంచాయతీ'),
'C016':('બગીચો','ఉద్యానవనం'),
'C017':('જાતીય સતામણી','છેડતી','లైంగిక వేధింపులు','వేధింపు','यौन उत्पीड़न','लैंगिक छळ'),
'C018':('બાળ દુર્વ્યવહાર','పిల్లలపై దుర్వినియోగం','बाल शोषण','child abuse'),
'C019':('પેન્શન','કલ્યાણ યોજના','పింఛను','సంక్షేమ పథకం'),
'C020':('શાળાની ઇમારત','పాఠశాల భవనం'),
'C021':('બસ સ્ટોપ','బస్ స్టాప్'),
'C022':('કૃષિ સેવા','వ్యవసాయ సేవ'),
'C023':('સિંચાઈ','కాలువ','నీటిపారుదల'),
'C024':('પશુ દવાખાનું','పశు వైద్యశాల'),
'C026':('domestic violence','घरेलू हिंसा','कौटुंबिक हिंसा','ઘરેલુ હિંસા','గృహ హింస'),
}.items(): TERMS[code]+=terms
for code, extra in {'C001':('road kharab','rasta kharab','sadak kharab','khadde'),'C004':('pani nahi','paani nahi','pani yet nahi','paani yet nahi','water nahi','water band','पाणी बंद','पानी बंद','नळाला पाणी नाही'),'C003':('pipe phut','pipeline phut','पाईप फुट'),'C006':('kachra nahi uthaya','kachra uchalla nahi'),'C009':('light band','streetlight band','दिवा बंद'),'C008':('gutter block','nali jam')}.items(): TERMS[code]+=extra
for code, extra in {
'C003':('burst pipe','broken water pipe','पाईप गळती','पाइप से पानी','પાઇપમાંથી પાણી','పైపు నుంచి నీరు'),
'C004':('water shortage','no drinking water','पाणी मिळत नाही','पानी नहीं आ रहा','પાણી આવતું નથી','నీటి కొరత'),
'C009':('street lights','streetlight not working','रस्त्यावरील दिवे','सड़क की बत्ती','સ્ટ્રીટલાઇટ','వీధి లైట్లు'),
'C008':('drain blocked','नाली बंद','गटार तुंब','ગટર બંધ','కాలువ మూసుకుపోయింది'),
}.items(): TERMS[code]+=extra
PROTECTED={'C010','C017','C018','C026','C030'}

def protection_evidence(description):
    """Ignore only an exact, explicitly negative questionnaire line; retain all other evidence."""
    value=unicodedata.normalize('NFKC',description or '').casefold()
    return '\n'.join(line for line in value.splitlines() if not re.fullmatch(
        r'\s*is anyone in immediate danger\?\s*no\.?\s*', line))


def protected_description(description):
    """Conservative local protection signal, independent of the selected category."""
    value=protection_evidence(description)
    return any(term.casefold() in value for code in PROTECTED for term in TERMS[code])

def rank_categories(description,available):
    value=unicodedata.normalize('NFKC',description).casefold()
    scored=[(sum(len(term) for term in terms if term in value),code) for code,terms in TERMS.items() if code in available]
    scored=[(n,c) for n,c in scored if n]
    protected=[x for x in scored if x[1] in PROTECTED]
    return [c for _,c in sorted(protected or scored,key=lambda x:(-x[0],x[1]))[:3]]
def next_citizen_step(description,locality,category):
    if not description.strip(): return 'Describe the issue in your own words.'
    if not locality.strip(): return 'Where did the issue occur?'
    if not category: return 'Choose or confirm the suggested category.'
    return 'Review your details and save the draft.'
def plan_steps(status,designated,acknowledged,total,completed,support_blocked):
    if status=='assignment_pending': return ['Confirm approved assignment']
    if status not in ('assigned','in_progress','awaiting_dependency'): return []
    if not designated: return ['Designate an eligible officer']
    if not acknowledged: return ['Obtain officer acknowledgement']
    if support_blocked: return ['Complete departmental support','Review work order dependencies']
    if not total: return ['Prepare an inspection work order']
    if completed<total: return ['Review work order dependencies','Complete outstanding work orders']
    return ['Prepare resolution evidence','Submit resolution for independent review']


# Language aliases describe service concepts, not authorization or category IDs.
# Match them to the active master by the canonical service label, so changing an
# identifier cannot silently change the policy applied to a complaint.
SERVICE_LABELS=(
 'Potholes / damaged roads','Footpath / sidewalk damage','Pipeline leakage',
 'Irregular water supply','Water quality concern','Missed waste collection',
 'Open dumping / litter','Blocked drainage','Streetlight not working',
 'Exposed wire / electrical hazard','Public health centre facility issue',
 'Unsafe public sanitation condition','Delayed certificate / record service',
 'Land record correction request','Gram panchayat service issue',
 'Public park / public space maintenance','Women safety / harassment concern',
 'Child safety / protection concern','Welfare scheme application delay',
 'Government school infrastructure issue','Bus stop / public transport facility issue',
 'Agricultural extension service request','Irrigation support / canal maintenance',
 'Veterinary service access issue','Ration shop service grievance',
 'Threat / immediate public safety concern','Localised flooding / storm damage',
 'Complaint routed to wrong department','Repeated unresolved civic issue',
 'Confidential medical-service access concern',
)

def normalize_label(value):
    return ' '.join(unicodedata.normalize('NFKC',value or '').casefold().split())

LABEL_ALIASES={normalize_label(label):TERMS[f'C{i:03}'] for i,label in enumerate(SERVICE_LABELS,1)}

def imported_terms(category):
    metadata=getattr(category,'policy_metadata',None)
    record=metadata.get('record') if isinstance(metadata,dict) else None
    if not isinstance(record,dict):record={}
    label=normalize_label(record.get('subcategory') or getattr(category,'name',''))
    return _catalog_terms(label)


@lru_cache(maxsize=1024)
def _catalog_terms(label):
    # Cache only public category terms. No descriptions or identity data.
    return tuple(dict.fromkeys([label,*[part.strip() for part in label.split('/') if len(part.strip())>=5],*LABEL_ALIASES.get(label,())]))

def rank_imported_categories(description,categories):
    value=normalize_label(description)
    matches=[]
    for code,category in categories.items():
        terms=imported_terms(category)
        score=sum(len(term) for term in terms if term and term in value)
        # A reported leak can be separated from the asset by a long location phrase.
        # Match the imported service label, never a deployment-specific department ID.
        if ('pipeline leakage' in terms and
            re.search(r'\b(?:pipe(?:line)?s?)\b[^.!?]{0,120}\bleak(?:ing|s|age|ed)?\b|\bleak(?:ing|s|age|ed)?\b[^.!?]{0,60}\bpipes?(?:line)?\b',value)):
            score+=30
        if score:
            matches.append((bool(category.sensitive or category.identity_hiding),score,code))
    return [code for _,__,code in sorted(matches,key=lambda x:(-int(x[0]),-x[1],x[2]))[:3]]



async def gemini_category_hint(description, candidates, *, consent, protected):
    """Use Gemini only after explicit consent and only for locally safe category candidates."""
    if not consent or protected or not isinstance(description, str) or not 1 <= len(description) <= 4000:
        return None
    safe_categories = {
        item["id"]: item["name"]
        for item in candidates
        if isinstance(item, dict) and item.get("protected") is False
        and isinstance(item.get("id"), str) and isinstance(item.get("name"), str)
    }
    if not safe_categories:
        return None
    try:
        import asyncio
        from backend.app.agents.gemini import Gemini
        provider = Gemini()
        proposal = await asyncio.to_thread(provider.classify, description, safe_categories)
        if proposal.category_id not in safe_categories:
            return None
        return {"category_id": proposal.category_id, "category_name": safe_categories[proposal.category_id],
                "model": provider.model}
    except Exception:
        # Local assistance remains available when Gemini is not configured or fails.
        return None
