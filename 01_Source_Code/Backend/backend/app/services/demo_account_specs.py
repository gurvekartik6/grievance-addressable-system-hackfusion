"""Pure isolated account planning; importing this module performs no I/O."""
from hashlib import sha256

DOMAIN='jansahayak.example'
SLUGS=('pwd','waterdept','sanitationdept','healthdept','electricaldept','revenuedept','ruraldept','municipal','wcd','socialjustice','educationdept','transportdept','agriculturedept','animaldept','fooddept','safetydept','womensupport','childprotection','disasterdept','grievancedept')

def account_specs(department_codes=None, *, legacy_names=True):
    """Derive isolated staff identities from the supplied master, never real contacts."""
    legacy={f'D{i:03}':slug for i,slug in enumerate(SLUGS,1)}
    codes=list(legacy) if department_codes is None else list(department_codes)
    if not codes or len(codes)>100 or any(not isinstance(code,str) or not code.strip() or len(code)>80 for code in codes) or len(set(codes))!=len(codes):
        raise ValueError('Expected 1–100 unique source departments')
    for code in sorted(codes):
        slug=legacy.get(code) if legacy_names else None
        slug=slug or 'dept'+sha256(code.encode()).hexdigest()[:24]
        yield (f'{slug}@{DOMAIN}','department',code,'supervisor',f'{slug} supervisor')
        for n in range(1,21):
            yield (f'officer{n:02}{slug}@{DOMAIN}','department',code,'officer',f'{slug} officer {n:02}')
    yield (f'admin@{DOMAIN}','admin',None,'admin','Demo administrator')
    for n in (1,2):
        yield (f'reviewer{n:02}@{DOMAIN}','officer',None,'reviewer',f'Independent reviewer {n:02}')
    yield (f'citizen@{DOMAIN}','citizen',None,'citizen','Demo citizen')
