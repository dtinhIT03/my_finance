from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.models import BudgetItem, RecurringOccurrence
from app.models.enums import RecurringOccurrenceStatus, TransactionSource, TransactionType
from app.schemas.recurring import RecurringOccurrenceUpdateInput
from app.schemas.transaction import TransactionInput
from app.services.errors import NotFoundError, ValidationError
from app.services.transaction_service import create_transaction


def list_occurrences(session: Session, user_id: int, month: str) -> list[RecurringOccurrence]:
    return list(
        session.scalars(
            select(RecurringOccurrence)
            .options(
                joinedload(RecurringOccurrence.recurring_expense),
                joinedload(RecurringOccurrence.transaction),
                joinedload(RecurringOccurrence.budget_month),
            )
            .join(RecurringOccurrence.budget_month)
            .where(RecurringOccurrence.budget_month.has(month=month), RecurringOccurrence.budget_month.has(user_id=user_id))
            .order_by(RecurringOccurrence.id)
        )
    )


def update_occurrence(session: Session, user_id: int, data: RecurringOccurrenceUpdateInput) -> RecurringOccurrence:
    occurrence = session.scalar(
        select(RecurringOccurrence)
        .options(joinedload(RecurringOccurrence.recurring_expense), joinedload(RecurringOccurrence.budget_month))
        .join(RecurringOccurrence.budget_month)
        .where(RecurringOccurrence.id == data.occurrence_id, RecurringOccurrence.budget_month.has(user_id=user_id))
    )
    if occurrence is None:
        raise NotFoundError("Không tìm thấy recurring occurrence.")

    occurrence.amount = data.amount
    occurrence.status = data.status

    if data.status == RecurringOccurrenceStatus.SKIPPED:
        occurrence.transaction_id = None
        session.commit()
        return occurrence

    if data.status == RecurringOccurrenceStatus.PAID:
        item = session.scalar(
            select(BudgetItem).where(
                BudgetItem.budget_month_id == occurrence.budget_month_id,
                BudgetItem.code == occurrence.recurring_expense.budget_item_code,
            )
        )
        if item is None:
            raise ValidationError("Không tìm thấy category tương ứng cho khoản định kỳ.")

        transaction_type = TransactionType.EXPENSE
        if item.kind.value == "DEBT":
            transaction_type = TransactionType.DEBT_PAYMENT
        elif item.kind.value == "SAVING":
            transaction_type = TransactionType.SAVING_TRANSFER

        transaction = create_transaction(
            session,
            user_id,
            TransactionInput(
                budget_item_id=item.id,
                transaction_date=date.fromisoformat(f"{occurrence.budget_month.month}-01"),
                amount=data.amount,
                transaction_type=transaction_type,
                payment_method=data.payment_method,
                source=TransactionSource.RECURRING,
                note=data.note or f"Recurring: {occurrence.recurring_expense.name}",
                recurring_occurrence_id=occurrence.id,
            ),
        )
        session.refresh(occurrence)
        return occurrence

    session.commit()
    return occurrence
