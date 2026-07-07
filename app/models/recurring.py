from sqlalchemy import Boolean, Enum, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin
from app.models.enums import RecurringOccurrenceStatus


class RecurringExpense(TimestampMixin, Base):
    __tablename__ = "recurring_expenses"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    default_amount: Mapped[int] = mapped_column(Integer, nullable=False)
    budget_item_code: Mapped[str] = mapped_column(String(100), nullable=False)
    default_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    occurrences = relationship("RecurringOccurrence", back_populates="recurring_expense")


class RecurringOccurrence(TimestampMixin, Base):
    __tablename__ = "recurring_occurrences"
    __table_args__ = (UniqueConstraint("recurring_expense_id", "budget_month_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    recurring_expense_id: Mapped[int] = mapped_column(ForeignKey("recurring_expenses.id"), nullable=False)
    budget_month_id: Mapped[int] = mapped_column(ForeignKey("budget_months.id"), nullable=False)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    status: Mapped[RecurringOccurrenceStatus] = mapped_column(
        Enum(RecurringOccurrenceStatus, native_enum=False),
        nullable=False,
        default=RecurringOccurrenceStatus.PENDING,
    )
    transaction_id: Mapped[int | None] = mapped_column(ForeignKey("transactions.id"), unique=True)

    recurring_expense = relationship("RecurringExpense", back_populates="occurrences")
    budget_month = relationship("BudgetMonth", back_populates="recurring_occurrences")
    transaction = relationship("Transaction", back_populates="occurrence")
