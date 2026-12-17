"""Conservative, private extraction of explicit location references.

All extracted values are proposals. No guessed jurisdiction, identity,
category authorization or external model processing is performed here.
"""
import re
import unicodedata

_LABEL = r"(?:locality|location|village|ward|taluka|gaon|गाव|गाँव|गांव|वार्ड|तालुका|ठिकाण|स्थान|ગામ|વિસ્તાર|વોર્ડ|గ్రామం|ప్రాంతం|వార్డు)"
_LABELLED = re.compile(r"(?<!\w)"+_LABEL+r"\s*[:=：]\s*([^\n,;.!?।]{1,160})", re.I)
_IN_PLACE = re.compile(r"(?<!\w)(?:in|at)\s+(?:village|ward|locality|taluka)\s+([^\n,;.!?।]{1,160})", re.I)
_WARD_NUMBER = re.compile(r"(?<!\w)(?:ward|वार्ड|वॉर्ड|વોર્ડ|వార్డు)\s+(?:no\.?\s*)?(\d{1,4})(?!\w)", re.I)
_STOP = re.compile(r"\s+(?:for|since|because|and|from)\s+|\s+(?:पासून|से|થી|నుంచి)(?:\s|$)", re.I)

def locality_proposal(description):
    """Return one explicitly reported place, or nothing if ambiguous."""
    value = unicodedata.normalize("NFKC", description or "")
    found = []
    for pattern in (_LABELLED, _IN_PLACE):
        for match in pattern.finditer(value):
            place = " ".join(_STOP.split(match.group(1), maxsplit=1)[0].split())
            if not place or len(place)>100 or not any(ch.isalnum() for ch in place):
                continue
            # Never infer a location from another labelled field.
            if ":" in place or "=" in place or "@" in place:
                continue
            if re.search(r'(?:ward|वार्ड|वॉर्ड|વોર્ડ|వార్డు)\s*(?:[:=：]\s*)?
    for match in _WARD_NUMBER.finditer(value):
        found.append("Ward "+match.group(1))
    unique = {place.casefold(): place for place in found}
    return next(iter(unique.values())) if len(unique)==1 else None

def resolved_locality(description, explicit):
    if explicit and explicit.strip():
        return explicit.strip(), "citizen_entered"
    proposal = locality_proposal(description)
    return (proposal, "explicit_text_proposal") if proposal else ("", "missing")
,match.group(0)[:match.start(1)-match.start()].strip(),re.I) and place.isdecimal():
                place = 'Ward '+place
            found.append(place)
    for match in _WARD_NUMBER.finditer(value):
        found.append("Ward "+match.group(1))
    unique = {place.casefold(): place for place in found}
    return next(iter(unique.values())) if len(unique)==1 else None

def resolved_locality(description, explicit):
    if explicit and explicit.strip():
        return explicit.strip(), "citizen_entered"
    proposal = locality_proposal(description)
    return (proposal, "explicit_text_proposal") if proposal else ("", "missing")
