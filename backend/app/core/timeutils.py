"""Fechas de negocio en hora local del restaurante.

La base de datos (MariaDB -06:00) y Laravel (America/Mexico_City) trabajan con
datetimes naive en hora local. Se preserva esa semántica.
"""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.core.config import get_settings


def now_mx() -> datetime:
    tz = ZoneInfo(get_settings().timezone)
    return datetime.now(tz).replace(tzinfo=None)


def today_mx() -> date:
    return now_mx().date()
