"""Fail-closed M04 policy: human review only; no closure or assignment execution."""

def evaluate(rules, grievance, category):
    if rules != {'schema_version': 1, 'require_human_review': True}:
        raise ValueError('Unsupported policy')
    sensitive = bool(grievance.is_sensitive or category.sensitive or grievance.identity_hidden or category.identity_hiding)
    return {'outcome':'human_review_required','sensitive':sensitive,'auto_close_allowed':False}
