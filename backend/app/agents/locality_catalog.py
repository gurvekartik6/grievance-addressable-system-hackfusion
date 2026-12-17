"""Dataset-derived locality hints. Never infer coordinates or authorize routing."""
import re
import unicodedata

def locality_display(value):
    return ' '.join(unicodedata.normalize('NFKC', value or '').split())

def locality_key(value):
    return locality_display(value).casefold()

def locality_index(rows):
    index={}
    for row in rows:
        name=locality_display(row.get('broad_location_locality'))
        taluka=locality_display(row.get('broad_location_taluka'))
        if not name or not taluka:continue
        # Multiple talukas with the same locality name remain distinct.
        index.setdefault(locality_key(name),{})[(locality_key(name),locality_key(taluka))]=(name,taluka)
    return index

def match_locality(value,rows):
    matches=locality_index(rows).get(locality_key(value),{})
    if len(matches)!=1:
        return {'status':'ambiguous' if matches else 'not_matched','requires_confirmation':True}
    name,taluka=next(iter(matches.values()))
    return {'status':'exact_dataset_match','locality':name,'taluka':taluka,'requires_confirmation':True}

def jurisdiction_report(departments, rows):
    """Report only explicit source names; a free-form mapping is not a routing rule."""
    areas={locality_key(row.get('broad_location_taluka')) for row in rows}
    areas.discard('')
    mapped=[]
    for row in departments:
        value=locality_display(row.get('jurisdiction_mapping'))
        # A source heading followed by a semicolon-separated list is supported.
        # Other mapping formats are retained as unparsed rather than guessed.
        parts=value.split(':',1)
        names=[locality_display(x) for x in parts[-1].split(';') if x.strip()]
        keys={locality_key(x) for x in names}
        known=keys&areas
        mapped.append({'department_id':row['department_id'],'jurisdiction_type':row.get('jurisdiction_type'),
                       'matched_talukas':len(known),'unmatched_entries':len(keys-known),
                       'status':'matched' if known and keys<=areas else 'partial' if known else 'unparsed'})
    index=locality_index(rows)
    return {'talukas':len(areas),'locality_names':len(index),
            'ambiguous_locality_names':sum(len(v)>1 for v in index.values()),'departments':mapped}
