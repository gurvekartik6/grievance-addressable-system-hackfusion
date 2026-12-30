"""Complete JanSahayak domain model registry.

All tables are declared here so Alembic can discover the complete metadata.
Business state transitions and authorization remain service-layer responsibilities.
"""
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID

from sqlalchemy.orm import relationship

from backend.app.models.base import CommonModel


def _model(name, table, columns, constraints=()):
    attrs = {"__tablename__": table}
    if constraints:
        attrs["__table_args__"] = tuple(constraints)
    for col_name, col_type, options in columns:
        options = dict(options)
        foreign_key = options.pop("foreign_key", None)
        if foreign_key:
            attrs[col_name] = Column(col_type, ForeignKey(foreign_key, **{
                k: options.pop(k) for k in list(options) if k == "ondelete"
            }), **options)
        else:
            attrs[col_name] = Column(col_type, **options)
    return type(name, (CommonModel,), attrs)


def S(name, length=160, **kw): return (name, String(length), kw)
def T(name, **kw): return (name, Text(), kw)
def B(name, **kw): return (name, Boolean(), kw)
def I(name, **kw): return (name, Integer(), kw)
def N(name, precision=12, scale=4, **kw): return (name, Numeric(precision, scale), kw)
def J(name, **kw): return (name, JSONB(¶»§q«^