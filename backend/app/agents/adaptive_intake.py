"""Private extraction of explicit location references; never guesses jurisdiction."""
import re
import unicodedata

_LABEL = r"(?:locality|location|village|ward|taluka|gaon|गाव|गाँव|गांव|वार्ड|तालुका|ठिकाण|स्थान|ગામ|વિસ્તાર|વોર્ડ|గ్రామం|ప్రాంతం|వార్డు)"
_LABELLED = re.compile(r"(?<!\w)("+_LABEL+r")\s*[:=：]\s*([^\n,;.!?।]{1,160})", re.I)
_IN_PLACE = re.compile(r"(?<!\w)(?:in|at)\s+(village|ward|locality|taluka)\s+([^\n,;.!?।]{1,160})", re.I)
_WARD_NUMBER = re.compile(r"(?<!\w)(?:ward|वार्ड|वॉर्ड|વોર્ડ|వార్డు)\s+(?:no\.?\s*)?(\d{1,4})(?!\w)", re.I)
_STOP = re.compile(r"\s+(?:for|since|because|and|from)\s+|\s+(?:पासून|से|થી|నుంచి)(?:\s|$)", re.I)
_WARD = {"ward","वार्ड","वॉर्ड","વોર્ડ","వార్డు"}

def locality_proposal(description):
    """Return one explicitly reported place, or nothing if ambiguous."""
    value = unicodedata.normalize("NFKC", description or "")
    value = "".join(str(unicodedata.decimal(ch)) if ch.isdecimal() else ch for ch in value)
    found = []
    for pattern in (_LABELLED, _IN_PLACE):
        for match in pattern.finditer(value):
            label, raw = match.groups()
            place = " ".join(_STOP.split(raw, maxsplit=1)[0].split())
            if not place or len(place)>100 or not any(ch.isalnum() for ch in place):
                continue
            if ":" in place or "=" in place or "@" in place:
                continue
            if label.casefold() in _WARD:
                number = re.fullmatch(r"(?:no\s*)?(\d{1,4})", place, re.I)
                if number:
                    place = "Ward "+number.group(1)
                elif place.casefold()=="no":
                    continue
            found.append(place)
    for match in _WARD_NUMBER.finditer(value):
        found.append("Ward "+match.group(1))
    # A single explicit place before a verb can be suggested for confirmation.
    if not found:
        found.extend(re.findall(r"\b(?:[Ii]n|[Aa]t) ([A-Z][a-zA-Z-]{2,49}(?: [A-Z][a-zA-Z-]{2,49}){0,2})(?= (?:has|have|is|was|for|since|near)\b|[.!?,]|$)", value))
    if not found:
        # Explicit regional locative markers, not inferred jurisdiction.
        found.extend(re.findall(r"(?:^|[\s,।])([^\s,।.!?]{2,60})\s+(?:येथील|येथे|यहाँ|के\s+(?:मुख्य|बस|शिवाजी)|में)(?=\s|$)", value))
    if not found:
        found.extend(re.findall(r"(?:^|[\s,।])([\u0a80-\u0aff]{2,60}?)(?:માં|ના)(?=[\s,।.!?]|$)", value))
        found.extend(re.findall(r"(?:^|[\s,।])([\u0c00-\u0c7f]{2,60}?)(?:లోని|లో)(?=[\s,।.!?]|$)", value))
    unique = {place.casefold(): place for place in found}
    return next(iter(unique.values())) if len(unique)==1 else None

def resolved_locality(description, explicit):
    if explicit and explicit.strip():
        return explicit.strip(), "citizen_entered"
    proposal = locality_proposal(description)
    return (proposal, "explicit_text_proposal") if proposal else ("", "missing")
