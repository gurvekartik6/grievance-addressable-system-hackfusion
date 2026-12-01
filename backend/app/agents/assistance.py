"""Bounded local assistance; recommendations never authorize execution."""
import unicodedata
TERMS={
'C001':('pothole','damaged road','road damage','खड्ड','गड्ढ','रस्ता खराब','सड़क खराब'),
'C002':('footpath','sidewalk','पदपथ','फुटपाथ'),
'C003':('pipeline leak','pipe leak','water leakage','पाणी गळ','पाइप लीक'),
'C004':('no water','water supply','पाणी येत नाही','पाणीपुरवठा','पानी नहीं','जल आपूर्ति'),
'C005':('dirty water','water quality','गंदा पानी','दूषित पाणी'),
'C006':('garbage collection','waste collection','कचरा उचल','कचरा नहीं'),
'C007':('dumping','litter','garbage dump','कचऱ्याचा ढीग'),
'C008':('blocked drain','drainage','sewer','नाली','गटार','नाला'),
'C009':('streetlight','street light','street lamp','स्ट्रीट लाइट','पथदिवा'),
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
REGIONAL={'C001':('ખાડા','ખરાબ રસ્તા','గుంత','పాడైన రోడ్డు'),'C002':('ફૂટપાથ','పాదచారి మార్గం'),'C003':('પાઇપ લીક','પાણી લીક','పైపు లీక్'),'C004':('પાણી પુરવઠો','પાણી નથી','నీటి సరఫరా','నీరు రావడం లేదు'),'C005':('ગંદુ પાણી','మురికి నీరు'),'C006':('કચરો ઉપાડ','చెత్త సేకరణ'),'C007':('કચરાનો ઢગલો','చెత్త కుప్ప'),'C008':('ગટર','మురుగు కాలువ'),'C009':('શેરીની લાઇટ','સ્ટ્રીટ લાઇટ','వీధి దీపం'),'C010':('ખુલ્લો વાયર','విద్యుత్ తీగ'),'C017':('મહિલા સુરક્ષા','మహిళల భద్రత'),'C018':('બાળ સુરક્ષા','పిల్లల భద్రత'),'C025':('રેશન','రేషన్'),'C026':('તાત્કાલિક જોખમ','తక్షణ ప్రమాదం')}
for code,terms in REGIONAL.items(): TERMS[code]+=terms
PROTECTED={'C010','C017','C018','C026','C030'}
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
