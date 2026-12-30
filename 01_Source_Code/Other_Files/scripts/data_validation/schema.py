from dataclasses import dataclass


@dataclass(frozen=True)
class DatasetSchema:
    filename: str
    required_columns: tuple[str, ...]


DATASET_SCHEMAS = (
    DatasetSchema('department_directory.csv', ('department_id', 'department_name', 'service_scope', 'jurisdiction_type', 'jurisdiction_mapping', 'contact_email_demo', 'contact_channel', 'mock_webhook_id', 'is_real_contact', 'notes')),
    DatasetSchema('grievance_category_master.csv', ('category_id', 'category', 'subcategory', 'responsible_department_id', 'responsible_department', 'default_assignee', 'sla_days', 'sensitive', 'identity_hiding', 'default_priority', 'auto_resolution_allowed', 'policy_note')),
    DatasetSchema('mock_grievance_history.csv', ('grievance_id', 'complaint_text', 'category_id', 'category', 'subcategory', 'department_id', 'broad_location_taluka', 'broad_location_locality', 'submission_date', 'resolution_date', 'status', 'resolution_text', 'citizen_feedback', 'priority', 'sla_days', 'sensitive', 'identity_hiding', 'resolution_actor', 'ai_auto_closed', 'data_origin')),
)
