from __future__ import annotations

from datetime import datetime

from sqlalchemy import Select, desc, select
from sqlalchemy.orm import Session, joinedload

from app.models import BudgetItem, BudgetMonth, FundAccount, FundEntry, RecurringOccurrence, Transaction
from app.models.enums import (
    BudgetItemKind,
    FundAccountCode,
    PaymentMethod,
    RecurringOccurrenceStatus,
    TransactionSource,
    TransactionType,
)
from app.schemas.transaction import TransactionInput, TransactionUpdateInput
from app.services.errors import NotFoundError, ValidationError
from app.utils.time import utc_now


def list_transactions(session: Session, user_id: int, month: str | None = None) -> list[Transaction]:
    query = (
        select(Transaction)
        .options(joinedload(Transaction.budget_item), joinedload(Transaction.budget_month))
        .join(BudgetMonth)
        .where(BudgetMonth.user_id == user_id)
        .where(Transaction.deleted_at.is_(None))
        .order_by(desc(Transaction.transaction_date), desc(Transaction.created_at))
    )
    if month:
        query = query.where(BudgetMonth.month == month)
    return list(session.scalars(query))


def get_transaction(session: Session, user_id: int, transaction_id: int) -> Transaction:
    transaction = session.scalar(
        select(Transaction)
        .options(joinedload(Transaction.budget_item), joinedload(Transaction.budget_month))
        .join(BudgetMonth)
        .where(Transaction.id == transaction_id, BudgetMonth.user_id == user_id)
    )
    if transaction is None:
        raise NotFoundError("Không tìm thấy giao dịch.")
    return transaction


def create_transaction(session: Session, user_id: int, data: TransactionInput) -> Transaction:
    item = _get_budget_item_for_write(session, user_id, data.budget_item_id)
    data = _normalize_transaction_type(item, data)
    _validate_transaction_input(item, data)

    transaction = Transaction(
        budget_month_id=item.budget_month_id,
        budget_item_id=item.id,
        transaction_type=data.transaction_type,
        transaction_date=data.transaction_date,
        amount=data.amount,
        payment_method=data.payment_method,
        source=data.source,
        note=data.note,
    )
    session.add(transaction)
    session.flush()

    _sync_related_records(session, transaction, item, data.recurring_occurrence_id)
    session.commit()
    session.refresh(transaction)
    return transaction


def update_transaction(session: Session, user_id: int, data: TransactionUpdateInput) -> Transaction:
    transaction = get_transaction(session, user_id, data.transaction_id)
    item = _get_budget_item_for_write(session, user_id, data.budget_item_id)
    data = _normalize_transaction_type(item, data)
    _validate_transaction_input(item, data)

    transaction.budget_month_id = item.budget_month_id
    transaction.budget_item_id = item.id
    transaction.transaction_type = data.transaction_type
    transaction.transaction_date = data.transaction_date
    transaction.amount = data.amount
    transaction.payment_method = data.payment_method
    transaction.source = data.source
    transaction.note = data.note
    transaction.deleted_at = None
    session.flush()

    _remove_related_records(session, transaction)
    _sync_related_records(session, transaction, item, data.recurring_occurrence_id)
    session.commit()
    session.refresh(transaction)
    return transaction


def soft_delete_transaction(session: Session, user_id: int, transaction_id: int) -> Transaction:
    transaction = get_transaction(session, user_id, transaction_id)
    transaction.deleted_at = utc_now()
    _remove_related_records(session, transaction)
    session.commit()
    return transaction


def restore_transaction(session: Session, user_id: int, transaction_id: int) -> Transaction:
    transaction = get_transaction(session, user_id, transaction_id)
    if transaction.deleted_at is None:
        return transaction
    item = _get_budget_item_for_write(session, user_id, transaction.budget_item_id)
    transaction.deleted_at = None
    session.flush()
    _sync_related_records(session, transaction, item, None)
    session.commit()
    session.refresh(transaction)
    return transaction


def get_last_used_payment_method(session: Session, user_id: int) -> PaymentMethod:
    method = session.scalar(
        select(Transaction.payment_method)
        .join(BudgetMonth)
        .where(BudgetMonth.user_id == user_id)
        .where(Transaction.deleted_at.is_(None), Transaction.source == TransactionSource.MANUAL)
        .order_by(desc(Transaction.created_at))
    )
    return method or PaymentMethod.CASH


def get_last_manual_transaction(session: Session, user_id: int) -> Transaction | None:
    return session.scalar(
        select(Transaction)
        .options(joinedload(Transaction.budget_item))
        .join(BudgetMonth)
        .where(BudgetMonth.user_id == user_id)
        .where(Transaction.deleted_at.is_(None), Transaction.source == TransactionSource.MANUAL)
        .order_by(desc(Transaction.created_at))
    )


