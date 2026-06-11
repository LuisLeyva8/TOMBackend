from datetime import date, datetime, time
from decimal import Decimal


def money(value: Decimal | float | int | None) -> float:
    if value is None:
        return 0.0
    return float(round(Decimal(str(value)), 2))


def fmt_datetime(value: datetime | None) -> str | None:
    return value.strftime("%Y-%m-%d %H:%M:%S") if value else None


def fmt_date(value: date | None) -> str | None:
    return value.strftime("%Y-%m-%d") if value else None


def fmt_time(value: time | None) -> str | None:
    return value.strftime("%H:%M:%S") if value else None
