from datetime import date, datetime, time

from sqlalchemy import Boolean, Date, DateTime, Enum, String, Time
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.enums import DailyCheckInStatus


class DailyCheckIn(Base):
    __tablename__ = "daily_checkins"

    id: Mapped[int] = mapped_column(primary_key=True)
    checkin_date: Mapped[date] = mapped_column(Date, unique=True, nullable=False)
    status: Mapped[DailyCheckInStatus] = mapped_column(
        Enum(DailyCheckInStatus, native_enum=False),
        nullable=False,
        default=DailyCheckInStatus.NO_SPEND,
    )
    confirmed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class PushSubscription(Base):
    __tablename__ = "push_subscriptions"

    id: Mapped[int] = mapped_column(primary_key=True)
    endpoint: Mapped[str] = mapped_column(String(1024), unique=True, nullable=False)
    p256dh: Mapped[str] = mapped_column(String(512), nullable=False)
    auth: Mapped[str] = mapped_column(String(512), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    reminder_time: Mapped[time] = mapped_column(Time, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="Asia/Ho_Chi_Minh")
    last_reminder_date: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
