"""Conservative workload-aware SLA advisory, not a calibrated probability model."""
from datetime import datetime
from statistics import median
from backend.app.agents.locality_catalog import locality_key

def recurrence(rows,locality):
    dates=set()
    key=locality_key(locality)
    if key:
        for row in rows:
            if key!=locality_key(row.get('broad_location_locality')):continue
            try: dates.add(datetime.strptime(row['submission_date'],'%d-%m-%Y').date())
            except (KeyError,ValueError,TypeError):continue
    # Multiple distinct historical dates suggest recurrence, not future likelihood.
    return {'historical_occurrence_days':len(dates),'signal':'repeated' if len(dates)>=3 else 'limited','calibrated':False}

def assess_delay(*,typical,sample,remaining,age,stage_age,active,capacity,blocked,recurrence_days):
    reasons=[]
    suggestions=[]
    if capacity<=0 and active>0:
        reasons.append('no_available_capacity');suggestions.append('review_officer_availability')
    elif capacity>0 and active>=capacity:
        reasons.append('capacity_pressure');suggestions.append('review_workload_distribution')
    if blocked:
        reasons.append('blocked_dependencies');suggestions.append('coordinate_dependencies')
    if recurrence_days>=3:
        suggestions.append('investigate_recurrent_issue')
    estimate=None
    if typical is not None and sample>=5:
        # Do not assume overdue historical work is almost finished.
        estimate=max(0.5,typical-age) if age<typical else max(0.5,typical*0.5)
        if stage_age>=max(1,typical*0.5):
            reasons.append('stage_delay')
            suggestions.append('review_stalled_case')
        if capacity<=0 and active>0:estimate*=1.5
        elif capacity>0 and active>=capacity:estimate*=1.25
        if blocked:estimate+=1
        if estimate>=remaining:
            reasons.append('estimated_delay')
            suggestions.append('review_sla_intervention')
    warning=bool('estimated_delay' in reasons or 'no_available_capacity' in reasons or
                 ('blocked_dependencies' in reasons and remaining<=3))
    return {'method':'synthetic_history_workload_v1','historical_median_days':typical,
            'historical_sample':sample,'remaining_days':round(remaining,3),
            'estimated_remaining_days':round(estimate,3) if estimate is not None else None,
            'stage_age_days':round(stage_age,3),'department_active_assignments':active,
            'available_capacity':capacity,'blocked_dependencies':blocked,
            'historical_occurrence_days':recurrence_days,'reasons':reasons,
            'recommendations':suggestions,'warning':warning,'calibrated':False,
            'execution_authorized':False}
