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
            attrs[col_name] = Column(
                col_type,
                ForeignKey(
                    foreign_key, **{k: options.pop(k) for k in list(options) if k == "ondelete"}
                ),
                **options,
            )
        else:
            attrs[col_name] = Column(col_type, **options)
    return type(name, (CommonModel,), attrs)


def S(name, length=160, **kw):
    return (name, String(length), kw)


def T(name, **kw):
    return (name, Text(), kw)


def B(name, **kw):
    return (name, Boolean(), kw)


def I(name, **kw):
    return (name, Integer(), kw)


def N(name, precision=12, scal¶»§q«^u‘•¹”€øô€À9½¹™¥‘•¹”€ğô€Ä¤ˆ°(€€€€€€€€€€€¹…µ”ô‰­}¥¹Ñ•±±¥•¹•}™¥¹‘¥¹}½¹™¥‘•¹”ˆ°(€€€€€€€€¤°(€€€t°(¤)É…Á¡9½‘”€ô}µ½‘•° (€€€€‰É…Á¡9½‘”ˆ°(€€€€‰É…Á¡}¹½‘•Ìˆ°(€€€l(€€€€€€€L ‰•¹Ñ¥Ñå}ÑåÁ”ˆ°€àÀ°¹Õ±±…‰±”õ…±Í”¤°(€€€€€€€L ‰•¹Ñ¥Ñå}­•äˆ°€ÄàÀ°¹Õ±±…‰±”õ…±Í”¤°(€€€€€€€L ‰‘¥ÍÁ±…å}±…‰•°ˆ°€ÈĞÀ°¹Õ±±…‰±”õ…±Í”¤°(€€€€€€€L ‰Í½ÕÉ•}ÍÕ‰©•Ñ}ÑåÁ”ˆ°€àÀ¤°(€€€€€€€€ ‰Í½ÕÉ•}ÍÕ‰©•Ñ}¥ˆ°UU%¡…Í}ÕÕ¥õQÉÕ”¤°ì‰¹Õ±±…‰±”ˆèQÉÕ•ô¤°(€€€€€€€( ‰…ÑÑÉ¥‰ÕÑ•Ìˆ¤°(€€€€€€€( ‰ÁÉ½Ù•¹…¹”ˆ¤°(€€€t°(€€€mU¹¥ÅÕ•½¹ÍÑÉ…¥¹Ğ ‰•¹Ñ¥Ñå}ÑåÁ”ˆ°€‰•¹Ñ¥Ñå}­•äˆ°¹…µ”ô‰ÕÅ}É…Á¡}•¹Ñ¥Ñå}­•äˆ¥t°(¤)É…Á¡‘”€ô}µ½‘•° (€€€€‰É…Á¡‘”ˆ°(€€€€‰É…Á¡}•‘•Ìˆ°(€€€l(€€€€€€€}™¬ ‰Í½ÕÉ•}¹½‘•}¥ˆ°€‰É…Á¡}¹½‘•Ì¹¥ˆ°¹Õ±±…‰±”õ…±Í”°½¹‘•±•Ñ”ô‰Mˆ¤°(€€€€€€€}™¬ ‰Ñ…É•Ñ}¹½‘•}¥ˆ°€‰É…Á¡}¹½‘•Ì¹¥ˆ°¹Õ±±…‰±”õ…±Í”°½¹‘•±•Ñ”ô‰Mˆ¤°(€€€€€€€L ‰É•±…Ñ¥½¹}ÑåÁ”ˆ°€àÀ°¹Õ±±…‰±”õ…±Í”¤°(€€€€€€€8 ‰½¹™¥‘•¹”ˆ°€Ø°€Ô¤°(€€€€€€€L ‰½¹™¥Éµ…Ñ¥½¹}ÍÑ…ÑÕÌˆ°€ÌÀ°¹Õ±±…‰±”õ…±Í”°‘•™…Õ±Ğô‰ÍÕ•ÍÑ•ˆ¤°(€€€€€€€( ‰•Ù¥‘•¹”ˆ¤°(€€€t°(€€€l(€€€€€€€U¹¥ÅÕ•½¹ÍÑÉ…¥¹Ğ (€€€€€€€€€€€€‰Í½ÕÉ•}¹½‘•}¥ˆ°(€€€€€€€€€€€€‰Ñ…É•Ñ}¹½‘•}¥ˆ°(€€€€€€€€€€€€‰É•±…Ñ¥½¹}ÑåÁ”ˆ°(€€€€€€€€€€€¹…µ”ô‰ÕÅ}É…Á¡}•‘”ˆ°(€€€€€€€€¤°(€€€€€€€¡•­½¹ÍÑÉ…¥¹Ğ (€€€€€€€€€€€€‰Í½ÕÉ•}¹½‘•}¥€ğøÑ…É•Ñ}¹½‘•}¥ˆ°(€€€€€€€€€€€¹…µ”ô‰­}É…Á¡}•‘•}¹½}Í•±™}±½½Àˆ°(€€€€€€€€¤°(€€€€€€€¡•­½¹ÍÑÉ…¥¹Ğ (€€€€€€€€€€€€‰½¹™¥‘•¹”%L9U10=H€¡½¹™¥‘•¹”€øô€À9½¹™¥‘•¹”€ğô€Ä¤ˆ°(€€€€€€€€€€€¹…µ”ô‰­}É…Á¡}•‘•}½¹™¥‘•¹”ˆ°(€€€€€€€€¤°(€€€t°(¤)M¥µÕ±…Ñ¥½¹IÕ¸€ô}µ½‘•° (€€€€‰M¥µÕ±…Ñ¥½¹IÕ¸ˆ°(€€€€‰Í¥µÕ±…Ñ¥½¹~ÚîÆ­y