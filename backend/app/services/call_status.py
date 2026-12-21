"""Read only the latest caller-owned status. Never speak complaint details."""
from sqlalchemy import select
from backend.app.agents.assistance import protected_description
from backend.app.models.registry import Citizen, Grievance, GrievanceCategory, User
from backend.app.services.contact_identity import bound

# Each phrase is fixed so database content never reaches the voice renderer.
PHRASES = {
    'en': ('Please check the portal.', 'Complaint received.', 'Assigned to an officer.', 'Work is in progress.', 'Resolved.', 'Closed.', 'Reopened.'),
    'hi': ('कृपया पोर्टल देखें।', 'शिकायत मिली है।', 'अधिकारी को सौंपी गई है।', 'काम जारी है।', 'समाधान हो गया है।', 'शिकायत बंद है।', 'शिकायत फिर खोली गई है।'),
    'mr': ('कृपया पोर्टल पहा.', 'तक्रार मिळाली आहे.', 'अधिकाऱ्याकडे सोपवली आहे.', 'काम सुरू आहे.', 'निराकरण झाले आहे.', 'तक्रार बंद आहे.', 'तक्रार पुन्हा उघडली आहे.'),
    'gu': ('કૃપા કરીને પોર્ટલ જુઓ.', 'ફરિયાદ મળી છે.', 'અધિકારીને સોંપી છે.', 'કામ ચાલુ છે.', 'ઉકેલ આવી ગયો છે.', 'ફરિયાદ બંધ છે.', 'ફરિયાદ ફરી ખોલી છે.'),
    'te': ('దయచేసి పోర్టల్ చూడండి.', 'ఫిర్యాదు అందింది.', 'అధికారికి అప్పగించారు.', 'పని జరుగుతోంది.', 'పరిష్కరించారు.', 'ఫిర్యాదు ముగిసింది.', 'ఫిర్యాదు మళ్లీ తెరిచారు.'),
}
STATES = dict(submitted=1, enrichment_pending=1, enrichment_delayed=1, triage=1,
              assignment_pending=1, assigned=2, in_progress=3, resolved=4, closed=5, reopened=6)


def phrase(row, language):
    if (not row or row.is_sensitive or row.identity_hidden or row.sensitive is not False
            or row.identity_hiding is not False or not row.description
            or protected_description(row.description)):
        return PHRASES[language][0]
    return PHRASES[language][STATES.get(row.status, 0)]


async def latest(db, uid, phone, language):
    user = await db.get(User, uid, with_for_update=True)
    if (not user or not user.is_active or user.is_service_account or user.phone_number != phone
            or not await bound(db, uid, phone)):
        return None
    query = (select(Grievance.status, Grievance.description, Grievance.is_sensitive,
                    Grievance.identity_hidden, GrievanceCategory.sensitive, GrievanceCategory.identity_hiding)
             .join_from(Grievance, Citizen, Grievance.citizen_id == Citizen.id)
             .outerjoin(GrievanceCategory, Grievance.category_id == GrievanceCategory.id)
             .where(Citizen.user_id == uid)
             .order_by(Grievance.submitted_at.desc(), Grievance.id.desc()).limit(1))
    return phrase((await db.execute(query)).first(), language)
