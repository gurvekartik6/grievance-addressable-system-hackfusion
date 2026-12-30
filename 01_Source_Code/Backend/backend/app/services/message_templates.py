"""Fixed privacy-preserving templates, no citizen complaint text in a simulated message."""
TEMPLATES={
'grievance.submitted':('Complaint received.','शिकायत प्राप्त हुई।','तक्रार प्राप्त झाली.','ફરિયાદ મળી.','ఫిర్యాదు అందింది.'),
'execution.officer_designated':('Complaint assigned to an officer.','शिकायत अधिकारी को सौंपी गई।','तक्रार अधिकाऱ्याला सोपवली आहे.','ફરિયાદ અધિકારીને સોંપાઈ.','ఫిర్యాదు అధికారికి కేటాయించబడింది.'),
'execution.sla_alert':('Deadline needs attention.','समय सीमा पर ध्यान दें।','मुदतीकडे लक्ष देणे आवश्यक आहे.','સમયમર્યાદા પર ધ્યાન આપો.','గడువుపై దృష్టి పెట్టాలి.'),
'execution.assignment_unavailable':('No eligible officer available.','योग्य अधिकारी उपलब्ध नहीं है।','पात्र अधिकारी उपलब्ध नाही.','લાયક અધિકારી ઉપલબ્ધ નથી.','అర్హత గల అధికారి అందుబాటులో లేరు.'),
'lifecycle.clarification_requested':('More information requested.','अधिक जानकारी मांगी गई है।','अधिक माहिती मागितली आहे.','વધુ માહિતી માંગવામાં આવી છે.','మరింత సమాచారం కోరబడింది.'),
'lifecycle.resolved':('Resolution available for review.','समाधान समीक्षा के लिए उपलब्ध है।','निराकरण पाहण्यासाठी उपलब्ध आहे.','ઉકેલ સમીક્ષા માટે ઉપલબ્ધ છે.','పరిష్కారం సమీక్షకు అందుబాటులో ఉంది.'),
'lifecycle.reopened':('Complaint reopened for further review.','शिकायत फिर से समीक्षा के लिए खोली गई।','तक्रार पुढील पुनरावलोकनासाठी पुन्हा उघडली आहे.','ફરિયાદ વધુ સમીક્ષા માટે ફરી ખોલાઈ.','ఫిర్యాదు తదుపరి సమీక్ష కోసం తిరిగి తెరవబడింది.'),
'lifecycle.closed':('Complaint closed.','शिकायत बंद हुई।','तक्रार बंद झाली.','ફરિયાદ બંધ થઈ.','ఫిర్యాదు ముగిసింది.')
}
DEFAULT=('Complaint updated.','शिकायत अपडेट हुई।','तक्रार अद्ययावत झाली.','ફરિયાદ અપડેટ થઈ.','ఫిర్యాదు నవీకరించబడింది.')
def message_for(event,lang):
    return TEMPLATES.get(event,DEFAULT)[{'en':0,'hi':1,'mr':2,'gu':3,'te':4}.get(lang,0)]
