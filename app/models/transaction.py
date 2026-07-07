from datetime import date, datetime

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin
from app.models.enums import PaymentMethod, TransactionSource, TransactionType


class Transaction(TimestampMixin, Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(primary_key=True)
    budget_month_id: Mapped[int] = mapped_column(ForeignKey("budget_months.id"), nullable=False, index=True)
    budget_item_id: Mapped[int] = mapped_column(ForeignKey("budget_items.id"), nullable=False, index=True)
    transaction_type: Mapped[TransactionType] = mapped_column(
        Enum(TransactionType, native_enum=False),
        nullable=False,
    )
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    payment_method: Mapped[PaymentMethod] = mapped_column(
        Enum(PaymentMethod, native_enum=False),
        nullable=False,
        default=PaymentMethod.CASH,
    )
    source: Mapped[TransactionSource] = mapped_column(
        Enum(TransactionSource, native_enum=False),
        nullable=False,
        default=TransactionSource.MANUAL,
    )
    note: Mapped[str | None] = mapped_column(Text)
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    budget_month = relationship("BudgetMonth", back_populates="transactions")
    budget_item = relationship("BudgetItem", back_populates="transactions")
    occurrence = relationship("RecurringOccurrence", back_populates="transaction", uselist=False)
    fund_entry = relationship("FundEntry", back_populates="transaction", uselist=False)
