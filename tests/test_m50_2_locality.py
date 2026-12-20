import pytest
from backend.app.agents.adaptive_intake import locality_proposal, resolved_locality

@pytest.mark.parametrize("description,expected", [
    ("In Deglur, near the main market, garbage collection has stopped.", "Deglur"),
    ("At New Delhi, waste collection has stopped.", "New Delhi"),
    ("कंधार येथील मुख्य रस्त्यावर पथदिवे बंद आहेत.", "कंधार"),
    ("बिलोली में पानी गंदा है।", "बिलोली"),
    ("અર્ધાપુરમાં street lights બંધ છે.", "અર્ધાપુર"),
    ("లోహాలో water pipeline leakage ఉంది.", "లోహా"),
    ("Garbage collection has stopped.", None),
    ("In Deglur, and in Mudkhed, garbage collection has stopped.", None),
])
def test_explicit_locality(description, expected):
    assert locality_proposal(description) == expected

def test_citizen_location_overrides_proposal():
    assert resolved_locality("In Deglur, waste collection stopped.", "Mudkhed") == ("Mudkhed", "citizen_entered")

@pytest.mark.parametrize("text", ["અર્ધાપુરમાં, નાંદેડમાં", "లోహాలో, నాందేడులో"])
def test_multiple_regional_locations_are_ambiguous(text):
    assert locality_proposal(text) is None
