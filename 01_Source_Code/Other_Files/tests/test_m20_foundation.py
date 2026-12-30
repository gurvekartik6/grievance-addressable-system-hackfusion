from scripts.data_validation.loader import load_all_datasets
from scripts.data_validation.manifest import manifest
from backend.app.agents.intake_hints import hints,normalize_locality

def test_versioned_pack():
    rows=load_all_datasets()
    report=manifest(rows)
    assert report['valid']
    assert report==manifest(rows)
    assert len(report['dataset_version'])==64
    assert report['files']['mock_grievance_history.csv']['rows']==len(rows['mock_grievance_history.csv'])

def test_multilingual_reported_impact():
    result=hints('तीन दिवस पाणी नाही. ५० घरांना त्रास.','  Ward   2 ')
    assert result['affected_population']['count']==50
    assert result['affected_population']['verification']=='citizen_reported'
    assert result['normalized_locality']=='ward 2'
    assert hints('no water')['affected_population'] is None
    assert normalize_locality('  ＡＢＣ  ')=='abc'