def _get_budget_item_for_write(session: Session, user_id: int, budget_item_id: int) -> BudgetItem:
    item = session.scalar(
        select(BudgetItem)
        .options(joinedload(BudgetItem.children), joinedload(BudgetItem.budget_month))
        .join(BudgetMonth)
        .where(BudgetItem.id == budget_item_id, BudgetMonth.user_id == user_id)
    )
    if item is None:
        raise NotFoundError("Không tìm thấy budget item.")
    return item


def _validate_transaction_input(item: BudgetItem, data: TransactionInput) -> None:
    if data.amount <= 0:
        raise ValidationError("Số tiền phải lớn hơn 0.")

    transaction_month = data.transaction_date.strftime("%Y-%m")
    if item.budget_month.month != transaction_month:
        raise ValidationError("Budget item phải thuộc đúng tháng giao dịch.")

    if item.children:
        raise ValidationError("Không thể ghi giao dịch trực tiếp vào mục cha đã có mục con.")

    if data.transaction_type == TransactionType.SAVING_TRANSFER and item.kind != BudgetItemKind.SAVING:
        raise ValidationError("SAVING_TRANSFER chỉ được gắn với mục SAVING.")
    if data.transaction_type == TransactionType.DEBT_PAYMENT and item.kind != BudgetItemKind.DEBT:
        raise ValidationError("DEBT_PAYMENT chỉ được gắn với mục DEBT.")
    if data.transaction_type == TransactionType.EXPENSE and item.kind in {
        BudgetItemKind.SAVING,
        BudgetItemKind.DEBT,
    }:
        raise ValidationError("EXPENSE không phù hợp với mục SAVING hoặc DEBT.")


def _normalize_transaction_type(item: BudgetItem, data: TransactionInput) -> TransactionInput:
    if item.kind == BudgetItemKind.SAVING:
        return data.model_copy(update={"transaction_type": TransactionType.SAVING_TRANSFER})
    if item.kind == BudgetItemKind.DEBT:
        return data.model_copy(update={"transaction_type": TransactionType.DEBT_PAYMENT})
    if data.transaction_type in {TransactionType.SAVING_TRANSFER, TransactionType.DEBT_PAYMENT}:
        return data.model_copy(update={"transaction_type": TransactionType.EXPENSE})
    return data


def _sync_related_records(
    session: Session,
    transaction: Transaction,
    item: BudgetItem,
    recurring_occurrence_id: int | None,
) -> None:
    _sync_fund_entry(session, transaction, item)
    _sync_occurrence(session, transaction, recurring_occurrence_id)


def _remove_related_records(session: Session, transaction: Transaction) -> None:
    occurrence = session.scalar(
        select(RecurringOccurrence).where(RecurringOccurrence.transaction_id == transaction.id)
    )
    if occurrence:
        occurrence.transaction_id = None
        occurrence.status = RecurringOccurrenceStatus.PENDING

    fund_entry = session.scalar(select(FundEntry).where(FundEntry.transaction_id == transaction.id))
    if fund_entry:
        session.delete(fund_entry)


def _sync_occurrence(session: Session, transaction: Transaction, recurring_occurrence_id: int | None) -> None:
    if recurring_occurrence_id is None and transaction.source != TransactionSource.RECURRING:
        return

    occurrence = None
    if recurring_occurrence_id is not None:
        occurrence = session.scalar(
            select(RecurringOccurrence).where(RecurringOccurrence.id == recurring_occurrence_id)
        )
    elif transaction.source == TransactionSource.RECURRING:
        occurrence = session.scalar(
            select(RecurringOccurrence).where(RecurringOccurrence.transaction_id == transaction.id)
        )

    if occurrence:
        occurrence.transaction_id = transaction.id
        occurrence.status = RecurringOccurrenceStatus.PAID


def _sync_fund_entry(session: Session, transaction: Transaction, item: BudgetItem) -> None:
    fund_code = None
    if transaction.transaction_type == TransactionType.SAVING_TRANSFER and item.code == "emergency_fund":
        fund_code = FundAccountCode.EMERGENCY
    elif transaction.transaction_type == TransactionType.SAVING_TRANSFER and item.code == "long_term_saving":
        fund_code = FundAccountCode.LONG_TERM_SAVING

    if fund_code is None:
        return

    fund_account = session.scalar(select(FundAccount).where(FundAccount.code == fund_code))
    if fund_account is None:
        return

    session.add(
        FundEntry(
            fund_account_id=fund_account.id,
            transaction_id=transaction.id,
            entry_date=transaction.transaction_date,
            amount=transaction.amount,
            note=transaction.note,
            created_at=transaction.transaction_date,
        )
    )
