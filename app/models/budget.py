from sqlalchemy import Enum, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin
from app.models.enums import BudgetItemKind, BudgetMonthStatus, TemplateType


class BudgetMonth(TimestampMixin, Base):
    __tablename__ = "budget_months"
    __table_args__ = (UniqueConstraint("user_id", "month"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    month: Mapped[str] = mapped_column(String(7), nullable=False, index=True)
    planned_income: Mapped[int] = mapped_column(Integer, nullable=False)
    template_type: Mapped[TemplateType] = mapped_column(
        Enum(TemplateType, native_enum=False),
        nullable=False,
        default=TemplateType.CUSTOM,
    )
    status: Mapped[BudgetMonthStatus] = mapped_column(
        Enum(BudgetMonthStatus, native_enum=False),
        nullable=False,
        default=BudgetMonthStatus.DRAFT,
    )
    notes: Mapped[str | None] = mapped_column(Text)

    user = relationship("User", back_populates="budget_months")
    budget_items = relationship(
        "BudgetItem",
        back_populates="budget_month",
        cascade="all, delete-orphan",
        order_by="BudgetItem.sort_order",
    )
    transactions = relationship("Transaction", back_populates="budget_month")
    recurring_occurrences = relationship("RecurringOccurrence", back_populates="budget_month")


class BudgetItem(TimestampMixin, Base):
    __tablename__ = "budget_items"
    __table_args__ = (UniqueConstraint("budget_month_id", "code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    budget_month_id: Mapped[int] = mapped_column(ForeignKey("budget_months.id"), nullable=False)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("budget_items.id"))
    code: Mapped[str] = mapped_column(String(100), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    planned_amount: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[BudgetItemKind] = mapped_column(Enum(BudgetItemKind, native_enum=False), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    budget_month = relationship("BudgetMonth", back_populates="budget_items")
    parent = relationship("BudgetItem", remote_side="BudgetItem.id", back_populates="children")
    children = relationship("BudgetItem", back_populates="parent", order_by="BudgetItem.sort_order")
    transactions = relationship("Transaction", back_populates="budget_item")
