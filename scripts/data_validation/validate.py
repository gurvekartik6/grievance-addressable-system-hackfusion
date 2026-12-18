"""Validate immutable synthetic source data; never print complaint content."""
from datetime import datetime
import json
from scripts.data_validation.loader import load_all_datasets, DatasetLoadError
from backend.app.core.department_names import normalize_department_name


def validate(datasets):
    errors = []
    def require(condition, label):
        if not condition:
            errors.append(label)
    def index(filename, key):
        rows = datasets[filename]
        result = {}
        for n, row in enumerate(rows, 2):
            value = row[key]
            require(bool(value.strip()) and value not in result, f'{filename}:{n}: invalid ID')
            result[value] = row
        return result
    departments = index('department_directory.csv', 'department_id')
    categories = index('grievance_category_master.csv', 'category_id')
    history = index('mock_grievance_history.csv', 'grievance_id')
    def boolean(row, field, label):
        require(row[field] in ('TRUE', 'FALSE'), f'{label}: invalid {field}')
        return row[field] == 'TRUE'
    def sla(row, label):
        try:
            require(int(row['sla_days']) > 0, f'{label}: invalid SLA')
        except ValueError:
            errors.append(f'{label}: invalid SLA')
    department_names = set()
    for key, row in departments.items():
        name = normalize_department_name(row['department_name']).lower()
        require(bool(name) and name not in department_names, f'{key}: duplicate or empty department name')
        department_names.add(name)
        require(row['is_real_contact'] == 'FALSE', f'{key}: non-synthetic contact')
        require(row['contact_email_demo'].endswith('.invalid'), f'{key}: unsafe demo email')
    for key, row in categories.items():
        require(row['default_priority'] in ('LOW','MEDIUM','HIGH','CRITICAL'), f'{key}: invalid default priority')
        require(row['responsible_department_id'] in departments, f'{key}: unknown department')
        sensitive = boolean(row, 'sensitive', key)
        hidden = boolean(row, 'identity_hiding', key)
        auto = boolean(row, 'auto_resolution_allowed', key)
        require(not ((sensitive or hidden) and auto), f'{key}: unsafe auto-resolution policy')
        sla(row, key)
    for key, row in history.items():
        category = categories.get(row['category_id'])
        require(category is not None, f'{key}: unknown category')
        require(row['department_id'] in departments, f'{key}: unknown department')
        require(row['data_origin'] == 'SYNTHETIC_DEMO', f'{key}: invalid provenance')
        sensitive = boolean(row, 'sensitive', key)
        hidden = boolean(row, 'identity_hiding', key)
        auto = boolean(row, 'ai_auto_closed', key)
        if category:
            for field in ('sensitive', 'identity_hiding', 'category', 'subcategory'):
                require(row[field] == category[field], f'{key}: category {field} mismatch')
            require(row['department_id'] == category['responsible_department_id'], f'{key}: routing mismatch')
            require(row['sla_days'] == category['sla_days'], f'{key}: SLA mismatch')
            require(not auto or category['auto_resolution_allowed']=='TRUE', f'{key}: historical automation not permitted')
            sensitive |= category['sensitive'] == 'TRUE'
            hidden |= category['identity_hiding'] == 'TRUE'
        require(not ((sensitive or hidden) and auto), f'{key}: unsafe historical closure')
        if (sensitive or hidden) and row['status'] in ('Resolved', 'Closed'):
            require(row['resolution_actor'] == 'HUMAN_OFFICER', f'{key}: missing human resolution')
        sla(row, key)
        try:
            start = datetime.strptime(row['submission_date'], '%d-%m-%Y')
            if row['resolution_date']:
                end = datetime.strptime(row['resolution_date'], '%d-%m-%Y')
                require(end >= start, f'{key}: resolution before submission')
        except ValueError:
            errors.append(f'{key}: invalid date')
    return errors


def main():
    try:
        datasets = load_all_datasets()
        errors = validate(datasets)
    except DatasetLoadError as exc:
        print(str(exc))
        return 1
    print(json.dumps({'counts': {k: len(v) for k, v in datasets.items()}, 'errors': errors}, indent=2))
    return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main())
