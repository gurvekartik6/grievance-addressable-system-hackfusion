import pytest
from backend.app.agents.adaptive_intake import locality_proposal, resolved_locality
from backend.app.agents.intake_hints import hints

@pytest.mark.parametrize('description,expected',[
    ('No water. Village: Bhokar; 30 households affected','Bhokar'),
    ('pani nahi in village Bhokar for 3 days','Bhokar'),
    ('पाणी नाही. गाव: भोकर, ३० घरे','भोकर'),
    ('પાણી નથી. ગામ: ભોકર','ભોકર'),
    ('నీరు రావడం లేదు. గ్రామం: భోకర్','భోకర్'),
    ('Streetlight unavailable in ward 4','Ward 4'),
    ('No water for 3 days',None),
    ('Village: Bhokar; locality: Other',None),
    ('Location: name@example.invalid',None),
])
def test_explicit_locality(description,expected):
    assert locality_proposal(description)==expected

def test_explicit_citizen_edit_overrides_proposal():
    assert resolved_locality('Village: Bhokar','Corrected locality')==('Corrected locality','citizen_entered')

def test_reported_population_and_duration():
    data=hints('pani nahi in village Bhokar for 3 days; 30 households affected','Bhokar')
    assert data['affected_population']['count']==30
    assert data['affected_population']['verification']=='citizen_reported'
    assert data['duration_as_reported']=='3 days'


def test_pipeline_leaking_with_location_beats_generic_water_supply():
    from types import SimpleNamespace
    from backend.app.agents.assistance import rank_imported_categories

    description = ("A water supply pipeline near the main market in Mudkhed has been leaking "
                   "for three days. Residents are experiencing insufficient water supply.")
    def category(name):
        return SimpleNamespace(name=name, sensitive=False, identity_hiding=False)
    choices = {'C003':category('Pipeline leakage'), 'C004':category('Irregular water supply')}
    assert rank_imported_categories(description,choices)[0]=='C003'
    assert locality_proposal(description)=='Mudkhed'
    assert resolved_locality(description,'Explicit locality')[0]=='Explicit locality'
