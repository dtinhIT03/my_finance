from datetime import date

from sqlalchemy import Date, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin
from app.models.enums import FundAccountCode


class FundAccount(TimestampMixin, Base):
    __tablename__ = "fund_accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[FundAccountCode] = mapped_column(
        Enum(FundAccountCode, native_enum=False),
        unique=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    opening_balance: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    minimum_target: Mapped[int] = mapped_column(Integer, nullable=False)
    better_target: Mapped[int] = mapped_column(Integer, nullable=False)

    entries = relationship("FundEntry", back_populates="fund_account", cascade="all, delete-orphan")


class FundEntry(Base):
    __tablename__ = "fund_entries"

    id: Mapped[int] = mapped_column(primary_key=True)
    fund_account_id: Mapped[int] = mapped_column(ForeignKey("fund_accounts.id"), nullable=False)
    transaction_id: Mapped[int | None] = mapped_column(ForeignKey("transactions.id"), unique=True)
    entry_date: Mapped[date] = mapped_column(Date, nullable=False)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[date] = mapped_column(Date, nullable=False)

    fund_account = relationship("FundAccount", back_populates="entries")
    transaction = relationship("Transaction", back_populates="fund_entry")
