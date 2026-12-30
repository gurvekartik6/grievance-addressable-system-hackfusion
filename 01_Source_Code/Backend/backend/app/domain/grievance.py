from datetime import timedelta

# Only registration/enrichment transitions are enabled in M03.
TRANSITIONS = {
    'submitted': {'enrichment_pending'},
    'enrichment_pending': {'triage', 'enrichment_delayed'},
    'enrichment_delayed': {'triage'},
}

def validate_transition(current, target):
    if target not in TRANSITIONS.get(current, set()):
        raise ValueError('Transition not enabled')

def sla_due(submitted, days):
    if days is None or days < 0:
        raise ValueError('Invalid SLA configuration')
    return submitted + timedelta(days=days)

def missing_fields(fields):
    return [key for key in ('description','locality_reference','category_candidate') if not fields.get(key)]
