from datetime import datetime
from decimal import Decimal
from typing import Annotated

from sqlalchemy import BigInteger, Integer, Numeric
from sqlalchemy.orm import DeclarativeBase, mapped_column

BigIntPK = BigInteger().with_variant(Integer, "sqlite")

intpk = Annotated[int, mapped_column(BigIntPK, primary_key=True, autoincrement=True)]
money_col = Annotated[Decimal, mapped_column(Numeric(10, 2), default=Decimal("0.00"))]


class Base(DeclarativeBase):
    type_annotation_map = {
        Decimal: Numeric(10, 2),
    }


def utcnow_naive() -> datetime:
    from app.core.timeutils import now_mx

    return now_mx()
