"""Synthetic-only aggregate intelligence; no external calls or business mutations."""
from collections import Counter, defaultdict
from datetime import date, timedelta, datetime
from hashlib import sha256
import json
import math
from statistics import median

VERSION = 'm10-evidence-2'
MIN_GROUP = 5

def eligible(rows):
    return [r for r in rows if r.get('data_origin') == 'SYNTHETIC_DEMO' and r.get('sensitive') == 'FALSE' and r.get('identity_hiding') == 'FALSE']

def day(value):
    return datetime.strptime(value, '%d-%m-%Y').date()

def digest(value):
    return sha256(json.dumps(value, sort_keys=True, default=str).encode()).hexdigest()

def report(rows):
    rows = eligible(rows)
    groups = defaultdict(list)
    workload = Counter()
    for r in rows:
        groups[(r['broad_location_taluka'], r['category_id'])].append(r)
        if r['status'] not in ('Resolved', 'Closed'):
            workload[r['department_id']] += 1
    clusters, edges = [], []
    for (area, category), records in sorted(groups.items()):
        if len(records) < MIN_GROUP:
            continue
        dates = [day(r['submission_date']) for r in records]
        weeks = Counter((d - timedelta(days=d.weekday())).isoformat() for d in dates)
        start, end = min(dates), max(dates)
        clusters.append(dict(area=area, category=category, count=len(records), start=start, end=end,
            recurrence_candidate=len(weeks)>=3, hypothesis='Repeated reporting may indicate a recurring issue; separate incidents or reporting bias are alternatives',
            evidence_hash=digest(sorted(r['grievance_id'] for r in records)), human_status='unreviewed'))
        edges.append(dict(source='area:'+area,target='category:'+category,relationship='AGGREGATED_REPORTS',origin='imported_source', count=len(records),evidence_hash=clusters[-1]['evidence_hash']))
    root_causes, anomalies = [], []
    for cluster in clusters:
        records=groups[(cluster['area'],cluster['category'])]
        departments=Counter(r['department_id'] for r in records)
        for department,count in sorted(departments.items()):
            if count>=MIN_GROUP:
                edges.append(dict(source='area:'+cluster['area']+'|category:'+cluster['category'],target='department:'+department,relationship='REPORTED_ROUTING',origin='imported_source',count=count,evidence_hash=digest(sorted(r['grievance_id'] for r in records if r['department_id']==department))))
        if cluster['recurrence_candidate']:
            root_causes.append(dict(area=cluster['area'],category=cluster['category'],count=cluster['count'],hypothesis='Recurring service issue candidate',alternatives=['Separate incidents','Reporting bias','Repeated reporting'],evidence_hash=cluster['evidence_hash'],human_status='unreviewed',causal_claim=False))
        weeks=Counter(day(r['submission_date'])-timedelta(days=day(r['submission_date']).weekday()) for r in records)
        first,last=min(weeks),max(weeks)
        # Exclude partial boundary weeks; require four complete baseline weeks.
        for offset in range(5,(last-first).days//7):
            current=first+timedelta(weeks=offset)
            baseline=[weeks[current-timedelta(weeks=i)] for i in range(1,5)]
            typical=median(baseline)
            count=weeks[current]
            if count>=MIN_GROUP and count>=max(2*typical,typical+3):
                anomalies.append(dict(area=cluster['area'],category=cluster['category'],week=current.isoformat(),count=count,baseline_median=typical,method='four_week_median_spike',evidence_hash=digest([cluster['evidence_hash'],current,baseline,count]),human_status='unreviewed',approval='required'))
    recommendations=[dict(action='review recurring reports',area=c['area'],category=c['category'],approval='required',evidence_hash=c['evidence_hash'],human_status='unreviewed') for c in clusters if c['recurrence_candidate']]
    return dict(model=VERSION, provenance='SYNTHETIC_DEMO', hotspots=sorted(clusters,key=lambda c:-c['count']), graph=edges,root_cause_candidates=root_causes,anomaly_candidates=anomalies,
        historical_unresolved_workload={k:v for k,v in sorted(workload.items()) if v>=MIN_GROUP}, recommendations=recommendations,
        forecast_status='unavailable', missing_forecast_data=['verified asset identifiers','maintenance and inspection time series'], budget_status='unavailable',
        limitations=['Not current workload or verified incidents','Counts are not population-adjusted','Small groups suppressed','No causal or probability inference','Anomalies are heuristic historical candidates, not verified incidents'])

def sla_signal(due, now, estimated_remaining_hours):
    if due is None or due.utcoffset() is None or now.utcoffset() is None:
        return 'unknown'
    if not math.isfinite(estimated_remaining_hours) or estimated_remaining_hours < 0:
        raise ValueError('invalid remaining hours')
    remaining=(due-now).total_seconds()/3600
    return 'overdue' if remaining<=0 else 'scenario_at_risk' if estimated_remaining_hours>=remaining else 'scenario_on_track'

def simulate(queue, staff, jobs_per_staff_day, arrivals_per_day, sla_days, snapshot):
    if not all(type(x) is int and 0<=x<=100000 for x in (queue,staff,jobs_per_staff_day,arrivals_per_day,sla_days)) or min(staff,jobs_per_staff_day,sla_days)<1:
        raise ValueError('invalid simulation inputs')
    inputs=dict(queue=queue,staff=staff,jobs_per_staff_day=jobs_per_staff_day,arrivals_per_day=arrivals_per_day,sla_days=sla_days,snapshot=snapshot)
    capacity=staff*jobs_per_staff_day
    net=capacity-arrivals_per_day
    return dict(model=VERSION,inputs=inputs,hash=digest([VERSION,inputs]),capacity_per_day=capacity,
        queue_clear_days=math.ceil(queue/net) if net>0 else (0 if queue==0 else None),
        initial_queue_service_days=math.ceil(queue/capacity), scenario_sla_risk=queue>capacity*sla_days or net<0,
        sensitivity=[dict(staff=n,capacity=n*jobs_per_staff_day,net=n*jobs_per_staff_day-arrivals_per_day) for n in sorted({max(1,staff-1),staff,staff+1})],
        approval='required',budget_status='unavailable',limitations=['Constant daily rates; no individual wait or SLA probability','No live assignments or spending'])
