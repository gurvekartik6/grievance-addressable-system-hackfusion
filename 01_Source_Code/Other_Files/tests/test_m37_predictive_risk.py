from backend.app.agents.predictive_risk import assess_delay,recurrence

def test_workload_and_dependencies_increase_estimate():
    base=dict(typical=5,sample=12,remaining=5,age=1,stage_age=1,active=2,capacity=10,blocked=0,recurrence_days=0)
    normal=assess_delay(**base)
    busy=assess_delay(**{**base,'active':10,'blocked':1,'recurrence_days':3})
    assert not normal['warning']
    assert busy['warning'] and busy['estimated_remaining_days']>normal['estimated_remaining_days']
    assert 'coordinate_dependencies' in busy['recommendations']
    assert 'investigate_recurrent_issue' in busy['recommendations']
    assert busy['execution_authorized'] is False and busy['calibrated'] is False

def test_missing_history_does_not_invent_estimate():
    result=assess_delay(typical=None,sample=2,remaining=4,age=1,stage_age=1,active=0,capacity=0,blocked=0,recurrence_days=0)
    assert result['estimated_remaining_days'] is None and result['warning']
    assert 'review_officer_availability' in result['recommendations']

def test_recurrence_counts_distinct_days_and_locality():
    rows=[{'broad_location_locality':' Ward  3 ','submission_date':d} for d in ('01-02-2026','01-02-2026','02-02-2026','03-02-2026','bad')]
    rows.append({'broad_location_locality':'Other','submission_date':'04-02-2026'})
    assert recurrence(rows,'ward 3')=={'historical_occurrence_days':3,'signal':'repeated','calibrated':False}
    assert recurrence(rows,'') ['historical_occurrence_days']==0
