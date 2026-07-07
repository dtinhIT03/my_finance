from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from app.config import get_settings


def get_business_timezone() -> ZoneInfo:
    return ZoneInfo(get_settings().timezone)


def utc_now() -> datetime:
    return datetime.now(UTC)


def local_now() -> datetime:
    return datetime.now(get_business_timezone())


def local_today() -> date:
    return local_now().date()
