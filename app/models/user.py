from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(64), nullable=False)

    budget_months = relationship("BudgetMonth", back_populates="user")
    daily_checkins = relationship("DailyCheckIn", back_populates="user")
    push_subscriptions = relationship("PushSubscription", back_populates="user")
