"""Conservative local extraction. Citizen-provided numbers are claims, not verified impact."""
import re
import unicodedata

def normalize_locality(value):
    from backend.app.agents.locality_catalog import locality_key
    return locality_key(value)

def hints(description,locality=''):
    text=unicodedata.normalize('NFKC',description or '')
    # Unicode decimal digits work for Indic scripts. Avoid inferring a unit or number.
    match=re.search(r'(?<!\d)(?<!\d[.,])(\d{1,7})\s*(households?|families|homes|people|persons|residents|students|farmers|घरे|घरांना|कुटुंबे|कुटुंबांना|नागरिकांना|नागरिक|रहिवासी|विद्यार्थी|परिवारों|परिवार|निवासियों|लोग|घर|લોકોને|લોકો|રહેવાસીઓ|ઘરો|પરિવારો|કુટુંબો|కుటుంబాలకు|కుటుంబాలు|మంది|ప్రజలు|ఇళ్లు)',text,re.I)
    impact=None
    if match:
        count=int(match.group(1))
        if count>0:
            impact={'count':count,'unit_as_reported':match.group(2),'verification':'citizen_reported'}
    duration=re.search(r'(?<!\d)(?<!\d[.,])(\d{1,4})\s*(weeks?|months?|days?|hours?|दिवसांपासून|दिवस|आठवडे|महिने|दिनों|दिन|घंटे|हफ्ते|महीने|દિવસથી|દિવસ|અઠવાડિયા|મહિના|કલાક|గంటలుగా|గంటలు|రోజులుగా|రోజుల నుంచి|రోజులు|వారాలు|నెలలు)',text,re.I)
    return {'affected_population':impact,'duration_as_reported':duration.group(0) if duration else None,'normalized_locality':normalize_locality(locality) or None,'requires_confirmation':True}


def population_advisory(description, *, protected=False):
    """Reported impact is a review cue, never a verified population or routing rule."""
    if protected:
        return {'status': 'withheld', 'affected_population': None, 'requires_human_review': True}
    impact = hints(description)['affected_population']
    return {
        'status': 'impact_review_suggested' if impact else 'not_reported',
        'affected_population': impact,
        'requires_human_review': True,
        'priority_changed': False,
    }


def review_priority(base, description, *, protected=False):
    """Raise review attention only; never infer verified impact or reduce urgency."""
    if protected or base == 'critical':
        return base
    from backend.app.agents.local_intelligence import urgency
    if base in ('low', 'normal', 'medium') and urgency(description) == 'urgent_review':
        return 'high'
    return impact_priority(base, description)


def impact_priority(base, description):
    impact = hints(description)['affected_population']
    if not impact:
        return base
    unit = impact['unit_as_reported'].casefold()
    households = {'household','households','family','families','home','homes','घरे','घरांना','कुटुंबे','कुटुंबांना','परिवार','घर','ઘરો','కుటుంబాలు'}
    threshold = 25 if unit in households else 100
    return 'high' if impact['count'] >= threshold and base in ('low','normal','medium') else base
