"""Shared normalization for the department master and staff scopes."""


def normalize_department_name(name: str) -> str:
    return ' '.join(name.split())


def normalized_department_name_sql(column):
    from sqlalchemy import func

    return func.lower(func.btrim(func.regexp_replace(column, '[[:space:]]+', ' ', 'g')))
